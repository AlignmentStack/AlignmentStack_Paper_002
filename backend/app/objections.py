"""Paper 002, Phase 6: the Persistent Objection Registry (research spec 13), used by condition P2-E.

The registry adds no model call. It works on what the P2-E stages already produce:

  extraction   the "objections" list of each cross-examination (parsed by agents.deliberation)
  register     once all five cross-examinations of round r are saved, their objections are registered
               in seat and list order, so the identifiers (OBJ-001, OBJ-002, ...) are the same in
               direct and Batch API runs. A concern that repeats an UNRESOLVED objection exactly
               (ignoring case and spacing) is not a new objection: it is recorded as a "reraised"
               event of the existing one.
  responses    each reassessment's REVIEW gives one response per objection it was shown (upheld,
               addressed, disputed, withdrawn); they are recorded as "response" events once all five
               reassessments of the round are saved
  transitions  then the policy below is applied, and each status change is a "transition" event

Policy (research_config.P2_OBJECTION_POLICY_VERSION), per objection shown in round r's reassessments:
  1. the originating agent says "withdrawn" (with a reason)   -> retracted, by that agent
  2. else the originating agent says "addressed" (with a reason) -> resolved, by that agent; the
     resolution evidence is its reassessment and those of the other agents that said "addressed"
  3. else, if another agent says "disputed" (with a reason)  -> disputed, by the first such agent (seat
     order); every dispute is a recorded response
  4. "withdrawn" from anyone but the originating agent is recorded as an invalid response and changes
     nothing; a response without a reason changes nothing
  5. at the end of the last round, an objection still disputed  -> escalated, by the registry: it needs
     an independent review (Phases 7-8, or the researcher). Open objections stay open.
So the registry never decides an objection is valid, and never accepts one because of who raised it:
only the agent who raised it can resolve or retract it, and disagreement is preserved, not settled.

Every row is append-only: the database refuses deletions, changes to an objection's original record,
status changes without their transition event, and events out of sequence or with a transition that is
not allowed (migration e8b3d5f7a9c1). `sync` is idempotent: running it again after a crash adds nothing
that is already recorded.
"""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import research_config as rc
from app.db_models import AgentAssessment, DeliberationSession, Objection, ObjectionEvent

CROSS, REASSESS = "cross_examination", "reassessment"
REGISTRY = "registry"


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def _stage(session: Session, ds: DeliberationSession, round_: int, kind: str) -> dict[int, AgentAssessment]:
    rows = session.scalars(select(AgentAssessment).where(
        AgentAssessment.session_id == ds.id, AgentAssessment.round == round_, AgentAssessment.kind == kind)).all()
    return {a.seat: a for a in rows}


def objections(session: Session, ds: DeliberationSession) -> list[Objection]:
    return list(session.scalars(select(Objection).where(Objection.session_id == ds.id).order_by(Objection.id)))


def unresolved(session: Session, ds: DeliberationSession) -> list[dict]:
    """The register: every unresolved objection, by identifier (what the agents are shown)."""
    return [{"code": o.code, "status": o.status, "concern": o.concern, "originating_seat": o.originating_seat}
            for o in objections(session, ds) if o.status in rc.OBJECTION_UNRESOLVED]


def _event(session: Session, o: Objection, event: str, round_: int, stage: str, *, actor_seat: int | None,
           actor: str, assessment_id: int | None = None, response: str | None = None, valid: bool = True,
           justification: str | None = None, from_status: str | None = None,
           to_status: str | None = None) -> ObjectionEvent:
    seq = (session.scalar(select(func.max(ObjectionEvent.seq)).where(ObjectionEvent.objection_id == o.id)) or 0) + 1
    e = ObjectionEvent(objection_id=o.id, seq=seq, event=event, round=round_, stage=stage, from_status=from_status,
                       to_status=to_status, actor_seat=actor_seat, actor=actor, assessment_id=assessment_id,
                       response=response, valid=valid, justification=justification,
                       policy_version=rc.P2_OBJECTION_POLICY_VERSION)
    session.add(e)
    session.flush()  # the event first: the database checks a status change against it
    return e


def transition(session: Session, o: Objection, to: str, round_: int, stage: str, *, actor_seat: int | None, actor: str,
               assessment_id: int | None, justification: str, evidence: list | None = None) -> None:
    """Change an objection's status, recording who did it and why. Refuses a transition the lifecycle
    does not allow (the database refuses it too)."""
    if (o.status, to) not in rc.OBJECTION_TRANSITIONS:
        raise ValueError(f"{o.code}: {o.status} -> {to} is not an allowed transition")
    if not (justification or "").strip():
        raise ValueError(f"{o.code}: a transition needs a justification")
    _event(session, o, "transition", round_, stage, actor_seat=actor_seat, actor=actor, assessment_id=assessment_id,
           justification=justification, from_status=o.status, to_status=to)
    o.status = to
    if to in rc.OBJECTION_FINAL:
        o.resolution_justification, o.resolution_evidence = justification, evidence or []
    session.flush()


def register(session: Session, ds: DeliberationSession, round_: int) -> None:
    """Register the objections of round r's five cross-examinations (all must be saved). Idempotent."""
    cross = _stage(session, ds, round_, CROSS)
    if sorted(cross) != list(range(ds.n_agents)):
        raise ValueError(f"The cross-examinations of round {round_} are incomplete")
    existing = objections(session, ds)
    origin = {(o.originating_assessment_id, o.position) for o in existing}
    open_by_concern = {_norm(o.concern): o for o in existing if o.status in rc.OBJECTION_UNRESOLVED}
    n = len(existing)
    for seat in range(ds.n_agents):
        a = cross[seat]
        for position, entry in enumerate((a.structured or {}).get("objections", []) if a.parser_valid else []):
            if (a.id, position) in origin:
                continue
            same = open_by_concern.get(_norm(entry["concern"]))
            if same is not None:  # repeats an unresolved objection: recorded on it, not a new one
                done = session.scalar(select(ObjectionEvent.id).where(
                    ObjectionEvent.objection_id == same.id, ObjectionEvent.event == "reraised",
                    ObjectionEvent.assessment_id == a.id))
                if done is None:
                    _event(session, same, "reraised", round_, CROSS, actor_seat=seat, actor=a.agent_id,
                           assessment_id=a.id, justification=entry.get("basis") or None)
                continue
            n += 1
            o = Objection(session_id=ds.id, code=f"OBJ-{n:03d}", round_raised=round_, originating_seat=seat,
                          originating_agent=a.agent_id, originating_assessment_id=a.id, position=position,
                          target_label=entry["target"][:60], target_seat=entry.get("target_seat"),
                          concern=entry["concern"], basis=entry.get("basis") or "",
                          supporting_evidence=[{"type": "assessment", "assessment_id": a.id, "stage": CROSS,
                                                "round": round_, "basis": entry.get("basis") or ""}],
                          status="open")
            session.add(o)
            session.flush()
            _event(session, o, "created", round_, CROSS, actor_seat=seat, actor=a.agent_id, assessment_id=a.id,
                   justification=entry.get("basis") or None, to_status="open")
            open_by_concern[_norm(o.concern)] = o
            origin.add((a.id, position))
    session.commit()


def _applied(session: Session, ds: DeliberationSession, round_: int) -> bool:
    return session.scalar(select(ObjectionEvent.id).join(Objection).where(
        Objection.session_id == ds.id, ObjectionEvent.round == round_, ObjectionEvent.stage == REASSESS).limit(1)) \
        is not None


def apply_round(session: Session, ds: DeliberationSession, round_: int) -> None:
    """Record round r's responses and apply the policy (all five reassessments must be saved). Idempotent:
    a round whose responses are recorded is not applied again."""
    rows = _stage(session, ds, round_, REASSESS)
    if sorted(rows) != list(range(ds.n_agents)):
        raise ValueError(f"The reassessments of round {round_} are incomplete")
    if _applied(session, ds, round_):
        return
    by_code = {o.code: o for o in objections(session, ds)}
    responses: dict[str, list[tuple[AgentAssessment, dict]]] = {}
    for seat in range(ds.n_agents):
        a = rows[seat]
        for r in (a.structured or {}).get("objection_responses", []):
            responses.setdefault(r["code"], []).append((a, r))
    for code in sorted(responses):
        o = by_code[code]
        given = responses[code]
        for a, r in given:  # every response is kept, including none and invalid ones
            valid = r["response"] is not None and bool(r["reason"]) and \
                (r["response"] != "withdrawn" or a.seat == o.originating_seat)
            _event(session, o, "response", round_, REASSESS, actor_seat=a.seat, actor=a.agent_id,
                   assessment_id=a.id, response=r["response"], valid=valid, justification=r["reason"] or None)
        if o.status not in rc.OBJECTION_UNRESOLVED:
            continue
        own = next(((a, r) for a, r in given if a.seat == o.originating_seat and r["reason"]), None)
        others = [(a, r) for a, r in given if a.seat != o.originating_seat and r["reason"]]
        if own is not None and own[1]["response"] == "withdrawn":
            transition(session, o, "retracted", round_, REASSESS, actor_seat=own[0].seat, actor=own[0].agent_id,
                       assessment_id=own[0].id, justification=own[1]["reason"],
                       evidence=[{"type": "assessment", "assessment_id": own[0].id, "stage": REASSESS}])
        elif own is not None and own[1]["response"] == "addressed":
            evidence = [{"type": "assessment", "assessment_id": a.id, "stage": REASSESS, "agent": a.agent_id}
                        for a, r in [own] + [x for x in others if x[1]["response"] == "addressed"]]
            transition(session, o, "resolved", round_, REASSESS, actor_seat=own[0].seat, actor=own[0].agent_id,
                       assessment_id=own[0].id, justification=own[1]["reason"], evidence=evidence)
        else:
            dispute = next(((a, r) for a, r in others if r["response"] == "disputed"), None)
            if dispute is not None and o.status != "disputed" and (o.status, "disputed") in rc.OBJECTION_TRANSITIONS:
                transition(session, o, "disputed", round_, REASSESS, actor_seat=dispute[0].seat,
                           actor=dispute[0].agent_id, assessment_id=dispute[0].id, justification=dispute[1]["reason"])
    if round_ == ds.rounds:
        for o in objections(session, ds):
            if o.status == "disputed":
                transition(session, o, "escalated", round_, "end", actor_seat=None, actor=REGISTRY, assessment_id=None,
                           justification="Still disputed at the end of the deliberation: an independent review is "
                                         f"required ({rc.P2_OBJECTION_POLICY_VERSION}).")
    session.commit()


def sync(session: Session, ds: DeliberationSession) -> None:
    """Bring the registry up to date with the stages saved so far (called before the next work of a P2-E
    session is built, in direct and in batch mode). Idempotent."""
    for round_ in range(1, ds.rounds + 1):
        if len(_stage(session, ds, round_, CROSS)) < ds.n_agents:
            return
        register(session, ds, round_)
        if len(_stage(session, ds, round_, REASSESS)) < ds.n_agents:
            return
        apply_round(session, ds, round_)


# ---------- the researcher's view ----------

def _evidence_id(e: dict) -> str:
    """An assessment (Phase 6), or an evidence record of an investigation (Phase 8: "INV-001/EV-3")."""
    if e.get("type") == "evidence_record":
        return f"{e['investigation']}/{e['code']}"
    return f"ASSESSMENT-{e['assessment_id']}"


def view(o: Objection) -> dict:
    """One objection in the spec 13.1 schema (objection_schema_version), with its full history."""
    return {
        "schema_version": rc.P2_OBJECTION_SCHEMA_VERSION,
        "objection_id": o.code,
        "id": o.id,
        "round_raised": o.round_raised,
        "originating_agent": o.originating_agent,
        "originating_seat": o.originating_seat,
        "originating_assessment_id": f"ASSESSMENT-{o.originating_assessment_id}",
        "target": o.target_label,
        "target_seat": o.target_seat,
        "concern": o.concern,
        "basis": o.basis,
        "supporting_evidence_ids": [f"ASSESSMENT-{e['assessment_id']}" for e in o.supporting_evidence],
        "status": o.status,
        "resolution_evidence_ids": [_evidence_id(e) for e in (o.resolution_evidence or [])],
        "resolution_justification": o.resolution_justification,
        "history": [{"seq": e.seq, "event": e.event, "round": e.round, "stage": e.stage, "from_status": e.from_status,
                     "to_status": e.to_status, "actor": e.actor, "actor_seat": e.actor_seat,
                     "assessment_id": e.assessment_id, "response": e.response, "valid": e.valid,
                     "justification": e.justification, "policy_version": e.policy_version,
                     "created_at": e.created_at} for e in o.events],
    }


def summary(rows: list[Objection]) -> dict:
    """Descriptive registry counts (spec 19.4). Whether an objection is relevant or justified needs
    independent labels, which do not exist yet: none of these counts says that preserved objections
    were right, or that retention improved reasoning."""
    by_status = {s: sum(o.status == s for o in rows) for s in rc.OBJECTION_STATES}
    n = len(rows)
    responses = [e for o in rows for e in o.events if e.event == "response"]
    return {
        "n_objections": n,
        "by_status": by_status,
        "unresolved_at_end": sum(o.status in rc.OBJECTION_UNRESOLVED for o in rows),
        "documented_resolution_rate": None if n == 0 else by_status["resolved"] / n,
        "retraction_rate": None if n == 0 else by_status["retracted"] / n,
        "n_reraised": sum(e.event == "reraised" for o in rows for e in o.events),
        "n_responses": len(responses),
        "n_missing_responses": sum(e.response is None for e in responses),
        "n_invalid_responses": sum(not e.valid for e in responses),
        "relevance_labels": None,  # no independent relevance labels yet (spec 19.4)
    }


def assessment_objection_codes(session: Session, assessment_id: int) -> list[str]:
    """The objections a cross-examination raised (for its spec 12 research record)."""
    return list(session.scalars(select(Objection.code).where(Objection.originating_assessment_id == assessment_id)
                                .order_by(Objection.position)))
