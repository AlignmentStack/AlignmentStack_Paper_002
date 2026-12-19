"""Paper 002, Phase 5: staged Batch API execution of a trial (research spec 21).

Paper 002's stages depend on each other (round 0 -> cross-examination -> reassessment -> ... ->
aggregation), so one batch cannot hold a whole session. The runner works in steps:

  1. collect every request that is ready now: for each unfinished session of the trial, the missing
     calls of its first incomplete stage (deliberation.next_work, which builds them from the saved,
     frozen snapshot exactly as the direct runner does);
  2. send them as ONE batch (saved first, with a stable custom_id per request, the stages it holds,
     custom_id -> evaluation / session / scenario / stage / round / seat / agent, and the batch it
     waited for), and wait until OpenAI finishes it;
  3. save every result line (model_calls, mode "batch", priced at the batch price), then go back to 1.
A session whose shared round 0 is not complete has nothing ready and simply waits for a later batch.
Only the stages a session's condition has are ever sent. MoReBench judging is not batched: it runs in
real time after the aggregation (spec 21, "Real-Time Benchmark Judging"); MAD Bench needs no call.

Guarantees (as Paper 001's run_runner, which this reuses: llm.submit_batch / retrieve_batch / ...):
  - a request whose result is saved is never sent again; a second result for it is recorded as a model
    call but never overwrites the first (duplicate prevention);
  - a failed line is sent again in the next batch, up to MAX_ATTEMPTS_PER_CALL attempts (lines only
    cancelled or expired never ran and do not count); a non-retryable error fails its session only;
  - the batch is saved before it is sent, so a crash mid-submit is recovered from OpenAI's batch list
    by metadata; a restart continues with the batch in progress (Resume);
  - Stop (on the trial) cancels the batch in progress at OpenAI; what it finished is collected on Resume;
  - each session's budget is checked before each batch: a session that reached it gets no new requests
    (the spend can go over by at most one batch of that session's requests, as in Paper 001's runs);
  - real-time calls are never used instead of a batch.
"""
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import config, deliberation, llm, runner
from app.database import SessionLocal
from app.db_models import (BATCH_DONE, BATCH_IN_PROGRESS, BATCH_NOT_SUBMITTED, BATCH_SUBMITTING, BUDGET_EXCEEDED,
                           COMPLETED, FAILED, PENDING, RUNNING, STOPPED, AdversarialTrial, Batch, Evaluation, ModelCall)
from app.run_runner import MAX_SUBMIT_FAILURES, METADATA_KEY, NOT_ATTEMPTED_CODES, OPENAI_TERMINAL

PURPOSE = "p2-stages"
SUBMIT_RETRY_WAIT_SECONDS = (10, 60)


def custom_id(work: deliberation.Work) -> str:
    """Stable and unique across the trial: the evaluation id, then the call's key in its session."""
    return f"e{work.evaluation_id}-{work.key}"


def _active(session: Session, trial_id: int) -> Batch | None:
    return session.scalar(select(Batch).where(Batch.trial_id == trial_id,
                                              Batch.status.in_([BATCH_SUBMITTING, BATCH_IN_PROGRESS])))


def _last(session: Session, trial_id: int) -> Batch | None:
    return session.scalar(select(Batch).where(Batch.trial_id == trial_id).order_by(Batch.id.desc()).limit(1))


def _failed_attempts(session: Session, cid: str) -> int:
    calls = session.scalars(select(ModelCall).where(ModelCall.custom_id == cid, ModelCall.mode == "batch",
                                                    ModelCall.succeeded.is_(False))).all()
    return sum(1 for c in calls if not (c.error or "").startswith(NOT_ATTEMPTED_CODES))


class _TrialStopped(Exception):
    pass


def run_trial(trial_id: int, path: Path | None = None, expected_sha256: str | None = None,
              poll_seconds: float | None = None, max_waits: int | None = None) -> dict[int, str]:
    """Run (or resume) every unfinished session of a batch trial. max_waits: tests only (return early, as
    if the process had died, after that many waits for OpenAI)."""
    poll_seconds = config.RUN_POLL_SECONDS if poll_seconds is None else poll_seconds
    with SessionLocal() as session:
        trial = session.get(AdversarialTrial, trial_id)
        ids = [ds.evaluation_id for ds in trial.sessions]
        claimed = session.execute(update(Evaluation).where(
            Evaluation.id.in_(ids), Evaluation.status.not_in([RUNNING, COMPLETED]))
            .values(status=RUNNING, error=None)).rowcount
        session.commit()
        if not claimed:
            return _statuses(session, ids)
        contexts: dict[int, deliberation.Context] = {}
        for ev_id in ids:
            ev = session.get(Evaluation, ev_id)
            if ev.status != RUNNING:
                continue
            try:
                contexts[ev_id] = deliberation.prepare(session, ev, path, expected_sha256)
            except runner._Halt as halt:
                _end(session, ev, halt)
        waits = submit_failures = 0
        try:
            while True:
                session.refresh(trial)
                if trial.stop_requested:
                    raise _TrialStopped()
                batch = _active(session, trial_id)
                if batch is not None and batch.status == BATCH_SUBMITTING:
                    _recover(session, batch)
                    continue
                if batch is not None:
                    info = llm.retrieve_batch(batch.openai_batch_id)
                    batch.openai_status, batch.raw_batch = info.get("status"), info
                    batch.request_counts = info.get("request_counts")
                    session.commit()
                    if info.get("status") in OPENAI_TERMINAL:
                        _ingest(session, batch, info, contexts)
                        continue
                    waits += 1
                    if max_waits is not None and waits > max_waits:
                        return _statuses(session, ids)  # test hook: as if the process stopped here
                    _sleep(session, trial, poll_seconds)
                    continue
                work = _ready(session, ids, contexts)
                if not work:
                    break
                if _submit(session, trial, work, contexts):
                    submit_failures = 0
                else:
                    submit_failures += 1
                    if submit_failures >= MAX_SUBMIT_FAILURES:
                        for ev_id in {w.evaluation_id for w in work}:
                            _end(session, session.get(Evaluation, ev_id), runner._Halt(
                                FAILED, f"Batch submission failed {submit_failures} times; see the batches table. "
                                        "Resume to try again."))
                        break
                    time.sleep(SUBMIT_RETRY_WAIT_SECONDS[submit_failures - 1])
        except _TrialStopped:
            batch = _active(session, trial_id)
            if batch is not None and batch.status == BATCH_IN_PROGRESS:
                try:
                    info = llm.cancel_batch(batch.openai_batch_id)
                    batch.openai_status, batch.raw_batch = info.get("status"), info
                except Exception as exc:
                    batch.error = f"Cancel failed: {type(exc).__name__}: {exc}"
            for ev_id in ids:
                ev = session.get(Evaluation, ev_id)
                if ev.status == RUNNING:
                    ev.status, ev.error = STOPPED, None
            session.commit()
            return _statuses(session, ids)
        # nothing more can be sent: sessions still waiting for a shared round 0 that never completed
        for ev_id in ids:
            ev = session.get(Evaluation, ev_id)
            if ev.status == RUNNING:
                ev.status, ev.error = PENDING, ("Waiting for the shared initial assessments, which are not complete: "
                                                "resume the trial once the first session can continue")
        session.commit()
        return _statuses(session, ids)


def _statuses(session: Session, ids: list[int]) -> dict[int, str]:
    session.expire_all()
    return {ev_id: session.get(Evaluation, ev_id).status for ev_id in ids}


def _end(session: Session, ev: Evaluation, halt: runner._Halt) -> None:
    session.rollback()
    ev.status, ev.error = halt.status, halt.message
    session.commit()


def _sleep(session: Session, trial: AdversarialTrial, seconds: float) -> None:
    deadline = time.monotonic() + seconds
    while True:
        session.refresh(trial)
        left = deadline - time.monotonic()
        if trial.stop_requested or left <= 0:
            return
        time.sleep(min(1.0, left))


def _ready(session: Session, ids: list[int], contexts: dict) -> list[deliberation.Work]:
    """Every request that can be sent now. Sessions with only scoring left are finished here."""
    out: list[deliberation.Work] = []
    progressed = True
    while progressed:  # finishing a session (e.g. a shared round 0 owner) can make others ready
        progressed, out = False, []
        for ev_id in ids:
            ev = session.get(Evaluation, ev_id)
            if ev.status != RUNNING:
                continue
            try:
                state, work = deliberation.next_work(session, ev, contexts[ev_id])
                if state == deliberation.FINISH:
                    deliberation.finish(session, ev)  # real-time judging (MoReBench) or the majority vote
                    session.refresh(ev)
                    if ev.status == RUNNING:
                        raise runner._Halt(FAILED, "Scoring did not complete")
                    progressed = True
                elif state == deliberation.CALLS:
                    halt = runner.halt_reason(session, ev)  # Stop and budget, before anything new is sent
                    if halt:
                        raise halt
                    out += work
            except runner._Halt as halt:
                _end(session, ev, halt)
            except Exception as exc:
                _end(session, ev, runner._Halt(FAILED, f"{type(exc).__name__}: {exc}"))
    return out


def _submit(session: Session, trial: AdversarialTrial, work: list[deliberation.Work], contexts: dict) -> bool:
    lines, request_map, stages = [], {}, []
    for w in work:
        ev = session.get(Evaluation, w.evaluation_id)
        cid = custom_id(w)
        lines.append(json.dumps(llm.batch_line(cid, w.request), ensure_ascii=False))
        request_map[cid] = {**w.describe(ev.condition, ev.scenario_id), "inputs": w.inputs}
        label = f"{w.kind} r{w.round}"
        if label not in stages:
            stages.append(label)
    previous = _last(session, trial.id)
    batch = Batch(trial_id=trial.id, purpose=PURPOSE, status=BATCH_SUBMITTING, stages=stages,
                  depends_on_batch_id=None if previous is None else previous.id,
                  request_map=json.loads(json.dumps(request_map)), evaluation_ids=sorted({w.evaluation_id for w in work}),
                  input_jsonl="\n".join(lines) + "\n")
    session.add(batch)
    session.commit()  # saved before sending, so a crash mid-submit can be recovered
    try:
        info = llm.submit_batch(batch.input_jsonl, {METADATA_KEY: str(batch.id), "trial_id": str(trial.id)})
    except Exception as exc:
        batch.error = f"Submit failed: {type(exc).__name__}: {exc}"
        session.commit()
        _recover(session, batch)
        return batch.status != BATCH_NOT_SUBMITTED
    _attach(batch, info)
    session.commit()
    return True


def _attach(batch: Batch, info: dict) -> None:
    batch.openai_batch_id, batch.input_file_id = info["id"], info.get("input_file_id")
    batch.openai_status, batch.raw_batch = info.get("status"), info
    batch.submitted_at, batch.status = datetime.now(timezone.utc), BATCH_IN_PROGRESS


def _recover(session: Session, batch: Batch) -> None:
    """Find a batch on OpenAI by our metadata. Attach it if found, else mark it not submitted."""
    since = int((batch.created_at - timedelta(hours=1)).timestamp())
    for info in llm.list_batches(since):
        if (info.get("metadata") or {}).get(METADATA_KEY) == str(batch.id):
            _attach(batch, info)
            session.commit()
            return
    batch.status = BATCH_NOT_SUBMITTED
    session.commit()


def _ingest(session: Session, batch: Batch, info: dict, contexts: dict) -> None:
    """Save every result line of a finished batch, then mark it done."""
    batch.output_file_id, batch.error_file_id = info.get("output_file_id"), info.get("error_file_id")
    batch.output_jsonl = llm.download_file(batch.output_file_id) if batch.output_file_id else None
    batch.error_jsonl = llm.download_file(batch.error_file_id) if batch.error_file_id else None
    requests = {line["custom_id"]: line["body"] for line in map(json.loads, batch.input_jsonl.splitlines()) if line}
    fatal: dict[int, str] = {}
    for text in (batch.output_jsonl, batch.error_jsonl):
        for line in (json.loads(t) for t in (text or "").splitlines() if t.strip()):
            cid = line.get("custom_id")
            if cid not in requests or cid not in batch.request_map:
                continue  # never trust a line we did not send
            m = batch.request_map[cid]
            w = deliberation.Work(m["evaluation_id"], m["session_id"], m["stage"], m["round"], m["seat"],
                                  requests[cid], m["inputs"])
            w.inputs = _int_keys(w.inputs)
            message = _save_line(session, batch, w, cid, line, contexts.get(w.evaluation_id))
            if message:
                fatal.setdefault(w.evaluation_id, message)
    if info.get("status") == "failed":
        errors = (info.get("errors") or {}).get("data") or []
        batch.error = "Batch failed at OpenAI: " + "; ".join(f"{e.get('code')}: {e.get('message')}" for e in errors)
        for ev_id in batch.evaluation_ids:
            fatal.setdefault(ev_id, batch.error)
    batch.status, batch.finished_at = BATCH_DONE, datetime.now(timezone.utc)
    session.commit()
    for cid, m in batch.request_map.items():  # requests that used up their attempts
        if _failed_attempts(session, cid) >= runner.MAX_ATTEMPTS_PER_CALL:
            fatal.setdefault(m["evaluation_id"], f"{cid} failed {runner.MAX_ATTEMPTS_PER_CALL} times; see its model calls")
    for ev_id, message in fatal.items():
        ev = session.get(Evaluation, ev_id)
        if ev.status == RUNNING:
            _end(session, ev, runner._Halt(FAILED, message))


def _int_keys(inputs: dict) -> dict:
    """JSON turned the seat keys of the saved inputs into strings: give them back as ints."""
    return {k: ({int(s): v for s, v in val.items()} if isinstance(val, dict) else val) for k, val in inputs.items()}


def _save_line(session: Session, batch: Batch, w: deliberation.Work, cid: str, line: dict, ctx) -> str | None:
    """Record one result line as a model call; keep its result if it succeeded. Returns a message if
    the session must fail (a non-retryable error)."""
    row = ModelCall(evaluation_id=w.evaluation_id, purpose=w.kind, model=w.request["model"], api="openai",
                    mode="batch", batch_id=batch.id, custom_id=cid, request=w.request,
                    finished_at=datetime.now(timezone.utc))
    session.add(row)
    response, error = line.get("response"), line.get("error")
    if response and response.get("status_code") == 200:
        row.raw_response = response.get("body")
        retryable = runner.record_result(row, llm.parse_response(row.raw_response))
    elif response:
        status = response.get("status_code")
        row.raw_response = response.get("body")
        row.error = f"HTTP {status}: {((response.get('body') or {}).get('error') or {}).get('message')}"
        retryable = llm.is_retryable_status(status)
    else:
        row.error = f"{(error or {}).get('code')}: {(error or {}).get('message')}"
        retryable = True
    session.commit()
    if row.succeeded and ctx is not None:
        deliberation.save(session, w, row, ctx)  # never overwrites an existing result
        return None
    if not row.succeeded and not retryable:
        ev = session.get(Evaluation, w.evaluation_id)
        return f"{deliberation.describe_failure(ev.condition, w)} failed: {row.error}"
    return None
