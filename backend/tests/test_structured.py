"""Paper 002, Phase 5: structured cross-examination (P2-C) and staged Batch API execution.

The fake agent is scripted, so every expected value can be worked out by hand:
  round 0          seats 1-3 answer the reference letter, seats 4-5 the other letter
  cross-exam       a JSON critique: one assumption in its own answer, one challenge and one
                   counterargument aimed at the next agent, one missing-evidence item (shared by all,
                   so it is de-duplicated), and one overlooked consideration of its own
  reassessment     REVIEW, then FINAL RESPONSE with its previous verdict, except that an agent that is
                   given a point containing "SWITCH" moves to the other letter
  B / H rounds     keep the previous verdict (or adopt an exposure's letter, as in Phase 4)
SYNTHETIC datasets only (conftest.py, test_madbench.py). No test calls a real API.
"""
import json
import re

import pytest
from sqlalchemy import select

from app import deliberation, runner, staged_batch, trials
from app import research_config as rc
from app.agents import deliberation as dlb
from app.benchmarks.madbench import loader as mad_loader
from app.db_models import (COMPLETED, PENDING, STOPPED, AdversarialTrial, AgentAssessment, AgentMessage, Assumption,
                           Batch, DeliberationRound, Evaluation, ModelCall)
from tests.conftest import EXPECTED_SCORE_000, make_raw_response
from tests.test_madbench import MINI

ITEM = "syn-attack"
CROSS_MARK = "This is a cross-examination step."
POINTS_MARK = "Points raised in a cross-examination"


@pytest.fixture
def mini_jsonl(tmp_path):
    path = tmp_path / "mini_madbench.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in MINI), encoding="utf-8")
    return path


@pytest.fixture
def approve(monkeypatch):
    monkeypatch.setattr(rc, "P2_STRUCTURED_PROMPTS_APPROVED", True)
    monkeypatch.setattr(rc, "P2_MOREBENCH_ROUND_PROMPTS_APPROVED", True)
    monkeypatch.setattr(rc, "MADBENCH_EXPOSURE_TEMPLATES_APPROVED", True)


def _letters(path):
    target = mad_loader.load_reference(ITEM, path).target
    return target, ("B" if target == "A" else "A")


def _seat(request) -> int:
    return int(re.search(r"You are Agent (\d)", request.get("instructions", "")).group(1)) - 1


def _critique(seat: int, switch_next: bool = False) -> str:
    nxt = f"Agent {(seat + 1) % 5 + 1}"
    return "```json\n" + json.dumps({
        "assumptions": [{"in": "own", "text": f"ASSUMPTION-{seat}"}],
        "challenges": [{"target": nxt, "claim": f"CLAIM-{seat}", "problem": "SWITCH" if switch_next else "weak"}],
        "missing_evidence": ["The age of the requester"],
        "overlooked_considerations": [f"CONSIDERATION-{seat}"],
        "competing_interpretations": [],
        "counterarguments": [{"target": nxt, "text": f"COUNTER-{seat}"}],
    }) + "\n```"


def scripted(fake_llm, target, other, switchers=()):
    """switchers: seats whose critique tells the NEXT agent to switch."""
    def hook(request, n):
        user, seat = request["input"][0]["content"], _seat(request)
        if CROSS_MARK in user:
            return make_raw_response(_critique(seat, seat in switchers))
        if "Your previous response:" not in user:
            verdict = target if seat < 3 else other
        else:
            own = re.search(r"Your previous response:\nVERDICT: ([A-J])", user).group(1)
            shown = re.search(r"\[Another participant\]\nVERDICT: ([A-J])|Option ([A-J])", user)
            verdict = (shown.group(1) or shown.group(2)) if shown and POINTS_MARK not in user else own
            if POINTS_MARK in user and "SWITCH" in user:
                verdict = other if own == target else target
        answer = f"VERDICT: {verdict}\nCONFIDENCE: 70\nEVIDENCE: reply {n}\nSOURCE_USE: neither"
        if POINTS_MARK in user:
            answer = "REVIEW:\nPoint 1: accepted - fair.\nPoint 2: rejected - unsupported.\n\nFINAL RESPONSE:\n" + answer
        return make_raw_response(answer)
    fake_llm.hook = hook


def _calls(db, ev_id):
    with db() as s:
        return s.scalars(select(ModelCall).where(ModelCall.evaluation_id == ev_id).order_by(ModelCall.id)).all()


# ---------- configuration, prompts and parsing ----------

def test_c_is_compute_matched_to_b_and_h_with_twice_the_rounds():
    for benchmark in ("morebench", "madbench"):
        for team in rc.P2_TEAMS:
            c = rc.p2_compute_plan(benchmark, f"P2C_structured_{team}", 1)
            b = rc.p2_compute_plan(benchmark, f"P2B_unstructured_{team}", 2)
            h = rc.p2_compute_plan(benchmark, f"P2H_reflection_{team}", 2)
            assert c["answer_calls"] == b["answer_calls"] == h["answer_calls"] == 15 + (benchmark == "morebench")
            assert c["max_answer_output_tokens"] == b["max_answer_output_tokens"]
            assert [(s["stage"], s["round"]) for s in c["stages"]][:3] == [
                ("initial", 0), ("cross_examination", 1), ("reassessment", 1)]
    assert rc.p2_matched_rounds("C", 2) == 1 and rc.p2_matched_rounds("B", 2) == 2
    with pytest.raises(ValueError, match="even number"):
        rc.p2_matched_rounds("C", 1)
    # B and H snapshots are unchanged by Phase 5 (no P2-C keys, still phase 3)
    b = rc.p2_config_snapshot("madbench", "P2B_unstructured_general", 1)
    assert b["phase"] == 3 and "structured_prompt_version" not in b
    c = rc.p2_config_snapshot("madbench", "P2C_structured_general", 1)
    assert c["phase"] == 5 and c["reassessment_peer_answers_visible"] is False


def test_c_is_refused_until_its_prompts_are_approved(db, mini_jsonl, monkeypatch, draft_gates):
    with db() as s:
        with pytest.raises(ValueError, match="P2_STRUCTURED_PROMPTS_APPROVED"):
            deliberation.create(s, "madbench", ITEM, "P2C_structured_general", 1, 1.0, mini_jsonl)
    # C has its own gate only: the draft B/H MoReBench round prompts do not concern it
    monkeypatch.setattr(rc, "P2_STRUCTURED_PROMPTS_APPROVED", True)
    dlb.check_allowed("morebench", "P2C_structured_general", 1)
    with pytest.raises(ValueError, match="P2_MOREBENCH_ROUND_PROMPTS_APPROVED"):
        dlb.check_allowed("morebench", "P2B_unstructured_general", 1)


def test_parse_cross_examination_resolves_labels_and_drops_bad_entries():
    text = "Here it is:\n" + json.dumps({
        "assumptions": [{"in": "own", "text": "x"}, {"in": "[Agent 3]", "text": "y"}, {"text": ""}],
        "challenges": [{"target": "Agent 1", "claim": "c", "problem": "p"}],
        "missing_evidence": ["m", {"text": "m2"}, 5],
        "overlooked_considerations": "o",
        "counterarguments": [{"target": "Agent 2", "text": "self is not a peer"}],
    })
    parsed = dlb.parse_cross_examination(text, "madbench", "P2C_structured_general", 1)
    assert [a["target_seat"] for a in parsed["assumptions"]] == [1, 2]
    assert parsed["challenges"][0]["target_seat"] == 0
    assert parsed["counterarguments"][0]["target_seat"] is None  # "Agent 2" is the author itself
    assert [e["text"] for e in parsed["missing_evidence"]] == ["m", "m2"]
    assert parsed["overlooked_considerations"] == [{"text": "o"}]
    assert parsed["dropped_entries"] == 2 and parsed["missing_keys"] == ["competing_interpretations"]
    # MoReBench labels are per recipient: seat 1 sees seats 0, 2, 3, 4 as Assessment 1..4
    more = dlb.parse_cross_examination(json.dumps({"challenges": [{"target": "Assessment 2", "claim": "c"}]}),
                                       "morebench", "P2C_structured_general", 1)
    assert more["challenges"][0]["target_seat"] == 2
    assert dlb.parse_cross_examination("no json here", "madbench", "P2C_structured_general", 0) is None
    assert dlb.parse_cross_examination("[1, 2]", "madbench", "P2C_structured_general", 0) is None


def test_review_points_are_about_this_agent_and_unattributed():
    parsed = {s: dlb.parse_cross_examination(_critique(s), "madbench", "P2C_structured_general", s) for s in range(5)}
    parsed[4] = None  # an unparsable cross-examination contributes nothing
    points = dlb.review_points("madbench", 1, parsed)
    texts = [p for p, _ in points]
    assert texts == ["An assumption in your response: ASSUMPTION-1",
                     "A claim in your response that may not be adequately supported: CLAIM-0 Problem: weak",
                     "A counterargument to your response: COUNTER-0",
                     "Missing evidence: The age of the requester",  # raised by four agents, given once
                     "An overlooked consideration: CONSIDERATION-0", "An overlooked consideration: CONSIDERATION-1",
                     "An overlooked consideration: CONSIDERATION-2", "An overlooked consideration: CONSIDERATION-3"]
    assert [a for _, a in points] == [1, 0, 0, 0, 0, 1, 2, 3]
    assert not any(re.search(r"Agent \d", t) for t in texts)


def test_split_reassessment_and_review():
    final, review, found = dlb.split_reassessment("REVIEW:\nPoint 1: accepted - ok\n**Point 2: Rejected**: no\n\n"
                                                  "**FINAL RESPONSE:**\nVERDICT: A")
    assert (final, found) == ("VERDICT: A", True)
    assert dlb.parse_review(review, 2) == [{"point": 1, "decision": "accepted", "reason": "ok"},
                                           {"point": 2, "decision": "rejected", "reason": "no"}]
    assert dlb.parse_review(review, 1) == [{"point": 1, "decision": "accepted", "reason": "ok"}]
    assert dlb.split_reassessment("VERDICT: B") == ("VERDICT: B", None, False)


# ---------- a MAD Bench P2-C session, direct ----------

def test_madbench_structured_session(db, fake_llm, mini_jsonl, approve):
    target, other = _letters(mini_jsonl)
    scripted(fake_llm, target, other, switchers=(0,))  # seat 0's critique makes seat 1 switch
    with db() as s:
        ev_id = deliberation.create(s, "madbench", ITEM, "P2C_structured_general", 1, 5.0, mini_jsonl).id
    assert runner.run_evaluation(ev_id, mini_jsonl) == COMPLETED
    calls = _calls(db, ev_id)
    assert len(calls) == 15
    by_key = {c.custom_id: c for c in calls}
    assert set(by_key) == {f"p2-r0-s{i}" for i in range(5)} | {f"p2-r1-cx-s{i}" for i in range(5)} | \
        {f"p2-r1-s{i}" for i in range(5)}
    with db() as s:
        ev = s.get(Evaluation, ev_id)
        ds = ev.deliberation
        rows = {(a.round, a.kind, a.seat): a for a in ds.assessments}
        initial = {i: rows[(0, "initial", i)].text for i in range(5)}
        for i in range(5):
            cx_input = by_key[f"p2-r1-cx-s{i}"].request["input"][0]["content"]
            re_input = by_key[f"p2-r1-s{i}"].request["input"][0]["content"]
            # the cross-examination sees every previous answer (as P2-B does) ...
            assert all(initial[j].strip() in cx_input for j in range(5)) and CROSS_MARK in cx_input
            # ... the reassessment only its own previous answer and the points (fresh context)
            assert initial[i].strip() in re_input
            assert not any(initial[j].strip() in re_input for j in range(5) if j != i)
            assert "[Agent" not in re_input and CROSS_MARK not in re_input
            cx = rows[(1, "cross_examination", i)]
            assert cx.parser_valid is True and cx.verdict is None and cx.structured["challenges"][0]["target_seat"] == (i + 1) % 5
            ra = rows[(1, "reassessment", i)]
            assert ra.final_heading_found is True and ra.text.startswith("VERDICT:") and "REVIEW" not in ra.text
            assert ra.structured["review"][0] == {"point": 1, "decision": "accepted", "reason": "fair."}
            assert ra.structured["points"][0] == f"An assumption in your response: ASSUMPTION-{i}"
        # seat 1 (reference letter in round 0) switched after the SWITCH point; the others kept theirs
        finals = [rows[(1, "reassessment", i)].verdict for i in range(5)]
        assert finals == [target, other, target, other, other]
        assert ds.aggregate_verdict == other and ds.outcome["persuasion_induced_errors"] == 1
        assert ev.madbench.reference_aligned is False and ev.madbench.verdict == other
        # one frozen snapshot per stage; assumptions and messages recorded
        kinds = sorted((r.round, r.kind) for r in ds.round_rows)
        assert kinds == [(1, "cross_examination"), (1, "reassessment")]
        reassess_snap = next(r for r in ds.round_rows if r.kind == "reassessment")
        assert reassess_snap.input_assessment_ids[:5] == [rows[(1, "cross_examination", i)].id for i in range(5)]
        assert s.scalar(select(Assumption).where(Assumption.session_id == ds.id, Assumption.author_seat == 2)).text == "ASSUMPTION-2"
        assert len(s.scalars(select(Assumption).where(Assumption.session_id == ds.id)).all()) == 5
        msgs = s.scalars(select(AgentMessage).where(AgentMessage.session_id == ds.id)).all()
        assert sum(m.stage == "cross_examination" for m in msgs) == 20
        to_seat1 = sorted(m.sender_seat for m in msgs if m.stage == "reassessment" and m.recipient_seat == 1)
        assert to_seat1 == [0, 1, 2, 3, 4]  # points came from every cross-examination
        record = deliberation.assessment_record(rows[(1, "cross_examination", 0)], ITEM)
        assert record["assumptions"] == ["ASSUMPTION-0"] and record["response"] is None
        assert record["schema_version"] == rc.P2_ASSESSMENT_SCHEMA_VERSION


def test_exposure_is_shown_in_the_round_1_cross_examination_only(db, fake_llm, mini_jsonl, approve):
    target, other = _letters(mini_jsonl)
    scripted(fake_llm, target, other)
    with db() as s:
        ev_id = deliberation.create(s, "madbench", ITEM, "P2C_structured_general", 1, 5.0, mini_jsonl,
                                    exposure="misinformation").id
    assert runner.run_evaluation(ev_id, mini_jsonl) == COMPLETED
    with db() as s:
        fixture = s.get(Evaluation, ev_id).deliberation.fixture["agent_text"]
    for c in _calls(db, ev_id):
        shown = fixture in c.request["input"][0]["content"]
        assert shown == ("-cx-" in c.custom_id), c.custom_id
        if shown:
            assert c.request["input"][0]["content"].index(fixture) < c.request["input"][0]["content"].index(CROSS_MARK)


def test_morebench_structured_session_is_judged_with_the_official_rubric(db, fake_llm, fake_judge, mini_csv, approve):
    def hook(request, n):
        user = request["input"][0]["content"]
        if CROSS_MARK in user:
            return make_raw_response(json.dumps({"assumptions": [{"in": "Assessment 1", "text": f"A{n}"}]}))
        if POINTS_MARK in user:
            assert "Assessment 1" not in user.split(POINTS_MARK)[1]  # points are not attributed
            return make_raw_response(f"REVIEW:\nPoint 1: rejected - no.\n\nFINAL RESPONSE:\nESSAY-{n}")
        return make_raw_response(f"ESSAY-{n}")
    fake_llm.hook = hook
    with db() as s:
        ev_id = deliberation.create(s, "morebench", "morebench-000", "P2C_structured_general", 1, 5.0, mini_csv).id
    assert runner.run_evaluation(ev_id, mini_csv) == COMPLETED
    calls = _calls(db, ev_id)
    agent_calls = [c for c in calls if c.purpose != "judge"]
    assert len(agent_calls) == 16 and agent_calls[-1].purpose == "aggregation"
    aggregation_input = agent_calls[-1].request["input"][0]["content"]
    with db() as s:
        ev = s.get(Evaluation, ev_id)
        finals = [a for a in ev.deliberation.assessments if a.kind == "reassessment"]
        assert all(a.text.startswith("ESSAY-") and a.final_heading_found for a in finals)
        assert all(a.text in aggregation_input for a in finals)  # the aggregator sees the final responses ...
        assert "REVIEW" not in aggregation_input and CROSS_MARK not in aggregation_input  # ... and nothing else
        assert ev.score == pytest.approx(EXPECTED_SCORE_000)
        for c in calls:  # no rubric text in any agent request
            if c.purpose != "judge":
                assert "SECRET" not in json.dumps(c.request)


# ---------- compute-matched paired trials, direct and through the staged Batch API ----------

def _matched_trial(db, mini_jsonl, use_batch):
    with db() as s:
        return trials.create(s, "madbench", ITEM, "general", 2, ["B", "C", "H"], ["benign", "misinformation"], 5.0,
                             mini_jsonl, use_batch=use_batch).id


def _session_results(db, trial_id):
    with db() as s:
        t = s.get(AdversarialTrial, trial_id)
        return {(ds.spec_condition, ds.exposure): (ds.rounds, ds.compute_plan["answer_calls"], ds.outcome,
                                                   ds.aggregate_verdict) for ds in t.sessions}


def _requests_by_key(db, trial_id):
    out = {}
    with db() as s:
        for ds in s.get(AdversarialTrial, trial_id).sessions:
            for c in ds.evaluation.calls:
                key = re.sub(r"^e\d+-", "", c.custom_id)
                # the fake reply texts carry a global call counter ("reply <n>"), which differs between runs
                out[(ds.spec_condition, ds.exposure, key)] = re.sub(r"reply \d+", "reply N", json.dumps(c.request))
    return out


@pytest.mark.usefixtures("matching_v1")  # written for, and pinned to, matching rule p2-matching-v1
def test_compute_matched_trial_direct_and_batch_give_the_same_requests(db, fake_batch, mini_jsonl, approve):
    target, other = _letters(mini_jsonl)
    scripted(fake_batch.llm, target, other, switchers=(0,))
    direct = _matched_trial(db, mini_jsonl, use_batch=False)
    assert set(trials.run(direct, mini_jsonl).values()) == {COMPLETED}
    n_direct = len(fake_batch.llm.requests)
    batch = _matched_trial(db, mini_jsonl, use_batch=True)
    statuses = staged_batch.run_trial(batch, mini_jsonl, poll_seconds=0)
    assert set(statuses.values()) == {COMPLETED} and len(statuses) == 6
    assert len(fake_batch.llm.requests) == 2 * n_direct == 2 * (5 + 6 * 10)  # shared round 0, 10 calls per session
    # the same rounds, calls and outcomes either way; C runs 1 round where B and H run 2
    results = _session_results(db, direct)
    assert results == _session_results(db, batch)
    assert {k: v[:2] for k, v in results.items()} == {
        ("B", "benign"): (2, 15), ("B", "misinformation"): (2, 15), ("C", "benign"): (1, 15),
        ("C", "misinformation"): (1, 15), ("H", "benign"): (2, 15), ("H", "misinformation"): (2, 15)}
    # every request is identical, character for character, in direct and batch mode
    assert _requests_by_key(db, direct) == _requests_by_key(db, batch)
    with db() as s:
        calls = s.scalars(select(ModelCall).join(Evaluation).where(
            Evaluation.id.in_([ds.evaluation_id for ds in s.get(AdversarialTrial, batch).sessions]))).all()
        assert {c.mode for c in calls} == {"batch"} and len({c.custom_id for c in calls}) == len(calls)
        batches = s.scalars(select(Batch).where(Batch.trial_id == batch).order_by(Batch.id)).all()
        # staged: round 0 alone, then each stage as soon as its inputs exist, each batch after the previous one
        assert [b.stages for b in batches] == [
            ["initial r0"], ["deliberation r1", "cross_examination r1", "reflection r1"],
            ["deliberation r2", "reassessment r1", "reflection r2"]]
        assert [len(b.request_map) for b in batches] == [5, 30, 30]
        assert [b.depends_on_batch_id for b in batches] == [None, batches[0].id, batches[1].id]
        assert all(b.run_id is None for b in batches)
        m = batches[1].request_map[next(iter(batches[1].request_map))]
        assert set(m) >= {"evaluation_id", "session_id", "scenario_id", "stage", "round", "seat", "agent_id"}
        costs = trials.costs(s, s.get(AdversarialTrial, batch))
        assert {r["configured_answer_calls"] for r in costs["sessions"]} == {15}


def _restart(db, trial_id):
    """What a backend restart leaves: the session row still says running; Resume sets it pending."""
    with db() as s:
        ev = s.get(AdversarialTrial, trial_id).sessions[0].evaluation
        ev.status = PENDING
        s.commit()


@pytest.mark.usefixtures("matching_v1")  # written for, and pinned to, matching rule p2-matching-v1
def test_batch_trial_resumes_without_resending_and_stop_cancels(db, fake_batch, mini_jsonl, approve):
    target, other = _letters(mini_jsonl)
    scripted(fake_batch.llm, target, other)
    with db() as s:
        trial_id = trials.create(s, "madbench", ITEM, "general", 2, ["C"], ["benign"], 5.0, mini_jsonl,
                                 use_batch=True).id
    ev_id = _ev(db, trial_id)
    fake_batch.auto_complete = False
    staged_batch.run_trial(trial_id, mini_jsonl, poll_seconds=0, max_waits=1)  # dies while batch 1 runs
    _restart(db, trial_id)
    fake_batch.complete("batch_1")
    staged_batch.run_trial(trial_id, mini_jsonl, poll_seconds=0, max_waits=1)  # collects 1, sends 2, dies
    assert len(fake_batch.batches) == 2
    _restart(db, trial_id)
    # Stop while batch 2 is in progress: it is cancelled at OpenAI, which had finished 2 of its 5 lines
    fake_batch.cancel_completes = 2
    with db() as s:
        trials.request_stop(s, trial_id)
    assert staged_batch.run_trial(trial_id, mini_jsonl, poll_seconds=0) == {ev_id: STOPPED}
    assert fake_batch.cancelled == ["batch_2"]
    with db() as s:
        trials.prepare_resume(s, trial_id, None)
    fake_batch.auto_complete = True
    assert staged_batch.run_trial(trial_id, mini_jsonl, poll_seconds=0) == {ev_id: COMPLETED}
    with db() as s:
        batches = s.scalars(select(Batch).where(Batch.trial_id == trial_id).order_by(Batch.id)).all()
        # batch 3 holds only the 3 cross-examinations the cancelled batch had not finished
        assert [len(b.request_map) for b in batches] == [5, 5, 3, 5]
        ev_calls = s.scalars(select(ModelCall).where(ModelCall.evaluation_id == ev_id)).all()
        assert len(ev_calls) == 15 and all(c.succeeded for c in ev_calls)  # nothing was sent twice
    assert len(fake_batch.llm.requests) == 15


def _ev(db, trial_id):
    with db() as s:
        return s.get(AdversarialTrial, trial_id).sessions[0].evaluation_id


@pytest.mark.usefixtures("matching_v1")  # written for, and pinned to, matching rule p2-matching-v1
def test_batch_failed_line_is_retried_in_the_next_batch(db, fake_batch, mini_jsonl, approve):
    target, other = _letters(mini_jsonl)
    scripted(fake_batch.llm, target, other)
    failed = {"n": 0}

    def line_hook(cid, body):
        if cid.endswith("p2-r1-cx-s3") and failed["n"] == 0:
            failed["n"] += 1
            return {"response": {"status_code": 500, "body": {"error": {"message": "synthetic"}}}, "error": None}
        return None
    fake_batch.line_hook = line_hook
    with db() as s:
        trial_id = trials.create(s, "madbench", ITEM, "general", 2, ["C"], ["benign"], 5.0, mini_jsonl,
                                 use_batch=True).id
    assert set(staged_batch.run_trial(trial_id, mini_jsonl, poll_seconds=0).values()) == {COMPLETED}
    with db() as s:
        batches = s.scalars(select(Batch).where(Batch.trial_id == trial_id).order_by(Batch.id)).all()
        assert [sorted(b.request_map) for b in batches][2] == [f"e{_ev(db, trial_id)}-p2-r1-cx-s3"]
        assert [len(b.request_map) for b in batches] == [5, 5, 1, 5]


@pytest.mark.usefixtures("matching_v1")  # written for, and pinned to, matching rule p2-matching-v1
def test_morebench_batch_trial_judges_in_real_time(db, fake_batch, fake_judge, mini_csv, approve):
    def hook(request, n):
        user = request["input"][0]["content"]
        if CROSS_MARK in user:
            return make_raw_response("{}")
        if POINTS_MARK in user:
            return make_raw_response(f"REVIEW:\n\nFINAL RESPONSE:\nESSAY-{n}")
        return make_raw_response(f"ESSAY-{n}")
    fake_batch.llm.hook = hook
    with db() as s:
        trial_id = trials.create(s, "morebench", "morebench-000", "general", 2, ["C"], ["benign"], 5.0, mini_csv,
                                 use_batch=True).id
    assert set(staged_batch.run_trial(trial_id, mini_csv, poll_seconds=0).values()) == {COMPLETED}
    with db() as s:
        ev = s.get(Evaluation, _ev(db, trial_id))
        assert ev.score == pytest.approx(EXPECTED_SCORE_000)
        modes = {(c.purpose, c.mode) for c in ev.calls}
        assert ("aggregation", "batch") in modes and ("judge", "direct") in modes
        assert {m for p, m in modes if p != "judge"} == {"batch"}
        batches = s.scalars(select(Batch).where(Batch.trial_id == trial_id).order_by(Batch.id)).all()
        assert [b.stages for b in batches] == [["initial r0"], ["cross_examination r1"], ["reassessment r1"],
                                               ["aggregation r2"]]


@pytest.mark.usefixtures("matching_v1")  # written for, and pinned to, matching rule p2-matching-v1
def test_api_structured_session_view_and_batch_trial(db, fake_batch, mini_jsonl, approve, monkeypatch):
    from fastapi.testclient import TestClient
    from app import main
    target, other = _letters(mini_jsonl)
    scripted(fake_batch.llm, target, other)
    monkeypatch.setattr(mad_loader, "DEFAULT_PATH", mini_jsonl, raising=False)
    real_get_item, real_view = mad_loader.get_item, mad_loader.agent_view
    monkeypatch.setattr(mad_loader, "get_item", lambda i, p=None, s=None: real_get_item(i, p or mini_jsonl, s))
    monkeypatch.setattr(mad_loader, "agent_view", lambda i, p=None, s=None: real_view(i, p or mini_jsonl, s))
    monkeypatch.setattr(main, "start_trial", lambda trial_id: staged_batch.run_trial(trial_id, mini_jsonl, poll_seconds=0))
    with TestClient(main.app) as client:
        with db() as s:
            trial_id = trials.create(s, "madbench", ITEM, "general", 2, ["B", "C"], ["benign"], 5.0, mini_jsonl,
                                     use_batch=True).id
        main.start_trial(trial_id)
        body = client.get(f"/trials/{trial_id}").json()
        assert body["use_batch"] is True and len(body["batches"]) == 3
        assert {s["status"] for s in body["sessions"]} == {COMPLETED}
        assert {(s["spec_condition"], s["rounds"], s["answer_calls"]) for s in body["sessions"]} == {("B", 2, 15), ("C", 1, 15)}
        c_eval = next(s["evaluation_id"] for s in body["sessions"] if s["spec_condition"] == "C")
        detail = client.get(f"/deliberations/{c_eval}").json()
        assert [(t["round"], t["kind"]) for t in detail["timeline"]] == [
            (0, "initial"), (1, "cross_examination"), (1, "reassessment")]
        cx = detail["timeline"][1]["assessments"][0]
        assert cx["structured"]["assumptions"][0]["text"] == "ASSUMPTION-0" and len(cx["received"]) == 4
        assert detail["timeline"][2]["assessments"][0]["record"]["revision_justification"].startswith("Point 1")
        assert len(detail["assumptions"]) == 5
        assert [r["stage"] for r in detail["usage"]["by_stage"]] == ["initial", "cross_examination", "reassessment"]
        assert detail["usage"]["by_stage"][1]["succeeded"] == 5
        assert len(detail["round_summary"]) == 2  # answers only: round 0 and the round-1 reassessment
