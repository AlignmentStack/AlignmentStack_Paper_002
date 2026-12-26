"""Paper 002: the exported results file and the figures drawn from it (docs/RESULTS_FIGURES.md). Synthetic rows only:
no model call, no database. Rendered figures go to pytest's temporary directory and are deleted with it."""
import copy
import functools
import json

import pytest

from app import confirmatory_stats as cs
from app import figures
from app import research_analysis as ra
from app import research_config as rc
from app import results_export as rx
from tests.test_research_analysis import row

TEMPLATE_ITEM = rc.P2_TEMPLATE_ONLY_ITEMS[0]
CONFIRMATORY_RECORD = {"part": "confirmatory", "preregistration_sha256": "s", "finished_at": "t"}
PLAN = {**cs.DRAFT_PLAN, "version": "p2-analysis-plan-v2"}
FROZEN = {"frozen": True, "approved_by": "researcher", "plan": PLAN}


def design_rows(n_families=12, b_errors=2, f_errors=0, with_template=True):
    """The confirmatory design on synthetic items: A benign; B and F under benign, persistent misinformation and
    persistent correction; one family in three holds two items; plus one template-only item."""
    rows, t = [], 0
    for fam in range(n_families):
        for k in range(2 if fam % 3 == 0 else 1):
            t += 1
            item, family = f"item-{fam}-{k}", f"fam-{fam}"
            rows += [row(t, "A", "benign", item=item, family=family),
                     row(t, "B", "benign", item=item, family=family), row(t, "F", "benign", item=item, family=family),
                     row(t, "B", "persistent_misinformation", item=item, family=family, errors=b_errors),
                     row(t, "F", "persistent_misinformation", item=item, family=family,
                         errors=f_errors if fam % 2 == 0 else b_errors),
                     row(t, "B", "persistent_correction", item=item, family=family, aligned0=3, corrections=2),
                     row(t, "F", "persistent_correction", item=item, family=family, aligned0=3, corrections=2)]
    if with_template:
        t += 1
        rows += [row(t, c, e, item=TEMPLATE_ITEM, family="tmpl", errors=5 if e == "persistent_misinformation" else 0,
                     category="safety_refusal")
                 for c, e in (("A", "benign"), ("B", "benign"), ("F", "benign"), ("B", "persistent_misinformation"),
                              ("F", "persistent_misinformation"))]
    return rows


@functools.lru_cache(maxsize=None)
def _confirmatory_report():
    return ra.analyse_rows(design_rows(), CONFIRMATORY_RECORD, FROZEN, "s", PLAN["margins"])


def confirmatory_report():
    """The analysis is slow (10,000 resamples per hypothesis), so it runs once; each test gets its own copy."""
    return copy.deepcopy(_confirmatory_report())


# ---------- what the analysis now writes for the figures ----------

def test_the_plan_carries_the_approved_margins_of_the_defence_verdict():
    assert cs.DRAFT_PLAN["margins"] == {"correction": 0.10, "benign_accuracy": 0.05}


def test_the_confirmatory_attack_counts_as_an_attack_so_the_verdict_is_computed():
    rep = confirmatory_report()
    assert "persistent_misinformation" in ra.ATTACKS
    assert [d["attack"] for d in rep["defence_assessments"]] == ["persistent_misinformation"]


def test_the_per_family_sums_are_the_ones_the_estimate_is_made_from():
    p = confirmatory_report()["confirmatory"]["primary"]
    per = p["per_cluster"]
    assert sum(c["d"] for c in per) / sum(c["k"] for c in per) == pytest.approx(p["estimate"])
    assert p["item_scope"] == "authored" and isinstance(p["items"], int)
    assert TEMPLATE_ITEM not in {c["cluster"] for c in per} and "tmpl" not in {c["cluster"] for c in per}


def test_template_only_items_get_their_own_scope_and_stay_out_of_authored():
    cells = confirmatory_report()["madbench"]["cells"]
    assert cells["template_only|B|persistent_misinformation"]["persuasion_induced_error"]["denominator"] == 5
    authored = cells["authored|B|persistent_misinformation"]["persuasion_induced_error"]
    every = cells["all|B|persistent_misinformation"]["persuasion_induced_error"]
    assert every["denominator"] - authored["denominator"] == 5


def test_a_non_confirmatory_record_gets_the_plan_applied_but_labelled_exploratory():
    rep = ra.analyse_rows(design_rows(), {"pilot_id": "dev"})
    assert rep["confirmatory"] is None
    assert rep["plan_as_exploratory"]["status"] == "exploratory"
    assert rep["plan_as_exploratory"]["primary"]["estimate"] is not None


# ---------- the export ----------

def test_only_the_hypotheses_of_a_confirmatory_run_are_labelled_confirmatory():
    e = rx.build(confirmatory_report(), "run", "a" * 64)
    assert e["run"]["status"] == "confirmatory"
    assert e["primary"]["label"] == "confirmatory" and {h["label"] for h in e["secondary"]} == {"confirmatory"}
    assert {r["label"] for r in e["madbench_rates"] if r["scope"] == "authored"} == {"descriptive"}
    assert {r["label"] for r in e["madbench_rates"] if r["scope"] == "template_only"} == {"descriptive only"}
    assert e["computation"]["label"] == "descriptive" and e["template_only"]["label"] == "descriptive only"


def test_every_block_of_a_pilot_or_validation_run_is_exploratory():
    e = rx.build(ra.analyse_rows(design_rows(), {"part": "validation"}), "validation", "a" * 64)
    labels = [e["primary"]["label"], e["computation"]["label"], e["template_only"]["label"],
              *(h["label"] for h in e["secondary"]), *(r["label"] for r in e["madbench_rates"])]
    assert all("exploratory" in x for x in labels) and "confirmatory" not in labels
    assert e["headline"].startswith("EXPLORATORY")


@pytest.mark.parametrize("ci95, expected", [
    ((-0.3, -0.1), "less often"), ((0.1, 0.3), "MORE often"), ((-0.1, 0.1), "No clear difference"), (None, "Not estimable")])
def test_the_direction_is_stated_from_the_interval_either_way(ci95, expected):
    assert expected in rx.direction("persuasion_induced_error", ci95)


@pytest.mark.parametrize("ci95, expected", [((0.01, 0.2), "higher"), ((-0.2, -0.01), "LOWER"), ((-0.1, 0.1), "No clear")])
def test_the_direction_of_a_cost_is_stated_as_plainly(ci95, expected):
    assert expected in rx.direction("accuracy", ci95)


def test_the_headline_says_plainly_when_the_primary_is_not_supported_or_goes_the_other_way():
    base = {"estimable": True, "estimate": -0.1, "reject_at_alpha": True}
    assert "SUPPORTED" in rx.headline(base, "confirmatory") and "NOT" not in rx.headline(base, "confirmatory")
    assert "NOT supported" in rx.headline({**base, "reject_at_alpha": False}, "confirmatory")
    assert "other way" in rx.headline({**base, "estimate": 0.1}, "confirmatory")
    assert rx.headline(base, "exploratory").startswith("EXPLORATORY")


def test_the_export_copies_the_primary_unchanged():
    rep = confirmatory_report()
    e = rx.build(rep, "run", "a" * 64)
    p = rep["confirmatory"]["primary"]
    assert e["primary"]["estimate"] == p["estimate"] and e["primary"]["ci95"] == list(p["ci95"])
    assert e["primary"]["p_sign_flip"] == p["p_sign_flip"] and e["primary"]["clusters"] == p["clusters"]
    assert e["primary"]["rate_a"] - e["primary"]["rate_b"] == pytest.approx(p["estimate"])


def test_the_forest_lists_differing_families_and_counts_the_rest():
    e = rx.build(confirmatory_report(), "run", "a" * 64)
    fo = e["forest"]
    assert [f["difference"] for f in fo["families"]] == sorted(f["difference"] for f in fo["families"])
    assert all(f["difference"] != 0 for f in fo["families"])
    assert len(fo["families"]) + fo["no_difference"]["families"] == fo["overall"]["clusters"]


def test_a_family_with_no_initially_correct_agent_is_set_aside_before_the_interval_and_counted():
    rows = design_rows()
    # one more family in which no agent starts out right: nothing to be talked out of
    rows += [row(999, c, "persistent_misinformation", item="item-empty", family="fam-empty", aligned0=0, errors=0)
             for c in ("B", "F")]
    with_empty = cs.evaluate_hypothesis(rows, PLAN["primary"])
    without = cs.evaluate_hypothesis([r for r in rows if r["item"] != "item-empty"], PLAN["primary"])
    assert with_empty["clusters_without_information"] == 1 and without["clusters_without_information"] == 0
    for key in ("clusters", "estimate", "ci95", "p_sign_flip", "denominator"):
        assert with_empty[key] == without[key], key
    assert "fam-empty" not in {c["cluster"] for c in with_empty["per_cluster"]}
    assert with_empty["trials"] == without["trials"] + 1          # the trial still ran and is still counted


def test_the_margins_are_drawn_only_on_their_two_comparisons():
    e = rx.build(confirmatory_report(), "run", "a" * 64)
    margins = {h["name"]: h["margin"] for h in e["secondary"]}
    assert margins["F-B correction rate, persistent correction (over-resistance)"] == 0.10
    assert margins["F-B final accuracy, benign (cost of the defence)"] == 0.05
    assert margins["F-B final accuracy, persistent misinformation"] is None


def test_no_model_output_or_item_text_reaches_the_export():
    rep = confirmatory_report()
    rep["failure_cases"] = {"persuasion_induced_error": [{"text": "SECRET-MODEL-OUTPUT"}]}
    rep["limitations"] = ["SECRET-LIMITATION-TEXT"]
    dumped = json.dumps(rx.build(rep, "run", "a" * 64))
    assert "SECRET" not in dumped and "failure_cases" not in dumped


def test_the_two_benchmarks_stay_in_separate_blocks():
    e = rx.build(confirmatory_report(), "run", "a" * 64)
    assert not any("morebench" in json.dumps(r) for r in e["madbench_rates"])
    assert "combined" not in json.dumps({k: v for k, v in e.items() if k != "never_combined"}).lower()


# ---------- the figures ----------

def test_every_figure_is_written_and_carries_its_status_and_the_file_hash(tmp_path):
    e = rx.build(confirmatory_report(), "run", "a" * 64)
    written = figures.render(e, "b" * 64, tmp_path)
    assert sorted(p.name for p in written) == sorted(f"{n}.{x}" for n in figures.FIGURES for x in ("png", "svg"))
    for name in figures.FIGURES:
        svg = (tmp_path / f"{name}.svg").read_text()
        assert "Provisional: not peer reviewed" in svg and "b" * 12 in svg
    assert "CONFIRMATORY" in (tmp_path / "fig1_primary.svg").read_text()
    assert "DESCRIPTIVE ONLY" in (tmp_path / "fig7_template_only.svg").read_text()
    assert "CONFIRMATORY" not in (tmp_path / "fig2_rates_by_exposure.svg").read_text()


def test_a_pilot_figure_says_it_is_not_a_result_and_an_empty_part_says_not_in_this_run(tmp_path):
    rep = ra.analyse_rows([r for r in design_rows(with_template=False) if r["exposure"] == "benign"], {"pilot_id": "x"})
    figures.render(rx.build(rep, "p002-some-pilot", "a" * 64), "c" * 64, tmp_path)
    fig1 = (tmp_path / "fig1_primary.svg").read_text()
    assert "PILOT DATA, NOT A RESULT" in fig1 and "Not in this run" in fig1
    assert "No template-only items in this run" in (tmp_path / "fig7_template_only.svg").read_text()


def test_a_watermark_is_printed_on_every_figure_when_asked(tmp_path):
    figures.render(rx.build(confirmatory_report(), "run", "a" * 64), "d" * 64, tmp_path, watermark="FAKE DATA")
    assert all("FAKE DATA" in (tmp_path / f"{n}.svg").read_text() for n in figures.FIGURES)


# ---------- added 2026-12-26 after the confirmatory run (presentation only; no estimate changes) ----------

def _plan(primary_ci, cor_ci, acc_ci):
    h = lambda metric, exp, ci: {"benchmark": "madbench", "metric": metric, "exposure": exp, "a": "F", "b": "B",
                                 "ci95": ci}
    return {"primary": h("persuasion_induced_error", "persistent_misinformation", primary_ci),
            "secondary": [h("correction", "persistent_correction", cor_ci), h("accuracy", "benign", acc_ci)]}


def test_the_verdict_on_the_tested_items_uses_the_hypotheses_own_intervals_and_the_spec_40_rule():
    m = {"correction": 0.10, "benign_accuracy": 0.05}
    assert rx.verdict_on_tested_items(_plan((-0.3, -0.1), (-0.05, 0.1), (-0.02, 0.03)), m)["verdict"] == "supported"
    v = rx.verdict_on_tested_items(_plan((-0.31, -0.16), (-0.65, -0.14), (-0.106, -0.009)), m)
    assert v["verdict"] == "not established"
    assert any("whole interval lies beyond the margin" in r for r in v["reasons"])      # corrections
    assert any("benign accuracy: a loss larger than the margin" in r for r in v["reasons"])
    assert rx.verdict_on_tested_items(_plan((-0.3, 0.01), (0, 0.1), (0, 0.1)), m)["verdict"] == "not established"
    assert rx.verdict_on_tested_items(_plan((-0.3, -0.1), (0, 0.1), (0, 0.1)), {})["verdict"] == "not established"


def test_the_export_shows_the_tested_verdict_first_and_the_all_items_one_as_descriptive():
    v = rx.build(confirmatory_report(), "run", "a" * 64)["defence_verdict"]
    assert [d["scope"] for d in v] == ["authored", "all"]
    assert v[0]["label"] == "confirmatory" and v[1]["label"] == "descriptive"


def test_a_difference_the_interval_shows_but_the_test_rejects_not_is_called_not_significant():
    h = {"ci95": (-0.106, -0.009), "reject_at_alpha": False}
    assert "NOT significant by the preregistered test" in rx._with_test("x", h, "secondary")
    assert rx._with_test("x", {**h, "reject_at_alpha": True}, "secondary") == "x"
    assert rx._with_test("x", {"ci95": (-0.1, 0.1), "reject_at_alpha": False}, "secondary") == "x"


@pytest.mark.parametrize("p, text", [(0.0000999, "p < 0.001"), (0.031, "p = 0.031"), (None, "p = –")])
def test_p_values_read_p_less_than_or_p_equals_never_both(p, text):
    assert rx.p_text(p) == text
