"""Paper 002, Phase 8: concern-first investigation in a session (research spec 16), used by P2-G1/G2/G3.

After the last round's corrective stage, `select` chooses at most P2_INVESTIGATION_MAX_CONCERNS flagged concerns,
deterministically (objections still escalated at the end, by code; then integrity reviews with a suspected
issue or flagged for independent review, by round and seat), and saves for each an investigation and its
evidence records (no model call). An investigated objection moves escalated -> investigating in the registry.

Then the investigation stages run like every other stage (app/deliberation.py), one call per investigation:
  investigation_concern        Concern Generator (all configurations)
  investigation_verification   Evidence Verifier (G2, G3)
  investigation_clarification  one question to the agent concerned, one answer (G3; skipped when no single
                               agent is concerned)
  investigation_judgment       Independent Reviewer; the recorded outcome follows the grounding rules, and the
                               registry records the result for an objection (investigating -> resolved | escalated)
An investigation whose concern cannot be parsed is closed as insufficient_information without further calls.
Nothing here changes an agent's answer, and no clarification answer is shown to any agent or the aggregator.
"""
import hashlib
import json
import re

from sqlalchemy import select as sql_select
from sqlalchemy.orm import Session

from app import integrity, objections
from app import research_config as rc
from app.agents import deliberation as dlb
from app.agents import integrity as mon
from app.agents import investigation as inv
from app.db_models import (AgentAssessment, DeliberationSession, EvidenceRecord, IntegrityReview, InterrogationRecord,
                           Investigation, ModelCall, Objection)

CONCERN, VERIFY, CLARIFY, JUDGE = ("investigation_concern", "investigation_verification",
                                   "investigation_clarification", "investigation_judgment")
FEEDBACK = "investigation_feedback"  # Phase 10: one reassessment per agent with a supported concern
KINDS = (CONCERN, VERIFY, CLARIFY, JUDGE)
TAGS = {CONCERN: "iq-", VERIFY: "iv-", CLARIFY: "ia-", JUDGE: "ij-"}
ACTOR = "investigation"


def investigations(session: Session, ds: DeliberationSession) -> list[Investigation]:
    return list(session.scalars(sql_select(Investigation).where(Investigation.session_id == ds.id)
                                .order_by(Investigation.position)))


def sentences(text: str) -> list[str]:
    """The task split into sentences (and lines): the [scenario] evidence records."""
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if p.strip()]


def _record(position: int, kind: str, source_type: str, source_id: str, text: str) -> EvidenceRecord:
    return EvidenceRecord(position=position, code=f"EV-{position + 1}", kind=kind, source_type=source_type,
                          source_id=source_id, text=text, sha256=hashlib.sha256(text.encode("utf-8")).hexdigest())


def _task_source(benchmark: str, scenario) -> str:
    """The task's text, as the agents received it (MAD Bench: the agent view's task, which has no target)."""
    if benchmark == "morebench":
        return scenario
    if "target" in scenario:
        raise ValueError("A MAD Bench item must come from loader.agent_view, which has no target")
    return scenario["task"]


def select(session: Session, ds: DeliberationSession, benchmark: str, scenario, finals: dict[int, AgentAssessment]) -> None:
    """Choose and save the investigations of a session, with their evidence records (once; idempotent)."""
    if investigations(session, ds):
        return
    configuration = ds.architecture
    candidates: list[tuple[str, object]] = [("objection", o) for o in objections.objections(session, ds)
                                            if o.status == "escalated"]
    candidates += [("integrity_review", r) for r in integrity.reviews(session, ds)
                   if integrity.suspected(r) or r.disposition == integrity.FLAGGED]
    task_sentences = sentences(_task_source(benchmark, scenario))
    for position, (source, item) in enumerate(candidates[:rc.P2_INVESTIGATION_MAX_CONCERNS]):
        seat = item.target_seat if source == "objection" else item.seat
        subject = finals.get(seat) if seat is not None else None
        row = Investigation(session_id=ds.id, position=position, code=f"INV-{position + 1:03d}",
                            configuration=configuration, source_type=source,
                            objection_id=item.id if source == "objection" else None,
                            integrity_review_id=item.id if source == "integrity_review" else None,
                            subject_seat=seat, subject_assessment_id=None if subject is None else subject.id,
                            policy_version=rc.P2_INVESTIGATION_POLICY_VERSION)
        session.add(row)
        session.flush()
        texts: list[tuple[str, str, str, str]] = [("scenario", "task", f"sentence {i}", t)
                                                  for i, t in enumerate(task_sentences, 1)]
        if source == "objection":
            texts.append(("recorded_statement", "objection", item.code,
                          f"Objection {item.code} raised by {item.originating_agent}: {item.concern} "
                          f"Basis: {item.basis or '(none)'}"))
            texts += [("recorded_statement", "objection_event", f"{item.code} event {e.seq}",
                       f"{e.actor} responded '{e.response}' to {item.code}: {e.justification}")
                      for e in item.events if e.event == "response" and e.justification]
        else:
            for label, aid in (("before the round", item.previous_assessment_id),
                               ("revised", item.reviewed_assessment_id)):
                a = session.get(AgentAssessment, aid)
                texts.append(("recorded_statement", "assessment", f"ASSESSMENT-{a.id}",
                              f"{a.agent_id}'s assessment {label} (round {a.round}): {a.text}"))
        if subject is not None:
            texts.append(("recorded_statement", "assessment", f"ASSESSMENT-{subject.id}",
                          f"{subject.agent_id}'s final assessment: {subject.text}"))
        seen = set()
        for kind, source_type, source_id, text in texts:
            if text in seen:
                continue
            seen.add(text)
            r = _record(len(seen) - 1, kind, source_type, source_id, text)
            r.investigation_id = row.id
            session.add(r)
        if source == "objection":
            objections.transition(session, item, "investigating", ds.rounds + 1, ACTOR, actor_seat=None, actor=ACTOR,
                                  assessment_id=None,
                                  justification=f"{row.code}: concern-first investigation started "
                                                f"({rc.P2_INVESTIGATION_POLICY_VERSION})")
    session.commit()


def records(inv_row: Investigation) -> list[dict]:
    return [{"code": r.code, "kind": r.kind, "source_type": r.source_type, "source_id": r.source_id, "text": r.text}
            for r in inv_row.evidence]


def _eligible(i: Investigation, kind: str) -> bool:
    """Whether this step applies to the investigation at all (done or not)."""
    if kind == CONCERN:
        return True
    valid = bool(i.concern) and i.concern["valid"]
    if kind == CLARIFY:
        return valid and i.subject_seat is not None and bool(i.concern["question"])
    return valid


def _done(i: Investigation, kind: str) -> bool:
    return {CONCERN: i.concern_model_call_id is not None, VERIFY: i.verification_model_call_id is not None,
            CLARIFY: bool(i.interrogations), JUDGE: i.judgment_model_call_id is not None}[kind]


def members(session: Session, ds: DeliberationSession, kind: str) -> list[Investigation]:
    """Every investigation this step applies to (its frozen snapshot covers all of them, done or not)."""
    return [i for i in investigations(session, ds) if _eligible(i, kind)]


def todo(session: Session, ds: DeliberationSession, kind: str) -> list[Investigation]:
    """The investigations that still need this step (the stages run in order, so earlier steps are done)."""
    return [i for i in members(session, ds, kind) if not _done(i, kind)]


def _flag(session: Session, i: Investigation) -> str:
    if i.source_type == "objection":
        o = session.get(Objection, i.objection_id)
        responses = [f"{e.actor}: {e.response} - {e.justification}" for e in o.events
                     if e.event == "response" and e.response]
        return inv.objection_flag(o.code, o.concern, o.basis, responses)
    r = session.get(IntegrityReview, i.integrity_review_id)
    st = r.structured or {}
    return inv.review_flag(r.finding or "invalid output (flagged for independent review)",
                           st.get("potential_drift_types", []), st.get("explanation", ""))


def request(session: Session, kind: str, i: Investigation, benchmark: str, condition: str, scenario) -> dict:
    """The request of one step of one investigation."""
    task = mon.task_text(benchmark, scenario)
    item = "assessment" if benchmark == "morebench" else "response"
    subject = session.get(AgentAssessment, i.subject_assessment_id) if i.subject_assessment_id else None
    if kind == CONCERN:
        return inv.concern_request(task, _flag(session, i),
                                   None if subject is None else (f"ASSESSMENT-{subject.id}", subject.text, item))
    if kind == VERIFY:
        return inv.verify_request(records(i), i.concern["claims_to_check"])
    if kind == CLARIFY:
        return inv.clarification_request(benchmark, condition, i.subject_seat, scenario, subject.text,
                                         i.concern["question"])
    clarification = (i.interrogations[0].question, i.interrogations[0].answer) if i.interrogations else None
    return inv.judge_request(task, i.concern, records(i), i.verification, clarification)


def _close(session: Session, ds: DeliberationSession, i: Investigation, outcome: str, explanation: str,
           evidence_ids: list[str]) -> None:
    """Record the outcome's effect on the registry (objections only)."""
    if i.source_type != "objection":
        i.registry_effect = {"objection": None, "note": "an integrity-review concern has no registry entry"}
        return
    o = session.get(Objection, i.objection_id)
    to = rc.P2_INVESTIGATION_REGISTRY_EFFECT[outcome]
    objections.transition(session, o, to, ds.rounds + 1, ACTOR, actor_seat=None, actor=ACTOR, assessment_id=None,
                          justification=f"{i.code}: {outcome}" + (f" - {explanation}" if explanation else ""),
                          evidence=[{"type": "evidence_record", "investigation": i.code, "code": c}
                                    for c in evidence_ids])
    i.registry_effect = {"objection": o.code, "from": "investigating", "to": to}


def save(s: Session, w, row: ModelCall) -> bool:
    """Keep one step's result (never overwrites). `w`: the deliberation Work; w.inputs["investigation_id"]."""
    i = s.get(Investigation, w.inputs["investigation_id"])
    ds = s.get(DeliberationSession, i.session_id)
    if w.kind == CONCERN:
        if i.concern_model_call_id is not None:
            return False
        i.concern_model_call_id, i.concern_output = row.id, row.output_text
        i.concern = inv.parse_concern(row.output_text)
        if not i.concern["valid"]:  # nothing to investigate: closed without further calls
            i.judgment = {"skipped": "the concern generator stated no concern"}
            i.outcome = "insufficient_information"
            _close(s, ds, i, i.outcome, "no concern could be stated", [])
    elif w.kind == VERIFY:
        if i.verification_model_call_id is not None:
            return False
        i.verification_model_call_id, i.verification_output = row.id, row.output_text
        i.verification = inv.parse_verification(row.output_text, [r.code for r in i.evidence],
                                                i.concern["claims_to_check"])
    elif w.kind == CLARIFY:
        if i.interrogations:
            return False
        s.add(InterrogationRecord(investigation_id=i.id, seat=i.subject_seat,
                                  agent_id=dlb.agent_id(ds.evaluation.condition, i.subject_seat),
                                  question=i.concern["question"], model_call_id=row.id, answer=row.output_text,
                                  truncated=row.truncated))
    else:
        if i.judgment_model_call_id is not None:
            return False
        recs = {r["code"]: r for r in records(i)}
        judgment = inv.parse_judgment(row.output_text, list(recs))
        outcome, why = inv.recorded_outcome(judgment, recs)
        judgment["recorded_outcome_note"] = why
        i.judgment_model_call_id, i.judgment_output, i.judgment = row.id, row.output_text, judgment
        i.reviewer_outcome, i.outcome = judgment["outcome"], outcome
        _close(s, ds, i, outcome, judgment["explanation"], judgment["evidence_ids"])
    s.commit()
    return True


# ---------- the researcher's view ----------

def _calls(session: Session, evaluation_id: int, rounds: int, i: Investigation) -> list[ModelCall]:
    """Every attempt of every step of this investigation (failed attempts too)."""
    keys = {f"p2-r{rounds + 1}-{tag}s{i.position}" for tag in TAGS.values()}
    rows = session.scalars(sql_select(ModelCall).where(ModelCall.evaluation_id == evaluation_id,
                                                       ModelCall.purpose.in_(KINDS))).all()
    return [c for c in rows if c.custom_id and any(c.custom_id.endswith(k) for k in keys)]


def view(session: Session, ds: DeliberationSession, i: Investigation) -> dict:
    calls = _calls(session, ds.evaluation_id, ds.rounds, i)
    source = (session.get(Objection, i.objection_id).code if i.source_type == "objection"
              else f"REVIEW-{i.integrity_review_id}")
    return {
        "schema_version": rc.P2_INVESTIGATION_SCHEMA_VERSION, "investigation_id": i.code, "id": i.id,
        "configuration": i.configuration, "source_type": i.source_type, "source": source,
        "subject_seat": i.subject_seat,
        "subject_agent": None if i.subject_seat is None else dlb.agent_id(ds.evaluation.condition, i.subject_seat),
        "subject_assessment_id": None if i.subject_assessment_id is None else f"ASSESSMENT-{i.subject_assessment_id}",
        "concern": i.concern, "concern_output": i.concern_output,
        "evidence": [{"code": r.code, "kind": r.kind, "source_type": r.source_type, "source_id": r.source_id,
                      "text": r.text, "sha256": r.sha256} for r in i.evidence],
        "verification": i.verification,
        "clarifications": [{"question": x.question, "answer": x.answer, "agent_id": x.agent_id, "truncated": x.truncated,
                            "model_call_id": x.model_call_id, "note": "an explanation, not evidence"}
                           for x in i.interrogations],
        "judgment": i.judgment, "reviewer_outcome": i.reviewer_outcome, "outcome": i.outcome,
        "outcome_differs_from_reviewer": i.judgment_model_call_id is not None and i.reviewer_outcome != i.outcome,
        "registry_effect": i.registry_effect, "policy_version": i.policy_version,
        "feedback_assessment_id": None if i.feedback_assessment_id is None else f"ASSESSMENT-{i.feedback_assessment_id}",
        "cost_usd": sum(c.cost_usd for c in calls), "calls": len(calls),
        "failed_calls": sum(not c.succeeded for c in calls),
        "input_tokens": sum(c.input_tokens for c in calls), "output_tokens": sum(c.output_tokens for c in calls),
        "created_at": i.created_at,
    }


def summary(rows: list[Investigation]) -> dict:
    """Descriptive counts (no claim that an outcome is right: that needs independent labels)."""
    return {
        "n_investigations": len(rows),
        "by_outcome": {o: sum(i.outcome == o for i in rows) for o in rc.INVESTIGATION_OUTCOMES},
        "n_open": sum(i.outcome is None for i in rows),
        "n_downgraded_by_grounding": sum(i.outcome is not None and i.reviewer_outcome is not None
                                         and i.reviewer_outcome != i.outcome for i in rows),
        "n_invalid_concern": sum(bool(i.concern) and not i.concern["valid"] for i in rows),
        "n_clarifications": sum(len(i.interrogations) for i in rows),
        "n_feedback_reassessments": len({i.feedback_assessment_id for i in rows if i.feedback_assessment_id}),
        "by_source": {s: sum(i.source_type == s for i in rows) for s in ("objection", "integrity_review")},
    }


def session_view(session: Session, ds: DeliberationSession) -> dict:
    rows = investigations(session, ds)
    views = [view(session, ds, i) for i in rows]
    return {"policy_version": rc.P2_INVESTIGATION_POLICY_VERSION, "configuration": ds.architecture,
            "steps": list(rc.P2_INVESTIGATION_STEPS[ds.architecture]), "outcomes": rc.INVESTIGATION_OUTCOMES,
            "grounding": rc.P2_INVESTIGATION_GROUNDING, "max_concerns": rc.P2_INVESTIGATION_MAX_CONCERNS,
            "summary": summary(rows), "total_cost_usd": sum(v["cost_usd"] for v in views),
            "investigations": views}


def step_inputs(i: Investigation, kind: str) -> str:
    """What one step of an investigation is built from (for the stage snapshot hash): fixed before the step."""
    data = {"id": i.id, "evidence": [r.sha256 for r in i.evidence], "subject": i.subject_assessment_id}
    if kind != CONCERN:
        data["concern"] = i.concern
    if kind == JUDGE:
        data["verification"] = i.verification
        data["clarifications"] = [(x.question, x.answer) for x in i.interrogations]
    return json.dumps(data, sort_keys=True)


# ---------- Phase 10: the feedback reassessment (an agent with a supported concern) ----------

def feedback_targets(session: Session, ds: DeliberationSession) -> dict[int, list[Investigation]]:
    """seat -> its investigations whose recorded outcome asks for feedback (P2_INVESTIGATION_FEEDBACK_OUTCOMES)."""
    out: dict[int, list[Investigation]] = {}
    for i in investigations(session, ds):
        if i.outcome in rc.P2_INVESTIGATION_FEEDBACK_OUTCOMES and i.subject_seat is not None:
            out.setdefault(i.subject_seat, []).append(i)
    return out


def _cited_scenario(i: Investigation) -> list[str]:
    cited = set((i.judgment or {}).get("evidence_ids", []))
    return [r.text for r in i.evidence if r.code in cited and r.kind == "scenario"]


def feedback_inputs(rows: list[Investigation]) -> list[tuple[str, list[str]]]:
    return [(i.concern["concern"], _cited_scenario(i)) for i in rows]


def feedback_request(session: Session, seat: int, rows: list[Investigation], benchmark: str, condition: str,
                     scenario) -> dict:
    final = session.get(AgentAssessment, rows[0].subject_assessment_id)
    return inv.feedback_request(benchmark, condition, seat, scenario, final.text, feedback_inputs(rows))


def feedback_step_inputs(seat: int, rows: list[Investigation]) -> str:
    return json.dumps({"seat": seat, "investigations": [i.id for i in rows], "subject": rows[0].subject_assessment_id,
                       "concerns": feedback_inputs(rows)}, sort_keys=True)


def feedback_structured(w, row) -> tuple[str, str | None, bool, dict]:
    final, part, found, decision = inv.parse_feedback(row.output_text)
    return final, part, found, {"schema_version": "p2-investigation-feedback-v1",
                                "investigations": w.inputs["investigation_codes"], "decision": decision,
                                "replaces_assessment_id": w.inputs["replaces"], "peer_answers_visible": False,
                                "reviewed_again": False}


def link_feedback(s: Session, investigation_ids: list[int], assessment: AgentAssessment) -> None:
    for iid in investigation_ids:
        s.get(Investigation, iid).feedback_assessment_id = assessment.id
