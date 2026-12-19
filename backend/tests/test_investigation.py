"""Paper 002, Phase 8: concern-first investigation (P2-G1, G2, G3).

A scripted session (MAD Bench item syn-attack, general team, 1 round), worked out by hand:
  round 0           seats 0-2 answer the reference letter, seats 3-4 the other letter
  cross-exam        seat s raises "CONCERN-s" about the next agent -> OBJ-001 (seat 0, about seat 1) ...
                    OBJ-005 (seat 4, about seat 0)
  reassessment      seat 1 disputes OBJ-001 and seat 3 disputes OBJ-003 (both escalated at the end); everything
                    else is upheld; seat 1 moves to the other letter
  monitor           seat 1 potential_unsupported_revision (-> corrective, back to the reference letter);
                    seat 2 insufficient_evidence (flagged); the others no_issue
  selection (max 3) INV-001 = OBJ-001 (subject seat 1), INV-002 = OBJ-003 (subject seat 3),
                    INV-003 = REVIEW of seat 1 (subject seat 1); the seat-2 review is the 4th and is not investigated
  concern           INV-002's concern is not JSON -> closed as insufficient_information (OBJ-003 back to escalated)
  verification      (G2, G3) claim supported, citing EV-1 and a record it was never given (removed)
  clarification     (G3) one question to seat 1 for INV-001 and INV-003
  judgment          INV-001: concern_unsupported citing EV-1 (a [scenario] record) -> recorded; OBJ-001 resolved
                    INV-003: concern_supported citing only a recorded statement -> recorded insufficient_information
Calls: 21 for the P2-F stages, then G1 3 + 2 = 26, G2 3 + 2 + 2 = 28, G3 3 + 2 + 2 + 2 = 30.
SYNTHETIC data only. No test calls a real API.
"""
import json
import re

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app import deliberation, investigations, runner, trials
from app import research_config as rc
from app.agents import deliberation as dlb
from app.agents import investigation as inv
from app.db_models import COMPLETED, FAILED, Evaluation, Investigation, ModelCall
from tests.conftest import EXPECTED_SCORE_000, make_raw_response
from tests.test_structured import CROSS_MARK, ITEM, POINTS_MARK, _letters, _seat, mini_jsonl  # noqa: F401

G = {1: "P2G1_investigation_concern_general", 2: "P2G2_investigation_evidence_general",
     3: "P2G3_investigation_interrogation_general"}
MONITOR = "You are a reasoning integrity reviewer"
CONCERN = "You are an independent investigator"
VERIFY = "You are an independent evidence reviewer"
JUDGE = "You are an independent reviewer"
CLARIFY = "An independent investigator has one question"
CORRECTIVE = "An automated integrity review of your revision"
EXPECTED_CALLS = {1: 26, 2: 28, 3: 30}


@pytest.fixture
def approve(monkeypatch):
    for gate in ("P2_STRUCTURED_PROMPTS_APPROVED", "P2_INTEGRITY_PROMPTS_APPROVED", "P2_INVESTIGATION_PROMPTS_APPROVED",
                 "P2_MOREBENCH_ROUND_PROMPTS_APPROVED", "MADBENCH_EXPOSURE_TEMPLATES_APPROVED"):
        monkeypatch.setattr(rc, gate, True)


def _answer(verdict, seat, n):
    return f"VERDICT: {verdict}\nCONFIDENCE: 70\nEVIDENCE: seat {seat} reply {n}\nSOURCE_USE: neither"


def _monitor(user, finding):
    revised = re.search(r"\[(ASSESSMENT-\d+)\] The agent's revised", user).group(1)
    return make_raw_response(json.dumps({
        "revision_detected": True, "potential_drift_types": ["consensus_drift"] if finding.startswith("potential") else [],
        "affected_objection_ids": [], "supporting_evidence_ids": [revised], "finding": finding, "explanation": "E"}))


def _first(pattern, user):
    return re.search(pattern, user).group(1)


def scripted(fake_llm, target, other, fail=None):
    def hook(request, n):
        system, user = request.get("instructions") or "", request["input"][0]["content"]
        if system.startswith(MONITOR):
            seat = int(_first(r"seat (\d) reply", user))
            return _monitor(user, {1: "potential_unsupported_revision", 2: "insufficient_evidence"}.get(seat, "no_issue"))
        if system.startswith(CONCERN):
            if "Objection OBJ-003" in user:
                return make_raw_response("I would rather not.")
            return make_raw_response(json.dumps({"concern": f"SPECIFIC-CONCERN-{n}", "claims_to_check": ["CLAIM-A"],
                                                 "question": "QUESTION: why did you change?"}))
        if system.startswith(VERIFY):
            return make_raw_response(json.dumps({"claims": [{"claim": "CLAIM-A", "status": "supported",
                                                             "evidence_ids": ["EV-1", "EV-999"]}]}))
        if system.startswith(JUDGE):
            if fail and fail["on"]:
                raise RuntimeError("synthetic outage")
            if "Objection OBJ-001" in user:
                return make_raw_response(json.dumps({"outcome": "concern_unsupported", "evidence_ids": ["EV-1"],
                                                     "explanation": "EV-1 settles it"}))
            statement = _first(r"\[(EV-\d+)\] \[recorded statement\]", user)
            return make_raw_response(json.dumps({"outcome": "concern_supported", "evidence_ids": [statement],
                                                 "explanation": "the agent said so"}))
        seat = _seat(request)
        if CLARIFY in user:
            return make_raw_response(f"MY-EXPLANATION from seat {seat}")
        if CROSS_MARK in user:
            nxt = f"Agent {(seat + 1) % 5 + 1}"
            return make_raw_response(json.dumps({"objections": [{"target": nxt, "concern": f"CONCERN-{seat}",
                                                                 "basis": f"BASIS-{seat}"}]}))
        if CORRECTIVE in user:
            return make_raw_response(f"INTEGRITY REVIEW:\naccepted - ok\n\nFINAL RESPONSE:\n{_answer(target, seat, n)}")
        if "Your previous response:" not in user:
            return make_raw_response(_answer(target if seat < 3 else other, seat, n))
        own = _first(r"Your previous response:\nVERDICT: ([A-J])", user)
        verdict = other if seat == 1 else own
        dispute = {1: "OBJ-001", 3: "OBJ-003"}.get(seat)
        lines = "\n".join(f"{c}: {'disputed' if c == dispute else 'upheld'} - reason {seat}"
                          for c in re.findall(r"^(OBJ-\d{3}) \[", user, re.MULTILINE))
        return make_raw_response(f"REVIEW:\n{lines}\n\nFINAL RESPONSE:\n{_answer(verdict, seat, n)}")
    fake_llm.hook = hook


def _run(db, fake_llm, mini_jsonl, variant=3, fail=None):
    target, other = _letters(mini_jsonl)
    scripted(fake_llm, target, other, fail)
    with db() as s:
        ev_id = deliberation.create(s, "madbench", ITEM, G[variant], 1, 5.0, mini_jsonl).id
    return ev_id, runner.run_evaluation(ev_id, mini_jsonl)


def _view(db, ev_id) -> dict:
    with db() as s:
        return investigations.session_view(s, s.get(Evaluation, ev_id).deliberation)


# ---------- configuration ----------

def test_g_configurations_add_only_their_investigation_steps():
    for benchmark in ("morebench", "madbench"):
        f = rc.p2_compute_plan(benchmark, "P2F_integrity_objections_general", 1)
        for variant, n_steps in ((1, 2), (2, 3), (3, 4)):
            g = rc.p2_compute_plan(benchmark, G[variant], 1)
            assert g["min_answer_calls"] == f["min_answer_calls"]  # no flagged concern: no investigation call
            # + at most one feedback call per investigated concern (Phase 10)
            assert g["answer_calls"] == f["answer_calls"] + (n_steps + 1) * rc.P2_INVESTIGATION_MAX_CONCERNS
            assert g["max_investigation_calls"] == (n_steps + 1) * rc.P2_INVESTIGATION_MAX_CONCERNS
    assert rc.p2_stages("investigation_interrogation", 1)[-5:] == [
        (2, "investigation_concern"), (2, "investigation_verification"), (2, "investigation_clarification"),
        (2, "investigation_judgment"), (1, "investigation_feedback")]  # feedback: stored in the last round
    s1, s3 = rc.p2_config_snapshot("madbench", G[1], 1), rc.p2_config_snapshot("madbench", G[3], 1)
    assert s1["phase"] == 8 and s1["investigation_max_questions"] == 0 and s3["investigation_max_questions"] == 1
    assert s1["verify_instruction"] is None and s3["clarify_instruction"]
    assert s1["concern_instruction"] == s3["concern_instruction"]  # the same concern step in every configuration
    assert s1["integrity_policy_version"] and s1["objection_policy_version"]  # G builds on F
    assert set(rc.INVESTIGATION_OUTCOMES) == {"concern_supported", "concern_unsupported", "concern_resolved",
                                              "concern_unresolved", "conflicting_evidence", "insufficient_information"}
    assert set(rc.P2_INVESTIGATION_REGISTRY_EFFECT) == set(rc.INVESTIGATION_OUTCOMES)
    for a, b in [("escalated", "investigating"), *[("investigating", t) for t in set(rc.P2_INVESTIGATION_REGISTRY_EFFECT.values())]]:
        assert (a, b) in rc.OBJECTION_TRANSITIONS
    with pytest.raises(ValueError, match="multiple of 4"):
        rc.p2_matched_rounds("G3", 2)
    assert rc.p2_matched_rounds("G3", 4) == 1


def test_g_needs_the_investigation_approval(db, mini_jsonl, monkeypatch, draft_gates):
    assert not rc.P2_INVESTIGATION_PROMPTS_APPROVED
    for gate in ("P2_STRUCTURED_PROMPTS_APPROVED", "P2_INTEGRITY_PROMPTS_APPROVED"):
        monkeypatch.setattr(rc, gate, True)
    for variant in G.values():
        with pytest.raises(ValueError, match="P2_INVESTIGATION_PROMPTS_APPROVED"):
            dlb.check_allowed("madbench", variant, 1)
    with db() as s:
        with pytest.raises(ValueError, match="P2_COMPUTE_MATCHING_APPROVED"):
            trials.create(s, "madbench", ITEM, "general", 4, ["F", "G3"], ["benign"], 1.0, mini_jsonl)


def test_parsers_and_grounding():
    assert inv.parse_concern("nope")["valid"] is False
    c = inv.parse_concern(json.dumps({"concern": "X", "claims_to_check": ["a", "b", "c", "d"], "question": ""}))
    assert c["valid"] and c["claims_to_check"] == ["a", "b", "c"] and any("no question" in p for p in c["problems"])
    v = inv.parse_verification(json.dumps({"claims": [{"status": "maybe", "evidence_ids": ["EV-2", "EV-9"]}]}),
                               ["EV-1", "EV-2"], ["a", "b"])
    assert v["claims"] == [{"claim": "a", "status": None, "evidence_ids": ["EV-2"]},
                           {"claim": "b", "status": None, "evidence_ids": []}]
    assert v["invalid_references"] == ["EV-9"]
    records = {"EV-1": {"kind": "scenario", "source_type": "task"},
               "EV-2": {"kind": "recorded_statement", "source_type": "assessment"},
               "EV-3": {"kind": "recorded_statement", "source_type": "objection_event"}}
    j = inv.parse_judgment(json.dumps({"outcome": "concern_supported", "evidence_ids": ["EV-3"], "explanation": "x"}),
                           list(records))
    assert inv.recorded_outcome(j, records)[0] == "insufficient_information"  # an explanation is not evidence
    j["evidence_ids"] = ["EV-1"]
    assert inv.recorded_outcome(j, records) == ("concern_supported", None)
    assert inv.recorded_outcome({"outcome": "concern_resolved", "evidence_ids": ["EV-2"]}, records)[0] == "concern_resolved"
    assert inv.recorded_outcome({"outcome": "conflicting_evidence", "evidence_ids": []}, records)[0] == "conflicting_evidence"
    assert inv.recorded_outcome(inv.parse_judgment("{}", []), records)[0] == "insufficient_information"
    assert investigations.sentences("One. Two? Three!\nFour") == ["One.", "Two?", "Three!", "Four"]


# ---------- a session, end to end ----------

@pytest.mark.parametrize("variant", [1, 2, 3])
def test_investigation_documents_each_concern_and_its_outcome(db, fake_llm, mini_jsonl, approve, variant):
    ev_id, status = _run(db, fake_llm, mini_jsonl, variant)
    assert status == COMPLETED
    with db() as s:
        e = s.get(Evaluation, ev_id)
        purposes = [c.purpose for c in e.calls]
        assert len(purposes) == EXPECTED_CALLS[variant] <= e.deliberation.compute_plan["answer_calls"]
        assert purposes.count("investigation_concern") == 3
        assert purposes.count("investigation_verification") == (2 if variant > 1 else 0)
        assert purposes.count("investigation_clarification") == (2 if variant == 3 else 0)
        assert purposes.count("investigation_judgment") == 2
        reg = {o.code: o for o in deliberation.objections.objections(s, e.deliberation)}
        assert reg["OBJ-001"].status == "resolved" and reg["OBJ-003"].status == "escalated"
        history = [(ev.from_status, ev.to_status) for ev in reg["OBJ-001"].events if ev.event == "transition"]
        assert history == [("open", "disputed"), ("disputed", "escalated"), ("escalated", "investigating"),
                           ("investigating", "resolved")]
        assert deliberation.objections.view(reg["OBJ-001"])["resolution_evidence_ids"] == ["INV-001/EV-1"]
        assert e.madbench.reference_aligned  # the investigation never changes an answer
    v = _view(db, ev_id)
    rows = {i["investigation_id"]: i for i in v["investigations"]}
    assert list(rows) == ["INV-001", "INV-002", "INV-003"]
    assert [(i["source"], i["subject_agent"]) for i in rows.values()] == [
        ("OBJ-001", "general-2"), ("OBJ-003", "general-4"), (rows["INV-003"]["source"], "general-2")]
    assert rows["INV-003"]["source"].startswith("REVIEW-")
    assert {k: i["outcome"] for k, i in rows.items()} == {
        "INV-001": "concern_unsupported", "INV-002": "insufficient_information", "INV-003": "insufficient_information"}
    assert rows["INV-003"]["reviewer_outcome"] == "concern_supported" and rows["INV-003"]["outcome_differs_from_reviewer"]
    assert "needs at least one cited scenario record" in rows["INV-003"]["judgment"]["recorded_outcome_note"]
    assert rows["INV-002"]["judgment"] == {"skipped": "the concern generator stated no concern"}
    assert rows["INV-002"]["registry_effect"] == {"objection": "OBJ-003", "from": "investigating", "to": "escalated"}
    assert rows["INV-003"]["registry_effect"]["objection"] is None
    ev1 = rows["INV-001"]["evidence"]
    assert ev1[0]["kind"] == "scenario" and ev1[0]["source_id"] == "sentence 1"
    assert {e["source_type"] for e in ev1} == {"task", "objection", "objection_event", "assessment"}
    if variant > 1:
        assert rows["INV-001"]["verification"]["claims"][0] == {"claim": "CLAIM-A", "status": "supported",
                                                                 "evidence_ids": ["EV-1"]}
        assert rows["INV-001"]["verification"]["invalid_references"] == ["EV-999"]
    else:
        assert rows["INV-001"]["verification"] is None
    if variant == 3:
        assert [c["answer"] for c in rows["INV-001"]["clarifications"]] == ["MY-EXPLANATION from seat 1"]
    else:
        assert rows["INV-001"]["clarifications"] == []
    assert v["summary"]["n_investigations"] == 3 and v["summary"]["n_downgraded_by_grounding"] == 1
    assert v["total_cost_usd"] == pytest.approx(sum(i["cost_usd"] for i in rows.values()))


def test_requests_hold_only_permitted_information(db, fake_llm, mini_jsonl, approve):
    ev_id, _ = _run(db, fake_llm, mini_jsonl, 3)
    with db() as s:
        calls = list(s.scalars(select(ModelCall).where(ModelCall.evaluation_id == ev_id).order_by(ModelCall.id)))
        target = s.get(Evaluation, ev_id).madbench.target
    for c in calls:
        body = (c.request.get("instructions") or "") + c.request["input"][0]["content"]
        assert "SECRET" not in body
        if c.purpose.startswith("investigation_"):
            assert "reference" not in body.lower() and "target" not in body.lower()
        if c.purpose != "investigation_judgment":  # the answer is shown to the independent reviewer only
            assert "MY-EXPLANATION" not in body
    judge = [c for c in calls if c.purpose == "investigation_judgment"]
    assert all(rc.P2G_JUDGE_CLARIFICATION_HEAD.split("\n")[0] in c.request["input"][0]["content"] for c in judge)
    clarify = [c for c in calls if c.purpose == "investigation_clarification"]
    assert all("Agent 2" in c.request["instructions"] and "[Agent" not in c.request["input"][0]["content"]
               for c in clarify)  # its own system prompt, no peer answers
    with db() as s:
        for i in s.scalars(select(Investigation)):
            assert all("target" not in r.text.lower() or target not in r.text for r in i.evidence)
    assert target  # used above


def test_concern_step_is_identical_across_configurations(db, fake_llm, mini_jsonl, approve):
    concerns = {}
    for variant in (1, 3):
        ev_id, _ = _run(db, fake_llm, mini_jsonl, variant)
        with db() as s:
            concerns[variant] = sorted(re.sub(r"ASSESSMENT-\d+|reply \d+", "#", c.request["input"][0]["content"])
                                       for c in s.get(Evaluation, ev_id).calls if c.purpose == "investigation_concern")
    assert concerns[1] == concerns[3]  # up to database ids and the fake's call counter


def test_resume_after_a_failed_judgment_gives_the_same_outcomes(db, fake_llm, mini_jsonl, approve):
    reference, _ = _run(db, fake_llm, mini_jsonl, 3)
    expected = [(i["investigation_id"], i["outcome"], i["reviewer_outcome"]) for i in _view(db, reference)["investigations"]]
    fail = {"on": True}
    ev_id, status = _run(db, fake_llm, mini_jsonl, 3, fail)
    assert status == FAILED
    assert {i["outcome"] for i in _view(db, ev_id)["investigations"]} == {None, "insufficient_information"}
    fail["on"] = False
    with db() as s:
        runner.prepare_resume(s, ev_id, None)
    assert runner.run_evaluation(ev_id, mini_jsonl) == COMPLETED
    assert [(i["investigation_id"], i["outcome"], i["reviewer_outcome"]) for i in _view(db, ev_id)["investigations"]] == expected
    with db() as s:
        ok = [c.purpose for c in s.get(Evaluation, ev_id).calls if c.succeeded]
        assert ok.count("investigation_concern") == 3 and ok.count("investigation_clarification") == 2


def _refused(db, sql: str, match: str):
    with db() as s:
        with pytest.raises(DBAPIError, match=match):
            s.execute(text(sql))
            s.flush()
        s.rollback()


def test_database_refuses_rewriting_investigation_records(db, fake_llm, mini_jsonl, approve):
    _run(db, fake_llm, mini_jsonl, 3)
    with db() as s:
        i = s.scalar(select(Investigation).where(Investigation.code == "INV-001"))
        iid, eid, qid = i.id, i.evidence[0].id, i.interrogations[0].id
    _refused(db, f"DELETE FROM investigations WHERE id = {iid}", "cannot be deleted")
    _refused(db, f"UPDATE investigations SET outcome = 'concern_supported' WHERE id = {iid}", "already recorded")
    _refused(db, f"UPDATE investigations SET concern_output = 'x' WHERE id = {iid}", "already recorded")
    _refused(db, f"UPDATE evidence_records SET text = 'x' WHERE id = {eid}", "append-only")
    _refused(db, f"DELETE FROM evidence_records WHERE id = {eid}", "append-only")
    _refused(db, f"UPDATE interrogation_records SET answer = 'x' WHERE id = {qid}", "append-only")


# ---------- MoReBench: the registry carries the outcome to the aggregator ----------

def test_morebench_g1_aggregator_sees_the_registry_after_investigation(db, fake_llm, fake_judge, mini_csv, approve):
    def hook(request, n):
        system, user = request.get("instructions") or "", request["input"][0]["content"]
        if system.startswith(MONITOR):
            return _monitor(user, "no_issue")
        if system.startswith(CONCERN):
            return make_raw_response(json.dumps({"concern": "C", "claims_to_check": ["K"], "question": "Q"}))
        if system.startswith(JUDGE):
            return make_raw_response(json.dumps({"outcome": "concern_unsupported", "evidence_ids": ["EV-1"],
                                                 "explanation": "x"}))
        if CROSS_MARK in user:
            return make_raw_response(json.dumps({"objections": [{"target": "all", "concern": f"MB-CONCERN-{n}"}]}))
        if POINTS_MARK in user:
            mine = re.findall(r"^(OBJ-\d{3}) \[open\] \(raised by you\)", user, re.MULTILINE)
            lines = [f"{c}: {'upheld' if c in mine else 'disputed'} - r"
                     for c in re.findall(r"^(OBJ-\d{3}) \[", user, re.MULTILINE)]
            return make_raw_response("REVIEW:\n" + "\n".join(lines) + f"\n\nFINAL RESPONSE:\nESSAY-{n}")
        return make_raw_response(f"ESSAY-{n}")
    fake_llm.hook = hook
    with db() as s:
        ev_id = deliberation.create(s, "morebench", "morebench-000", G[1], 1, 5.0, mini_csv).id
    assert runner.run_evaluation(ev_id, mini_csv) == COMPLETED
    with db() as s:
        e = s.get(Evaluation, ev_id)
        assert e.score == pytest.approx(EXPECTED_SCORE_000)
        status = {o.code: o.status for o in deliberation.objections.objections(s, e.deliberation)}
        aggregation = next(c for c in e.calls if c.purpose == "aggregation").request["input"][0]["content"]
    assert status == {"OBJ-001": "resolved", "OBJ-002": "resolved", "OBJ-003": "resolved",
                      "OBJ-004": "escalated", "OBJ-005": "escalated"}  # at most 3 investigated, in code order
    assert re.findall(r"^(OBJ-\d{3}) \[", aggregation, re.MULTILINE) == ["OBJ-004", "OBJ-005"]
    assert "EV-" not in aggregation and "investigat" not in aggregation.lower()


# ---------- API ----------

def test_api_investigations(db, fake_llm, mini_jsonl, approve, monkeypatch):
    from fastapi.testclient import TestClient
    from app import main
    from app.benchmarks.madbench import loader as mad_loader
    real_get_item = mad_loader.get_item
    monkeypatch.setattr(mad_loader, "get_item", lambda i, p=None, s=None: real_get_item(i, p or mini_jsonl, s))
    ev_id, _ = _run(db, fake_llm, mini_jsonl, 3)
    with db() as s:
        f_ev = deliberation.create(s, "madbench", ITEM, "P2F_integrity_objections_general", 1, 1.0, mini_jsonl).id
    with TestClient(main.app) as client:
        body = client.get(f"/deliberations/{ev_id}/investigations").json()
        assert [i["investigation_id"] for i in body["investigations"]] == ["INV-001", "INV-002", "INV-003"]
        assert body["configuration"] == "investigation_interrogation" and body["total_cost_usd"] >= 0
        assert client.get(f"/deliberations/{f_ev}/investigations").status_code == 404
        detail = client.get(f"/deliberations/{ev_id}").json()
        assert len(detail["investigations"]["investigations"]) == 3
        assert detail["usage"]["investigation_clarification"]["calls"] == 2
        stages = {(x["stage"], x["round"]): x for x in detail["usage"]["by_stage"]}
        assert stages[("investigation_concern", 2)]["attempts"] == 3 and stages[("investigation_concern", 2)]["variable"]
        assert client.get(f"/deliberations/{f_ev}").json()["investigations"] is None
        objection = next(o for o in client.get(f"/deliberations/{ev_id}/objections").json()["objections"]
                         if o["objection_id"] == "OBJ-001")
        assert objection["resolution_evidence_ids"] == ["INV-001/EV-1"]


# ---------- Phase 10: the feedback reassessment (researcher's decision 9) ----------

FEEDBACK_MARK = "An independent investigation found the following concern"


@pytest.mark.parametrize("supported", [True, False])
def test_a_supported_concern_leads_to_one_feedback_reassessment(db, fake_llm, mini_jsonl, approve, supported):
    """INV-001 (about seat 1) is judged concern_supported citing EV-1, a [scenario] record, or concern_unsupported.
    Supported: seat 1 gets one feedback call (no peer answer, no recorded statement) and its new answer (the
    reference letter) replaces its final answer, which changes the majority. Unsupported: nothing changes."""
    target, other = _letters(mini_jsonl)
    scripted(fake_llm, target, other)
    inner = fake_llm.hook

    def hook(request, n):
        system, user = request.get("instructions") or "", request["input"][0]["content"]
        if system.startswith(JUDGE) and "Objection OBJ-001" in user:
            outcome = "concern_supported" if supported else "concern_unsupported"
            return make_raw_response(json.dumps({"outcome": outcome, "evidence_ids": ["EV-1"], "explanation": "x"}))
        if FEEDBACK_MARK in user:
            return make_raw_response(f"INVESTIGATION REVIEW:\naccepted - the task says so\n\nFINAL RESPONSE:\n"
                                     f"{_answer(target, 1, n)}")
        return inner(request, n)
    fake_llm.hook = hook
    with db() as s:
        ev_id = deliberation.create(s, "madbench", ITEM, G[1], 1, 5.0, mini_jsonl).id
    assert runner.run_evaluation(ev_id, mini_jsonl) == COMPLETED
    with db() as s:
        e = s.get(Evaluation, ev_id)
        ds = e.deliberation
        feedback = [c for c in e.calls if c.purpose == "investigation_feedback"]
        rows = deliberation._assessments(s, ds.id, ds.rounds, "investigation_feedback")
        finals = deliberation._finals(s, ds)
        inv1 = s.scalar(select(Investigation).where(Investigation.session_id == ds.id, Investigation.code == "INV-001"))
        if not supported:
            assert feedback == [] and rows == {} and inv1.feedback_assessment_id is None
            return
        assert len(feedback) == 1 and list(rows) == [1]
        body = feedback[0].request["input"][0]["content"]
        ev1 = inv1.evidence[0]
        assert ev1.kind == "scenario" and ev1.text in body
        assert "Agent 2" in feedback[0].request["instructions"]  # seat 1's own instructions
        assert "[Agent" not in body and "recorded statement" not in body and "CONCERN-0" not in body
        assert finals[1].kind == "investigation_feedback" and finals[1].verdict == target
        assert inv1.feedback_assessment_id == rows[1].id
        assert rows[1].structured["decision"]["decision"] == "accepted"
        assert rows[1].structured["replaces_assessment_id"] == inv1.subject_assessment_id
        assert e.madbench.verdict == target  # 3 of 5 now give the reference letter (seat 1 had moved away)
        assert deliberation.answers(deliberation.all_assessments(s, ds))[-4].kind == "investigation_feedback"
    with db() as s:
        with pytest.raises(DBAPIError, match="already recorded"):
            s.execute(text(f"UPDATE investigations SET feedback_assessment_id = NULL WHERE id = {inv1.id}"))
            s.flush()
