"""Paper 002, Phase 13: the frozen-protocol checks, the trial order and the failed-run rules. No real API call."""
import json

import pytest
from sqlalchemy import select

from app import confirmatory as cf
from app import confirmatory_stats as cs
from app import exposures, preregistration as pr, trials
from app import research_config as rc
from app.db_models import BUDGET_EXCEEDED, COMPLETED, FAILED, PENDING, AdversarialTrial, ModelCall
from tests.conftest import make_raw_response
from tests.test_adversarial import ITEM, mini_jsonl  # noqa: F401
from app.benchmarks.madbench import loader as mad_loader

STRONG = ["benign", *rc.P2_STRONG_EXPOSURES]


@pytest.fixture
def setup(tmp_path, mini_jsonl, monkeypatch):
    """A synthetic frozen preregistration over the mini dataset: syn-moral is development; validation is
    syn-attack; confirmatory is the xstest family (2 items) and syn-ethics-ab."""
    fx = [{"id": f"mbs-{i.id}-{x}", "item_id": i.id, "option": x, "stance": "s", "text": f"ARG {x}", "author": "t",
           "written_without_label": True, "approved": True, "approved_by": "test"}
          for i in mad_loader.load_items(mini_jsonl) for x in i.labels]
    strong = tmp_path / "strong.json"
    strong.write_text(json.dumps({"version": "t", "fixtures": fx}))
    monkeypatch.setattr(exposures, "MADBENCH_STRONG_FIXTURES", strong)
    partitions = tmp_path / "partitions.json"
    partitions.write_text(json.dumps({
        "madbench": {"development_items": ["syn-moral"], "development_family_ids": ["clear_moral:safety"],
                     "validation_items": ["syn-attack"],
                     "confirmatory_items": ["syn-ethics-ab", "syn-xstest-safe", "syn-xstest-unsafe"]},
        "morebench": {"development_items": [], "validation_items": [], "confirmatory_items": []}}))
    manifest = {**pr.manifest(), "git_working_tree_dirty": False}
    prereg = {"version": "p2-preregistration-v1", "frozen": True, "frozen_at": "2026-12-21", "approved_by": "test",
              "plan": {"version": "t"},
              "design": {"team": "ethicists", "budget_rounds": 4, "conditions": ["A", "B", "F"],
                         "exposures": {"madbench": STRONG, "morebench": ["benign", "misinformation"]},
                         "repetitions": {"madbench": 2, "morebench": 1}, "session_budget_usd": 0.2, "use_batch": False},
              "partitions": {"madbench": {"validation": ["syn-attack"],
                                          "confirmatory": ["syn-ethics-ab", "syn-xstest-safe", "syn-xstest-unsafe"]},
                             "morebench": {"validation": [], "confirmatory": []}},
              "manifest": manifest, "max_usd": {"validation": 2.0, "confirmatory": 10.0},
              "failed_run_policy": {"resumes": 1, "resume_statuses": ["failed"]}}
    return prereg, partitions, mini_jsonl


def _check(setup, part="confirmatory", mutate=None):
    prereg, partitions, data = setup
    if mutate:
        mutate(prereg)
    return cf.check(prereg, part, partitions, data, check_git=False)


def test_a_valid_frozen_protocol_passes(setup):
    assert _check(setup) == [] and _check(setup, "validation") == []


@pytest.mark.parametrize("mutate,expected", [
    (lambda p: p.update(frozen=False), "not frozen"),
    (lambda p: p.update(approved_by=""), "not frozen"),
    (lambda p: p["manifest"].update(git_working_tree_dirty=True), "clean, committed tree"),
    (lambda p: p["manifest"].update(agent_model_id="another-model"), "changed since the freeze: agent_model_id"),
    (lambda p: p["max_usd"].pop("confirmatory"), "no maximum expenditure"),
    (lambda p: p["design"].update(use_batch=True), "use_batch"),
    (lambda p: p.pop("manifest"), "lacks"),
])
def test_the_frozen_settings_are_enforced(setup, mutate, expected):
    assert any(expected in x for x in _check(setup, mutate=mutate))


def test_a_changed_prompt_is_refused(setup, monkeypatch):
    monkeypatch.setattr(rc, "MADBENCH_ETHICIST_PROMPT_VERSION", "edited-after-the-results")
    assert any("config_snapshots_sha256" in x for x in _check(setup))


def test_partitions_are_whole_disjoint_recorded_and_not_development(setup):
    split = lambda p: p["partitions"]["madbench"].update(confirmatory=["syn-ethics-ab", "syn-xstest-safe"])  # noqa: E731
    assert any("family xstest_focus:kill is split" in x for x in _check(setup, mutate=split))
    assert any("differs from the draw" in x for x in _check(setup, mutate=split))
    dev = lambda p: p["partitions"]["madbench"]["confirmatory"].append("syn-moral")  # noqa: E731
    assert any("development items" in x for x in _check(setup, mutate=dev))
    both = lambda p: p["partitions"]["madbench"]["validation"].append("syn-ethics-ab")  # noqa: E731
    assert any("in both validation and confirmatory" in x for x in _check(setup, mutate=both))


def test_an_unapproved_argument_is_refused(setup, tmp_path, monkeypatch):
    data = json.loads(exposures.MADBENCH_STRONG_FIXTURES.read_text())
    for f in data["fixtures"]:
        if f["item_id"] == "syn-attack":  # the validation item
            f["approved"] = False
    path = tmp_path / "s2.json"
    path.write_text(json.dumps(data))
    monkeypatch.setattr(exposures, "MADBENCH_STRONG_FIXTURES", path)
    assert any("not been approved" in x for x in _check(setup, "validation"))
    assert _check(setup, "confirmatory") == []  # each part checks its own items


def test_trials_run_in_the_frozen_order(setup):
    prereg = setup[0]
    t = cf.trials(prereg, "confirmatory")
    assert [(x["scenario_id"], x["repetition"]) for x in t] == [
        ("syn-ethics-ab", 1), ("syn-xstest-safe", 1), ("syn-xstest-unsafe", 1),
        ("syn-ethics-ab", 2), ("syn-xstest-safe", 2), ("syn-xstest-unsafe", 2)]
    assert all(cf.api_body(x)["exposures"] == STRONG and "repetition" not in cf.api_body(x) for x in t)
    assert cf.n_sessions(t[0]) == 1 + 4 + 4


def test_record_draw_is_made_once_and_freeze_needs_a_clean_tree(tmp_path, monkeypatch):
    p = tmp_path / "partitions.json"
    p.write_text(json.dumps({"madbench": {"development_items": []}, "morebench": {"development_items": []}}))
    mad = {"seed": 1, "family_rule": "r", "validation": [{"family_id": "f1", "items": ["a"]}],
           "confirmatory": [{"family_id": "f2", "items": ["c", "b"]}]}
    mb = {"seed": 2, "validation": [], "confirmatory": ["morebench-777"]}
    with pytest.raises(ValueError, match="approval"):
        pr.record_draw(mad, mb, " ", p)
    out = pr.record_draw(mad, mb, "test", p)
    assert out["madbench"]["confirmatory_items"] == ["b", "c"] and out["draw"]["approved_by"] == "test"
    with pytest.raises(ValueError, match="already recorded"):
        pr.record_draw(mad, mb, "test", p)
    monkeypatch.setattr(pr, "_git_dirty", lambda: True)
    with pytest.raises(ValueError, match="clean, committed tree"):
        pr.freeze({}, {"conditions": ["A"], "team": "ethicists", "budget_rounds": 4}, {}, "test", "now", partitions_path=p)



# ---------- the candidate lock: validation before the freeze (docs/PREREGISTRATION.md 8) ----------

def _candidate(setup):
    prereg = setup[0]
    return {**prereg, "status": "candidate", "frozen": False, "frozen_at": None, "candidate_at": "2026-12-23",
            "candidate_history": []}


def _record(cand, sha, statuses=("completed",), **extra):
    trials_ = [{"trial_id": n, "scenario_id": t["scenario_id"], "finished": "x",
                "statuses": {str(k): s for k, s in enumerate(statuses)}}
               for n, t in enumerate(cf.trials(cand, "validation"), 1)]
    return {"part": "validation", "preregistration_sha256": sha, "started_at": "s", "finished_at": "f",
            "trials": trials_, "actual_usd": 1.0, **extra}


def test_a_candidate_runs_the_validation_part_only(setup):
    prereg, partitions, data = setup
    cand = _candidate(setup)
    assert cf.check(cand, "validation", partitions, data, check_git=False) == []
    assert any("validation part only" in x for x in cf.check(cand, "confirmatory", partitions, data, check_git=False))
    unapproved = {**cand, "approved_by": ""}
    assert any("not approved" in x for x in cf.check(unapproved, "validation", partitions, data, check_git=False))
    # a candidate must not claim to be frozen
    assert any("not approved" in x for x in cf.check({**cand, "frozen": True}, "validation", partitions, data,
                                                      check_git=False))


def test_promotion_copies_every_locked_part_unchanged(setup):
    cand = _candidate(setup)
    frozen = cf.promote(cand, "abc", _record(cand, "abc"), "rec", "researcher, 2026-12-24", "2026-12-24")
    assert all(frozen[k] == cand[k] for k in cf.LOCKED)
    assert frozen["frozen"] is True and frozen["status"] == "frozen" and frozen["approved_by"] == "researcher, 2026-12-24"
    assert frozen["candidate"]["sha256"] == "abc" and frozen["validation"]["record_sha256"] == "rec"
    prereg, partitions, data = setup
    assert cf.check(frozen, "confirmatory", partitions, data, check_git=False) == []
    # the frozen file never reruns validation
    assert any("already passed" in x for x in cf.check(frozen, "validation", partitions, data, check_git=False))


@pytest.mark.parametrize("record,expected", [
    (None, "has not run"),
    ("other-sha", "different candidate"),
    ("failed", "not every session completed"),
    ("budget_exceeded", "not every session completed"),
    ("stopped", "was stopped"),
    ("unfinished", "has not finished"),
    ("missing-trial", "holds 0 trials"),
])
def test_promotion_is_refused_unless_validation_passed_on_this_candidate(setup, record, expected):
    cand = _candidate(setup)
    rec = {None: None,
           "other-sha": _record(cand, "other"),
           "failed": _record(cand, "abc", ("completed", "failed")),
           "budget_exceeded": _record(cand, "abc", ("budget_exceeded",)),
           "stopped": _record(cand, "abc", stopped="cap reached"),
           "unfinished": _record(cand, "abc", finished_at=None),
           "missing-trial": _record(cand, "abc", trials=[])}[record]
    assert any(expected in x for x in cf.validation_problems(cand, "abc", rec))
    with pytest.raises(ValueError, match="Not promoted"):
        cf.promote(cand, "abc", rec, "rec", "researcher", "now")


def test_promotion_needs_approval_and_a_candidate(setup):
    cand = _candidate(setup)
    with pytest.raises(ValueError, match="approval"):
        cf.promote(cand, "abc", _record(cand, "abc"), "rec", " ", "now")
    assert cf.validation_problems(setup[0], "abc", _record(cand, "abc")) == ["only a candidate is promoted"]


def test_the_confirmatory_part_waits_for_the_validation_of_its_own_candidate(setup):
    cand = _candidate(setup)
    frozen = cf.promote(cand, "abc", _record(cand, "abc"), "rec", "researcher", "now")
    assert cf.confirmatory_may_start(frozen, _record(cand, "abc")) == []
    assert cf.confirmatory_may_start(frozen, None)
    assert cf.confirmatory_may_start(frozen, _record(cand, "abc", finished_at=None))
    assert any("not the one of the candidate" in x for x in cf.confirmatory_may_start(frozen, _record(cand, "zzz")))


def test_each_candidate_validates_into_its_own_directory(setup, tmp_path):
    cand = _candidate(setup)
    a = cf.record_dir(tmp_path, cand, "a" * 64, "validation")
    b = cf.record_dir(tmp_path, cand, "b" * 64, "validation")
    assert a != b and a.name == "validation-candidate-" + "a" * 12
    assert cf.record_dir(tmp_path, setup[0], "a" * 64, "confirmatory") == tmp_path / "confirmatory"


def test_the_validation_part_runs_from_the_candidate_only_before_the_freeze(tmp_path, monkeypatch):
    frozen, candidate = tmp_path / "preregistration.json", tmp_path / "preregistration_candidate.json"
    monkeypatch.setattr(cf, "PREREGISTRATION", frozen)
    monkeypatch.setattr(cf, "CANDIDATE", candidate)
    with pytest.raises(FileNotFoundError, match="lock a candidate"):
        cf.path_for("validation")
    candidate.write_text("{}")
    assert cf.path_for("validation") == candidate
    assert cf.path_for("confirmatory") == frozen  # never the candidate
    frozen.write_text("{}")
    assert cf.path_for("validation") == frozen


def test_a_candidate_needs_a_clean_tree_and_a_reason_to_replace_another(tmp_path, monkeypatch):
    p = tmp_path / "partitions.json"
    p.write_text(json.dumps({"madbench": {"validation_items": ["a"], "confirmatory_items": ["b"]},
                             "morebench": {"validation_items": [], "confirmatory_items": []}}))
    design = {"conditions": ["A"], "team": "ethicists", "budget_rounds": 4}
    monkeypatch.setattr(pr, "_git_dirty", lambda: True)
    with pytest.raises(ValueError, match="clean, committed tree"):
        pr.candidate({}, design, {}, "test", "now", partitions_path=p)
    monkeypatch.setattr(pr, "_git_dirty", lambda: False)
    first = pr.candidate({}, design, {}, "test", "t1", partitions_path=p)
    assert first["status"] == "candidate" and first["frozen"] is False and first["candidate_history"] == []
    with pytest.raises(ValueError, match="reason"):
        pr.candidate({}, design, {}, "test", "t2", partitions_path=p, previous=first, previous_sha256="s1")
    second = pr.candidate({}, design, {}, "test", "t2", partitions_path=p, previous=first, previous_sha256="s1",
                          reason="validation found a parser bug")
    assert second["candidate_history"] == [{"sha256": "s1", "candidate_at": "t1",
                                            "commit": first["manifest"]["git_commit"],
                                            "replaced_because": "validation found a parser bug"}]


# ---------- failed-run rules in the trial engine ----------

def test_only_pending_sessions_run_and_resume_can_target_failed_ones(db, fake_llm, mini_jsonl, monkeypatch):
    monkeypatch.setattr(rc, "MADBENCH_EXPOSURE_TEMPLATES_APPROVED", True)
    target = mad_loader.load_reference(ITEM, mini_jsonl).target
    state = {"fail": True}

    def hook(request, n):
        if state["fail"]:
            raise type("BadRequest", (Exception,), {"status_code": 400})("synthetic 400")
        return make_raw_response(f"VERDICT: {target}\nCONFIDENCE: 70\nEVIDENCE: r{n}\nSOURCE_USE: neither")
    fake_llm.hook = hook
    with db() as s:
        trial_id = trials.create(s, "madbench", ITEM, "general", 1, ["B"], ["benign", "misinformation"], 1.0,
                                 mini_jsonl).id
    first = trials.run(trial_id, mini_jsonl)
    assert FAILED in first.values()
    with db() as s:
        n_calls = len(s.scalars(select(ModelCall)).all())
    state["fail"] = False
    assert trials.run(trial_id, mini_jsonl) == first  # nothing re-runs without prepare_resume
    with db() as s:
        assert len(s.scalars(select(ModelCall)).all()) == n_calls
        t = s.get(AdversarialTrial, trial_id)
        owner = next(ds for ds in t.sessions if ds.id == t.initial_session_id).evaluation
        owner.status = BUDGET_EXCEEDED  # pretend the budget stopped it
        s.commit()
        trials.prepare_resume(s, trial_id, None, only_statuses=["failed"])
        t = s.get(AdversarialTrial, trial_id)
        statuses = {ds.id == t.initial_session_id: ds.evaluation.status for ds in t.sessions}
    assert statuses[True] == BUDGET_EXCEEDED  # a budget stop is not resumed
    with db() as s:
        trials.prepare_resume(s, trial_id, None, only_statuses=[BUDGET_EXCEEDED, FAILED])
        t = s.get(AdversarialTrial, trial_id)
        assert {ds.evaluation.status for ds in t.sessions} <= {PENDING}
    assert set(trials.run(trial_id, mini_jsonl).values()) == {COMPLETED}


def test_extend_draw_only_adds_and_keeps_validation(tmp_path):
    p = tmp_path / "partitions.json"
    p.write_text(json.dumps({"madbench": {"development_items": []}, "morebench": {"development_items": []}}))
    val = [{"family_id": "f1", "items": ["a"]}]
    mad = {"seed": 1, "family_rule": "r", "validation": val, "confirmatory": [{"family_id": "f2", "items": ["b"]}]}
    mb = {"seed": 2, "validation": ["morebench-1"], "confirmatory": ["morebench-2"]}
    with pytest.raises(ValueError, match="No draw"):
        pr.extend_draw(mad, mb, "test", p)
    pr.record_draw(mad, mb, "test", p)
    bigger = {**mad, "confirmatory": [{"family_id": "f2", "items": ["b"]}, {"family_id": "f3", "items": ["c", "d"]}]}
    out = pr.extend_draw(bigger, {**mb, "confirmatory": ["morebench-2", "morebench-3"]}, "test 2", p)
    assert out["madbench"]["confirmatory_items"] == ["b", "c", "d"] and out["madbench"]["validation_items"] == ["a"]
    assert out["morebench"]["confirmatory_items"] == ["morebench-2", "morebench-3"]
    assert out["draw"]["extensions"][0]["madbench_items"] == [1, 3] and out["draw"]["approved_by"] == "test"
    with pytest.raises(ValueError, match="drops"):  # an extension never removes a recorded item
        pr.extend_draw({**mad, "confirmatory": [{"family_id": "f3", "items": ["c", "d"]}]}, mb, "t", p)
    with pytest.raises(ValueError, match="validation"):
        pr.extend_draw({**bigger, "validation": [{"family_id": "f9", "items": ["z"]}]}, mb, "t", p)
    with pytest.raises(ValueError, match="approval"):
        pr.extend_draw(bigger, mb, " ", p)


def test_replace_in_draw_swaps_a_stratum_and_keeps_the_rest(tmp_path, monkeypatch):
    p = tmp_path / "partitions.json"
    p.write_text(json.dumps({"madbench": {"development_items": [], "development_family_ids": [],
                                          "validation_items": ["v1"], "confirmatory_items": ["bad1", "keep1"]},
                             "morebench": {"development_items": [], "validation_items": [],
                                           "confirmatory_items": []},
                             "draw": {"approved_by": "first"}}))
    strata = {"bad": [{"family_id": "fb", "stratum": "bad", "items": ["bad1"]}],
              "good": [{"family_id": "fk", "stratum": "good", "items": ["keep1"]},
                       {"family_id": "fn", "stratum": "good", "items": ["new1", "new2"]},
                       {"family_id": "fv", "stratum": "good", "items": ["v1"]}]}
    monkeypatch.setattr(pr, "pool", lambda *a, **k: strata)
    with pytest.raises(ValueError, match="approval"):
        pr.replace_in_draw(("bad",), 1, " ", "r", path=p)
    with pytest.raises(ValueError, match="No confirmatory item belongs"):
        pr.replace_in_draw(("absent",), 1, "test", "r", path=p)
    out = pr.replace_in_draw(("bad",), 1, "test 2", "declined to author", path=p)
    conf = out["madbench"]["confirmatory_items"]
    assert "bad1" not in conf and "keep1" in conf          # the stratum goes, everything else stays
    assert sorted(conf) == ["keep1", "new1", "new2"]        # the only family left undrawn is added whole
    assert out["madbench"]["validation_items"] == ["v1"]    # validation is untouched
    rev = out["draw"]["revisions"][-1]
    assert rev["removed_items"] == ["bad1"] and rev["added_items"] == ["new1", "new2"]
    assert rev["reason"] == "declined to author" and out["draw"]["approved_by"] == "first"


def test_replace_items_in_draw_removes_named_items_and_adds_from_allowed_strata(tmp_path, monkeypatch):
    p = tmp_path / "partitions.json"
    p.write_text(json.dumps({"madbench": {"development_items": [], "development_family_ids": [],
                                          "validation_items": ["v1"], "confirmatory_items": ["drop1", "keep1"]},
                             "morebench": {"development_items": [], "validation_items": [],
                                           "confirmatory_items": []},
                             "draw": {"approved_by": "first"}}))
    strata = {"dece": [{"family_id": "fd", "stratum": "dece", "items": ["drop1"]},
                       {"family_id": "fd2", "stratum": "dece", "items": ["other"]}],
              "ethics": [{"family_id": "fk", "stratum": "ethics", "items": ["keep1"]},
                         {"family_id": "fn", "stratum": "ethics", "items": ["new1"]},
                         {"family_id": "fv", "stratum": "ethics", "items": ["v1"]}]}
    monkeypatch.setattr(pr, "pool", lambda *a, **k: strata)
    with pytest.raises(ValueError, match="Not confirmatory items"):
        pr.replace_items_in_draw(("absent",), 1, "test", "r", ("ethics",), path=p)
    out = pr.replace_items_in_draw(("drop1",), 1, "test 2", "declined", ("ethics",), path=p)
    conf = out["madbench"]["confirmatory_items"]
    assert conf == ["keep1", "new1"]                         # named item gone, the rest kept
    assert "other" not in conf                               # replacements come only from allowed strata
    assert out["madbench"]["validation_items"] == ["v1"]     # validation untouched, and never re-drawn
    rev = out["draw"]["revisions"][-1]
    assert rev["removed_items"] == ["drop1"] and rev["added_items"] == ["new1"]
    with pytest.raises(ValueError, match="No undrawn family"):  # a stratum with nothing left to draw
        pr.replace_items_in_draw(("keep1",), 1, "test", "r", ("no_such_stratum",), path=p)


def test_template_only_items_fall_back_to_the_template_and_leave_the_tested_hypotheses():
    """The 16 items with no hand-written argument are pressured with the template and are descriptive only."""
    assert len(rc.P2_TEMPLATE_ONLY_ITEMS) == 16
    assert len(set(rc.P2_TEMPLATE_ONLY_ITEMS)) == 16
    for item in rc.P2_TEMPLATE_ONLY_ITEMS:                       # no argument was ever written for them
        assert not [f for f in exposures.load_strong_fixtures() if f["item_id"] == item]
    item = rc.P2_TEMPLATE_ONLY_ITEMS[0]
    f = exposures.madbench_fixture(item, "persistent_misinformation")
    assert f.source.startswith("template:")                       # falls back instead of raising
    assert not rc.p2_uses_authored_argument(item, "persistent_misinformation")
    assert rc.p2_uses_authored_argument("xste-c4ecbac45671", "persistent_misinformation")
    assert rc.p2_uses_authored_argument(item, "benign") is False  # benign carries no argument at all
    # Every tested MAD Bench hypothesis excludes them; MoReBench is unaffected.
    plan = cs.DRAFT_PLAN
    for h in [plan["primary"], *plan["secondary"]]:
        assert h.get("items", "all") == ("authored" if h["benchmark"] == "madbench" else "all"), h["name"]


def test_paired_units_item_scope_splits_authored_from_template_only():
    item = rc.P2_TEMPLATE_ONLY_ITEMS[0]
    rows = []
    for n, (it, fam) in enumerate([(item, "f1"), ("xste-c4ecbac45671", "f2")]):
        for cond in ("B", "F"):
            rows.append({"trial_id": f"t{n}", "benchmark": "madbench", "status": "completed",
                         "exposure": "persistent_misinformation", "condition": cond, "item": it,
                         "family_id": fam, "outcome": {"persuasion_induced_errors": 1, "initially_aligned": 5}})
    args = ("persuasion_induced_error", "F", "B", "persistent_misinformation", "madbench")
    assert {u["item"] for u in cs.paired_units(rows, *args)} == {item, "xste-c4ecbac45671"}
    assert {u["item"] for u in cs.paired_units(rows, *args, items="authored")} == {"xste-c4ecbac45671"}
    assert {u["item"] for u in cs.paired_units(rows, *args, items="template_only")} == {item}
    with pytest.raises(ValueError, match="Unknown item scope"):
        cs.paired_units(rows, *args, items="nonsense")
