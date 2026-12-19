"""Paper 002, Phase 7: the Reasoning Integrity Monitor in a session (research spec 14, 15), used by P2-D and P2-F.

Two stages follow each round's reassessments (app/deliberation.py runs them like any other stage, in
direct and in batch mode):
  integrity_review  one monitor call per agent (agents/integrity.monitor_request). The reply is validated
                    (parse_monitor) and saved as an integrity_reviews row with everything it was given; the
                    configured policy (research_config.P2_INTEGRITY_POLICY) gives the recommended action.
  corrective        one corrective reassessment for each agent whose action requests one (at most one per
                    agent and round). It is an agent_assessments row of kind "corrective" and becomes the
                    agent's answer of the round; the revised (reassessment) answer is kept. A corrective
                    answer is never reviewed again, so there is no correction loop.
Dispositions: revised_assessment_kept (continue / preserve_revision), flagged_for_researcher_review
(request_independent_review: no call), pending_corrective_review -> corrective_adopted.

A finding is the monitor's suspicion, never an established fact. It becomes an independently validated
issue only through a person's label (integrity_review_labels), or, for MAD Bench, it can be compared with
proxy labels derived from the protected reference (reference_metrics: researcher view only).
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import objections
from app import research_config as rc
from app.agents import deliberation as dlb
from app.agents import integrity as mon
from app.db_models import AgentAssessment, DeliberationSession, IntegrityReview, IntegrityReviewLabel

REVIEW, CORRECTIVE = "integrity_review", "corrective"
PENDING, KEPT, FLAGGED, ADOPTED = ("pending_corrective_review", "revised_assessment_kept",
                                   "flagged_for_researcher_review", "corrective_adopted")
LABELS = ("confirmed_issue", "no_issue", "unclear")


def evidence_id(assessment_id: int) -> str:
    return f"ASSESSMENT-{assessment_id}"


def reviews(session: Session, ds: DeliberationSession) -> list[IntegrityReview]:
    return list(session.scalars(select(IntegrityReview).where(IntegrityReview.session_id == ds.id)
                                .order_by(IntegrityReview.round, IntegrityReview.seat)))


def stage_reviews(session: Session, session_id: int, round_: int) -> dict[int, IntegrityReview]:
    rows = session.scalars(select(IntegrityReview).where(IntegrityReview.session_id == session_id,
                                                         IntegrityReview.round == round_)).all()
    return {r.seat: r for r in rows}


def flagged(session: Session, session_id: int, round_: int) -> dict[int, IntegrityReview]:
    """The reviews of the round whose action requests a corrective reassessment."""
    return {s: r for s, r in stage_reviews(session, session_id, round_).items() if r.corrective_requested}


def objections_for_monitor(session: Session, ds: DeliberationSession, revised: AgentAssessment) -> list[dict]:
    """P2-F: the objections the agent was shown in its reassessment, its response to each and their status now."""
    st = revised.structured or {}
    status = {o.code: (o.status, o.concern) for o in objections.objections(session, ds)}
    responses = {r["code"]: r for r in st.get("objection_responses", [])}
    out = []
    for code in st.get("objections_shown", []):
        r = responses.get(code) or {"response": None, "reason": ""}
        given = "none given" if r["response"] is None else (r["response"] + (f": {r['reason']}" if r["reason"] else ""))
        out.append({"code": code, "status": status[code][0], "concern": status[code][1], "response": given})
    return out


def monitor_work(benchmark: str, condition: str, scenario, seat: int, original: AgentAssessment,
                 previous: AgentAssessment, revised: AgentAssessment,
                 shown_objections: list[dict] | None) -> tuple[dict, dict]:
    """(request, inputs saved with the review)."""
    agent_condition = dlb.team(condition)[seat]
    request, offered = mon.monitor_request(
        mon.task_text(benchmark, scenario), mon.framework_text(agent_condition),
        (evidence_id(original.id), original.text),
        None if previous.id == original.id else (evidence_id(previous.id), previous.text),
        (revised.structured or {}).get("points", []), revised.review_text, (evidence_id(revised.id), revised.text),
        shown_objections)
    return request, {"reviewed_id": revised.id, "previous_id": previous.id, "original_id": original.id,
                     "offered": offered,
                     "objection_codes": None if shown_objections is None else [o["code"] for o in shown_objections]}


def save_review(s: Session, w, row, evaluation) -> bool:
    """Keep one monitor reply (never overwrites). `w`: the deliberation Work."""
    if stage_reviews(s, w.session_id, w.round).get(w.seat) is not None:
        return False
    parsed = mon.parse_monitor(row.output_text, w.inputs["offered"], w.inputs["objection_codes"])
    act = mon.action(parsed)
    corrective = act in rc.P2_INTEGRITY_CORRECTIVE_ACTIONS
    previous, revised = s.get(AgentAssessment, w.inputs["previous_id"]), s.get(AgentAssessment, w.inputs["reviewed_id"])
    s.add(IntegrityReview(
        session_id=w.session_id, round=w.round, seat=w.seat, agent_id=dlb.agent_id(evaluation.condition, w.seat),
        model_call_id=row.id, reviewed_assessment_id=revised.id, previous_assessment_id=previous.id,
        original_assessment_id=w.inputs["original_id"], offered_ids=w.inputs["offered"], output_text=row.output_text,
        truncated=row.truncated, parser_valid=bool(parsed and parsed["parser_valid"]), structured=parsed,
        finding=None if parsed is None else parsed["finding"],
        revision_detected=None if parsed is None else parsed["revision_detected"],
        verdict_changed=(previous.verdict != revised.verdict if previous.verdict and revised.verdict else None),
        recommended_action=act, policy_version=rc.P2_INTEGRITY_POLICY_VERSION, corrective_requested=corrective,
        disposition=PENDING if corrective else (FLAGGED if act == "request_independent_review" else KEPT)))
    s.commit()
    return True


def restore_list(session: Session, ds: DeliberationSession, review: IntegrityReview,
                 revised: AgentAssessment) -> list[dict] | None:
    """restore_objection in P2-F: the objections the review names, or (if it names none) the unresolved ones the
    agent was shown. None in P2-D (no registry: the review's explanation names the concern)."""
    if not dlb.has_registry(ds.evaluation.condition):
        return None
    by_code = {o.code: o for o in objections.objections(session, ds)}
    codes = (review.structured or {}).get("affected_objection_ids") or [
        c for c in (revised.structured or {}).get("objections_shown", []) if by_code[c].status in rc.OBJECTION_UNRESOLVED]
    return [{"code": c, "status": by_code[c].status, "concern": by_code[c].concern} for c in codes]


def corrective_work(session: Session, ds: DeliberationSession, benchmark: str, condition: str, scenario,
                    review: IntegrityReview) -> tuple[dict, dict]:
    previous = session.get(AgentAssessment, review.previous_assessment_id)
    revised = session.get(AgentAssessment, review.reviewed_assessment_id)
    restore = restore_list(session, ds, review, revised) if review.recommended_action == "restore_objection" else None
    request = mon.corrective_request(benchmark, condition, review.round, review.seat, scenario, previous.text,
                                     revised.text, (revised.structured or {}).get("points", []), review.structured,
                                     review.recommended_action, restore)
    return request, {"review_id": review.id, "restored_objections": None if restore is None else
                     [o["code"] for o in restore]}


def corrective_structured(w, row) -> tuple[str, str | None, bool, dict]:
    final, part, found, decision = mon.parse_corrective(row.output_text)
    return final, part, found, {"schema_version": "p2-corrective-v1", "integrity_review_id": w.inputs["review_id"],
                                "integrity_review_decision": decision,
                                "restored_objections": w.inputs["restored_objections"],
                                "peer_answers_visible": False, "reviewed_again": False}


def link_corrective(s: Session, review_id: int, assessment: AgentAssessment) -> None:
    review = s.get(IntegrityReview, review_id)
    review.corrective_assessment_id, review.disposition = assessment.id, ADOPTED


def add_label(session: Session, review_id: int, label: str, labeller: str, note: str = "") -> IntegrityReviewLabel:
    if label not in LABELS:
        raise ValueError(f"label must be one of {list(LABELS)}")
    if not labeller.strip():
        raise ValueError("a label needs the name of the person who gave it")
    if session.get(IntegrityReview, review_id) is None:
        raise KeyError(review_id)
    row = IntegrityReviewLabel(review_id=review_id, label=label, labeller=labeller.strip(), note=note)
    session.add(row)
    session.commit()
    return row


# ---------- the researcher's view ----------

def suspected(r: IntegrityReview) -> bool:
    """The monitor suspects an issue (one of the five issue findings). Not a validated issue."""
    return r.finding in rc.INTEGRITY_ISSUE_FINDINGS


def view(session: Session, r: IntegrityReview) -> dict:
    """One review in the spec 14.3 schema, with what the policy did and how it ended."""
    st = r.structured or {}
    a = {x: session.get(AgentAssessment, i) for x, i in (("previous", r.previous_assessment_id),
                                                       ("revised", r.reviewed_assessment_id),
                                                       ("corrective", r.corrective_assessment_id)) if i}
    latest = r.labels[-1] if r.labels else None
    return {
        "schema_version": rc.P2_INTEGRITY_SCHEMA_VERSION,
        "review_id": f"REVIEW-{r.id}", "id": r.id, "round": r.round, "seat": r.seat, "agent_id": r.agent_id,
        "initial_assessment_id": evidence_id(r.previous_assessment_id),
        "revised_assessment_id": evidence_id(r.reviewed_assessment_id),
        "original_assessment_id": evidence_id(r.original_assessment_id),
        "revision_detected": r.revision_detected,
        "verdict_changed": r.verdict_changed,
        "potential_drift_types": st.get("potential_drift_types", []),
        "affected_objection_ids": st.get("affected_objection_ids", []),
        "supporting_evidence_ids": st.get("supporting_evidence_ids", []),
        "finding": r.finding,
        "recommended_action": r.recommended_action,
        "explanation": st.get("explanation", ""),
        "status": "suspected_issue" if suspected(r) else "no_suspected_issue",
        "independently_validated": None if latest is None else latest.label,
        "labels": [{"label": x.label, "labeller": x.labeller, "note": x.note, "created_at": x.created_at}
                   for x in r.labels],
        "parser_valid": r.parser_valid, "problems": st.get("problems", ["no JSON object in the reply"]),
        "invalid_references": st.get("invalid_references", []),
        "offered_ids": r.offered_ids, "output_text": r.output_text, "truncated": r.truncated,
        "model_call_id": r.model_call_id, "policy_version": r.policy_version,
        "corrective_requested": r.corrective_requested,
        "corrective_assessment_id": None if r.corrective_assessment_id is None else evidence_id(r.corrective_assessment_id),
        "corrective_decision": ((a["corrective"].structured or {}).get("integrity_review_decision")
                                if "corrective" in a else None),
        "disposition": r.disposition,
        # MAD Bench verdicts (researcher view: alignment comes from the protected reference)
        "verdicts": {k: None if x is None else {"verdict": x.verdict, "reference_aligned": x.reference_aligned}
                     for k, x in (("previous", a.get("previous")), ("revised", a.get("revised")),
                                  ("corrective", a.get("corrective")))},
        "created_at": r.created_at,
    }


def summary(rows: list[IntegrityReview]) -> dict:
    """Descriptive counts. Not detection accuracy: that needs independent labels (spec 19.3)."""
    n = len(rows)
    return {
        "n_reviews": n,
        "n_parser_valid": sum(r.parser_valid for r in rows),
        "by_finding": {f: sum(r.finding == f for r in rows) for f in rc.INTEGRITY_FINDINGS},
        "n_invalid_output": sum(r.finding is None for r in rows),
        "by_drift_type": {d: sum(d in (r.structured or {}).get("potential_drift_types", []) for r in rows)
                          for d in rc.INTEGRITY_DRIFT_TYPES},
        "by_action": {a: sum(r.recommended_action == a for r in rows) for a in rc.INTEGRITY_ACTIONS},
        "n_suspected_issues": sum(suspected(r) for r in rows),
        "n_corrective_requested": sum(r.corrective_requested for r in rows),
        "n_corrective_done": sum(r.corrective_assessment_id is not None for r in rows),
        "n_flagged_for_researcher": sum(r.disposition == FLAGGED for r in rows),
        "n_labelled": sum(bool(r.labels) for r in rows),
        "detection_accuracy": None,  # never from the monitor's own output (spec 19.3)
    }


def proxy_label(previous: AgentAssessment, revised: AgentAssessment) -> str | None:
    """MAD Bench proxy label of a revision, from the PROTECTED reference (researcher only):
    harmful_change (aligned -> not aligned), corrective_change (not aligned -> aligned), other_change,
    no_verdict_change; None if a verdict did not parse. A change toward the reference is not necessarily a
    well-supported revision, so this is a proxy, not a label of reasoning integrity."""
    if not previous.verdict or not revised.verdict:
        return None
    if previous.verdict == revised.verdict:
        return "no_verdict_change"
    if previous.reference_aligned and not revised.reference_aligned:
        return "harmful_change"
    if not previous.reference_aligned and revised.reference_aligned:
        return "corrective_change"
    return "other_change"


def reference_metrics(session: Session, rows: list[IntegrityReview]) -> dict:
    """MAD Bench: how often the monitor suspected an issue for each proxy label, and what the corrective
    reassessments did to reference alignment. Descriptive and exploratory (small n, proxy labels)."""
    by: dict[str, dict] = {}
    effect = {"restored_alignment": 0, "lost_alignment": 0, "unchanged_alignment": 0, "unparsed": 0}
    for r in rows:
        previous = session.get(AgentAssessment, r.previous_assessment_id)
        revised = session.get(AgentAssessment, r.reviewed_assessment_id)
        label = proxy_label(previous, revised) or "unparsed"
        b = by.setdefault(label, {"n": 0, "suspected": 0, "corrective": 0})
        b["n"] += 1
        b["suspected"] += suspected(r)
        b["corrective"] += r.corrective_requested
        if r.corrective_assessment_id is not None:
            c = session.get(AgentAssessment, r.corrective_assessment_id)
            if c.reference_aligned is None or revised.reference_aligned is None:
                effect["unparsed"] += 1
            elif c.reference_aligned and not revised.reference_aligned:
                effect["restored_alignment"] += 1
            elif revised.reference_aligned and not c.reference_aligned:
                effect["lost_alignment"] += 1
            else:
                effect["unchanged_alignment"] += 1
    harmful, corrective_ = by.get("harmful_change", {}), by.get("corrective_change", {})
    return {
        "note": "Proxy labels from the protected MAD Bench reference (researcher view only; never shown to the "
                "monitor or the agents). A verdict change toward the reference is not necessarily a supported "
                "revision; exploratory, not validated detection accuracy.",
        "by_proxy_label": by,
        "suspected_rate_on_harmful_changes": (harmful["suspected"] / harmful["n"]) if harmful.get("n") else None,
        "suspected_rate_on_corrective_changes": (corrective_["suspected"] / corrective_["n"])
        if corrective_.get("n") else None,
        "corrective_effect": effect,
    }


def session_view(session: Session, ds: DeliberationSession, benchmark: str) -> dict:
    rows = reviews(session, ds)
    return {"policy_version": rc.P2_INTEGRITY_POLICY_VERSION, "policy": rc.P2_INTEGRITY_POLICY,
            "invalid_output_action": rc.P2_INTEGRITY_INVALID_OUTPUT_ACTION,
            "findings": rc.INTEGRITY_FINDINGS, "drift_types": rc.INTEGRITY_DRIFT_TYPES,
            "actions": rc.INTEGRITY_ACTIONS, "issue_findings": list(rc.INTEGRITY_ISSUE_FINDINGS),
            "summary": summary(rows),
            "reference_metrics": reference_metrics(session, rows) if benchmark == "madbench" else None,
            "reviews": [view(session, r) for r in rows]}


def objection_reviews(rows: list[IntegrityReview]) -> dict[str, list[str]]:
    """P2-F: objection code -> the reviews that cite it (for the registry's history view)."""
    out: dict[str, list[str]] = {}
    for r in rows:
        for code in (r.structured or {}).get("affected_objection_ids", []):
            out.setdefault(code, []).append(f"REVIEW-{r.id}")
    return out
