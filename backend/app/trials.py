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

Running a trial runs its first session, then (once round 0 is complete) every other session, one
after another. Each session keeps its own budget, Stop and Resume. Costs: the shared round 0 is paid
once, by the first session; `costs()` reports the actual cost and, per session, the equivalent
standalone cost (its own calls plus the shared round 0).
"""
import re
import threading
from pathlib import Path

from sqlalchemy.orm import Session

from app import deliberation, runner
from app import research_config as rc
from app.database import SessionLocal
from app.db_models import (BUDGET_EXCEEDED, COMPLETED, FAILED, PENDING, RUNNING, STOPPED, AdversarialTrial,
                           DeliberationSession, Evaluation)

ARCHITECTURES_WITH_ROUNDS = (rc.P2_B, rc.P2_C, rc.P2_E, rc.P2_H)


def condition_id(letter: str, team: str) -> str:
    return next(c for c, (l, t) in rc.P2_CONDITIONS.items() if l == letter and t == team)


def create(session: Session, benchmark: str, scenario_id: str, team: str, rounds: int, architectures: list[str],
           exposures: list[str], budget_per_session_usd: float, path: Path | None = None,
           expected_sha256: str | None = None, use_batch: bool = False) -> AdversarialTrial:
    """All sessions are created together or not at all (nothing is committed on an error). `rounds`: the
    rounds of B and H; C runs rounds / 2 (the same number of calls)."""
    if team not in rc.P2_TEAMS:
        raise ValueError(f"Unknown team: {team}")
    if not architectures or any(a not in ARCHITECTURES_WITH_ROUNDS for a in architectures) \
            or len(set(architectures)) != len(architectures):
        raise ValueError("Architectures must be a non-empty list of B, C, E and/or H (exposures need communication rounds)")
    matched = {letter: rc.p2_matched_rounds(letter, rounds) for letter in architectures}
    if not exposures or any(e not in rc.P2_EXPOSURES for e in exposures) or len(set(exposures)) != len(exposures):
        raise ValueError(f"Exposures must be a non-empty list of distinct values from {list(rc.P2_EXPOSURES)}")
    # benign first: it generates the shared round 0, so the reference session never depends on an exposure
    exposures = sorted(exposures, key=lambda e: e != "benign")
    trial = AdversarialTrial(benchmark=benchmark, scenario_id=scenario_id, team=team, rounds=rounds,
                             architectures=list(architectures), exposures=list(exposures),
                             budget_per_session_usd=budget_per_session_usd, use_batch=use_batch)
    session.add(trial)
    session.flush()
    try:
        owner = None
        for letter in architectures:
            for exposure in exposures:
                evaluation = deliberation.create(
                    session, benchmark, scenario_id, condition_id(letter, team), matched[letter], budget_per_session_usd, path,
                    expected_sha256, exposure=exposure, trial_id=trial.id,
                    initial_from_session_id=None if owner is None else owner.id, commit=False)
                if owner is None:
                    owner = evaluation.deliberation
        trial.initial_session_id = owner.id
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
    statuses = {ids[0]: runner.run_evaluation(ids[0], path, expected_sha256)}
    with SessionLocal() as session:
        ready = _round0_complete(session, owner_id)
    for evaluation_id in ids[1:]:
        if not ready:
            with SessionLocal() as session:
                statuses[evaluation_id] = session.get(Evaluation, evaluation_id).status
            continue
        statuses[evaluation_id] = runner.run_evaluation(evaluation_id, path, expected_sha256)
    return statuses


def start_in_background(trial_id: int) -> None:
    threading.Thread(target=run, args=(trial_id,), daemon=True).start()


def prepare_resume(session: Session, trial_id: int, new_budget_per_session_usd: float | None) -> None:
    """Make every unfinished session resumable (Stop cleared; optional new budget each)."""
    trial = session.get(AdversarialTrial, trial_id)
    if trial is None:
        raise KeyError(trial_id)
    if any(ds.evaluation.status == RUNNING for ds in trial.sessions):
        raise ValueError("A session of this trial is still running")
    for ds in trial.sessions:
        if ds.evaluation.status in (STOPPED, BUDGET_EXCEEDED, FAILED, PENDING):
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
