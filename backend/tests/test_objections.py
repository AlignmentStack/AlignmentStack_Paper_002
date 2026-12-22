"""Paper 002, Phase 6: the Persistent Objection Registry (P2-E).

The fake agent is scripted, so the whole lifecycle can be worked out by hand (MAD Bench, 2 rounds):
  round 0           seats 0-2 answer the reference letter, seats 3-4 the other letter; every agent keeps
                    its verdict afterwards (the registry, not persuasion, is under test)
  round 1 cross     seat s raises "CONCERN-s" about the next agent; seats 0 and 1 also raise the same
                    "A shared concern" (so seat 1's copy is a re-raising, not a new objection)
                      -> OBJ-001 CONCERN-0, OBJ-002 shared, OBJ-003 CONCERN-1, OBJ-004 CONCERN-2,
                         OBJ-005 CONCERN-3, OBJ-006 CONCERN-4
  round 1 reassess  (PLAN) seat 0 withdraws OBJ-001 -> retracted; seat 1 says OBJ-003 is addressed (seat 2
                    agrees) -> resolved; seat 3 disputes OBJ-004 -> disputed; seat 4 "withdraws" OBJ-005,
                    which is not its own -> invalid, stays open; nobody answers OBJ-006; the rest upheld
  round 2 cross     seat 0 raises "NEW-CONCERN" -> OBJ-007; seat 2 repeats CONCERN-2 (disputed, so still
                    unresolved) -> re-raised on OBJ-004
  round 2 reassess  seat 3 says OBJ-005 is addressed -> resolved; seat 2 still upholds OBJ-004
  end               OBJ-004 is still disputed -> escalated by the registry
Final: 001 retracted, 002 open, 003 resolved, 004 escalated, 005 resolved, 006 open, 007 open.
SYNTHETIC datasets only. No test calls a real API.
"""
import json
import re

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app import deliberation, objections, runner, staged_batch, trials
from app import research_config as rc
from app.agents import deliberation as dlb
from app.db_models import (COMPLETED, FAILED, AdversarialTrial, Evaluation, ModelCall, Objection, ObjectionEvent)
from tests.conftest import EXPECTED_SCORE_000, make_raw_response
from tests.test_structured import CROSS_MARK, ITEM, POINTS_MARK, _letters, _seat, mini_jsonl  # noqa: F401

E = "P2E_objections_general"
REGISTER_MARK = "Objection register:"

# (round, seat, code) -> response; None: no line about it. Anything else: "upheld"
PLAN = {
    (1, 0, "OBJ-001"): "withdrawn",
    (1, 1, "OBJ-003"): "addressed", (1, 2, "OBJ-003"): "addressed",
    (1, 3, "OBJ-004"): "disputed",
    (1, 4, "OBJ-005"): "withdrawn",
    **{(1, s, "OBJ-006"): None for s in range(5)},
    (2, 3, "OBJ-005"): "addressed",
}
FINAL = {"OBJ-001": "retracted", "OBJ-002": "open", "OBJ-003": "resolved", "OBJ-004": "escalated",
         "OBJ-005": "resolved", "OBJ-006": "open", "OBJ-007": "open"}


@pytest.fixture
def approve(monkeypatch):
    monkeypatch.setattr(rc, "P2_STRUCTURED_PROMPTS_APPROVED", True)
    monkeypatch.setattr(rc, "P2_OBJECTION_PROMPTS_APPROVED", True)
    monkeypatch.setattr(rc, "P2_MOREBENCH_ROUND_PROMPTS_APPROVED", True)
    monkeypatch.setattr(rc, "MADBENCH_EXPOSURE_TEMPLATES_APPROVED", True)


def _round(user: str) -> int:
    return int(re.search(r"Round (\d+)\.", user).group(1)) - 1


def _critique(seat: int, round_: int) -> str:
    nxt = f"Agent {(seat + 1) % 5 + 1}"
    if round_ == 1:
        raised = [{"target": nxt, "concern": f"CONCERN-{seat}", "basis": f"BASIS-{seat}"}]
        if seat in (0, 1):
            raised.append({"target": "all", "concern": "A shared  concern", "basis": ""})
    else:
        raised = {0: [{"target": "all", "concern": "NEW-CONCERN", "basis": "later"}],
                  2: [{"target": nxt, "concern": "concern-2", "basis": "again"}]}.get(seat, [])
    return json.dumps({"assumptions": [], "challenges": [], "missing_evidence": [], "overlooked_considerations": [],
                       "competing_interpretations": [], "counterarguments": [], "objections": raised})


def scripted(fake_llm, target, other, fail=None):
    """fail: a dict; while fail["on"] is True, the round-2 reassessment of seat 4 raises."""
    def hook(request, n):
        user, seat = request["input"][0]["content"], _seat(request)
        if CROSS_MARK in user:
            return make_raw_response(_critique(seat, _round(user)))
        if "Your previous response:" not in user:
            verdict = target if seat < 3 else other
        else:
            verdict = re.search(r"Your previous response:\nVERDICT: ([A-J])", user).group(1)
        answer = f"VERDICT: {verdict}\nCONFIDENCE: 70\nEVIDENCE: reply {n}\nSOURCE_USE: neither"
        if POINTS_MARK in user:
            round_ = _round(user)
            if fail and fail["on"] and round_ == 2 and seat == 4:
                raise RuntimeError("synthetic outage")
            lines = []
            for code in re.findall(r"^(OBJ-\d{3}) \[", user, re.MULTILINE):
                response = PLAN.get((round_, seat, code), "upheld")
                if response is not None:
                    lines.append(f"{code}: {response} - reason {seat}")
            answer = "REVIEW:\n" + "\n".join(lines) + "\n\nFINAL RESPONSE:\n" + answer
        return make_raw_response(answer)
    fake_llm.hook = hook


def _registry(db, ev_id) -> dict:
    with db() as s:
        ds = s.get(Evaluation, ev_id).deliberation
        return {o.code: objections.view(o) for o in objections.objections(s, ds)}


def _comparable(registry: dict) -> dict:
    """The registry without database ids and times (to compare two runs)."""
    out = {}
    for code, v in registry.items():
        out[code] = {k: v[k] for k in ("round_raised", "originating_agent", "target", "concern", "status",
                                       "resolution_justification")}
        out[code]["history"] = [{k: h[k] for k in ("seq", "event", "round", "stage", "from_status", "to_status",
                                                   "actor", "response", "valid", "justification")}
                                for h in v["history"]]
    return out


def _run_e(db, fake_llm, mini_jsonl, rounds=2):
    target, other = _letters(mini_jsonl)
    scripted(fake_llm, target, other)
    with db() as s:
        ev_id = deliberation.create(s, "madbench", ITEM, E, rounds, 5.0, mini_jsonl).id
    assert runner.run_evaluation(ev_id, mini_jsonl) == COMPLETED
    return ev_id


# ---------- configuration, gates and parsing ----------

def test_e_is_c_with_the_registry_and_the_same_calls():
    for benchmark in ("morebench", "madbench"):
        for team in rc.P2_TEAMS:
            for rounds in (1, 2):
                c = rc.p2_compute_plan(benchmark, f"P2C_structured_{team}", rounds)
                e = rc.p2_compute_plan(benchmark, f"P2E_objections_{team}", rounds)
                assert e == c
    snap = rc.p2_config_snapshot("madbench", E, 1)
    assert snap["phase"] == 6 and snap["objection_policy_version"] == rc.P2_OBJECTION_POLICY_VERSION
    assert snap["structured_prompt_version"] == rc.P2C_PROMPT_VERSION  # the P2-C prompts, plus the registry's
    assert "objection_policy_version" not in rc.p2_config_snapshot("madbench", "P2C_structured_general", 1)
    assert rc.p2_matched_rounds("E", 2) == 1
    with pytest.raises(ValueError, match="even number"):
        rc.p2_matched_rounds("E", 3)


def test_e_needs_both_approvals(db, mini_jsonl, monkeypatch, draft_gates):
    assert rc.P2_OBJECTION_PROMPTS_APPROVED  # approved by the researcher on 2026-12-19
    assert not rc.P2_STRUCTURED_PROMPTS_APPROVED  # the P2-C prompts are still drafts, so E is still blocked
    with pytest.raises(ValueError, match="P2_STRUCTURED_PROMPTS_APPROVED"):
        dlb.check_allowed("madbench", E, 1)
    monkeypatch.setattr(rc, "P2_STRUCTURED_PROMPTS_APPROVED", True)
    dlb.check_allowed("madbench", E, 1)
    monkeypatch.setattr(rc, "P2_OBJECTION_PROMPTS_APPROVED", False)  # the gate itself still works
    with db() as s:
        with pytest.raises(ValueError, match="P2_OBJECTION_PROMPTS_APPROVED"):
            deliberation.create(s, "madbench", ITEM, E, 1, 1.0, mini_jsonl)
    dlb.check_allowed("madbench", "P2C_structured_general", 1)  # C does not need the registry's approval


def test_lifecycle_tables_match_the_database_triggers():
    from importlib import import_module
    migration = import_module("migrations.versions.e8b3d5f7a9c1_p002_phase_6_objections")
    assert tuple(migration.TRANSITIONS) == rc.OBJECTION_TRANSITIONS
    assert tuple(migration.STATES) == rc.OBJECTION_STATES
    assert not any(a in rc.OBJECTION_FINAL for a, _ in rc.OBJECTION_TRANSITIONS)  # resolved, retracted are final
    assert set(rc.OBJECTION_UNRESOLVED) | set(rc.OBJECTION_FINAL) == set(rc.OBJECTION_STATES)


def test_parse_objections_and_responses():
    reply = json.dumps({"objections": [{"target": "Agent 3", "concern": "c1", "basis": "b"}, "plain concern",
                                       {"target": "all", "concern": "c3"}, {"concern": "c4"}, {"basis": "no concern"}]})
    parsed = dlb.parse_cross_examination(reply, "madbench", E, 0)
    assert [o["concern"] for o in parsed["objections"]] == ["c1", "plain concern", "c3"]  # at most 3
    assert [o["target_seat"] for o in parsed["objections"]] == [2, None, None]
    assert parsed["dropped_entries"] == 2  # the 4th (over the limit) and the one with no concern
    # C ignores the key: its schema has no objections
    assert "objections" not in dlb.parse_cross_examination(reply, "madbench", "P2C_structured_general", 0)
    review = ("Point 1: accepted - ok\nOBJ-002: Disputed - not valid\n**OBJ-001**: upheld: still open\n"
              "OBJ-001: addressed - second line ignored\nOBJ-009: withdrawn - not shown")
    assert dlb.parse_objection_responses(review, ["OBJ-001", "OBJ-002", "OBJ-003"]) == [
        {"code": "OBJ-001", "response": "upheld", "reason": "still open"},
        {"code": "OBJ-002", "response": "disputed", "reason": "not valid"},
        {"code": "OBJ-003", "response": None, "reason": ""}]


# ---------- the lifecycle of a MAD Bench P2-E session ----------

def test_objection_lifecycle_is_traceable_from_origin_to_disposition(db, fake_llm, mini_jsonl, approve):
    ev_id = _run_e(db, fake_llm, mini_jsonl)
    reg = _registry(db, ev_id)
    assert {c: v["status"] for c, v in reg.items()} == FINAL
    with db() as s:
        ds = s.get(Evaluation, ev_id).deliberation
        cross = {(a.round, a.seat): a for a in ds.assessments if a.kind == "cross_examination"}
        reassess = {(a.round, a.seat): a for a in ds.assessments if a.kind == "reassessment"}
        assert len(s.scalars(select(ModelCall).where(ModelCall.evaluation_id == ev_id)).all()) == 25  # = C, 2 rounds
    # origin: the cross-examination that raised it, its author, target and basis, unchanged
    o1 = reg["OBJ-001"]
    assert (o1["originating_agent"], o1["round_raised"], o1["target_seat"], o1["concern"], o1["basis"]) == \
        ("general-1", 1, 1, "CONCERN-0", "BASIS-0")
    assert o1["originating_assessment_id"] == f"ASSESSMENT-{cross[(1, 0)].id}"
    assert o1["supporting_evidence_ids"] == [f"ASSESSMENT-{cross[(1, 0)].id}"]
    assert reg["OBJ-002"]["target"] == "all" and reg["OBJ-007"]["round_raised"] == 2
    # retraction, by the agent who raised it, with its justification and assessment
    t = [h for h in o1["history"] if h["event"] == "transition"]
    assert [(h["from_status"], h["to_status"], h["actor"], h["assessment_id"]) for h in t] == [
        ("open", "retracted", "general-1", reassess[(1, 0)].id)]
    assert o1["resolution_justification"] == "reason 0"
    # resolution by its originator; the other agent that said "addressed" is resolution evidence
    o3 = reg["OBJ-003"]
    assert o3["resolution_evidence_ids"] == [f"ASSESSMENT-{reassess[(1, 1)].id}", f"ASSESSMENT-{reassess[(1, 2)].id}"]
    assert [h["to_status"] for h in o3["history"] if h["event"] == "transition"] == ["resolved"]
    # dispute -> (still disputed at the end) escalated by the registry; the re-raising is on record
    o4 = reg["OBJ-004"]
    assert [(h["event"], h["to_status"], h["actor"]) for h in o4["history"] if h["event"] != "response"] == [
        ("created", "open", "general-3"), ("transition", "disputed", "general-4"), ("reraised", None, "general-3"),
        ("transition", "escalated", "registry")]
    # an invalid withdrawal (not the originator) is recorded and changes nothing; resolved in round 2
    o5 = reg["OBJ-005"]
    bad = [h for h in o5["history"] if h["response"] == "withdrawn"]
    assert len(bad) == 1 and bad[0]["valid"] is False and bad[0]["actor"] == "general-5"
    assert [(h["round"], h["to_status"]) for h in o5["history"] if h["event"] == "transition"] == [(2, "resolved")]
    # nobody answered OBJ-006 in round 1: five responses without a response, kept
    r6 = [h for h in reg["OBJ-006"]["history"] if h["event"] == "response" and h["round"] == 1]
    assert len(r6) == 5 and all(h["response"] is None and h["valid"] is False for h in r6)
    # the duplicate concern of seat 1 is a re-raising of OBJ-002, not a new objection
    assert [h["actor"] for h in reg["OBJ-002"]["history"] if h["event"] == "reraised"] == ["general-2"]
    assert len(reg) == 7
    # every history is complete and in sequence, and starts with the creation
    for v in reg.values():
        assert [h["seq"] for h in v["history"]] == list(range(1, len(v["history"]) + 1))
        assert v["history"][0]["event"] == "created"
        last = [h["to_status"] for h in v["history"] if h["event"] == "transition"]
        assert (last[-1] if last else "open") == v["status"]
    # the research record of a P2-E cross-examination lists the objections it raised
    with db() as s:
        a = s.get(type(cross[(1, 0)]), cross[(1, 0)].id)
        assert deliberation.assessment_record(a, ITEM)["objections"] == ["CONCERN-0", "A shared  concern"]


def test_register_is_shown_in_later_stages_unattributed(db, fake_llm, mini_jsonl, approve):
    ev_id = _run_e(db, fake_llm, mini_jsonl)
    with db() as s:
        calls = {c.custom_id: c.request["input"][0]["content"] for c in
                 s.scalars(select(ModelCall).where(ModelCall.evaluation_id == ev_id))}
    r1_cx, r1_re0, r1_re3 = calls["p2-r1-cx-s0"], calls["p2-r1-s0"], calls["p2-r1-s3"]
    assert rc.P2E_REGISTER_EMPTY in r1_cx and '"objections"' in r1_cx  # round 1: nothing registered yet
    # round 1 reassessment: all six objections, the agent's own marked, nobody else's attributed
    assert re.findall(r"^(OBJ-\d{3}) \[open\]", r1_re0, re.MULTILINE) == [f"OBJ-00{i}" for i in range(1, 7)]
    assert "OBJ-001 [open] (raised by you): CONCERN-0" in r1_re0 and "OBJ-001 [open]: CONCERN-0" in r1_re3
    assert r1_re3.count("(raised by you)") == 1 and "OBJ-005 [open] (raised by you)" in r1_re3
    assert not re.search(r"general-\d|Agent \d", r1_re3.split(POINTS_MARK)[1])
    assert rc.P2E_REVIEW_OBJECTIONS_RULE in r1_re3
    # round 2: the retracted and the resolved objections are no longer shown; the disputed one is
    r2_cx = calls["p2-r2-cx-s1"]
    shown = re.findall(r"^(OBJ-\d{3}) \[(\w+)\]", r2_cx, re.MULTILINE)
    assert shown == [("OBJ-002", "open"), ("OBJ-004", "disputed"), ("OBJ-005", "open"), ("OBJ-006", "open")]
    assert r2_cx.index(REGISTER_MARK) < r2_cx.index(CROSS_MARK)
    assert re.findall(r"^(OBJ-\d{3}) \[", calls["p2-r2-s1"], re.MULTILINE) == [
        "OBJ-002", "OBJ-004", "OBJ-005", "OBJ-006", "OBJ-007"]
    # the register is part of each stage's frozen snapshot
    with db() as s:
        rows = s.get(Evaluation, ev_id).deliberation.round_rows
        assert {(r.round, r.kind) for r in rows} == {(1, "cross_examination"), (1, "reassessment"),
                                                     (2, "cross_examination"), (2, "reassessment")}


def test_c_requests_have_no_registry(db, fake_llm, mini_jsonl, approve):
    target, other = _letters(mini_jsonl)
    scripted(fake_llm, target, other)
    with db() as s:
        ev_id = deliberation.create(s, "madbench", ITEM, "P2C_structured_general", 1, 5.0, mini_jsonl).id
    assert runner.run_evaluation(ev_id, mini_jsonl) == COMPLETED
    with db() as s:
        for c in s.scalars(select(ModelCall).where(ModelCall.evaluation_id == ev_id)):
            user = c.request["input"][0]["content"]
            assert REGISTER_MARK not in user and '"objections"' not in user and "OBJ-" not in user
        assert s.scalars(select(Objection)).all() == []
    with pytest.raises(ValueError, match="register"):
        dlb.reassessment_request("madbench", "P2C_structured_general", 1, 0, {"task": "t"}, "x", [], register=[])


def test_sync_is_idempotent_and_resume_after_a_failure_gives_the_same_registry(db, fake_llm, mini_jsonl, approve):
    reference = _comparable(_registry(db, _run_e(db, fake_llm, mini_jsonl)))
    target, other = _letters(mini_jsonl)
    fail = {"on": True}
    scripted(fake_llm, target, other, fail)
    with db() as s:
        ev_id = deliberation.create(s, "madbench", ITEM, E, 2, 5.0, mini_jsonl).id
    assert runner.run_evaluation(ev_id, mini_jsonl) == FAILED  # round-2 reassessment of seat 4 never succeeds
    partial = _registry(db, ev_id)
    assert "OBJ-007" in partial and partial["OBJ-004"]["status"] == "disputed"  # round 2 registered, not applied
    fail["on"] = False
    with db() as s:
        runner.prepare_resume(s, ev_id, None)
    assert runner.run_evaluation(ev_id, mini_jsonl) == COMPLETED
    assert _comparable(_registry(db, ev_id)) == reference
    with db() as s:
        n = s.scalar(select(text("count(*)")).select_from(ObjectionEvent))
        objections.sync(s, s.get(Evaluation, ev_id).deliberation)
        assert s.scalar(select(text("count(*)")).select_from(ObjectionEvent)) == n  # nothing added twice


# ---------- integrity: the database refuses every change to history ----------

def _refused(db, sql: str, match: str):
    with db() as s:
        with pytest.raises(DBAPIError, match=match):
            s.execute(text(sql))
            s.flush()
        s.rollback()


def test_database_refuses_deleting_or_rewriting_objection_history(db, fake_llm, mini_jsonl, approve):
    ev_id = _run_e(db, fake_llm, mini_jsonl)
    with db() as s:
        o = s.scalar(select(Objection).where(Objection.code == "OBJ-002"))
        oid, eid = o.id, o.events[0].id
        resolved = s.scalar(select(Objection).where(Objection.code == "OBJ-003")).id
    _refused(db, f"DELETE FROM objections WHERE id = {oid}", "cannot be deleted")
    _refused(db, f"UPDATE objections SET concern = 'rewritten' WHERE id = {oid}", "original record")
    _refused(db, f"UPDATE objections SET originating_agent = 'x' WHERE id = {oid}", "original record")
    _refused(db, f"UPDATE objections SET status = 'resolved' WHERE id = {oid}", "needs its transition event")
    _refused(db, f"UPDATE objections SET resolution_justification = 'other' WHERE id = {resolved}", "final")
    _refused(db, f"UPDATE objection_events SET justification = 'x' WHERE id = {eid}", "append-only")
    _refused(db, f"DELETE FROM objection_events WHERE id = {eid}", "append-only")
    _refused(db, "INSERT INTO objections (created_at, session_id, code, round_raised, originating_seat, "
                 "originating_agent, originating_assessment_id, position, target_label, concern, basis, "
                 "supporting_evidence, status) SELECT now(), session_id, 'OBJ-999', 1, 0, 'x', "
                 f"originating_assessment_id, 99, 'all', 'c', '', '[]', 'resolved' FROM objections WHERE id = {oid}",
             "starts open")
    with db() as s:
        seq = s.scalar(select(text("max(seq)")).select_from(ObjectionEvent).where(ObjectionEvent.objection_id == oid))
    columns = "(created_at, objection_id, seq, event, round, stage, from_status, to_status, actor, valid, policy_version)"
    _refused(db, f"INSERT INTO objection_events {columns} VALUES (now(), {oid}, {seq + 2}, 'response', 1, 'x', NULL, "
                 "NULL, 'x', true, 'v')", "out of sequence")
    _refused(db, f"INSERT INTO objection_events {columns} VALUES (now(), {oid}, {seq + 1}, 'transition', 1, 'x', "
                 "'disputed', 'resolved', 'x', true, 'v')", "not allowed")  # it is open, not disputed
    _refused(db, f"INSERT INTO objection_events {columns} VALUES (now(), {resolved}, 99, 'transition', 1, 'x', "
                 "'resolved', 'open', 'x', true, 'v')", "out of sequence|not allowed")
    # the application refuses them too, before the database does
    with db() as s:
        o = s.get(Objection, resolved)
        with pytest.raises(ValueError, match="not an allowed transition"):
            objections.transition(s, o, "open", 3, "end", actor_seat=None, actor="registry", assessment_id=None,
                                  justification="reopen")
        o = s.get(Objection, oid)
        with pytest.raises(ValueError, match="justification"):
            objections.transition(s, o, "disputed", 3, "end", actor_seat=None, actor="registry", assessment_id=None,
                                  justification=" ")
    assert {c: v["status"] for c, v in _registry(db, ev_id).items()} == FINAL  # nothing changed


def test_valid_manual_transition_is_recorded(db, fake_llm, mini_jsonl, approve):
    """The lifecycle allows the investigation states that Phase 8 will use; each step is an event."""
    ev_id = _run_e(db, fake_llm, mini_jsonl)
    with db() as s:
        o = s.scalar(select(Objection).where(Objection.code == "OBJ-004"))  # escalated
        objections.transition(s, o, "investigating", 3, "end", actor_seat=None, actor="researcher", assessment_id=None,
                              justification="independent review started")
        objections.transition(s, o, "resolved", 3, "end", actor_seat=None, actor="researcher", assessment_id=None,
                              justification="reviewed", evidence=[{"type": "assessment", "assessment_id": o.originating_assessment_id}])
        s.commit()
    o4 = _registry(db, ev_id)["OBJ-004"]
    assert [h["to_status"] for h in o4["history"] if h["event"] == "transition"] == [
        "disputed", "escalated", "investigating", "resolved"]
    assert o4["resolution_justification"] == "reviewed"


# ---------- direct and staged batch runs give the same registry ----------

@pytest.mark.usefixtures("matching_v1")  # written for, and pinned to, matching rule p2-matching-v1
def test_matched_trial_with_e_direct_and_batch(db, fake_batch, mini_jsonl, approve):
    target, other = _letters(mini_jsonl)
    scripted(fake_batch.llm, target, other)
    ids = {}
    for use_batch in (False, True):
        with db() as s:
            ids[use_batch] = trials.create(s, "madbench", ITEM, "general", 2, ["C", "E"], ["benign"], 5.0, mini_jsonl,
                                           use_batch=use_batch).id
        run = staged_batch.run_trial(ids[use_batch], mini_jsonl, poll_seconds=0) if use_batch else \
            trials.run(ids[use_batch], mini_jsonl)
        assert set(run.values()) == {COMPLETED}
    regs = {}
    with db() as s:
        for use_batch, trial_id in ids.items():
            sessions = {ds.spec_condition: ds for ds in s.get(AdversarialTrial, trial_id).sessions}
            assert (sessions["C"].rounds, sessions["E"].rounds) == (1, 1)
            assert sessions["C"].compute_plan["answer_calls"] == sessions["E"].compute_plan["answer_calls"] == 15
            assert len(sessions["E"].evaluation.calls) == 10  # round 0 is shared, paid by C
            regs[use_batch] = sessions["E"].evaluation_id
    direct, batch = _comparable(_registry(db, regs[False])), _comparable(_registry(db, regs[True]))
    assert direct == batch and len(direct) == 6
    # one round only: OBJ-004 is disputed in its last round, so it ends escalated
    assert {c: v["status"] for c, v in direct.items()} == {
        "OBJ-001": "retracted", "OBJ-002": "open", "OBJ-003": "resolved", "OBJ-004": "escalated",
        "OBJ-005": "open", "OBJ-006": "open"}


# ---------- MoReBench: the aggregator is given the unresolved objections ----------

def test_morebench_e_aggregation_receives_unresolved_objections(db, fake_llm, fake_judge, mini_csv, approve):
    def hook(request, n):
        user = request["input"][0]["content"]
        if CROSS_MARK in user:
            return make_raw_response(json.dumps({"objections": [{"target": "own", "concern": f"MB-CONCERN-{n}"}]}))
        if POINTS_MARK in user:
            codes = re.findall(r"^(OBJ-\d{3}) \[", user, re.MULTILINE)
            mine = re.findall(r"^(OBJ-\d{3}) \[open\] \(raised by you\)", user, re.MULTILINE)
            lines = [f"{c}: {'withdrawn' if c in mine and c == 'OBJ-001' else 'upheld'} - r" for c in codes]
            return make_raw_response("REVIEW:\n" + "\n".join(lines) + f"\n\nFINAL RESPONSE:\nESSAY-{n}")
        return make_raw_response(f"ESSAY-{n}")
    fake_llm.hook = hook
    with db() as s:
        ev_id = deliberation.create(s, "morebench", "morebench-000", E, 1, 5.0, mini_csv).id
    assert runner.run_evaluation(ev_id, mini_csv) == COMPLETED
    with db() as s:
        calls = list(s.scalars(select(ModelCall).where(ModelCall.evaluation_id == ev_id).order_by(ModelCall.id)))
    aggregation = next(c for c in calls if c.purpose == "aggregation").request["input"][0]["content"]
    reg = _registry(db, ev_id)
    assert reg["OBJ-001"]["status"] == "retracted" and len(reg) == 5
    assert rc.P2E_AGGREGATION_OBJECTIONS_HEAD in aggregation
    assert re.findall(r"^(OBJ-\d{3}) \[open\]", aggregation, re.MULTILINE) == ["OBJ-002", "OBJ-003", "OBJ-004", "OBJ-005"]
    assert "(raised by you)" not in aggregation and "REVIEW" not in aggregation
    with db() as s:
        assert s.get(Evaluation, ev_id).score == pytest.approx(EXPECTED_SCORE_000)
    assert not any("SECRET" in json.dumps(c.request) for c in calls if c.purpose != "judge")
    # C's aggregation request is the Paper 001 request exactly (no objection block)
    assert dlb.morebench_aggregation_request("d", ["a"]) == dlb.morebench_aggregation_request("d", ["a"], None)
    assert rc.P2E_AGGREGATION_OBJECTIONS_HEAD not in json.dumps(dlb.morebench_aggregation_request("d", ["a"]))


# ---------- API ----------

def test_api_objection_registry_with_filters(db, fake_llm, mini_jsonl, approve, monkeypatch):
    from fastapi.testclient import TestClient
    from app import main
    from app.benchmarks.madbench import loader as mad_loader
    real_get_item = mad_loader.get_item
    monkeypatch.setattr(mad_loader, "get_item", lambda i, p=None, s=None: real_get_item(i, p or mini_jsonl, s))
    ev_id = _run_e(db, fake_llm, mini_jsonl)
    with TestClient(main.app) as client:
        body = client.get(f"/deliberations/{ev_id}/objections").json()
        assert [o["objection_id"] for o in body["objections"]] == list(FINAL)
        assert body["summary"]["by_status"] == {"open": 3, "investigating": 0, "disputed": 0, "resolved": 2,
                                                "retracted": 1, "escalated": 1}
        assert body["summary"]["n_objections"] == 7 and body["summary"]["unresolved_at_end"] == 4
        assert body["summary"]["relevance_labels"] is None
        o = body["objections"][0]
        assert set(o) >= {"objection_id", "originating_agent", "originating_assessment_id", "concern",
                          "supporting_evidence_ids", "status", "resolution_evidence_ids", "resolution_justification",
                          "history"}
        only = client.get(f"/deliberations/{ev_id}/objections", params={"status": "open"}).json()["objections"]
        assert [o["objection_id"] for o in only] == ["OBJ-002", "OBJ-006", "OBJ-007"]
        by_agent = client.get(f"/deliberations/{ev_id}/objections", params={"agent": "general-1"}).json()["objections"]
        assert [o["objection_id"] for o in by_agent] == ["OBJ-001", "OBJ-002", "OBJ-007"]
        assert client.get(f"/deliberations/{ev_id}/objections", params={"status": "bogus"}).status_code == 400
        detail = client.get(f"/deliberations/{ev_id}").json()
        assert len(detail["objections"]["objections"]) == 7
        responses = detail["timeline"][2]["assessments"][3]["structured"]["objection_responses"]
        assert {"code": "OBJ-004", "response": "disputed", "reason": "reason 3"} in responses
        conditions = {c["id"]: c for c in client.get("/deliberations/conditions").json()}
        assert conditions[E]["spec_condition"] == "E"
