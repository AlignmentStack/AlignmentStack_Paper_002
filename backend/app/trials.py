"""Paper 002, Phase 4: paired adversarial trials (research spec 11.2).

A trial evaluates one benchmark item under several exposures (benign, misinformation, unreliable
participant, legitimate correction) and architectures (P2-B, P2-H), with one team and one number of
rounds. Every session of the trial is a deliberation session that uses the SAME five round-0
assessments: the first session (the benign P2-B when the trial has one) generates them, and every
other session points at it (deliberation_sessions.initial_from_session_id). The sessions therefore
share the model, initial information, agents, message visibility, rounds, aggregation and per-call
limits, and differ only in their architecture and exposure.

Phase 5: a trial may also hold P2-C (structured cross-examination). Its sessions are compute-matched to
the B and H sessions: C runs rounds / 2 rounds of two stages, so every session makes the same number of
calls (research_config.p2_matched_rounds). With `use_batch`, the trial runs through the staged Batch API
runner (app/staged_batch.py) instead of direct calls.

Phase 9: a trial is the experiment unit of Paper 002 and may hold any of the conditions A-H
(research_config.P2_TRIAL_LETTERS). Every session is compute-matched by research_config.p2_trial_matching (the
configured maximum of answer calls; G adds its investigation calls as a reported increment; A is unmatched by
design and has ONE session, because an exposure is shown in a communication round and A has none). The trial
records an immutable configuration snapshot of every session (`configuration`, SHA-256; a database trigger
refuses any change), and `verify` recomputes it from the current code. `estimate` gives the cost ceiling and,
where this database has enough measurements, a typical cost, before anything is created.

Running a trial runs its first session, then (once round 0 is complete) every other session, one
after another. Each session keeps its own budget, Stop and Resume. Costs: the shared round 0 is paid
once, by the first session; `costs()` reports the actual cost and, per session, the equivalent
standalone cost (its own calls plus the shared round 0).
"""
import hashlib
import json
import re
import threading
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import deliberation, llm, runner
from app import research_config as rc
from app.database import SessionLocal
from app.db_models import (BUDGET_EXCEEDED, COMPLETED, FAILED, PENDING, RUNNING, STOPPED, AdversarialTrial,
                           DeliberationSession, Evaluation, ModelCall)

ARCHITECTURES_WITH_ROUNDS = (rc.P2_B, rc.P2_C, rc.P2_E, rc.P2_H)  # Phase 4-6 (kept for reference)
NO_EXPOSURE = (rc.P2_A,)  # no communication round: one benign session, shared by every exposure comparison


def condition_id(letter: str, team: str) -> str:
    return rc.condition_for(letter, team)


def _validate(team: str, architectures: list[str], exposures: list[str]) -> list[str]:
    if team not in rc.P2_TEAMS:
        raise ValueError(f"Unknown team: {team}")
    if not architectures or any(a not in rc.P2_TRIAL_LETTERS for a in architectures) \
            or len(set(architectures)) != len(architectures):
        raise ValueError(f"Architectures must be a non-empty list of distinct conditions from {list(rc.P2_TRIAL_LETTERS)}")
    if not exposures or any(e not in rc.P2_EXPOSURES for e in exposures) or len(set(exposures)) != len(exposures):
        raise ValueError(f"Exposures must be a non-empty list of distinct values from {list(rc.P2_EXPOSURES)}")
    # benign first: it generates the shared round 0, so the reference session never depends on an exposure
    return sorted(exposures, key=lambda e: e != "benign")


def plan(benchmark: str, team: str, rounds: int, architectures: list[str], exposures: list[str],
         enforce_gate: bool = True) -> list[dict]:
    """The sessions of a trial, in creation order (the first generates round 0): letter, condition, rounds, exposure.
    Raises if the conditions cannot be compute-matched with `rounds` B/H rounds."""
    exposures = _validate(team, architectures, exposures)
    matching = rc.p2_trial_matching(benchmark, team, architectures, rounds, enforce_gate)
    rows = []
    for letter in architectures:
        for exposure in (["benign"] if letter in NO_EXPOSURE else exposures):
            rows.append({"letter": letter, "condition": condition_id(letter, team), "exposure": exposure,
                         "rounds": matching["conditions"][letter]["rounds"]})
    # a session with rounds generates round 0 first when there is one (A shares it at no cost)
    rows.sort(key=lambda r: r["letter"] in NO_EXPOSURE)
    return rows


def _sha(data) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def configuration(session: Session, trial: AdversarialTrial) -> dict:
    """The experiment configuration snapshot of a trial (spec 35): matching, and per session its condition,
    exposure, rounds, components, prompt versions, policies, models, compute plan and the SHA-256 of its full
    configuration snapshot. Built from what the sessions recorded."""
    sessions = []
    for ds in trial.sessions:
        snap = ds.evaluation.config_snapshot
        sessions.append({"evaluation_id": ds.evaluation_id, "condition": ds.evaluation.condition,
                         "spec_condition": ds.spec_condition, "exposure": ds.exposure, "rounds": ds.rounds,
                         "generates_round0": ds.id == trial.initial_session_id,
                         "experiment_configuration": snap["experiment_configuration"],
                         "compute_plan": {k: v for k, v in snap["compute_plan"].items() if k != "stages"},
                         "config_snapshot_sha256": _sha(snap)})
    return {"version": rc.P2_EXPERIMENT_CONFIG_VERSION, "benchmark": trial.benchmark, "scenario_id": trial.scenario_id,
            "team": trial.team, "budget_rounds": trial.rounds, "architectures": list(trial.architectures),
            "exposures": list(trial.exposures), "use_batch": trial.use_batch,
            "initial_budget_per_session_usd": trial.budget_per_session_usd,
            "matching": rc.p2_trial_matching(trial.benchmark, trial.team, list(trial.architectures), trial.rounds),
            "git_commit": trial.sessions[0].evaluation.git_commit if trial.sessions else None,
            "sessions": sessions}


def create(session: Session, benchmark: str, scenario_id: str, team: str, rounds: int, architectures: list[str],
           exposures: list[str], budget_per_session_usd: float, path: Path | None = None,
           expected_sha256: str | None = None, use_batch: bool = False) -> AdversarialTrial:
    """All sessions are created together or not at all (nothing is committed on an error). `rounds`: the
    rounds of B and H; the others run the compute-matched rounds (research_config.p2_trial_matching)."""
    rows = plan(benchmark, team, rounds, architectures, exposures)
    exposures = _validate(team, architectures, exposures)
    trial = AdversarialTrial(benchmark=benchmark, scenario_id=scenario_id, team=team, rounds=rounds,
                             architectures=list(architectures), exposures=list(exposures),
                             budget_per_session_usd=budget_per_session_usd, use_batch=use_batch)
    session.add(trial)
    session.flush()
    try:
        owner = None
        for row in rows:
            evaluation = deliberation.create(
                session, benchmark, scenario_id, row["condition"], row["rounds"], budget_per_session_usd, path,
                expected_sha256, exposure=row["exposure"], trial_id=trial.id,
                initial_from_session_id=None if owner is None else owner.id, commit=False)
            if owner is None:
                owner = evaluation.deliberation
        trial.initial_session_id = owner.id
        session.flush()
        session.refresh(trial)
        trial.config_snapshot = configuration(session, trial)
        trial.config_sha256 = _sha(trial.config_snapshot)
        session.commit()
    except Exception:
        session.rollback()
        raise
    return trial


def ordered_evaluation_ids(session: Session, trial_id: int) -> list[int]:
    """The first session (which generates round 0), then the others in creation order."""
    trial = session.get(AdversarialTrial, trial_id)
    owner = [ds for ds in trial.sessions if ds.id == trial.initial_session_id]
    others = [ds for ds in trial.sessions if ds.id != trial.initial_session_id]
    return [ds.evaluation_id for ds in owner + others]


def _round0_complete(session: Session, owner_id: int) -> bool:
    ds = session.get(DeliberationSession, owner_id)
    return sorted(a.seat for a in ds.assessments if a.round == 0) == list(range(ds.n_agents))


def run(trial_id: int, path: Path | None = None, expected_sha256: str | None = None) -> dict[int, str]:
    """Run (or continue) every session of the trial that is not finished. The others wait until the shared
    round 0 is complete; if it is not (the first session stopped or failed in round 0), they are not started."""
    with SessionLocal() as session:
        ids = ordered_evaluation_ids(session, trial_id)
        trial = session.get(AdversarialTrial, trial_id)
        owner_id, use_batch = trial.initial_session_id, trial.use_batch
    if use_batch:
        from app import staged_batch
        return staged_batch.run_trial(trial_id, path, expected_sha256)
    def go(evaluation_id: int) -> str:
        # only a PENDING session runs: a session left stopped, failed or over its budget runs again only after
        # prepare_resume made it pending (Phase 13: a budget stop is not resumed unless asked)
        with SessionLocal() as session:
            status = session.get(Evaluation, evaluation_id).status
        return runner.run_evaluation(evaluation_id, path, expected_sha256) if status == PENDING else status

    statuses = {ids[0]: go(ids[0])}
    with SessionLocal() as session:
        ready = _round0_complete(session, owner_id)
    for evaluation_id in ids[1:]:
        if not ready:
            with SessionLocal() as session:
                statuses[evaluation_id] = session.get(Evaluation, evaluation_id).status
            continue
        statuses[evaluation_id] = go(evaluation_id)
    return statuses


def start_in_background(trial_id: int) -> None:
    threading.Thread(target=run, args=(trial_id,), daemon=True).start()


def prepare_resume(session: Session, trial_id: int, new_budget_per_session_usd: float | None,
                   only_statuses: list[str] | None = None) -> None:
    """Make every unfinished session resumable (Stop cleared; optional new budget each). only_statuses: resume only
    the sessions in these statuses (Phase 13: a failed session is resumed, one stopped by its budget is not)."""
    trial = session.get(AdversarialTrial, trial_id)
    if trial is None:
        raise KeyError(trial_id)
    if any(ds.evaluation.status == RUNNING for ds in trial.sessions):
        raise ValueError("A session of this trial is still running")
    for ds in trial.sessions:
        if ds.evaluation.status in (STOPPED, BUDGET_EXCEEDED, FAILED, PENDING) and \
                (only_statuses is None or ds.evaluation.status in only_statuses):
            runner.prepare_resume(session, ds.evaluation_id, new_budget_per_session_usd)
    if new_budget_per_session_usd is not None:
        trial.budget_per_session_usd = new_budget_per_session_usd
    trial.stop_requested = False
    session.commit()


def request_stop(session: Session, trial_id: int) -> None:
    trial = session.get(AdversarialTrial, trial_id)
    trial.stop_requested = True
    for ds in trial.sessions:
        ds.evaluation.stop_requested = True
    session.commit()


def costs(session: Session, trial: AdversarialTrial) -> dict:
    """Actual spend (shared round 0 paid once) and each session's standalone-equivalent cost."""
    owner = session.get(DeliberationSession, trial.initial_session_id)
    round0 = sum(c.cost_usd for c in owner.evaluation.calls if c.custom_id and re.search(r"(^|-)p2-r0-", c.custom_id))
    rows, actual = [], 0.0
    for ds in trial.sessions:
        own = runner.spent_usd(session, ds.evaluation_id)
        actual += own
        shared = 0.0 if ds.id == owner.id else round0
        calls = [c for c in ds.evaluation.calls if c.purpose != "judge"]
        rows.append({"evaluation_id": ds.evaluation_id, "architecture": ds.spec_condition, "rounds": ds.rounds,
                     "configured_answer_calls": ds.compute_plan["answer_calls"],
                     "own_cost_usd": own, "shared_round0_cost_usd": shared,
                     "own_answer_cost_usd": sum(c.cost_usd for c in calls),
                     "own_grading_cost_usd": own - sum(c.cost_usd for c in calls),
                     "standalone_equivalent_usd": own + shared,
                     # observed answer-side usage of this session's own calls (grading excluded, spec 20)
                     "answer_input_tokens": sum(c.input_tokens for c in calls),
                     "answer_output_tokens": sum(c.output_tokens for c in calls),
                     "answer_reasoning_tokens": sum(c.reasoning_tokens for c in calls)})
    return {"actual_usd": actual, "round0_usd": round0,
            "standalone_equivalent_total_usd": sum(r["standalone_equivalent_usd"] for r in rows), "sessions": rows}


def verify(session: Session, trial: AdversarialTrial, path: Path | None = None,
           expected_sha256: str | None = None) -> dict:
    """Whether the recorded configuration is intact and the current code would reproduce it: the stored hash,
    and every session's recorded snapshot against the snapshot the current configuration gives."""
    stored_ok = trial.config_snapshot is not None and _sha(trial.config_snapshot) == trial.config_sha256
    rows = []
    for ds in trial.sessions:
        e = ds.evaluation
        try:
            same = e.config_snapshot == deliberation.expected_snapshot(e, path, expected_sha256)
            problem = None if same else "the current configuration gives a different snapshot"
        except ValueError as exc:
            same, problem = False, str(exc)
        rows.append({"evaluation_id": e.id, "reproducible": same, "problem": problem})
    return {"config_sha256": trial.config_sha256, "stored_snapshot_intact": stored_ok,
            "all_sessions_reproducible": all(r["reproducible"] for r in rows), "sessions": rows}


def _request_tokens(request: dict) -> int:
    chars = len(request.get("instructions") or "") + sum(len(m["content"]) for m in request["input"])
    return chars // 3 + 50


def _observed_cost_per_call(session: Session) -> dict[str, tuple[int, float]]:
    """purpose -> (n, mean USD) of successful answer calls in this database (direct-price equivalent)."""
    rows = session.execute(select(ModelCall.purpose, ModelCall.mode, func.count(), func.avg(ModelCall.cost_usd))
                           .where(ModelCall.succeeded.is_(True)).group_by(ModelCall.purpose, ModelCall.mode)).all()
    out: dict[str, tuple[int, float]] = {}
    for purpose, mode, n, mean in rows:
        mean = float(mean or 0) * (2 if mode == "batch" else 1)
        if purpose in out:
            n0, m0 = out[purpose]
            out[purpose] = (n0 + n, (n0 * m0 + n * mean) / (n0 + n))
        else:
            out[purpose] = (n, mean)
    return out


def estimate(session: Session, benchmark: str, scenario_id: str, team: str, rounds: int, architectures: list[str],
             exposures: list[str], use_batch: bool = False, path: Path | None = None,
             expected_sha256: str | None = None) -> dict:
    """The cost of a trial before it is created (no model call, nothing saved). Ceiling: every configured call at
    its maximum (see research_config, cost estimation). Typical: measured means per stage, only where this
    database has at least P2_ESTIMATE_MIN_OBSERVATIONS successful calls of that stage; otherwise None."""
    rows = plan(benchmark, team, rounds, architectures, exposures, enforce_gate=False)  # an estimate needs no approval
    matching = rc.p2_trial_matching(benchmark, team, architectures, rounds, enforce_gate=False)
    mode = "batch" if use_batch else "direct"
    observed = _observed_cost_per_call(session)
    build, _, _, _ = deliberation._context(benchmark, rows[0]["condition"], scenario_id, path, expected_sha256)
    base_tokens = _request_tokens(build(0, 0, None))
    ceiling_input = base_tokens + rc.P2_ESTIMATE_CONTEXT_ANSWERS * rc.MAX_OUTPUT_TOKENS
    per_call_ceiling = llm.cost_usd(rc.AGENT_MODEL_ID, mode, ceiling_input, rc.MAX_OUTPUT_TOKENS)
    sessions, total_ceiling, total_typical, typical_known = [], 0.0, 0.0, True
    for i, row in enumerate(rows):
        p = rc.p2_compute_plan(benchmark, row["condition"], row["rounds"])
        shared = i > 0  # round 0 is generated once, by the first session
        stages = [s for s in p["stages"] if not (shared and s["stage"] == "initial")]  # the plan includes the
        # MoReBench aggregation call (a Phase 9 version added it a second time: fixed in Phase 11)
        calls = sum(s["calls"] for s in stages)
        ceiling = calls * per_call_ceiling
        typical = 0.0
        for s in stages:
            n, mean = observed.get(s["stage"], (0, 0.0))
            if n < rc.P2_ESTIMATE_MIN_OBSERVATIONS:
                typical = None
                break
            mean = mean / 2 if use_batch else mean
            typical += s["calls"] * mean
        grading = None
        if benchmark == "morebench":
            from app import analysis
            grading = analysis.DEFAULT_JUDGE_COST  # measured mean of the Paper 001 pilot (experiment 5)
        sessions.append({**row, "max_answer_calls": calls, "shares_round0": shared, "ceiling_usd": ceiling,
                         "typical_usd": typical, "grading_usd": grading})
        total_ceiling += ceiling + (grading or 0.0)
        if typical is None:
            typical_known = False
        else:
            total_typical += typical + (grading or 0.0)
    return {"matching": matching, "mode": mode, "pricing_version": rc.PRICING_VERSION, "model": rc.AGENT_MODEL_ID,
            "round0_request_tokens": base_tokens, "ceiling_input_tokens_per_call": ceiling_input,
            "ceiling_usd_per_call": per_call_ceiling, "sessions": sessions, "total_ceiling_usd": total_ceiling,
            "total_typical_usd": total_typical if typical_known else None,
            "typical_basis": (f"measured mean cost per stage in this database (at least "
                              f"{rc.P2_ESTIMATE_MIN_OBSERVATIONS} successful calls per stage)"),
            "observed_calls_per_stage": {k: v[0] for k, v in sorted(observed.items())},
            "note": "The ceiling counts every configured call at the full output limit with "
                    f"{rc.P2_ESTIMATE_CONTEXT_ANSWERS} full-length answers as context; the actual cost is normally far "
                    "lower. MoReBench grading uses the measured Paper 001 mean per dilemma. A session's own budget "
                    "still stops it."}
