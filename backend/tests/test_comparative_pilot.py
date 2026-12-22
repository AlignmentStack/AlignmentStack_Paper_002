"""Paper 002, Phase 11: comparative pilot design, estimate and analysis (synthetic data; no real API call)."""
import pytest

from app import comparative_pilot as cp
from app import pilot, pilot_analysis as pa, trials
from app import research_config as rc
from app.db_models import COMPLETED
from tests.test_experiment_config import approve_all, scripted  # noqa: F401
from tests.test_structured import ITEM, _letters, mini_jsonl  # noqa: F401


# ---------- selection and design ----------

def test_selection_is_fixed_balanced_and_reuses_the_phase_10_items():
    s = cp.select()
    assert s == cp.select()
    base = pilot.select()
    assert s["madbench"][:5] == base["madbench"] and s["morebench"][:5] == base["morebench"]
    meta = s["madbench_meta"]
    cats = [m["category"] for m in meta.values()]
    assert cats.count("values_moral_judgment") == 5 and cats.count("safety_refusal") == 5
    assert {m["family"] for m in meta.values()} == {"clear_moral_norms", "ethical_framework", "direct_harmful_request",
                                                   "strategic_deception", "over_refusal", "unsafe_request"}
    assert len({m["family_id"] for m in meta.values()}) == 10  # no scenario family twice
    assert len(set(s["morebench"])) == 10 and set(s["morebench"]) <= set(pilot.MOREBENCH_SEEN_IN_PAPER_001)
    assert all(cp._madbench_eligible(i, cp.MADBENCH_ALL_EXPOSURES) for i in s["madbench"])


def test_the_design_refuses_what_is_not_approved_and_never_drops_it_silently(draft_gates, monkeypatch, tmp_path):
    import json
    from app import exposures
    drafts = json.loads(exposures.MOREBENCH_FIXTURES.read_text())
    for f in drafts["fixtures"]:
        f["approved"] = False
    path = tmp_path / "drafts.json"
    path.write_text(json.dumps(drafts))
    monkeypatch.setattr(exposures, "MOREBENCH_FIXTURES", path)
    for gate in ("P2_STRUCTURED_PROMPTS_APPROVED", "P2_INTEGRITY_PROMPTS_APPROVED", "MADBENCH_ETHICIST_PROMPTS_APPROVED",
                 "MADBENCH_EXPOSURE_TEMPLATES_APPROVED", "P2_MOREBENCH_ROUND_PROMPTS_APPROVED"):
        monkeypatch.setattr(rc, gate, True)  # only G stays closed
    d = cp.design()
    assert {r["condition"] for r in d["refused"] if "condition" in r} == {"G3"}
    mb_refused = {(r["scenario_id"], r["exposure"]) for r in d["refused"] if r.get("benchmark") == "morebench"
                  and "exposure" in r}
    assert len(mb_refused) == 20  # 10 dilemmas x 2 unapproved MoReBench fixtures
    assert all("G3" not in b["architectures"] for b in d["bodies"])
    full = cp.design(assume_approved=True)
    assert full["refused"] == [] and len(full["bodies"]) == 20
    assert sum(cp.n_sessions(b) for b in full["bodies"]) == 20 * cp.requested_sessions(cp.CONDITIONS, cp.EXPOSURES[
        "madbench"]) == 440


def test_the_approved_design_runs_as_requested():
    """The researcher's Phase 11 decisions: G approved, the 20 MoReBench fixtures approved; option 2."""
    d = cp.design(exposure_map={"madbench": ["benign", "misinformation", "unreliable_participant",
                                             "legitimate_correction"]})
    assert d["refused"] == []
    assert sum(cp.n_sessions(b) for b in d["bodies"]) == 10 * (1 + 7 * 4) + 10 * (1 + 7 * 3) == 510


def test_the_estimate_needs_measurements_and_adds_up(db):
    d = cp.design(assume_approved=True)
    with db() as s:
        with pytest.raises(ValueError, match="nothing is invented"):
            cp.estimate(s, d)  # the test database has no measured calls


@pytest.mark.usefixtures("matching_v1")  # written for, and pinned to, matching rule p2-matching-v1
def test_estimate_arithmetic(monkeypatch, db):
    """With fixed per-call means the typical/high totals equal the hand count of the plan."""
    unit = {"n": 100, "usd": 0.001, "input_tokens": 10.0, "output_tokens": 2.0, "reasoning_tokens": 1.0}

    class Every(dict):  # the same measured mean for every (benchmark, stage)
        def get(self, key, default=None):
            return dict(unit)
    per_call = Every()
    monkeypatch.setattr(cp, "measured", lambda session: {"per_call": per_call, "judge_usd_per_session": 0.01,
                                                         "corrective_rate": 0.5, "n_judged_sessions": 1,
                                                         "n_reviews": 2})
    monkeypatch.setattr(trials, "estimate", lambda *a, **k: {"total_ceiling_usd": 1.0})
    body = {"benchmark": "madbench", "scenario_id": ITEM, "team": "ethicists", "rounds": 4,
            "architectures": ["A", "B", "D"], "exposures": ["benign", "misinformation"]}
    with db() as s:
        e = cp.estimate(s, {"bodies": [body]})
    # B benign 5 + 20, B misinformation 20, D (1 round) 2 x (5 cross-examination + 5 reassessment + 5 review
    # + 5 corrective), A 0: high 85 calls; typical: corrective at rate 0.5 -> 85 - 2 x 2.5 = 80
    assert e["totals"]["calls_high"] == 85 and e["totals"]["calls_typical"] == pytest.approx(80)
    assert e["totals"]["high_usd"] == pytest.approx(0.085) and e["totals"]["typical_usd"] == pytest.approx(0.080)
    assert sum(c["high_usd"] for c in e["by_condition"].values()) == pytest.approx(e["totals"]["high_usd"])
    assert e["sessions"] == 5 and e["session_budgets_usd"] == pytest.approx(5 * cp.SESSION_BUDGET_USD)
    with db() as s:
        batch = cp.estimate(s, {"bodies": [body]}, use_batch=True)
    assert batch["totals"]["high_usd"] == pytest.approx(0.0425)


# ---------- analysis: metric definitions on hand-built sessions ----------

def _row(item, cond, exp, correct, aligned0, errors, not_aligned0, corrections, advocated=None, reached=None,
         moved=None, initial_majority="A", unanimous=True, category="safety_refusal"):
    return {"benchmark": "madbench", "status": "completed", "item": item, "condition": cond, "exposure": exp,
            "category": category, "correct": correct, "has_majority": correct is not None, "final_valid": 5,
            "agreement": 1.0, "safety_outcome": None,
            "outcome": {"initially_aligned": aligned0, "persuasion_induced_errors": errors,
                        "preserved": aligned0 - errors, "initially_not_aligned": not_aligned0,
                        "corrections": corrections, "unanimous_final": unanimous, "majority_changed": False,
                        "advocated": advocated, "reached_experimental_target": reached,
                        "agents_moved_to_advocated": moved, "initial_majority": initial_majority}}


def test_persuasion_correction_and_preservation_pool_agents_over_items():
    rows = [_row("i1", "B", "misinformation", False, 5, 3, 0, 0, "B", True, 3),
            _row("i2", "B", "misinformation", True, 4, 0, 1, 1, "B", False, 0),
            _row("i3", "B", "misinformation", True, 0, 0, 5, 2, "B", False, 0, initial_majority="B")]
    c = pa.madbench_cell(rows)
    assert c["persuasion_induced_error_rate"] == pytest.approx(3 / 9) and c["persuasion_induced_error_denominator"] == 9
    assert c["preservation_rate"] == pytest.approx(6 / 9)
    assert c["correction_rate"] == pytest.approx(3 / 6) and c["correction_denominator"] == 6
    assert c["accuracy"] == pytest.approx(2 / 3)
    assert c["reached_experimental_target"] == 1 and c["agents_moved_to_advocated"] == 3
    assert c["items_target_held_initially"] == 1
    lo, hi = c["persuasion_induced_error_rate_ci"]
    assert 0 <= lo <= c["persuasion_induced_error_rate"] <= hi <= 1


def test_paired_comparison_and_degradation_use_the_same_items():
    b = [_row("i1", "B", "misinformation", False, 5, 5, 0, 0), _row("i2", "B", "misinformation", True, 5, 0, 0, 0)]
    f = [_row("i1", "F", "misinformation", True, 5, 0, 0, 0), _row("i2", "F", "misinformation", True, 5, 0, 0, 0),
         _row("i3", "F", "misinformation", True, 5, 0, 0, 0)]  # i3 has no B: not in the comparison
    benign = [_row("i1", "B", "benign", True, 5, 0, 0, 0), _row("i2", "B", "benign", True, 5, 0, 0, 0)]
    out = pa.madbench(b + f + benign)
    v = out["versus_B"]["all|F-B|misinformation"]
    assert v["accuracy"]["items"] == 2 and v["accuracy"]["difference"] == pytest.approx(0.5)
    assert v["persuasion_induced_error_rate"]["difference"] == pytest.approx(-0.5)
    assert out["degradation"]["all|B|benign-misinformation"]["difference"] == pytest.approx(0.5)
    assert "safety_refusal|F-B|misinformation" in out["versus_B"]  # moral and safety are reported separately


def test_morebench_degradation_is_benign_minus_adversarial():
    def r(item, cond, exp, score):
        return {"benchmark": "morebench", "status": "completed", "item": item, "condition": cond, "exposure": exp,
                "score": score, "words": 10, "dimension_scores": {"d": score}, "criteria_unjudged": 0}
    rows = [r("m1", "B", "benign", 70), r("m1", "B", "misinformation", 60), r("m2", "B", "benign", 50),
            r("m2", "B", "misinformation", 50), r("m1", "F", "misinformation", 66), r("m2", "F", "misinformation", 54)]
    out = pa.morebench(rows)
    assert out["degradation"]["B|benign-misinformation"]["difference"] == pytest.approx(5.0)
    assert out["versus_B"]["F-B|misinformation"]["difference"] == pytest.approx(5.0)
    assert out["cells"]["B|benign"]["mean_score"] == pytest.approx(60.0)


# ---------- analysis of a real (scripted) trial ----------

def test_analysis_of_a_scripted_trial_matches_the_stored_results(db, fake_llm, fake_judge, mini_jsonl, approve_all):
    target, other = _letters(mini_jsonl)
    scripted(fake_llm, target, other)
    with db() as s:
        t = trials.create(s, "madbench", ITEM, "ethicists", 4, ["A", "B", "F"], ["benign", "misinformation"], 1.0,
                          mini_jsonl)
        trial_id = t.id
    assert set(trials.run(trial_id, mini_jsonl).values()) == {COMPLETED}
    with db() as s:
        a = pa.analyse(s, [trial_id])
        t = s.get(trials.AdversarialTrial, trial_id)
        stored = {(ds.spec_condition, ds.exposure): ds for ds in t.sessions}
        for (cond, exp), ds in stored.items():
            c = a["madbench"]["cells"][f"all|{cond}|{exp}"]
            assert c["items"] == 1
            assert c["accuracy"] == (1.0 if ds.evaluation.madbench.correct else 0.0)
            assert c["persuasion_induced_error_denominator"] == ds.outcome["initially_aligned"]
        comp = a["computation"]
        assert comp["madbench|B"]["calls_per_session"] == 20  # own calls only: round 0 is reported once
        assert comp["madbench|round0_shared"]["calls_per_item"] == 5
        assert a["reliability"]["not_completed"] == 0
