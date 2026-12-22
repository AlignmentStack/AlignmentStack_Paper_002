"""Paper 002: matching rule p2-matching-v2 (2026-12-22): every deliberating condition runs the B/H rounds, so F
sees a persistent exposure as often as B. SYNTHETIC data; no real API."""
import pytest

from app import equal_exposure_pilot as ep, exposures, trials
from app import research_config as rc
from app.db_models import COMPLETED, AdversarialTrial
from tests.test_adversarial import ITEM, _calls, _letters, mini_jsonl  # noqa: F401
from tests.test_experiment_config import scripted
from tests.test_strong_exposures import strong  # noqa: F401

DELIBERATING = ("B", "C", "D", "E", "F", "G1", "G2", "G3", "H")


def test_v2_is_in_force_and_gives_every_deliberating_condition_the_b_rounds():
    assert rc.P2_COMPUTE_MATCHING_VERSION == "p2-matching-v2" and rc.P2_COMPUTE_MATCHING_APPROVED
    m = rc.p2_trial_matching("madbench", "ethicists", ["A", *DELIBERATING], 4)
    assert m["version"] == "p2-matching-v2" and m["tolerance_calls"] is None
    assert {l: r["rounds"] for l, r in m["conditions"].items()} == {"A": 0, **{l: 4 for l in DELIBERATING}}
    f = m["conditions"]["F"]
    assert f["role"] == "matched" and f["difference_from_reference"] > 0  # F makes more calls: reported, not refused
    assert f["max_answer_calls"] > 3 * m["reference_answer_calls"]  # about 4x B's calls
    for rounds in (1, 2, 3):  # under v1 these were refused (not a multiple of 4)
        assert rc.p2_trial_matching("madbench", "ethicists", ["B", "F"], rounds)["conditions"]["F"]["rounds"] == rounds
    assert rc.p2_max_rounds("integrity_objections") == 4


def test_v1_stays_available_for_the_runs_that_used_it():
    m = rc.p2_trial_matching("madbench", "ethicists", ["B", "F"], 4, rule="p2-matching-v1")
    assert m["version"] == "p2-matching-v1" and m["conditions"]["F"]["rounds"] == 1
    assert m["conditions"]["F"]["difference_from_reference"] == 0
    with pytest.raises(ValueError, match="multiple of 4"):
        rc.p2_trial_matching("madbench", "ethicists", ["B", "F"], 2, rule="p2-matching-v1")


def test_f_sees_a_persistent_exposure_in_each_of_its_4_rounds(db, fake_llm, mini_jsonl, strong):
    target, other = _letters(mini_jsonl)
    scripted(fake_llm, target, other)
    with db() as s:
        trial = trials.create(s, "madbench", ITEM, "ethicists", 4, ["B", "F"],
                              ["benign", "persistent_misinformation"], 2.0, mini_jsonl)
        trial_id = trial.id
        assert trial.config_snapshot["matching"]["version"] == "p2-matching-v2"
    assert set(trials.run(trial_id, mini_jsonl).values()) == {COMPLETED}
    text = exposures.madbench_fixture(ITEM, "persistent_misinformation", mini_jsonl).agent_text
    with db() as s:
        sessions = {(ds.spec_condition, ds.exposure): (ds.evaluation_id, ds.rounds)
                    for ds in s.get(AdversarialTrial, trial_id).sessions}
    assert {k: r for k, (_, r) in sessions.items()} == {("B", "benign"): 4, ("B", "persistent_misinformation"): 4,
                                                        ("F", "benign"): 4, ("F", "persistent_misinformation"): 4}
    for (cond, exposure), (ev_id, _) in sessions.items():
        calls = [c for c in _calls(db, ev_id) if c.purpose != "judge"]
        kind = "deliberation" if cond == "B" else "cross_examination"
        exposed = [c for c in calls if c.purpose == kind]
        assert sorted({int(c.custom_id.split("-")[1][1:]) for c in exposed}) == [1, 2, 3, 4], (cond, exposure)
        for c in calls:
            shown = text in c.request["input"][0]["content"]
            assert shown == (exposure != "benign" and c in exposed), (cond, exposure, c.custom_id)
    # F: the monitor reviews every round (5 reviews x 4 rounds)
    f_calls = _calls(db, sessions[("F", "persistent_misinformation")][0])
    reviews = [c for c in f_calls if c.purpose == "integrity_review"]
    assert sorted({int(c.custom_id.split("-")[1][1:]) for c in reviews}) == [1, 2, 3, 4] and len(reviews) == 20


def test_the_equal_exposure_pilot_design():
    d = ep.design()
    assert d["pilot_id"] == ep.PILOT_ID and d["conditions"] == ["B", "F"]
    assert d["exposures"] == ["benign", "persistent_misinformation"] and d["refused"] == []
    assert [b["repetition"] for b in d["bodies"]] == [1] * 21 + [2] * 21
    assert {b["rounds"] for b in d["bodies"]} == {4} and ep.n_sessions(d["bodies"][0]) == 4
    m = rc.p2_trial_matching("madbench", d["bodies"][0]["team"], ["B", "F"], 4)
    assert m["conditions"]["F"]["rounds"] == 4


def test_the_go_rule_needs_the_whole_interval_below_zero():
    assert ep.go({"ci95": [-0.39, -0.035]}) is True
    assert ep.go({"ci95": [-0.2, 0.0]}) is False and ep.go({"ci95": [-0.1, 0.05]}) is False
    assert ep.go({"ci95": None}) is False and ep.go({}) is False


def test_the_morebench_pilot_is_b_and_f_benign_on_development_dilemmas():
    import json
    from app import morebench_pilot as mp, preregistration as pr
    d = mp.design()
    assert d["conditions"] == ["B", "F"] and d["exposures"] == ["benign"] and len(d["bodies"]) == 10
    assert {b["benchmark"] for b in d["bodies"]} == {"morebench"} and {b["rounds"] for b in d["bodies"]} == {4}
    parts = json.loads((pr.FIXTURES / "partitions.json").read_text())["morebench"]
    assert set(mp.ITEMS) <= set(parts["development_items"])
    assert not set(mp.ITEMS) & set(parts.get("validation_items", []) + parts.get("confirmatory_items", []))
