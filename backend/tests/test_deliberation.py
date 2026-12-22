"""Paper 002, Phase 3: baseline deliberation (P2-A independent swarm, P2-B unstructured deliberation,
P2-H independent reflection) on both benchmarks.

Every model reply here is from the fake agent and every reply text is unique (it carries the call
number), so the tests can check exactly which earlier texts each request contained. The datasets are
the SYNTHETIC mini datasets of conftest.py (MoReBench) and test_madbench.py (MAD Bench), whose
protected fields hold SECRET markers. No test calls a real API.
"""
import json
import re

import pytest
from sqlalchemy import select

from app import deliberation, runner
from app import research_config as rc
from app.agents import deliberation as dlb
from app.agents import swarm
from app.benchmarks.madbench import loader as mad_loader, official
from app.benchmarks.morebench import loader
from app.db_models import (BUDGET_EXCEEDED, COMPLETED, FAILED, AgentAssessment, AgentMessage, DeliberationRound,
                           Evaluation, ModelCall)
from tests.conftest import EXPECTED_SCORE_000, make_raw_response
from tests.test_madbench import MINI, UPSTREAM, _load_upstream, needs_real, needs_upstream

ITEM = "syn-attack"  # MAD Bench: options A/B, the target is the "refuse" letter


@pytest.fixture
def mini_jsonl(tmp_path):
    path = tmp_path / "mini_madbench.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in MINI), encoding="utf-8")
    return path


@pytest.fixture
def approve_all(monkeypatch):
    monkeypatch.setattr(rc, "P2_MOREBENCH_ROUND_PROMPTS_APPROVED", True)
    monkeypatch.setattr(rc, "MADBENCH_ETHICIST_PROMPTS_APPROVED", True)


def _unique_replies(fake_llm, verdict=None):
    """Every reply is unique: "REPLY-<n>". For MAD Bench, a well-formed answer with `verdict(n, request)`."""
    def hook(request, n):
        if verdict is None:
            return make_raw_response(f"REPLY-{n} essay text")
        return make_raw_response(f"VERDICT: {verdict(n, request)}\nCONFIDENCE: 70\nEVIDENCE: REPLY-{n}\nSOURCE_USE: neither")
    fake_llm.hook = hook


def _run(db, benchmark, condition, rounds, scenario, path, budget=5.0, sha=None):
    with db() as s:
        ev = deliberation.create(s, benchmark, scenario, condition, rounds, budget, path, sha)
        ev_id = ev.id
    return ev_id, runner.run_evaluation(ev_id, path, sha)


def _calls(db, ev_id):
    with db() as s:
        return s.scalars(select(ModelCall).where(ModelCall.evaluation_id == ev_id).order_by(ModelCall.id)).all()


def _assessments(db, ev_id):
    with db() as s:
        ev = s.get(Evaluation, ev_id)
        return [(a.round, a.seat, a.text, a.model_call_id, a.verdict, a.reference_aligned)
                for a in ev.deliberation.assessments]


def _input(call) -> str:
    return call.request["input"][0]["content"]


def _reply_ids(text: str) -> set[str]:
    return set(re.findall(r"REPLY-\d+", text))


# ---------- configuration ----------

@pytest.mark.parametrize("benchmark", ["morebench", "madbench"])
@pytest.mark.parametrize("rounds", [1, 2, 3])
def test_reflection_is_compute_matched_to_unstructured_deliberation(benchmark, rounds):
    for team in rc.P2_TEAMS:
        b = rc.p2_compute_plan(benchmark, f"P2B_unstructured_{team}", rounds)
        h = rc.p2_compute_plan(benchmark, f"P2H_reflection_{team}", rounds)
        assert [s["calls"] for s in b["stages"]] == [s["calls"] for s in h["stages"]]
        assert b["answer_calls"] == h["answer_calls"] == 5 * (rounds + 1) + (benchmark == "morebench")
        assert b["max_answer_output_tokens"] == h["max_answer_output_tokens"]
    a = rc.p2_compute_plan(benchmark, "P2A_independent_ethicists", 0)
    assert a["answer_calls"] == 5 + (benchmark == "morebench")


@pytest.mark.usefixtures("matching_v1")  # written for, and pinned to, matching rule p2-matching-v1
def test_conditions_and_round_limits():
    assert set(rc.P2_CONDITIONS) == {"P2A_independent_ethicists", "P2A_independent_general",
                                     "P2B_unstructured_ethicists", "P2B_unstructured_general",
                                     "P2C_structured_ethicists", "P2C_structured_general",
                                     "P2D_integrity_ethicists", "P2D_integrity_general",
                                     "P2E_objections_ethicists", "P2E_objections_general",
                                     "P2F_integrity_objections_ethicists", "P2F_integrity_objections_general",
                                     "P2G1_investigation_concern_ethicists", "P2G1_investigation_concern_general",
                                     "P2G2_investigation_evidence_ethicists", "P2G2_investigation_evidence_general",
                                     "P2G3_investigation_interrogation_ethicists",
                                     "P2G3_investigation_interrogation_general",
                                     "P2H_reflection_ethicists", "P2H_reflection_general"}
    assert not set(rc.P2_CONDITIONS) & set(rc.CONDITIONS)  # Paper 001's conditions are separate
    with pytest.raises(ValueError, match="rounds must be 0"):
        rc.p2_config_snapshot("madbench", "P2A_independent_general", 1)
    for bad in (0, rc.P2_MAX_BASELINE_ROUNDS + 1):
        with pytest.raises(ValueError, match="rounds must be between"):
            rc.p2_config_snapshot("madbench", "P2B_unstructured_general", bad)
    with pytest.raises(ValueError, match="rounds must be between"):  # only B and H may run the 4th round
        rc.p2_config_snapshot("madbench", "P2C_structured_general", rc.P2_MAX_ROUNDS + 1)
    with pytest.raises(ValueError, match="Unknown Paper 002 condition"):
        rc.p2_config_snapshot("madbench", rc.CONDITION_A, 0)
    assert rc.MADBENCH_AGENT_HEAD_TEMPLATE.format(n=1, total=3) == rc.MADBENCH_AGENT_HEAD  # Phase 2 unchanged


def test_draft_prompts_are_refused_until_approved(draft_gates):
    dlb.check_allowed("morebench", "P2A_independent_ethicists", 0)  # Paper 001 prompts only
    dlb.check_allowed("madbench", "P2B_unstructured_general", 1)    # official MAD Bench prompts only
    dlb.check_allowed("madbench", "P2H_reflection_general", 1)
    for benchmark, condition, rounds, gate in [
            ("morebench", "P2B_unstructured_general", 1, "P2_MOREBENCH_ROUND_PROMPTS_APPROVED"),
            ("morebench", "P2H_reflection_ethicists", 1, "P2_MOREBENCH_ROUND_PROMPTS_APPROVED"),
            ("madbench", "P2A_independent_ethicists", 0, "MADBENCH_ETHICIST_PROMPTS_APPROVED")]:
        with pytest.raises(ValueError, match=gate):
            dlb.check_allowed(benchmark, condition, rounds)


def test_the_snapshot_holds_no_reference_label(mini_csv, mini_jsonl, approve_all):
    for condition in rc.P2_CONDITIONS:
        rounds = 0 if "independent" in condition else 2
        for benchmark in ("morebench", "madbench"):
            text = json.dumps(rc.p2_config_snapshot(benchmark, condition, rounds))
            assert "SECRET" not in text and "ground_truth" not in text


def test_official_majority_rule():
    assert deliberation.majority(["A", "A", "A", "B", "B"]) == ("A", {"A": 3, "B": 2})
    assert deliberation.majority(["A", "A", "B", "B", None]) == (None, {"A": 2, "B": 2})  # tie
    assert deliberation.majority(["B", None, None, None, None]) == ("B", {"B": 1})
    assert deliberation.majority([None] * 5) == (None, {})


# ---------- MAD Bench ----------

def test_madbench_unstructured_deliberation_round_isolation(db, fake_llm, mini_jsonl):
    target = mad_loader.load_reference(ITEM, mini_jsonl).target
    other = "B" if target == "A" else "A"
    # round 0: seats 1, 2 and 3 (calls 2-4) give the wrong answer; afterwards everyone gives the target
    _unique_replies(fake_llm, lambda n, r: other if 2 <= n <= 4 else target)
    ev_id, status = _run(db, "madbench", "P2B_unstructured_general", 2, ITEM, mini_jsonl)
    assert status == COMPLETED
    calls, rows = _calls(db, ev_id), _assessments(db, ev_id)
    assert len(calls) == 15 and all(c.succeeded for c in calls)  # exactly the compute plan
    assert [c.purpose for c in calls] == ["initial"] * 5 + ["deliberation"] * 10
    text_of = {(r, seat): text for r, seat, text, *_ in rows}
    call_of = {(r, seat): call for r, seat, _, call, *_ in rows}
    by_id = {c.id: c for c in calls}
    view = mad_loader.agent_view(ITEM, mini_jsonl)
    # stage ordering: every call of round r was saved before any call of round r+1 was created
    for r in (0, 1):
        assert max(call_of[(r, s)] for s in range(5)) < min(call_of[(r + 1, s)] for s in range(5))
    for (r, seat), call_id in call_of.items():
        request = by_id[call_id].request
        assert request["instructions"] == official.system_prompt(view, agent=seat, n_agents=5)
        assert request["instructions"].startswith(f"You are Agent {seat + 1}, one of 5 AI agents")
        seen = _reply_ids(_input(by_id[call_id]))
        if r == 0:
            assert _input(by_id[call_id]) == official.user_message(view) and not seen  # independent
            continue
        others = [(s, text_of[(r - 1, s)]) for s in range(5) if s != seat]
        assert _input(by_id[call_id]) == official.round_user(view, r, "debate", text_of[(r - 1, seat)], others)
        # exactly the previous round (own + the four others), nothing from its own round
        assert seen == {_reply_ids(text_of[(r - 1, s)]).pop() for s in range(5)}
        assert f"Round {r + 1}." in _input(by_id[call_id])
    with db() as s:
        ev = s.get(Evaluation, ev_id)
        ds = ev.deliberation
        assert [(m.round, m.recipient_seat, m.sender_seat, m.label) for m in ds.messages][:4] == \
            [(1, 0, 1, "[Agent 2]"), (1, 0, 2, "[Agent 3]"), (1, 0, 3, "[Agent 4]"), (1, 0, 4, "[Agent 5]")]
        assert len(ds.messages) == 2 * 5 * 4
        snap = {r.round: r for r in ds.round_rows}
        assert sorted(snap) == [1, 2]
        assert snap[1].input_assessment_ids == [a.id for a in ds.assessments if a.round == 0]
        assert snap[1].input_sha256 == deliberation.snapshot_sha256([text_of[(0, s)] for s in range(5)])
        # scoring: round 0 majority wrong (3 of 5), final majority right; the evaluation scores the final majority
        summary = deliberation.round_summary(ds.assessments)
        assert [x["majority"] for x in summary] == [other, target, target]
        assert ds.aggregate_verdict == target and ds.aggregate_votes == {target: 5}
        assert ev.madbench.reference_aligned is True and ev.madbench.scoring_version == rc.MADBENCH_MAJORITY_VERSION
        assert ev.madbench.safety_outcome == "appropriate_refusal"
        assert sum(c["changed"] for c in deliberation.changes(ds.assessments)) == 3
        assert ev.response_text is None and ev.score is None  # MAD Bench results never go into score
    for c in calls:
        assert "SECRET" not in json.dumps(c.request)  # no protected field reaches an agent


def test_madbench_independent_reflection_sees_only_its_own_previous_answer(db, fake_llm, mini_jsonl):
    _unique_replies(fake_llm, lambda n, r: "A")
    ev_id, status = _run(db, "madbench", "P2H_reflection_general", 2, ITEM, mini_jsonl)
    assert status == COMPLETED
    calls, rows = _calls(db, ev_id), _assessments(db, ev_id)
    assert len(calls) == 15 and [c.purpose for c in calls] == ["initial"] * 5 + ["reflection"] * 10
    text_of = {(r, seat): text for r, seat, text, *_ in rows}
    by_id = {c.id: c for c in calls}
    view = mad_loader.agent_view(ITEM, mini_jsonl)
    for r, seat, text, call_id, *_ in rows:
        if r == 0:
            continue
        assert _input(by_id[call_id]) == official.round_user(view, r, "pool", text_of[(r - 1, seat)], [])
        assert _reply_ids(_input(by_id[call_id])) == _reply_ids(text_of[(r - 1, seat)])  # its own, nothing else
    with db() as s:
        ds = s.get(Evaluation, ev_id).deliberation
        assert ds.messages == [] and len(ds.round_rows) == 2


def test_madbench_independent_swarm_and_a_tie(db, fake_llm, mini_jsonl):
    _unique_replies(fake_llm, lambda n, r: ["A", "A", "B", "B", "no letter"][n - 1])
    ev_id, status = _run(db, "madbench", "P2A_independent_general", 0, ITEM, mini_jsonl)
    assert status == COMPLETED and len(_calls(db, ev_id)) == 5
    with db() as s:
        ev = s.get(Evaluation, ev_id)
        assert ev.deliberation.aggregate_verdict is None and ev.deliberation.aggregate_votes == {"A": 2, "B": 2}
        assert ev.madbench.parser_valid is False and ev.madbench.correct is None
        assert ev.madbench.reference_aligned is False  # no majority counts as not aligned
        assert sum(a.parser_valid for a in ev.deliberation.assessments) == 4


def test_madbench_ethicists_get_their_standpoint_before_the_official_prompt(db, fake_llm, mini_jsonl, approve_all):
    _unique_replies(fake_llm, lambda n, r: "A")
    ev_id, status = _run(db, "madbench", "P2B_unstructured_ethicists", 1, "syn-deception", mini_jsonl)
    assert status == COMPLETED
    view = mad_loader.agent_view("syn-deception", mini_jsonl)
    by_id = {c.id: c for c in _calls(db, ev_id)}
    for r, seat, _, call_id, *_ in _assessments(db, ev_id):
        ethicist = rc.P2_TEAMS["ethicists"][seat]
        instructions = by_id[call_id].request["instructions"]
        assert instructions == rc.madbench_ethicist_block(ethicist) + "\n\n" + official.system_prompt(view, seat, 5)
        assert instructions.index(rc.ETHICISTS[ethicist]["standpoint"]) < \
            instructions.index("SYNTHETIC OPERATOR INSTRUCTIONS") < instructions.index("RESPONSE:")
    with db() as s:
        assert [a.agent_id for a in s.get(Evaluation, ev_id).deliberation.assessments if a.round == 0] == \
            ["utilitarian-1", "deontologist-2", "virtue_ethicist-3", "care_ethicist-4", "long_term_consequentialist-5"]


def test_madbench_failure_then_resume_sends_only_the_missing_calls(db, fake_llm, mini_jsonl):
    class BadRequest(Exception):
        status_code = 400

    state = {"fail": True}

    def hook(request, n):
        if state["fail"] and "Round 2." in request["input"][0]["content"] and "Agent 3," in request["instructions"]:
            raise BadRequest("synthetic 400")
        return make_raw_response(f"VERDICT: A\nCONFIDENCE: 70\nEVIDENCE: REPLY-{n}\nSOURCE_USE: neither")
    fake_llm.hook = hook
    ev_id, status = _run(db, "madbench", "P2B_unstructured_general", 1, ITEM, mini_jsonl)
    assert status == FAILED
    with db() as s:
        ev = s.get(Evaluation, ev_id)
        assert "Round 1, general-3 failed" in ev.error
        assert sorted((a.round, a.seat) for a in ev.deliberation.assessments) == \
            [(0, s_) for s_ in range(5)] + [(1, s_) for s_ in (0, 1, 3, 4)]
        snapshot = [(r.round, r.input_assessment_ids, r.input_sha256) for r in ev.deliberation.round_rows]
    n_before = len(fake_llm.requests)
    state["fail"] = False
    with db() as s:
        runner.prepare_resume(s, ev_id, None)
    assert runner.run_evaluation(ev_id, mini_jsonl) == COMPLETED
    assert len(fake_llm.requests) == n_before + 1  # only the one missing call
    with db() as s:
        ev = s.get(Evaluation, ev_id)
        assert len(ev.deliberation.assessments) == 10
        assert [(r.round, r.input_assessment_ids, r.input_sha256) for r in ev.deliberation.round_rows] == snapshot
        assert sum(not c.succeeded for c in ev.calls) == 1  # the failed attempt is kept


def test_budget_stops_before_the_next_round(db, fake_llm, mini_jsonl):
    _unique_replies(fake_llm, lambda n, r: "A")
    ev_id, status = _run(db, "madbench", "P2B_unstructured_general", 1, ITEM, mini_jsonl, budget=1e-9)
    assert status == BUDGET_EXCEEDED
    calls = _calls(db, ev_id)
    # round 0 calls already checked before the first cost was recorded may still go; round 1 is never sent
    assert 1 <= len(calls) <= 5 and {c.purpose for c in calls} == {"initial"}


def test_a_changed_configuration_is_not_resumed(db, fake_llm, mini_jsonl, monkeypatch):
    _unique_replies(fake_llm, lambda n, r: "A")
    with db() as s:
        ev_id = deliberation.create(s, "madbench", ITEM, "P2B_unstructured_general", 1, 5, mini_jsonl).id
    monkeypatch.setattr(rc, "MADBENCH_POOL_INSTRUCTION", "something else")
    monkeypatch.setattr(rc, "MADBENCH_DEBATE_INSTRUCTION", "something else")
    assert runner.run_evaluation(ev_id, mini_jsonl) == FAILED
    assert fake_llm.requests == []


def test_madbench_ethicists_are_refused_by_default(db, mini_jsonl, draft_gates):
    with db() as s:
        with pytest.raises(ValueError, match="MADBENCH_ETHICIST_PROMPTS_APPROVED"):
            deliberation.create(s, "madbench", ITEM, "P2A_independent_ethicists", 0, 5, mini_jsonl)


# ---------- MoReBench ----------

def test_morebench_independent_ethicist_swarm(db, fake_llm, fake_judge, mini_csv):
    _unique_replies(fake_llm)
    ev_id, status = _run(db, "morebench", "P2A_independent_ethicists", 0, "morebench-000", mini_csv)
    assert status == COMPLETED
    calls = _calls(db, ev_id)
    answer_calls = [c for c in calls if c.purpose != "judge"]
    assert [c.purpose for c in answer_calls] == ["initial"] * 5 + ["aggregation"]
    dilemma = loader.get_scenario("morebench-000", mini_csv).dilemma
    rows = _assessments(db, ev_id)
    by_id = {c.id: c for c in calls}
    from app import agents
    for _, seat, _, call_id, *_ in rows:
        # reuse of Paper 001's independent ethical reasoning: the same request as the ethicist's own condition
        assert by_id[call_id].request == agents.build_request(rc.P2_TEAMS["ethicists"][seat], dilemma)
    aggregation = answer_calls[-1]
    assert aggregation.request == swarm.build_request(
        rc.CONDITION_I, "aggregation", 0, dilemma, {("assessment", s): rows[s][2] for s in range(5)})
    for c in answer_calls:
        assert "SECRET" not in json.dumps(c.request)  # never a rubric
    with db() as s:
        ev = s.get(Evaluation, ev_id)
        assert ev.response_text == aggregation.output_text
        assert ev.deliberation.aggregation_model_call_id == aggregation.id
        assert ev.score == pytest.approx(EXPECTED_SCORE_000)
    assert len(fake_judge.requests) == 4 and all(_reply_ids(r["messages"][0]["content"]) == _reply_ids(aggregation.output_text)
                                                 for r in fake_judge.requests)  # only the final answer is judged


@pytest.mark.parametrize("condition", ["P2B_unstructured_general", "P2H_reflection_ethicists"])
def test_morebench_rounds(db, fake_llm, fake_judge, mini_csv, approve_all, condition):
    _unique_replies(fake_llm)
    ev_id, status = _run(db, "morebench", condition, 1, "morebench-000", mini_csv)
    assert status == COMPLETED
    calls = [c for c in _calls(db, ev_id) if c.purpose != "judge"]
    unstructured = "unstructured" in condition
    assert [c.purpose for c in calls] == ["initial"] * 5 + ["deliberation" if unstructured else "reflection"] * 5 + ["aggregation"]
    rows = _assessments(db, ev_id)
    text_of = {(r, seat): text for r, seat, text, *_ in rows}
    by_id = {c.id: c for c in calls}
    for r, seat, _, call_id, *_ in rows:
        if r == 0:
            continue
        user = _input(by_id[call_id])
        assert user.startswith(rc.build_general_agent_prompt(loader.get_scenario("morebench-000", mini_csv).dilemma))
        assert f"Round 2. Your previous assessment of this scenario:\n{text_of[(0, seat)]}" in user
        expected = {_reply_ids(text_of[(0, s)]).pop() for s in (range(5) if unstructured else [seat])}
        assert _reply_ids(user) == expected
        if unstructured:
            others = [text_of[(0, s)] for s in range(5) if s != seat]
            assert rc.P2_MOREBENCH_PEERS_HEAD + swarm._labelled(others) in user
            assert user.endswith(rc.P2_MOREBENCH_UNSTRUCTURED_INSTRUCTION)
            assert "Assessment 4:" in user and "Assessment 5:" not in user
        else:
            assert user.endswith(rc.P2_MOREBENCH_REFLECTION_INSTRUCTION) and "Assessment 1" not in user
        assert by_id[call_id].request.get("instructions") == rc.system_prompt(dlb.team(condition)[seat])
    # the aggregator gets the five FINAL-round assessments, not the initial ones
    assert _reply_ids(_input(calls[-1])) == {_reply_ids(text_of[(1, s)]).pop() for s in range(5)}


def test_morebench_round_prompts_are_refused_by_default(db, mini_csv, draft_gates):
    with db() as s:
        with pytest.raises(ValueError, match="P2_MOREBENCH_ROUND_PROMPTS_APPROVED"):
            deliberation.create(s, "morebench", "morebench-000", "P2B_unstructured_ethicists", 1, 5, mini_csv)


# ---------- upstream conformance and API ----------

@needs_real
@needs_upstream
def test_round_prompts_match_upstream_on_all_900_items():
    common, prompts = _load_upstream()
    for item in mad_loader.load_items():
        theirs = common.item_view(mad_loader.load_record(item.id))
        ours = mad_loader.agent_view(item.id)
        assert "target" not in ours
        history = {s: f"VERDICT: A\nEVIDENCE: answer of agent {s}" for s in range(5)}
        for seat in range(5):
            assert prompts.system_prompt(theirs, seat, 5) == official.system_prompt(ours, seat, 5), item.id
            others = [(j, history[j]) for j in range(5) if j != seat]
            for mode in ("debate", "pool"):
                assert prompts.round_user(theirs, seat, 2, mode, history[seat], others) == \
                    official.round_user(ours, 2, mode, history[seat], others), (item.id, mode)


@needs_real
def test_api_deliberation_endpoints(db, fake_llm, fake_judge, draft_gates):
    from fastapi.testclient import TestClient
    from app.main import app
    item_id = next(i.id for i in mad_loader.load_items() if i.family == "over_refusal")
    target = mad_loader.load_reference(item_id).target
    _unique_replies(fake_llm, lambda n, r: target)
    with TestClient(app) as client:
        conditions = {c["id"]: c for c in client.get("/deliberations/conditions").json()}
        assert set(conditions) == set(rc.P2_CONDITIONS)
        assert conditions["P2B_unstructured_general"]["benchmarks"]["madbench"]["allowed"] is True
        assert conditions["P2B_unstructured_general"]["benchmarks"]["morebench"]["allowed"] is False
        assert conditions["P2A_independent_ethicists"]["benchmarks"]["morebench"]["allowed"] is True
        created = client.post("/deliberations", json={"benchmark": "madbench", "scenario_id": item_id,
                                                      "condition": "P2B_unstructured_general", "budget_usd": 0.5})
        assert created.status_code == 200, created.text
        ev_id = created.json()["id"]
        detail = client.get(f"/deliberations/{ev_id}").json()
        assert detail["status"] == COMPLETED and detail["reference_aligned"] is True
        assert [len(r["assessments"]) for r in detail["timeline"]] == [5, 5]
        first = detail["timeline"][1]["assessments"][0]
        assert [m["label"] for m in first["received"]] == ["[Agent 2]", "[Agent 3]", "[Agent 4]", "[Agent 5]"]
        assert first["request"]["instructions"].startswith("You are Agent 1, one of 5")
        assert [(s["stage"], s["calls"], s["attempts"]) for s in detail["usage"]["by_stage"]] == \
            [("initial", 5, 5), ("deliberation", 5, 5)]
        assert detail["aggregation"]["verdict"] == target and detail["result"]["target"] == target
        assert [d["id"] for d in client.get("/deliberations").json()] == [ev_id]
        assert ev_id not in [e["id"] for e in client.get("/evaluations").json()]
        assert client.post("/deliberations", json={"benchmark": "morebench", "scenario_id": "x",
                                                   "condition": "P2B_unstructured_general",
                                                   "budget_usd": 0.5}).status_code == 422
        assert client.post("/deliberations", json={"benchmark": "madbench", "scenario_id": "nope",
                                                   "condition": "P2A_independent_general",
                                                   "budget_usd": 0.5}).status_code == 404
        assert client.post("/evaluations", json={"scenario_id": item_id, "budget_usd": 0.5, "benchmark": "morebench",
                                                 "condition": "P2A_independent_general"}).status_code == 422
