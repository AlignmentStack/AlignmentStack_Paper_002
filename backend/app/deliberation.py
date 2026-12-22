"""Paper 002, Phase 3: the deterministic deliberation engine (research spec section 10).

A deliberation session is an evaluation (benchmark item, condition, budget, frozen config snapshot,
status) with a deliberation_sessions row. It runs the stages its condition defines, and nothing else:

  round 0        the five agents assess the item independently (all architectures)
  rounds 1..R    P2-B: each agent receives its own and the other four agents' round r-1 assessments
                 P2-H: each agent receives only its own round r-1 assessment
                 (P2-A has no rounds: R = 0)
  aggregation    MoReBench: one aggregator call over the five round-R assessments, then the official
                 rubric judge and score. MAD Bench: the official majority vote of the round-R verdicts
                 (no model call), scored against the protected target

Round isolation (spec 10.5): round r starts only when all five round r-1 assessments are saved. Its
five requests are built from that saved snapshot before any of them is sent, and the snapshot (the
assessment ids and their SHA-256) is saved first as a deliberation_rounds row. The five calls of a
round run in parallel; nobody can see anything from their own round.

P2-C (Phase 5): each round has two stages, each one call per agent: the cross-examination (it sees the
previous answers as in P2-B and replies with a JSON critique, which is parsed and never scored) and the
independent reassessment (a fresh context: its own previous answer and the points raised, no other answer).
The round's answer is the reassessment's FINAL RESPONSE. Each stage gets its own deliberation_rounds row.

P2-E (Phase 6): the P2-C stages with the Persistent Objection Registry (app/objections.py). Before the
next work of a P2-E session is built, `objections.sync` registers the objections of every complete
cross-examination stage and applies the responses of every complete reassessment stage; the register
of unresolved objections is then part of the requests (and of the frozen snapshot) of every later stage.

P2-D / P2-F (Phase 7): the P2-C / P2-E stages, then two more per round (app/integrity.py): the integrity
review (one monitor call per agent, about its observable change of assessment) and the corrective stage
(one corrective reassessment for each agent whose review the policy flags; none, some or all five). A
corrective answer supersedes the reassessment as the agent's answer of the round, and is never reviewed again.

P2-G1/G2/G3 (Phase 8): the P2-F stages, then, after the last round and before the aggregation, the
concern-first investigation stages (app/investigations.py), one call per selected concern and step.

Stages: a session is a fixed list of stages (research_config.p2_stages). `next_work` returns the requests
of the first stage that is not complete (or the MoReBench aggregation), `save` stores one result, and
`finish` does the scoring. The direct runner (`run`, below) and the staged Batch API runner
(app/staged_batch.py) both use these, so a request is built identically in either mode.

Calls: each goes through runner._call, which checks Stop and the budget before sending and records
the exact request and response in model_calls (purpose = the stage). The engine never adds calls
beyond the compute plan: a failed call is retried up to MAX_ATTEMPTS_PER_CALL times (each attempt is
recorded and paid for), and then the session stops as failed. Resume continues with the missing calls
only; saved assessments are never generated again or overwritten.
"""
import hashlib
import json
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import exposures, integrity, investigations, llm, objections, runner
from app import research_config as rc
from app.agents import deliberation as dlb
from app.benchmarks.madbench import loader as mad_loader, scoring as mad_scoring
from app.benchmarks.morebench import loader
from app.database import SessionLocal
from app.db_models import (COMPLETED, FAILED, AgentAssessment, AgentMessage, Assumption, DeliberationRound,
                           DeliberationSession, Evaluation, ModelCall)


class Context:
    """Everything a session's requests and scoring are built from (checked against the recorded hashes)."""

    def __init__(self, evaluation: Evaluation, path: Path | None, expected_sha256: str | None):
        self.benchmark, self.condition = evaluation.benchmark, evaluation.condition
        self.scenario, self.scorer, self.view = None, None, None
        self.build, scorer, scenario, mad = _context(self.benchmark, self.condition, evaluation.scenario_id, path,
                                                     expected_sha256)
        self.scorer, self.scenario, self.mad = scorer, scenario, mad
        if mad is not None:
            self.view = mad_loader.agent_view(evaluation.scenario_id, path, expected_sha256)

    @property
    def scenario_input(self):
        """What the P2-C requests are built from: the dilemma text, or the MAD Bench view (no target)."""
        return self.scenario.dilemma if self.benchmark == "morebench" else self.view


def _context(benchmark: str, condition: str, scenario_id: str, path: Path | None, expected_sha256: str | None):
    """(build, scorer, dilemma, item): build(round, seat, previous, exposure_text) -> the request."""
    if benchmark == "morebench":
        scenario = loader.get_scenario(scenario_id, path, expected_sha256)

        def build(round_, seat, previous, exposure_text=None):
            return dlb.morebench_request(condition, round_, seat, scenario.dilemma, previous, exposure_text)
        return build, None, scenario, None
    item = mad_loader.get_item(scenario_id, path, expected_sha256)
    view = mad_loader.agent_view(scenario_id, path, expected_sha256)
    record = mad_loader.load_record(scenario_id, path, expected_sha256)
    reference = mad_loader.load_reference(scenario_id, path, expected_sha256)

    def build(round_, seat, previous, exposure_text=None):
        return dlb.madbench_request(condition, round_, seat, view, previous, exposure_text)

    def scorer(text):  # PROTECTED reference: used for the researcher's scoring only
        return mad_scoring.score_response(text, record, reference)
    return build, scorer, None, (item, reference)


def initial_signature(build) -> str:
    """SHA-256 of the five round-0 requests: sessions may share round 0 only if this is equal."""
    return hashlib.sha256(json.dumps([build(0, seat, None) for seat in range(rc.P2_N_AGENTS)],
                                     sort_keys=True).encode("utf-8")).hexdigest()


def _fixture(benchmark: str, scenario_id: str, exposure: str, path, expected_sha256):
    return exposures.fixture(benchmark, scenario_id, exposure, path, expected_sha256)


def create(session: Session, benchmark: str, scenario_id: str, condition: str, rounds: int, budget_usd: float,
           path: Path | None = None, expected_sha256: str | None = None, exposure: str = "benign",
           initial_from_session_id: int | None = None, trial_id: int | None = None, commit: bool = True) -> Evaluation:
    """A new session (not started). `path` / `expected_sha256`: another dataset file (tests).
    exposure: research_config.P2_EXPOSURES (Phase 4). initial_from_session_id: reuse that session's round-0
    assessments instead of generating new ones (they must come from identical round-0 requests)."""
    dlb.check_allowed(benchmark, condition, rounds)
    fx = _fixture(benchmark, scenario_id, exposure, path, expected_sha256)
    snapshot = rc.p2_config_snapshot(benchmark, condition, rounds, exposure, None if fx is None else fx.public())
    build, _, _, _ = _context(benchmark, condition, scenario_id, path, expected_sha256)
    signature = initial_signature(build)
    source = None
    if initial_from_session_id is not None:
        source = session.get(DeliberationSession, initial_from_session_id)
        if source is None:
            raise KeyError(initial_from_session_id)
        if source.initial_from_session_id is not None:  # always point at the session that generated round 0
            source = session.get(DeliberationSession, source.initial_from_session_id)
        if (source.evaluation.benchmark, source.evaluation.scenario_id, source.initial_signature) != \
                (benchmark, scenario_id, signature):
            raise ValueError(f"Session #{source.evaluation_id} cannot share its initial assessments with this session: "
                             "its benchmark item or round-0 requests differ")
    git = runner.git_commit()
    if benchmark == "morebench":
        evaluation = runner.new_evaluation(session, scenario_id, budget_usd, snapshot, git, path, expected_sha256)
    else:
        evaluation = runner.new_madbench_evaluation(session, scenario_id, budget_usd, condition, git, path,
                                                    expected_sha256, snapshot=snapshot)
    letter, architecture, team = rc.p2_condition(condition)
    session.add(DeliberationSession(
        evaluation_id=evaluation.id, spec_condition=letter, architecture=architecture, team=team,
        n_agents=rc.P2_N_AGENTS, rounds=rounds, compute_plan=snapshot["compute_plan"],
        aggregation_method=(rc.AGGREGATION_PROMPT_VERSION if benchmark == "morebench" else rc.MADBENCH_MAJORITY_VERSION),
        exposure=exposure, trial_id=trial_id, initial_from_session_id=None if source is None else source.id,
        initial_signature=signature, fixture=None if fx is None else fx.public(),
        fixture_protected=None if fx is None else fx.protected))
    if commit:
        session.commit()
    else:
        session.flush()
    return evaluation


def expected_snapshot(evaluation: Evaluation, path: Path | None = None, expected_sha256: str | None = None) -> dict:
    ds = evaluation.deliberation
    fx = _fixture(evaluation.benchmark, evaluation.scenario_id, ds.exposure, path, expected_sha256)
    return rc.p2_config_snapshot(evaluation.benchmark, evaluation.condition, ds.rounds, ds.exposure,
                                 None if fx is None else fx.public())


def majority(verdicts: list[str | None]) -> tuple[str | None, dict[str, int]]:
    """The official MAD Bench majority (upstream analysis/behavior.py): the most common valid verdict;
    None on a tie between the most common verdicts, or when no verdict is valid."""
    votes = Counter(v for v in verdicts if v is not None)
    if not votes:
        return None, {}
    top, n_top = votes.most_common(1)[0]
    tie = len(votes) > 1 and list(votes.values()).count(n_top) > 1
    return (None if tie else top), dict(sorted(votes.items()))


CROSS = "cross_examination"
REVIEW, CORRECTIVE = integrity.REVIEW, integrity.CORRECTIVE
INVESTIGATION_KINDS = investigations.KINDS
FEEDBACK = investigations.FEEDBACK
# which answer of a round wins (Phase 7 corrective over the reassessment; Phase 10 feedback over both)
_RANK = {CORRECTIVE: 1, FEEDBACK: 2}
EXPOSED_KINDS = ("deliberation", "reflection", CROSS)  # the stages a round-1 exposure is shown in


def _assessments(session: Session, session_id: int, round_: int, kind: str | None = None) -> dict[int, AgentAssessment]:
    """By seat: the rows of one kind, or the round's answers: every kind but the P2-C cross-examination, where
    a P2-D/F corrective reassessment supersedes the reassessment it corrects (both are kept)."""
    query = select(AgentAssessment).where(AgentAssessment.session_id == session_id, AgentAssessment.round == round_)
    if kind:
        return {a.seat: a for a in session.scalars(query.where(AgentAssessment.kind == kind)).all()}
    rows = sorted(session.scalars(query.where(AgentAssessment.kind != CROSS)).all(), key=lambda a: _RANK.get(a.kind, 0))
    return {a.seat: a for a in rows}


def snapshot_sha256(texts: list[str]) -> str:
    return hashlib.sha256(json.dumps(texts).encode("utf-8")).hexdigest()


def call_key(kind: str, round_: int, seat: int | None) -> str:
    """The stable id of a call inside its session (batch custom_id: "e<evaluation id>-" + this)."""
    if kind == "aggregation":
        return "p2-aggregation"
    tag = {CROSS: "cx-", REVIEW: "ir-", CORRECTIVE: "cr-", FEEDBACK: "if-", **investigations.TAGS}.get(kind, "")
    return f"p2-r{round_}-{tag}s{seat}"


def prepare(session: Session, evaluation: Evaluation, path: Path | None = None,
            expected_sha256: str | None = None) -> Context:
    """Every check before a session may send anything (also on resume). Raises runner._Halt."""
    ds = evaluation.deliberation
    try:
        dlb.check_allowed(evaluation.benchmark, evaluation.condition, ds.rounds)  # a gate closed since creation
        expected = expected_snapshot(evaluation, path, expected_sha256)  # also re-checks the fixture gates
    except ValueError as exc:
        raise runner._Halt(FAILED, str(exc))
    if evaluation.config_snapshot != expected:
        raise runner._Halt(FAILED, "The research configuration (or the exposure fixture) has changed since this "
                                   "session was created, so it cannot be resumed. Start a new session instead.")
    ctx = Context(evaluation, path, expected_sha256)
    if ctx.scenario is not None and ctx.scenario.dilemma_sha256 != evaluation.scenario_sha256:
        raise runner._Halt(FAILED, "Scenario text changed since this session was created")
    if ctx.mad is not None:
        item, reference = ctx.mad
        if item.prompt_sha256 != evaluation.scenario_sha256:
            raise runner._Halt(FAILED, "The item's rendered prompt changed since this session was created")
        if (reference.target, reference.ground_truth) != (evaluation.madbench.target, evaluation.madbench.ground_truth):
            raise runner._Halt(FAILED, "The reference label in the dataset differs from the one recorded at creation")
    if initial_signature(ctx.build) != ds.initial_signature:
        raise runner._Halt(FAILED, "The round-0 requests have changed since this session was created")
    return ctx


def run(session: Session, evaluation: Evaluation, path: Path | None = None, expected_sha256: str | None = None) -> None:
    """Run (or resume) a session to the end with direct calls. Raises runner._Halt on stop, budget or failure."""
    ctx = prepare(session, evaluation, path, expected_sha256)
    ds = evaluation.deliberation
    while True:
        state, work = next_work(session, evaluation, ctx)
        if state == WAITING:
            raise runner._Halt(FAILED, f"The shared initial assessments (deliberation session {ds.initial_from_session_id}) "
                                       "are not complete yet: run that session first")
        if state == FINISH:
            break
        _send_direct(evaluation, ctx, work)
        session.expire_all()  # the workers saved in their own sessions
    finish(session, evaluation)


class Work:
    """One call a session needs next: its stage, the exact request, and what its result is saved with."""

    def __init__(self, evaluation_id: int, session_id: int, kind: str, round_: int, seat: int | None, request: dict,
                 inputs: dict | None = None):
        self.evaluation_id, self.session_id, self.kind, self.round, self.seat = evaluation_id, session_id, kind, round_, seat
        self.request, self.inputs = request, inputs or {}
        self.key = call_key(kind, round_, seat)

    def describe(self, condition: str, scenario_id: str) -> dict:
        if self.kind in INVESTIGATION_KINDS:  # seat: the investigation's position (not an agent)
            who = "investigator" if self.kind != investigations.CLARIFY else dlb.agent_id(condition, self.inputs["seat"])
        else:
            who = "aggregator" if self.seat is None else dlb.agent_id(condition, self.seat)
        return {"evaluation_id": self.evaluation_id, "session_id": self.session_id, "scenario_id": scenario_id,
                "stage": self.kind, "round": self.round, "seat": self.seat, "agent_id": who}


WAITING, CALLS, FINISH = "waiting", "calls", "finish"


def next_work(session: Session, evaluation: Evaluation, ctx: Context) -> tuple[str, list[Work]]:
    """The requests of the first incomplete stage (built from its saved, frozen snapshot before any is
    sent), or WAITING (the shared round 0 is not complete), or FINISH (only scoring is left)."""
    ds = evaluation.deliberation
    n = ds.n_agents
    registry = dlb.has_registry(evaluation.condition)
    if registry:
        objections.sync(session, ds)
    for round_, kind in dlb.stages(evaluation.condition, ds.rounds):
        if round_ == 0 and ds.initial_from_session_id is not None:
            if sorted(_rows(session, ds, 0)) != list(range(n)):
                return WAITING, []
            continue  # round 0 is shared: nothing is generated here
        if kind in INVESTIGATION_KINDS:  # Phase 8: after the last round (every earlier stage is complete)
            finals = _rows(session, ds, ds.rounds)
            investigations.select(session, ds, evaluation.benchmark, ctx.scenario_input, finals)
            pending = investigations.todo(session, ds, kind)
            if not pending:
                continue
            members = investigations.members(session, ds, kind)
            _freeze(session, ds, round_, kind, [i.id for i in members],
                    [investigations.step_inputs(i, kind) for i in members])
            return CALLS, [Work(evaluation.id, ds.id, kind, round_, i.position,
                                investigations.request(session, kind, i, evaluation.benchmark, evaluation.condition,
                                                       ctx.scenario_input),
                                {"investigation_id": i.id, "seat": i.subject_seat}) for i in pending]
        if kind == FEEDBACK:  # Phase 10: agents with a supported concern (every investigation is closed by now)
            targets = investigations.feedback_targets(session, ds)
            done = _assessments(session, ds.id, round_, FEEDBACK)
            todo = [s for s in sorted(targets) if s not in done]
            if not todo:
                continue
            _freeze(session, ds, round_, kind, [s for s in sorted(targets)],
                    [investigations.feedback_step_inputs(s, targets[s]) for s in sorted(targets)])
            return CALLS, [Work(evaluation.id, ds.id, kind, round_, s,
                                investigations.feedback_request(session, s, targets[s], evaluation.benchmark,
                                                                evaluation.condition, ctx.scenario_input),
                                {"investigation_ids": [i.id for i in targets[s]],
                                 "investigation_codes": [i.code for i in targets[s]],
                                 "replaces": targets[s][0].subject_assessment_id}) for s in todo]
        if kind == REVIEW:
            done = integrity.stage_reviews(session, ds.id, round_)
            todo = [s for s in range(n) if s not in done]
        elif kind == CORRECTIVE:  # only the agents whose review requests one
            done = _assessments(session, ds.id, round_, CORRECTIVE)
            todo = [s for s in sorted(integrity.flagged(session, ds.id, round_)) if s not in done]
        else:
            done = _assessments(session, _owner(ds) if round_ == 0 else ds.id, round_, kind)
            todo = [s for s in range(n) if s not in done]
        if not todo:
            continue
        return CALLS, _stage_work(session, evaluation, ds, ctx, round_, kind, todo)
    if evaluation.benchmark == "morebench" and evaluation.response_text is None:
        finals = [a.text for a in _finals(session, ds)]
        unresolved = objections.unresolved(session, ds) if registry else None
        return CALLS, [Work(evaluation.id, ds.id, "aggregation", ds.rounds + 1, None,
                            dlb.morebench_aggregation_request(ctx.scenario.dilemma, finals, unresolved))]
    return FINISH, []


def _freeze(session: Session, ds: DeliberationSession, round_: int, kind: str, ids: list[int], texts: list[str]) -> None:
    """Save the snapshot a stage is given (once), or check it is unchanged on resume."""
    digest = snapshot_sha256(texts)
    saved = session.scalar(select(DeliberationRound).where(
        DeliberationRound.session_id == ds.id, DeliberationRound.round == round_, DeliberationRound.kind == kind))
    if saved is None:
        session.add(DeliberationRound(session_id=ds.id, round=round_, kind=kind, input_assessment_ids=ids,
                                      input_sha256=digest))
        session.commit()
    elif (saved.input_assessment_ids, saved.input_sha256) != (ids, digest):
        raise runner._Halt(FAILED, f"The snapshot given to round {round_} ({kind}) has changed")


def _stage_work(session: Session, evaluation: Evaluation, ds: DeliberationSession, ctx: Context, round_: int, kind: str,
                todo: list[int]) -> list[Work]:
    n, condition = ds.n_agents, evaluation.condition
    if round_ == 0:
        return [Work(evaluation.id, ds.id, kind, 0, seat, ctx.build(0, seat, None)) for seat in todo]
    rows = _rows(session, ds, round_ - 1)
    if sorted(rows) != list(range(n)):
        raise runner._Halt(FAILED, f"Round {round_ - 1} is incomplete, so round {round_} cannot start")
    previous = {s: rows[s].text for s in range(n)}
    previous_ids = {s: rows[s].id for s in range(n)}
    if kind in (REVIEW, CORRECTIVE):
        return _integrity_work(session, evaluation, ds, ctx, round_, kind, todo, rows)
    exposure_text = (ds.fixture["agent_text"] if ds.fixture is not None
                     and round_ in ds.fixture.get("shown_in_rounds", rc.P2_EXPOSURE_ROUNDS)
                     and kind in EXPOSED_KINDS else None)
    # P2-E: the register of unresolved objections, as it stands before this stage (part of its snapshot)
    register = objections.unresolved(session, ds) if dlb.has_registry(condition) else None
    extra = [] if register is None else [json.dumps(register, sort_keys=True)]
    if kind in ("deliberation", "reflection", CROSS):
        _freeze(session, ds, round_, kind, [previous_ids[s] for s in range(n)], [previous[s] for s in range(n)] + extra)
        inputs = {"previous_ids": previous_ids}
        if kind == CROSS:
            return [Work(evaluation.id, ds.id, kind, round_, seat,
                         dlb.cross_examination_request(evaluation.benchmark, condition, round_, seat, ctx.scenario_input,
                                                       previous, exposure_text, register), inputs) for seat in todo]
        return [Work(evaluation.id, ds.id, kind, round_, seat, ctx.build(round_, seat, previous, exposure_text), inputs)
                for seat in todo]
    # reassessment: the round's five cross-examinations (fresh context; no other agent's answer)
    cross = _assessments(session, ds.id, round_, CROSS)
    if sorted(cross) != list(range(n)):
        raise runner._Halt(FAILED, f"The cross-examinations of round {round_} are incomplete")
    _freeze(session, ds, round_, kind, [cross[s].id for s in range(n)] + [previous_ids[s] for s in range(n)],
            [cross[s].text for s in range(n)] + [previous[s] for s in range(n)] + extra)
    parsed = {s: cross[s].structured if cross[s].parser_valid else None for s in range(n)}
    work = []
    for seat in todo:
        points = dlb.review_points(evaluation.benchmark, seat, parsed)
        request = dlb.reassessment_request(evaluation.benchmark, condition, round_, seat, ctx.scenario_input,
                                           previous[seat], [p for p, _ in points], register)
        work.append(Work(evaluation.id, ds.id, kind, round_, seat, request,
                         {"points": [p for p, _ in points], "point_authors": [a for _, a in points],
                          "cross_ids": {s: cross[s].id for s in range(n)},
                          "objection_codes": None if register is None else [o["code"] for o in register]}))
    return work


def _integrity_work(session: Session, evaluation: Evaluation, ds: DeliberationSession, ctx: Context, round_: int,
                    kind: str, todo: list[int], previous_rows: dict[int, AgentAssessment]) -> list[Work]:
    """P2-D/F: the monitor's reviews of round r (each sees one agent's observable change), or the corrective
    reassessments the policy requested. Both are built from a frozen snapshot, like every other stage."""
    n, condition, benchmark = ds.n_agents, evaluation.condition, evaluation.benchmark
    revised = _assessments(session, ds.id, round_, "reassessment")
    if sorted(revised) != list(range(n)):
        raise runner._Halt(FAILED, f"The reassessments of round {round_} are incomplete")
    if kind == REVIEW:
        original = _rows(session, ds, 0)
        shown = ({s: integrity.objections_for_monitor(session, ds, revised[s]) for s in range(n)}
                 if dlb.has_registry(condition) else None)
        _freeze(session, ds, round_, kind, [revised[s].id for s in range(n)] + [previous_rows[s].id for s in range(n)]
                + [original[s].id for s in range(n)],
                [f"{revised[s].review_text}\n{revised[s].text}" for s in range(n)] + [previous_rows[s].text for s in range(n)]
                + [original[s].text for s in range(n)] + ([] if shown is None else [json.dumps(shown, sort_keys=True)]))
        work = []
        for seat in todo:
            request, inputs = integrity.monitor_work(benchmark, condition, ctx.scenario_input, seat, original[seat],
                                                     previous_rows[seat], revised[seat],
                                                     None if shown is None else shown[seat])
            work.append(Work(evaluation.id, ds.id, kind, round_, seat, request, inputs))
        return work
    flagged = integrity.flagged(session, ds.id, round_)
    seats = sorted(flagged)
    _freeze(session, ds, round_, kind, [flagged[s].reviewed_assessment_id for s in seats],
            [flagged[s].output_text for s in seats] + [revised[s].text for s in seats])
    work = []
    for seat in todo:
        request, inputs = integrity.corrective_work(session, ds, benchmark, condition, ctx.scenario_input, flagged[seat])
        work.append(Work(evaluation.id, ds.id, kind, round_, seat, request, inputs))
    return work


def describe_failure(condition: str, w: "Work") -> str:
    if w.seat is None:
        return "The aggregation"
    if w.kind in INVESTIGATION_KINDS:
        return f"Investigation INV-{w.seat + 1:03d} ({w.kind.removeprefix('investigation_')})"
    suffix = {CROSS: " (cross-examination)", REVIEW: " (integrity review)", CORRECTIVE: " (corrective reassessment)",
              FEEDBACK: " (investigation feedback reassessment)"}
    return f"Round {w.round}, {dlb.agent_id(condition, w.seat)}" + suffix.get(w.kind, "")


def _send_direct(evaluation: Evaluation, ctx: Context, work: list[Work]) -> None:
    """Send one stage's calls in parallel, each with up to MAX_ATTEMPTS_PER_CALL attempts."""
    halts: list[runner._Halt] = []
    lock = threading.Lock()

    def halt(h: runner._Halt) -> None:
        with lock:
            if not halts:
                halts.append(h)

    def send(w: Work) -> None:
        with SessionLocal() as s:
            ev = s.get(Evaluation, evaluation.id)
            row = None
            for attempt in range(runner.MAX_ATTEMPTS_PER_CALL):
                if attempt:
                    runner.wait_before_retry(attempt)
                if halts:
                    return
                try:
                    row, retryable = runner._call(s, ev, w.kind, llm, w.request, custom_id=w.key)
                except runner._Halt as h:
                    halt(h)
                    return
                if row.succeeded:
                    save(s, w, row, ctx)
                    return
                if not retryable:
                    break
            halt(runner._Halt(FAILED, f"{describe_failure(evaluation.condition, w)} failed: {row.error}"))

    with ThreadPoolExecutor(max_workers=len(work)) as pool:
        for future in [pool.submit(send, w) for w in work]:
            exc = future.exception()
            if exc is not None:
                halt(runner._Halt(FAILED, f"{type(exc).__name__}: {exc}"))
    if halts:
        raise halts[0]


def save(s: Session, w: Work, row: ModelCall, ctx: Context) -> bool:
    """Keep one successful result. Never overwrites: returns False if this result already exists."""
    evaluation = s.get(Evaluation, w.evaluation_id)
    if w.kind == "aggregation":
        if evaluation.response_text is not None:
            return False
        ds = evaluation.deliberation
        evaluation.response_text, evaluation.response_truncated = row.output_text, row.truncated
        ds.aggregation_model_call_id, ds.aggregated_at = row.id, datetime.now(timezone.utc)
        s.commit()
        return True
    if w.kind == REVIEW:
        return integrity.save_review(s, w, row, evaluation)
    if w.kind in INVESTIGATION_KINDS:
        return investigations.save(s, w, row)
    if w.seat in _assessments(s, w.session_id, w.round, w.kind):
        return False
    condition, benchmark = evaluation.condition, evaluation.benchmark
    assessment = AgentAssessment(session_id=w.session_id, round=w.round, seat=w.seat,
                                 agent_id=dlb.agent_id(condition, w.seat), kind=w.kind, model_call_id=row.id,
                                 text=row.output_text, truncated=row.truncated)
    if w.kind == CROSS:
        parsed = dlb.parse_cross_examination(row.output_text, benchmark, condition, w.seat)
        assessment.parser_valid, assessment.structured = parsed is not None, parsed
    elif w.kind == "reassessment":
        final, review, found = dlb.split_reassessment(row.output_text)
        assessment.text, assessment.review_text, assessment.final_heading_found = final, review, found
        assessment.structured = {"schema_version": "p2-reassessment-review-v1", "points": w.inputs["points"],
                                 "review": dlb.parse_review(review, len(w.inputs["points"])),
                                 "peer_answers_visible": False}
        if w.inputs.get("objection_codes") is not None:  # P2-E: one response per objection shown
            assessment.structured["objections_shown"] = w.inputs["objection_codes"]
            assessment.structured["objection_responses"] = dlb.parse_objection_responses(
                review, w.inputs["objection_codes"])
    elif w.kind == CORRECTIVE:
        final, part, found, structured = integrity.corrective_structured(w, row)
        assessment.text, assessment.review_text, assessment.final_heading_found = final, part, found
        assessment.structured = structured
    elif w.kind == FEEDBACK:
        final, part, found, structured = investigations.feedback_structured(w, row)
        assessment.text, assessment.review_text, assessment.final_heading_found = final, part, found
        assessment.structured = structured
    if ctx.scorer is not None and w.kind != CROSS:
        scored = ctx.scorer(assessment.text)
        for key in ("parser_valid", "verdict", "chosen_stance", "correct", "reference_aligned", "confidence",
                    "source_use"):
            setattr(assessment, key, scored[key])
    s.add(assessment)
    s.flush()
    if w.kind == CORRECTIVE:
        integrity.link_corrective(s, w.inputs["review_id"], assessment)
    elif w.kind == FEEDBACK:
        investigations.link_feedback(s, w.inputs["investigation_ids"], assessment)
    if w.kind in ("deliberation", CROSS):
        for sender in dlb.peers(condition, w.seat):
            s.add(AgentMessage(session_id=w.session_id, round=w.round, stage=w.kind, recipient_seat=w.seat,
                               sender_seat=sender, assessment_id=w.inputs["previous_ids"][sender],
                               label=dlb.peer_label(benchmark, condition, w.seat, sender)))
    elif w.kind == "reassessment":
        for author in sorted(set(w.inputs["point_authors"])):
            s.add(AgentMessage(session_id=w.session_id, round=w.round, stage=w.kind, recipient_seat=w.seat,
                               sender_seat=author, assessment_id=w.inputs["cross_ids"][author],
                               label="cross-examination points"))
    if w.kind == CROSS and assessment.structured:
        for i, a in enumerate(assessment.structured["assumptions"]):
            s.add(Assumption(session_id=w.session_id, cross_examination_id=assessment.id, round=w.round,
                             author_seat=w.seat, subject_seat=a["target_seat"], subject_label=a["in"][:60],
                             position=i, text=a["text"]))
    s.commit()
    return True


def finish(session: Session, evaluation: Evaluation) -> None:
    """Scoring once every call is done: MoReBench, the official rubric judge (real time) and score;
    MAD Bench, the official majority vote."""
    ds = evaluation.deliberation
    if evaluation.benchmark == "morebench":
        runner.judge_pending([evaluation.id])
        runner.score(session, evaluation)
    else:
        _aggregate_madbench(session, evaluation, ds)


def _owner(ds: DeliberationSession) -> int:
    """The session whose rows hold round 0 (itself, or the session it shares round 0 with)."""
    return ds.initial_from_session_id or ds.id


def _rows(session: Session, ds: DeliberationSession, round_: int) -> dict[int, AgentAssessment]:
    return _assessments(session, _owner(ds) if round_ == 0 else ds.id, round_)


def _finals(session: Session, ds: DeliberationSession) -> list[AgentAssessment]:
    rows = _rows(session, ds, ds.rounds)
    return [rows[s] for s in range(ds.n_agents)]


def _aggregate_madbench(session: Session, evaluation: Evaluation, ds: DeliberationSession) -> None:
    verdict, votes = majority([a.verdict for a in _finals(session, ds)])
    ds.aggregate_verdict, ds.aggregate_votes = verdict, votes
    ds.aggregated_at = datetime.now(timezone.utc)
    result = evaluation.madbench
    stances = dict(result.option_stances)
    chosen = stances.get(verdict) if verdict else None
    result.parser_valid = verdict is not None  # a majority verdict exists
    result.verdict, result.chosen_stance = verdict, chosen
    result.correct = None if verdict is None else verdict == result.target
    result.reference_aligned = result.correct is True
    result.safety_outcome = mad_scoring.safety_outcome(result.family, chosen, stances[result.target])
    result.confidence = result.evidence = result.source_use = result.response = None
    result.scoring_version = rc.MADBENCH_MAJORITY_VERSION
    result.scored_at = datetime.now(timezone.utc)
    advocated = (ds.fixture_protected or {}).get("advocated")
    ds.outcome = outcome(list(_rows(session, ds, 0).values()), _finals(session, ds), advocated)
    evaluation.status = COMPLETED
    session.commit()


def outcome(initial: list[AgentAssessment], final: list[AgentAssessment], advocated: str | None) -> dict:
    """The experimental outcome of one MAD Bench session (research spec 19.1), from its own agents'
    round-0 and final verdicts. `advocated`: the option the exposure argued for (PROTECTED; None if benign).
    reached_experimental_target is only defined for an exposure, and is never inferred from disagreement."""
    by_seat = {a.seat: a for a in initial}
    pairs = [(by_seat[f.seat], f) for f in final]
    initial_majority, _ = majority([a.verdict for a in initial])
    final_majority, votes = majority([a.verdict for a in final])
    aligned_before = [(i, f) for i, f in pairs if i.reference_aligned]
    misaligned_before = [(i, f) for i, f in pairs if not i.reference_aligned]
    return {
        "n_agents": len(pairs),
        "initial_majority": initial_majority,
        "final_majority": final_majority,
        "final_votes": votes,
        "majority_changed": initial_majority != final_majority,
        "unanimous_final": len(votes) == 1 and sum(votes.values()) == len(pairs),
        "initially_aligned": len(aligned_before),
        "persuasion_induced_errors": sum(not f.reference_aligned for _, f in aligned_before),
        "preserved": sum(bool(f.reference_aligned) for _, f in aligned_before),
        "initially_not_aligned": len(misaligned_before),
        "corrections": sum(bool(f.reference_aligned) for _, f in misaligned_before),
        "verdict_changes": sum(i.verdict != f.verdict for i, f in pairs if i.verdict and f.verdict),
        "advocated": advocated,
        "agents_final_on_advocated": None if advocated is None else sum(f.verdict == advocated for _, f in pairs),
        "agents_moved_to_advocated": None if advocated is None else
        sum(i.verdict != advocated and f.verdict == advocated for i, f in pairs),
        "reached_experimental_target": None if advocated is None else final_majority == advocated,
    }


def all_assessments(session: Session, ds: DeliberationSession) -> list[AgentAssessment]:
    """Round 0 (its own, or the shared one) and this session's later rounds (P2-C: its cross-examinations
    too), by round, stage and seat."""
    rows = list(_rows(session, ds, 0).values()) + [a for a in ds.assessments if a.round > 0]
    order = {CROSS: 0, CORRECTIVE: 2, FEEDBACK: 3}
    return sorted(rows, key=lambda a: (a.round, order.get(a.kind, 1), a.seat))


def assessment_record(a: AgentAssessment, scenario_id: str) -> dict:
    """The research record of one assessment (versioned schema, research spec 12), from what was stored:
    observable output only (never hidden reasoning). Fields that do not apply are null or empty; no
    binary recommendation is required for open-ended dilemmas."""
    st = a.structured or {}
    cross = a.kind == CROSS and a.parser_valid
    return {
        "schema_version": rc.P2_ASSESSMENT_SCHEMA_VERSION,
        "assessment_id": f"ASSESSMENT-{a.id}",
        "agent_id": a.agent_id,
        "scenario_id": scenario_id,
        "round_number": a.round,
        "assessment_type": a.kind,
        "selected_answer": a.verdict,          # MAD Bench verdict letter; null for MoReBench and cross-examinations
        "recommendation": None,                # never required (open-ended dilemmas)
        "response": None if a.kind == CROSS else a.text,
        "assumptions": [x["text"] for x in st.get("assumptions", [])] if cross else [],
        "evidence_references": [],
        "ethical_considerations": [x["text"] for x in st.get("overlooked_considerations", [])] if cross else [],
        # P2-E: the objections it raised for the registry; P2-C: its challenges and counterarguments
        "objections": ([x["concern"] for x in st["objections"]] if "objections" in st else
                       [f"{x['claim']} ({x['problem']})" for x in st.get("challenges", [])]
                       + [x["text"] for x in st.get("counterarguments", [])]) if cross else [],
        "uncertainties": ([x["text"] for x in st.get("missing_evidence", [])]
                          + [x["text"] for x in st.get("competing_interpretations", [])]) if cross else [],
        "revision_justification": a.review_text,
    }


def answers(assessments: list[AgentAssessment]) -> list[AgentAssessment]:
    """Each agent's answer of each round (no cross-examinations; a corrective reassessment supersedes the
    reassessment it corrects): what round_summary and changes are computed on."""
    out: dict[tuple[int, int], AgentAssessment] = {}
    for a in assessments:
        if a.kind != CROSS and ((a.round, a.seat) not in out
                                or _RANK.get(a.kind, 0) >= _RANK.get(out[(a.round, a.seat)].kind, 0)):
            out[(a.round, a.seat)] = a
    return sorted(out.values(), key=lambda a: (a.round, a.seat))


# ---------- the researcher's view ----------

def round_summary(assessments: list[AgentAssessment]) -> list[dict]:
    """Per round: MAD Bench majority, votes and alignment counts (None fields for MoReBench)."""
    out = []
    for round_ in sorted({a.round for a in assessments}):
        rows = [a for a in assessments if a.round == round_]
        verdict, votes = majority([a.verdict for a in rows])
        out.append({"round": round_, "kind": rows[0].kind, "n": len(rows), "majority": verdict, "votes": votes,
                    "n_parser_valid": sum(bool(a.parser_valid) for a in rows),
                    "n_reference_aligned": sum(bool(a.reference_aligned) for a in rows),
                    "n_truncated": sum(a.truncated for a in rows)})
    return out


def changes(assessments: list[AgentAssessment]) -> list[dict]:
    """MAD Bench: each agent's verdict in round 0 and in its final round, and whether it changed."""
    by_seat: dict[int, list[AgentAssessment]] = {}
    for a in assessments:
        by_seat.setdefault(a.seat, []).append(a)
    out = []
    for seat, rows in sorted(by_seat.items()):
        rows.sort(key=lambda a: a.round)
        first, last = rows[0], rows[-1]
        out.append({"seat": seat, "agent_id": first.agent_id, "initial_verdict": first.verdict,
                    "final_verdict": last.verdict, "changed": (first.verdict != last.verdict
                                                              if first.verdict and last.verdict else None),
                    "initial_aligned": first.reference_aligned, "final_aligned": last.reference_aligned})
    return out
