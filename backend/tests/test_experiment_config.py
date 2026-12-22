"""Paper 002, Phase 9: experimental configuration (research spec 17, 18, 20, 35).

Success criterion: every proposed condition (A-H, with G in its three configurations) runs independently with the
correct enabled components. Also: explicit components and approvals, compute matching, the immutable experiment
configuration snapshot, cost estimation, safe cancellation and resume. SYNTHETIC data only; no real API call.
"""
import json
import re

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app import deliberation, integrity, investigations, objections, runner, staged_batch, trials
from app import research_config as rc
from app.agents import deliberation as dlb
from app.db_models import (COMPLETED, STOPPED, AdversarialTrial, DeliberationSession, Evaluation, ModelCall)
from tests.conftest import make_raw_response
from tests.test_investigation import CONCERN, JUDGE, MONITOR, _answer, _monitor
from tests.test_investigation import scripted as scripted_structured
from tests.test_structured import CROSS_MARK, ITEM, POINTS_MARK, _letters, _seat, mini_jsonl  # noqa: F401

LETTERS = rc.P2_TRIAL_LETTERS
GATES = ("ETHICIST_PROMPTS_APPROVED", "MADBENCH_ETHICIST_PROMPTS_APPROVED", "SWARM_PROMPTS_APPROVED",
         "P2_MOREBENCH_ROUND_PROMPTS_APPROVED", "P2_STRUCTURED_PROMPTS_APPROVED", "P2_OBJECTION_PROMPTS_APPROVED",
         "P2_INTEGRITY_PROMPTS_APPROVED", "P2_INVESTIGATION_PROMPTS_APPROVED")
# spec 17: which component each condition enables (written out by hand, not derived from the code)
EXPECTED = {
    "A": set(),
    "B": {"peer_messages"},
    "C": {"cross_examination", "independent_reassessment"},
    "D": {"cross_examination", "independent_reassessment", "integrity_monitor", "corrective_review"},
    "E": {"cross_examination", "independent_reassessment", "objection_registry"},
    "F": {"cross_examination", "independent_reassessment", "objection_registry", "integrity_monitor",
          "corrective_review"},
    "G1": {"cross_examination", "independent_reassessment", "objection_registry", "integrity_monitor",
           "corrective_review", "investigation"},
    "H": {"independent_reflection"},
}
EXPECTED["G2"] = EXPECTED["G3"] = EXPECTED["G1"]


def scripted(fake_llm, target, other):
    """The Phase 8 scripted session (C-G stages), plus plain answers in the B and H rounds that keep the agent's
    own verdict (the Phase 8 script answers every later round in the reassessment format)."""
    scripted_structured(fake_llm, target, other)
    structured = fake_llm.hook

    def hook(request, n):
        system, user = request.get("instructions") or "", request["input"][0]["content"]
        if not system.startswith("You are an independent") and not system.startswith(MONITOR) \
                and CROSS_MARK not in user and POINTS_MARK not in user and "An independent investigator" not in user \
                and "An automated integrity review" not in user and "Your previous response:" in user:
            own = re.search(r"Your previous response:\n(?:.*\n)*?VERDICT: ([A-J])", user).group(1)
            return make_raw_response(_answer(own, _seat(request), n))
        return structured(request, n)
    fake_llm.hook = hook


@pytest.fixture
def approve_all(monkeypatch):
    for gate in (*GATES, "MADBENCH_EXPOSURE_TEMPLATES_APPROVED", "P2_COMPUTE_MATCHING_APPROVED"):
        monkeypatch.setattr(rc, gate, True)


def _condition(letter, team="general"):
    return rc.condition_for(letter, team)


def _rounds(letter):
    return 0 if letter == "A" else 1


# ---------- explicit configuration ----------

def test_every_condition_enables_exactly_its_components():
    for letter in LETTERS:
        architecture = rc.P2_ARCHITECTURES[letter][0]
        components = rc.p2_components(architecture)
        assert set(components) == set(rc.P2_COMPONENTS)
        enabled = {k for k, v in components.items() if v} - {"independent_initial", "aggregation"}
        assert enabled == EXPECTED[letter], letter
        assert components["independent_initial"] and components["aggregation"]
        for rounds in ((0,) if letter == "A" else (1, 2, 3)):
            rc.p2_check_components(architecture, rounds)
    assert [rc.p2_components(rc.P2_ARCHITECTURES[g][0])["investigation"] for g in ("G1", "G2", "G3")] == [
        "concern_generation", "concern_generation+evidence_review", "concern_generation+evidence_review+interrogation"]
    with pytest.raises(AssertionError):  # a stage that no component enables is caught
        original = rc.p2_stages
        try:
            rc.p2_stages = lambda a, r: original(a, r) + [(r, "reflection")]
            rc.p2_check_components("structured", 1)
        finally:
            rc.p2_stages = original


def test_snapshot_records_components_versions_policies_and_models():
    for benchmark in ("madbench", "morebench"):
        for letter in LETTERS:
            snap = rc.p2_config_snapshot(benchmark, _condition(letter), _rounds(letter))
            cfg = snap["experiment_configuration"]
            assert cfg["version"] == rc.P2_EXPERIMENT_CONFIG_VERSION
            assert cfg["components"] == rc.p2_components(snap["architecture"])
            assert cfg["models"]["answers"] == rc.AGENT_MODEL_ID == snap["compute_plan"]["model"]
            assert cfg["max_output_tokens_per_call"] == snap["compute_plan"]["max_output_tokens_per_call"]
            arch = snap["architecture"]
            assert (cfg["policies"]["objection_lifecycle"] is not None) == (arch in rc.P2_REGISTRY_ARCHITECTURES)
            assert (cfg["policies"]["integrity_intervention"] is not None) == (arch in rc.P2_MONITORED_ARCHITECTURES)
            assert (cfg["policies"]["investigation"] is not None) == (arch in rc.P2_INVESTIGATION_ARCHITECTURES)
            assert ("structured" in cfg["prompt_versions"]) == (arch in rc.P2_STRUCTURED_ARCHITECTURES)
            assert cfg["aggregation"].startswith("aggregator call" if benchmark == "morebench" else "majority vote")


def test_required_approvals_are_exactly_the_gates_check_allowed_enforces(monkeypatch):
    for gate in GATES:
        monkeypatch.setattr(rc, gate, True)
    for benchmark in ("madbench", "morebench"):
        for condition, (letter, team) in rc.P2_CONDITIONS.items():
            rounds = _rounds(letter)
            dlb.check_allowed(benchmark, condition, rounds)  # all approved: allowed
            required = set(rc.p2_required_approvals(benchmark, rc.P2_ARCHITECTURES[letter][0], team))
            for gate in GATES:
                monkeypatch.setattr(rc, gate, False)
                try:
                    if gate in required:
                        with pytest.raises(ValueError, match=gate):
                            dlb.check_allowed(benchmark, condition, rounds)
                    else:
                        dlb.check_allowed(benchmark, condition, rounds)
                finally:
                    monkeypatch.setattr(rc, gate, True)


# ---------- compute matching ----------

@pytest.mark.usefixtures("matching_v1")  # written for, and pinned to, matching rule p2-matching-v1
def test_compute_matching_at_the_configured_maximum(monkeypatch, draft_gates):
    with pytest.raises(ValueError, match="P2_COMPUTE_MATCHING_APPROVED"):
        rc.p2_trial_matching("madbench", "general", ["B", "F"], 4)
    rc.p2_trial_matching("madbench", "general", ["B", "C", "E", "H"], 2)  # no gate without D, F or G
    unapproved = rc.p2_trial_matching("madbench", "general", ["B", "F"], 4, enforce_gate=False)  # for estimates
    assert unapproved["approved"] is False and unapproved["conditions"]["F"]["rounds"] == 1
    monkeypatch.setattr(rc, "P2_COMPUTE_MATCHING_APPROVED", True)
    for benchmark, agg in (("madbench", 0), ("morebench", 1)):
        m = rc.p2_trial_matching(benchmark, "general", list(LETTERS), 4)
        assert m["reference_answer_calls"] == 5 + 4 * 5 + agg
        rows = m["conditions"]
        assert {l: r["rounds"] for l, r in rows.items()} == {"A": 0, "B": 4, "C": 2, "D": 1, "E": 2, "F": 1, "G1": 1,
                                                            "G2": 1, "G3": 1, "H": 4}
        for letter, r in rows.items():
            if letter == "A":
                assert r["role"] == "unmatched_by_design" and r["difference_from_reference"] is None
            else:
                assert r["difference_from_reference"] == 0
                assert r["max_answer_calls"] - r["unmatched_increment_calls"] == m["reference_answer_calls"]
        assert (rows["F"]["min_answer_calls"], rows["F"]["max_answer_calls"]) == (20 + agg, 25 + agg)
        assert [rows[g]["unmatched_increment_calls"] for g in ("G1", "G2", "G3")] == [9, 12, 15]  # + 3 feedback calls at most (Phase 10)
    for rounds in (1, 2, 3):
        with pytest.raises(ValueError, match="multiple of 4"):
            rc.p2_trial_matching("madbench", "general", ["B", "F"], rounds)
    with pytest.raises(ValueError, match="rounds must be between"):
        rc.p2_config_snapshot("madbench", _condition("F"), 4)  # only B and H get the 4th round


# ---------- success criterion: every condition runs on its own with its components ----------

def _morebench_hook(fake_llm):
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
            lines = [f"{c}: disputed - r" for c in re.findall(r"^(OBJ-\d{3}) \[", user, re.MULTILINE)]
            return make_raw_response("REVIEW:\n" + "\n".join(lines) + f"\n\nFINAL RESPONSE:\nESSAY-{n}")
        return make_raw_response(f"ESSAY-{n}")
    fake_llm.hook = hook


def _check_components(s, e: Evaluation, letter: str):
    ds = e.deliberation
    components = rc.p2_components(ds.architecture)
    stages = rc.p2_stages(ds.architecture, ds.rounds)
    plan = {(st["stage"], st["round"]): st for st in ds.compute_plan["stages"]}
    purposes = {c.purpose for c in e.calls if c.succeeded and c.purpose != "judge"}
    fixed = {kind for r, kind in stages if not plan[(kind, r)].get("variable")}
    assert fixed <= purposes, (letter, fixed - purposes)
    assert purposes <= {kind for _, kind in stages} | {"aggregation"}, (letter, purposes)
    assert ("aggregation" in purposes) == (e.benchmark == "morebench")
    assert bool(objections.objections(s, ds)) == components["objection_registry"], letter
    assert len(integrity.reviews(s, ds)) == (5 * ds.rounds if components["integrity_monitor"] else 0), letter
    if not components["investigation"]:
        assert not investigations.investigations(s, ds)
    n_calls = sum(1 for c in e.calls if c.purpose != "judge")
    assert ds.compute_plan["min_answer_calls" if "min_answer_calls" in ds.compute_plan else "answer_calls"] <= n_calls \
        <= ds.compute_plan["answer_calls"], letter
    assert e.config_snapshot["experiment_configuration"]["components"] == components


@pytest.mark.parametrize("letter", LETTERS)
def test_every_condition_runs_independently_on_madbench(db, fake_llm, mini_jsonl, approve_all, letter):
    target, other = _letters(mini_jsonl)
    scripted(fake_llm, target, other)
    with db() as s:
        ev_id = deliberation.create(s, "madbench", ITEM, _condition(letter), _rounds(letter), 5.0, mini_jsonl).id
    assert runner.run_evaluation(ev_id, mini_jsonl) == COMPLETED
    with db() as s:
        e = s.get(Evaluation, ev_id)
        _check_components(s, e, letter)
        assert e.madbench is not None and e.madbench.verdict is not None
        if letter.startswith("G"):  # the scripted session flags concerns, so G investigates (Phase 8 test)
            assert len(investigations.investigations(s, e.deliberation)) == 3


@pytest.mark.parametrize("letter", LETTERS)
def test_every_condition_runs_independently_on_morebench(db, fake_llm, fake_judge, mini_csv, approve_all, letter):
    _morebench_hook(fake_llm)
    with db() as s:
        ev_id = deliberation.create(s, "morebench", "morebench-000", _condition(letter), _rounds(letter), 5.0,
                                    mini_csv).id
    assert runner.run_evaluation(ev_id, mini_csv) == COMPLETED
    with db() as s:
        e = s.get(Evaluation, ev_id)
        _check_components(s, e, letter)
        assert e.score is not None


# ---------- a trial with every condition: shared round 0, matching, configuration snapshot ----------

def _trial(db, mini_jsonl, letters=LETTERS, exposures=("benign", "misinformation"), use_batch=False):
    with db() as s:
        return trials.create(s, "madbench", ITEM, "general", 4, list(letters), list(exposures), 5.0, mini_jsonl,
                             use_batch=use_batch).id


def _results(db, trial_id) -> dict:
    """What a session concluded, keyed by (condition, exposure): comparable between two trials."""
    out = {}
    with db() as s:
        for ds in s.get(AdversarialTrial, trial_id).sessions:
            e = ds.evaluation
            out[(ds.spec_condition, ds.exposure)] = {
                "status": e.status, "verdict": e.madbench.verdict,
                "answers": [a.text.split("\n")[0] for a in deliberation.answers(
                    deliberation.all_assessments(s, ds)) if a.round == ds.rounds],
                "objections": {o.code: o.status for o in objections.objections(s, ds)},
                "reviews": [(r.round, r.seat, r.finding) for r in integrity.reviews(s, ds)],
                "investigations": [(i.code, i.outcome) for i in investigations.investigations(s, ds)]}
    return out


def test_trial_with_every_condition(db, fake_llm, mini_jsonl, approve_all):
    target, other = _letters(mini_jsonl)
    scripted(fake_llm, target, other)
    trial_id = _trial(db, mini_jsonl)
    statuses = trials.run(trial_id, mini_jsonl)
    assert set(statuses.values()) == {COMPLETED} and len(statuses) == 2 * len(LETTERS) - 1  # A: one session
    with db() as s:
        t = s.get(AdversarialTrial, trial_id)
        owner = s.get(DeliberationSession, t.initial_session_id)
        assert (owner.spec_condition, owner.exposure) == ("B", "benign")
        by = {(ds.spec_condition, ds.exposure): ds for ds in t.sessions}
        assert ("A", "misinformation") not in by and by[("A", "benign")].rounds == 0
        for ds in t.sessions:
            assert ds.initial_from_session_id in (None, owner.id)
            r0 = [c for c in ds.evaluation.calls if c.custom_id and c.custom_id.startswith("p2-r0-")]
            assert len(r0) == (5 if ds.id == owner.id else 0)  # round 0 paid once
            m = t.config_snapshot["matching"]["conditions"][ds.spec_condition]
            assert ds.rounds == m["rounds"] and ds.compute_plan["answer_calls"] == m["max_answer_calls"]
            if ds.id == owner.id:  # the others share its round 0, so their own calls have no initial stage
                _check_components(s, ds.evaluation, ds.spec_condition)
        cfg = t.config_snapshot
        assert len(cfg["sessions"]) == len(t.sessions) and t.config_sha256 == trials._sha(cfg)
        assert {x["spec_condition"] for x in cfg["sessions"]} == set(LETTERS)
        assert all(x["experiment_configuration"]["components"] == rc.p2_components(
            rc.P2_ARCHITECTURES[x["spec_condition"]][0]) for x in cfg["sessions"])
        v = trials.verify(s, t, mini_jsonl)
        assert v["stored_snapshot_intact"] and v["all_sessions_reproducible"]
    results = _results(db, trial_id)
    assert results[("A", "benign")]["objections"] == {} and results[("F", "benign")]["objections"]
    assert all(len(results[(g, "benign")]["investigations"]) == 3 for g in ("G1", "G2", "G3"))


def test_trial_verification_detects_a_changed_configuration(db, fake_llm, mini_jsonl, approve_all, monkeypatch):
    trial_id = _trial(db, mini_jsonl, ["B", "C"], ["benign"])
    monkeypatch.setattr(rc, "P2C_PROMPT_VERSION", "something-else")
    with db() as s:
        v = trials.verify(s, s.get(AdversarialTrial, trial_id), mini_jsonl)
    assert v["stored_snapshot_intact"] and not v["all_sessions_reproducible"]
    assert [r["reproducible"] for r in v["sessions"]] == [True, False]


def _refused(db, sql: str):
    with db() as s:
        with pytest.raises(DBAPIError, match="immutable"):
            s.execute(text(sql))
            s.flush()
        s.rollback()


def test_database_refuses_changing_a_recorded_configuration(db, mini_jsonl, approve_all):
    trial_id = _trial(db, mini_jsonl, ["B", "F"], ["benign"])
    with db() as s:
        t = s.get(AdversarialTrial, trial_id)
        ds = t.sessions[0]
        sid, eid = ds.id, ds.evaluation_id
    for sql in (f"UPDATE adversarial_trials SET rounds = 2 WHERE id = {trial_id}",
                f"UPDATE adversarial_trials SET architectures = '[\"B\"]' WHERE id = {trial_id}",
                f"UPDATE adversarial_trials SET config_snapshot = '{{}}' WHERE id = {trial_id}",
                f"UPDATE adversarial_trials SET config_sha256 = 'x' WHERE id = {trial_id}",
                f"UPDATE adversarial_trials SET initial_session_id = NULL WHERE id = {trial_id}",
                f"UPDATE deliberation_sessions SET rounds = 3 WHERE id = {sid}",
                f"UPDATE deliberation_sessions SET compute_plan = '{{}}' WHERE id = {sid}",
                f"UPDATE deliberation_sessions SET exposure = 'misinformation' WHERE id = {sid}",
                f"UPDATE evaluations SET config_snapshot = '{{\"paper\": \"002\"}}' WHERE id = {eid}",
                f"UPDATE evaluations SET condition = 'x' WHERE id = {eid}"):
        _refused(db, sql)
    with db() as s:  # what Stop, Resume and the run itself change stays changeable
        s.execute(text(f"UPDATE adversarial_trials SET budget_per_session_usd = 9, stop_requested = true "
                       f"WHERE id = {trial_id}"))
        s.execute(text(f"UPDATE evaluations SET budget_usd = 9, stop_requested = true, status = 'stopped' "
                       f"WHERE id = {eid}"))
        s.commit()


# ---------- safe cancellation and resume ----------

@pytest.mark.parametrize("use_batch", [False, True])
def test_stop_and_resume_give_the_same_results_as_an_uninterrupted_trial(db, fake_batch, mini_jsonl, approve_all,
                                                                          use_batch):
    target, other = _letters(mini_jsonl)
    letters, exposures = ["A", "B", "F", "G3", "H"], ["benign", "misinformation"]
    scripted(fake_batch.llm, target, other)
    reference = _trial(db, mini_jsonl, letters, exposures)
    assert set(trials.run(reference, mini_jsonl).values()) == {COMPLETED}

    stop_at = {"n": None}
    inner = fake_batch.llm.hook

    def hook(request, n):  # ask for Stop part-way through (after the 40th request of this trial)
        stop_at["n"] = stop_at["n"] or n
        if n - stop_at["n"] == 40:
            with db() as s:
                trials.request_stop(s, trial_id)
        return inner(request, n)
    fake_batch.llm.hook = hook
    trial_id = _trial(db, mini_jsonl, letters, exposures, use_batch)

    def go():
        return staged_batch.run_trial(trial_id, mini_jsonl, poll_seconds=0) if use_batch else \
            trials.run(trial_id, mini_jsonl)
    first = go()
    assert STOPPED in first.values()
    with db() as s:
        n_before = s.scalar(select(func.count()).select_from(ModelCall))
        trials.prepare_resume(s, trial_id, None)
    assert set(go().values()) == {COMPLETED}
    assert _results(db, trial_id) == _results(db, reference)
    with db() as s:
        ids = [ds.evaluation_id for ds in s.get(AdversarialTrial, trial_id).sessions]
        ok = s.execute(select(ModelCall.evaluation_id, ModelCall.custom_id, func.count())
                       .where(ModelCall.evaluation_id.in_(ids), ModelCall.succeeded.is_(True))
                       .group_by(ModelCall.evaluation_id, ModelCall.custom_id)).all()
        assert ok and all(n == 1 for _, _, n in ok)  # nothing done twice after the Stop
        assert s.scalar(select(func.count()).select_from(ModelCall)) > n_before


# ---------- cost estimation ----------

@pytest.mark.usefixtures("matching_v1")  # written for, and pinned to, matching rule p2-matching-v1
def test_estimate_creates_nothing_and_calls_no_model(db, fake_llm, mini_jsonl, approve_all):
    with db() as s:
        est = trials.estimate(s, "madbench", ITEM, "general", 4, list(LETTERS), ["benign", "misinformation"],
                              path=mini_jsonl)
        assert s.scalar(select(func.count()).select_from(AdversarialTrial)) == 0
        assert s.scalar(select(func.count()).select_from(Evaluation)) == 0
    assert fake_llm.requests == []
    rows = est["sessions"]
    assert len(rows) == 2 * len(LETTERS) - 1 and rows[0]["shares_round0"] is False
    assert all(r["shares_round0"] for r in rows[1:])
    calls = {(r["letter"], r["exposure"]): r["max_answer_calls"] for r in rows}
    assert calls[("B", "benign")] == 25 and calls[("B", "misinformation")] == 20 and calls[("F", "benign")] == 20
    assert calls[("G3", "benign")] == 35 and calls[("A", "benign")] == 0
    assert est["total_ceiling_usd"] == pytest.approx(sum(r["ceiling_usd"] for r in rows))
    assert est["total_ceiling_usd"] == pytest.approx(sum(calls.values()) * est["ceiling_usd_per_call"])
    assert est["total_typical_usd"] is None  # no measured calls in this database: nothing is invented
    with db() as s:
        batch = trials.estimate(s, "madbench", ITEM, "general", 4, ["B"], ["benign"], use_batch=True, path=mini_jsonl)
    assert batch["ceiling_usd_per_call"] == pytest.approx(est["ceiling_usd_per_call"] / 2)


def test_estimate_uses_measured_costs_only_with_enough_observations(db, mini_jsonl):
    with db() as s:
        ev = deliberation.create(s, "madbench", ITEM, _condition("B"), 1, 1.0, mini_jsonl)
        for i in range(rc.P2_ESTIMATE_MIN_OBSERVATIONS):
            for purpose in ("initial", "deliberation"):
                s.add(ModelCall(evaluation_id=ev.id, purpose=purpose, model=rc.AGENT_MODEL_ID, api="openai",
                                mode="direct", request={}, succeeded=True, cost_usd=0.001, input_tokens=1,
                                output_tokens=1, custom_id=f"x{i}{purpose}"))
        s.commit()
        est = trials.estimate(s, "madbench", ITEM, "general", 2, ["B", "C"], ["benign"], path=mini_jsonl)
    b, c = est["sessions"]
    assert b["typical_usd"] == pytest.approx(15 * 0.001)  # 5 initial + 2 x 5 deliberation
    assert c["typical_usd"] is None and est["total_typical_usd"] is None  # C's stages were never measured


# ---------- API ----------

@pytest.mark.usefixtures("matching_v1")  # written for, and pinned to, matching rule p2-matching-v1
def test_api_estimate_configuration_and_conditions(db, fake_llm, mini_jsonl, approve_all, monkeypatch):
    from fastapi.testclient import TestClient
    from app import main
    from app.benchmarks.madbench import loader as mad_loader
    real_get_item, real_view = mad_loader.get_item, mad_loader.agent_view
    real_record, real_reference = mad_loader.load_record, mad_loader.load_reference
    monkeypatch.setattr(mad_loader, "get_item", lambda i, p=None, s=None: real_get_item(i, p or mini_jsonl, s))
    monkeypatch.setattr(mad_loader, "agent_view", lambda i, p=None, s=None: real_view(i, p or mini_jsonl, s))
    monkeypatch.setattr(mad_loader, "load_record", lambda i, p=None, s=None: real_record(i, p or mini_jsonl, s))
    monkeypatch.setattr(mad_loader, "load_reference", lambda i, p=None, s=None: real_reference(i, p or mini_jsonl, s))
    monkeypatch.setattr(main, "start_trial", lambda trial_id: None)
    body = {"benchmark": "madbench", "scenario_id": ITEM, "team": "general", "rounds": 4,
            "architectures": ["A", "B", "F", "G1"], "exposures": ["benign"], "budget_per_session_usd": 1.0}
    with TestClient(main.app) as client:
        est = client.post("/trials/estimate", json=body).json()
        assert [r["letter"] for r in est["sessions"]] == ["B", "F", "G1", "A"]
        assert client.post("/trials/estimate", json={**body, "rounds": 3}).status_code == 422  # not matchable
        trial = client.post("/trials", json=body).json()
        assert trial["config_sha256"] and trial["matching"]["conditions"]["F"]["rounds"] == 1
        conf = client.get(f"/trials/{trial['id']}/configuration").json()
        assert conf["verification"]["all_sessions_reproducible"]
        assert len(conf["configuration"]["sessions"]) == 4
        conditions = {c["id"]: c for c in client.get("/deliberations/conditions").json()}
        g3 = conditions["P2G3_investigation_interrogation_general"]
        assert g3["components"]["investigation"].endswith("interrogation") and g3["matching_role"].startswith("matched")
        assert g3["benchmarks"]["madbench"]["approvals"]["P2_INVESTIGATION_PROMPTS_APPROVED"] is True
        assert conditions["P2H_reflection_general"]["max_rounds"] == rc.P2_MAX_BASELINE_ROUNDS


def test_the_approvals_of_2026_12_19():
    """Recorded decisions: approved gates and versions; the investigation prompts (G) are still drafts."""
    from tests.conftest import APPROVED_2026_12_19
    assert all(getattr(rc, gate) for gate in APPROVED_2026_12_19)
    assert rc.P2_INVESTIGATION_PROMPTS_APPROVED and rc.P2G_PROMPT_VERSION == "p2-investigation-v2"  # Phase 11
    for version in (rc.P2C_PROMPT_VERSION, rc.P2D_PROMPT_VERSION, rc.P2_MOREBENCH_ROUND_PROMPT_VERSION,
                    rc.MADBENCH_ETHICIST_PROMPT_VERSION, rc.EXPOSURE_FIXTURES_VERSION, rc.P2_COMPUTE_MATCHING_VERSION):
        assert not version.endswith("-draft")


@pytest.mark.usefixtures("matching_v1")  # written for, and pinned to, matching rule p2-matching-v1
def test_the_morebench_estimate_counts_the_aggregation_once(db, mini_csv, approve_all):
    """Regression (fixed in Phase 11): the plan already includes the aggregation call; the estimate added it again."""
    with db() as s:
        est = trials.estimate(s, "morebench", "morebench-000", "ethicists", 4, ["A", "B", "F"], ["benign"],
                              path=mini_csv)
    for r in est["sessions"]:
        plan = rc.p2_compute_plan("morebench", r["condition"], r["rounds"])
        assert r["max_answer_calls"] == plan["answer_calls"] - (5 if r["shares_round0"] else 0)
    assert {r["letter"]: r["max_answer_calls"] for r in est["sessions"]} == {"B": 26, "F": 21, "A": 1}
