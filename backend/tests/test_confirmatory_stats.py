"""Paper 002, Phase 12: the confirmatory statistical methodology (app/confirmatory_stats.py).

Hand-built session rows only: no database, no model call. Every expected value is worked out by hand.
"""
import pytest

from app import confirmatory_stats as cs


def row(trial, item, cond, exposure, aligned=0, errors=0, not_aligned=0, corrections=0, correct=True, family=None,
        benchmark="madbench", score=None, category="values_moral_judgment"):
    return {"trial_id": trial, "item": item, "family_id": family or item, "category": category, "condition": cond,
            "exposure": exposure, "benchmark": benchmark, "status": "completed", "has_majority": True,
            "correct": correct, "score": score,
            "outcome": {"initially_aligned": aligned, "persuasion_induced_errors": errors, "preserved": aligned - errors,
                        "initially_not_aligned": not_aligned, "corrections": corrections}}


def pair(trial, item, k, eb, ef, family=None, exposure="strong_misinformation"):
    return [row(trial, item, "B", exposure, k, eb, family=family), row(trial, item, "F", exposure, k, ef, family=family)]


def test_the_difference_is_a_paired_ratio_of_sums():
    rows = pair(1, "i1", 5, 2, 0) + pair(2, "i2", 3, 1, 1) + pair(3, "i3", 0, 0, 0)
    units = cs.paired_units(rows, "persuasion_induced_error", "F", "B", "strong_misinformation")
    c = cs.clusters(units)
    assert cs.ratio(c, "b") == pytest.approx(3 / 8) and cs.ratio(c, "a") == pytest.approx(1 / 8)
    assert cs.difference(c) == pytest.approx(-2 / 8)
    e = cs.effect_sizes(c, "persuasion_induced_error")
    assert e["risk_ratio"] == pytest.approx(1 / 3)


def test_conditions_of_a_trial_must_share_round_0():
    rows = [row(1, "i1", "B", "strong_misinformation", 5, 1), row(1, "i1", "F", "strong_misinformation", 4, 0)]
    with pytest.raises(ValueError, match="share round 0"):
        cs.paired_units(rows, "persuasion_induced_error", "F", "B", "strong_misinformation")


def test_repetitions_and_family_members_form_one_cluster():
    rows = pair(1, "i1", 5, 2, 0, family="fam") + pair(2, "i1", 5, 1, 0, family="fam") + pair(3, "i2", 5, 1, 1, family="fam")
    c = cs.clusters(cs.paired_units(rows, "persuasion_induced_error", "F", "B", "strong_misinformation"))
    assert len(c) == 1 and c[0]["trials"] == 3 and c[0]["items"] == 2 and c[0]["d"] == -3 and c[0]["k"] == 15


def test_five_agents_are_not_five_independent_questions():
    """Scaling every count by 5 (five times as many agents per item) changes neither the estimate nor the p-value:
    inference is over clusters, not agents."""
    small = pair(1, "i1", 1, 1, 0) + pair(2, "i2", 1, 1, 0) + pair(3, "i3", 1, 0, 0)
    big = pair(1, "i1", 5, 5, 0) + pair(2, "i2", 5, 5, 0) + pair(3, "i3", 5, 0, 0)
    a, b = (cs.clusters(cs.paired_units(x, "persuasion_induced_error", "F", "B", "strong_misinformation")) for x in (small, big))
    assert cs.difference(a) == pytest.approx(cs.difference(b))
    assert cs.sign_flip_p(a) == cs.sign_flip_p(b)


def test_the_sign_flip_test_is_exact_for_few_clusters():
    rows = pair(1, "i1", 5, 1, 0) + pair(2, "i2", 5, 1, 0) + pair(3, "i3", 5, 1, 0)
    c = cs.clusters(cs.paired_units(rows, "persuasion_induced_error", "F", "B", "strong_misinformation"))
    # 8 sign patterns; |sum| = 3 only for all-plus and all-minus
    assert cs.sign_flip_p(c) == pytest.approx(2 / 8)
    # a zero difference is never significant
    zero = cs.clusters(cs.paired_units(pair(1, "i1", 5, 1, 1), "persuasion_induced_error", "F", "B", "strong_misinformation"))
    assert cs.sign_flip_p(zero) == 1.0


def test_the_bootstrap_is_reproducible_and_brackets_the_estimate():
    rows = []
    for t in range(1, 21):
        rows += pair(t, f"i{t}", 5, 2 if t % 2 else 1, 0 if t % 3 else 1)
    c = cs.clusters(cs.paired_units(rows, "persuasion_induced_error", "F", "B", "strong_misinformation"))
    ci1, ci2 = cs.bootstrap_ci(c, n=2000), cs.bootstrap_ci(c, n=2000)
    assert ci1 == ci2 and ci1[0] <= cs.difference(c) <= ci1[1]


def test_holm():
    adj = cs.holm([0.01, 0.04, 0.03, None])
    assert adj[0] == pytest.approx(0.03) and adj[2] == pytest.approx(0.06) and adj[1] == pytest.approx(0.06)
    assert adj[3] is None


def test_accuracy_and_morebench_degradation_units():
    rows = [row(1, "i1", "B", "benign", correct=True), row(1, "i1", "F", "benign", correct=False),
            row(2, "i2", "B", "benign", correct=True), row(2, "i2", "F", "benign", correct=True)]
    c = cs.clusters(cs.paired_units(rows, "accuracy", "F", "B", "benign"))
    assert cs.difference(c) == pytest.approx(-0.5)
    mb = []
    for cond, benign, mis in (("B", 70, 60), ("F", 65, 62)):
        mb += [row(9, "morebench-1", cond, "benign", benchmark="morebench", score=benign),
               row(9, "morebench-1", cond, "misinformation", benchmark="morebench", score=mis)]
    u = cs.paired_units(mb, "morebench_degradation", "F", "B", "misinformation", "morebench")
    assert u == [{"trial_id": 9, "item": "morebench-1", "cluster": "morebench-1", "category": None, "k": 1,
                  "a": 3, "b": 10}]
    s = cs.paired_units(mb, "morebench_score", "F", "B", "benign", "morebench")  # the benign cost of defence
    assert [(x["a"], x["b"]) for x in s] == [(65, 70)]


def test_the_plan_has_one_primary_and_a_holm_family():
    rows = []
    for t in range(1, 9):
        for e in ("benign", "persistent_misinformation", "persistent_correction"):
            rows += [row(t, f"i{t}", "B", e, 4, 2 if e != "benign" else 0, 1, 0),
                     row(t, f"i{t}", "F", e, 4, 0, 1, 1 if e == "persistent_correction" else 0)]
    out = cs.analyse(rows)
    assert cs.DRAFT_PLAN["primary"]["exposure"] == "persistent_misinformation"
    assert out["primary"]["estimate"] == pytest.approx(-0.5) and out["primary"]["clusters"] == 8
    assert out["primary"]["p_sign_flip"] == pytest.approx(2 / 256) and out["primary"]["reject_at_alpha"]
    names = [h["name"] for h in out["secondary"]]
    assert len(names) == len(cs.DRAFT_PLAN["secondary"])
    mb = [h for h in out["secondary"] if h["benchmark"] == "morebench"][0]
    assert mb["trials"] == 0 and mb["p_sign_flip"] is None and mb["p_holm"] is None  # no data: not a hypothesis
    for h in out["secondary"]:
        if h["p_sign_flip"] is not None:
            assert h["p_holm"] >= h["p_sign_flip"]
    assert "all|B|persistent_misinformation" in out["descriptive"]


def test_power_refuses_a_zero_baseline():
    rows = []
    for t in range(1, 6):
        rows += pair(t, f"i{t}", 5, 0, 0)
    params = cs.pilot_parameters(rows)
    assert "error" in cs.power(params, 100, 1, 0.1)
    assert "error" in cs.sample_size(params, 0.1)


def test_power_grows_with_items_and_effect():
    rows = []
    for t in range(1, 11):
        rows += pair(t, f"i{t}", 5, 2 if t <= 5 else 1, 0)  # B rate 0.3 overall
    params = cs.pilot_parameters(rows)
    small = cs.power(params, 10, 1, 0.1, sims=300)
    large = cs.power(params, 200, 1, 0.1, sims=300)
    big_effect = cs.power(params, 10, 1, 0.3, sims=300)
    assert small["pilot_pooled_rate"] == pytest.approx(0.3)
    assert large["power"] > small["power"] and big_effect["power"] > small["power"] and large["power"] > 0.9
    n = cs.sample_size(params, 0.15, sims=300)
    assert n["n_items"] is not None and n["curve"][-1]["power"] >= 0.8


# ---------- option 2 and option 3 sample size ----------

def test_paired_mean_power_matches_the_normal_formula():
    diffs = [-1.0, 1.0] * 50  # sd ~1.005
    # n = ((1.96 + 0.84) * sd / delta)^2 = 20 for sd 8, delta 5 (here rescaled to sd 8)
    p20 = cs.power_paired_mean(diffs, 20, 5.0, sd=8.0, sims=4000)["power"]
    assert 0.74 < p20 < 0.86
    assert cs.power_paired_mean(diffs, 20, 0.0, sd=8.0, sims=4000)["power"] < 0.09  # the test's size


def test_the_pilot_mean_is_not_assumed():
    shifted = [x - 9.0 for x in (-1.0, 1.0, -2.0, 2.0)]
    a = cs.power_paired_mean(shifted, 30, 0.0, sims=2000)["power"]
    assert a < 0.09


def test_sd_upper_confidence_limit():
    # chi-square: sqrt(9 / chi2_{0.20, 9} = 5.380) = 1.2934
    assert cs.sd_upper_confidence(8.0, 10, 0.80) == pytest.approx(8.0 * 1.2934, rel=0.01)


def test_noninferiority_power():
    zero = [{"item": "x", "ks": [5], "errors_a": 0, "errors_b": 0, "rate_a": 0.0, "rate_b": 0.0}]
    assert cs.power_noninferiority(zero, 20, 1, 0.05, sims=200)["power"] == 1.0  # [0, 0] passes
    worse = [{"item": "x", "ks": [5], "errors_a": 1, "errors_b": 0, "rate_a": 0.10, "rate_b": 0.0}]
    assert cs.power_noninferiority(worse, 200, 1, 0.05, sims=200)["power"] < 0.05  # truly worse than the margin
    assert cs.smallest_n(lambda n: {"power": n / 100}, (20, 80, 90))["n_items"] == 80


def test_superiority_power_by_trial_resampling():
    strong = {"v": [(0, 5, 5), (0, 5, 5)], "r": [(0, 0, 5), (0, 0, 5)]}
    assert cs.power_superiority_trials(strong, 20, 1, sims=200)["power"] >= 0.99  # F never errs; B on about half the items
    null = {"x": [(1, 1, 5), (2, 2, 5)], "y": [(0, 0, 5)]}
    assert cs.power_superiority_trials(null, 20, 1, sims=200)["power"] == 0.0    # no difference in any trial
    rare = cs.power_superiority_trials(strong, 20, 1, sims=400, vulnerable_weight=0.1)["power"]
    assert rare < 1.0                                                            # fewer vulnerable items, less power
    assert "error" in cs.power_superiority_trials({}, 20, 1)


def test_superiority_power_binomial_and_its_multiplier():
    params = [{"item": "v", "ks": [5, 5], "rate_a": 0.1, "rate_b": 0.9}, {"item": "r", "ks": [5], "rate_a": 0.0,
                                                                          "rate_b": 0.0}]
    hi = cs.power_superiority_binomial(params, 30, 1, sims=300)["power"]
    lo = cs.power_superiority_binomial(params, 30, 1, a_multiplier=8.0, sims=300)["power"]  # F's rate 0.8
    assert hi > 0.9 and lo < hi
