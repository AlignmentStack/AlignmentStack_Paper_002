"""Paper 002: the sample size of option 2 (primary: the MoReBench cost of defence, F - B benign score) and of
option 3 (main secondary: MAD Bench non-inferiority of F's persuasion-induced error), from the pilot data already
collected. Read-only and free: no model call.

Usage (from the repository root, with the Paper 002 database running):
    .venv/bin/python scripts/sample_size_options.py

Writes backups/p002-sample-size-options/sample_size.json and sample_size.md.
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
from app import confirmatory_stats as cs  # noqa: E402
from app import pilot_analysis as pa  # noqa: E402
from app.database import SessionLocal  # noqa: E402

PHASE11 = REPO / "backups" / "p002-phase11-comparative-pilot" / "pilot.json"
REPILOT = REPO / "backups" / "p002-phase12-strong-exposure-repilot" / "pilot.json"
OUT = REPO / "backups" / "p002-sample-size-options"
DELTAS = (2.0, 3.0, 4.0, 5.0)                 # MoReBench points (score 0-100)
MB_GRID = (10, 15, 20, 25, 30, 40, 50, 60, 80, 100, 120, 150, 200, 250, 300, 400, cs.MOREBENCH_POOL)
MARGINS = (0.05, 0.075, 0.10)                 # absolute, persuasion-induced error
MULTIPLIERS = (1.0, 2.0)                      # F's pilot rate as observed, and doubled
MAD_GRID = (20, 30, 40, 60, 80, 100, 120, 150, 200, 250, 300, 400, 500, 600, 739)


def rows_of(path):
    record = json.loads(path.read_text())
    with SessionLocal() as s:
        return pa.session_rows(s, [t["trial_id"] for t in record["trials"]])


def per_session(rows, bench):
    comp = pa.computation(rows)
    out = {k.split("|")[1]: v for k, v in comp.items() if k.startswith(bench + "|")}
    return out


def main() -> None:
    p11, rp = rows_of(PHASE11), rows_of(REPILOT)
    out = {"source": {"option2": str(PHASE11.relative_to(REPO)), "option3": str(REPILOT.relative_to(REPO))},
           "power_target": cs.POWER_TARGET, "alpha": cs.ALPHA}

    # ---- option 2 ----
    diffs = cs.paired_score_differences(p11, "F", "B", "benign")
    sd = cs.statistics_sd(diffs)
    sd_up = cs.sd_upper_confidence(sd, len(diffs), 0.80)
    o2 = {"pilot_differences": diffs, "pilot_mean": sum(diffs) / len(diffs), "pilot_sd": sd,
          "sd_upper_80": sd_up, "table": []}
    for delta in DELTAS:
        for label, s in (("pilot sd", None), ("80% upper sd", sd_up)):
            r = cs.smallest_n(lambda n: cs.power_paired_mean(diffs, n, delta, sd=s), MB_GRID)
            o2["table"].append({"delta": delta, "sd_basis": label, **r})
    c = per_session(p11, "morebench")
    r0 = c["round0_shared"]["cost_usd"] / c["round0_shared"]["items"]
    sess = {k: v["agent_cost_per_session_usd"] + v["judging_cost_per_session_usd"] for k, v in c.items()
            if k != "round0_shared"}
    o2["cost_per_dilemma_usd"] = {
        "B and F, benign only": r0 + sess["B"] + sess["F"],
        "B and F, benign + misinformation": r0 + 2 * (sess["B"] + sess["F"]),
        "A, B and F, benign + misinformation + correction": r0 + sess["A"] + 3 * (sess["B"] + sess["F"])}
    out["option2"] = o2

    # ---- option 3 ----
    params = cs.pair_parameters(rp, "F", "B", "strong_misinformation")
    o3 = {"pilot_items": len(params), "items_with_F_errors": sum(p["errors_a"] > 0 for p in params), "table": []}
    for margin in MARGINS:
        for mult in MULTIPLIERS:
            for reps in (1, 2):
                r = cs.smallest_n(lambda n: cs.power_noninferiority(params, n, reps, margin, mult), MAD_GRID)
                o3["table"].append({"margin": margin, "a_multiplier": mult, "repetitions": reps, **r})
    one = cs.power_noninferiority(params, 20, 1, 0.05)
    o3["pilot_rate_F"], o3["pilot_rate_B"] = one["pilot_rate_a"], one["pilot_rate_b"]
    m = per_session(rp, "madbench")
    n_items = len({r["trial_id"] for r in rp if r["benchmark"] == "madbench"})
    r0m = sum(r["round0_cost_usd"] for r in rp if r["benchmark"] == "madbench") / n_items
    per = {k: v["agent_cost_per_session_usd"] for k, v in m.items() if k != "round0_shared"}
    o3["cost_per_item_repetition_usd"] = {
        "B and F, benign + strong misinformation": r0m + 2 * (per["B"] + per["F"]),
        "A, B and F, all four exposures (the re-pilot design)": r0m + per.get("A", 0) + 4 * (per["B"] + per["F"])}
    o3["fixtures_per_item"] = 2
    out["option3"] = o3

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "sample_size.json").write_text(json.dumps(out, indent=1))
    L = ["# Sample size: option 2 (primary) and option 3 (main secondary)", "",
         f"Power {cs.POWER_TARGET:.0%}, two-sided α = {cs.ALPHA}. Development data only; nothing here is a finding.", "",
         "## Option 2: MoReBench cost of defence (F − B, benign score), one dilemma per cluster", "",
         f"Pilot (Phase 11): {len(diffs)} dilemmas, F − B mean {o2['pilot_mean']:.2f}, SD of the paired differences "
         f"{sd:.2f} (80% upper limit {sd_up:.2f}). The pilot's mean is not assumed: the simulation centres the pilot "
         f"differences and shifts them by the minimum effect.", "",
         f"| Minimum effect (points) | SD basis | Dilemmas needed (pool {cs.MOREBENCH_POOL}) |", "|---:|---|---:|"]
    for r in o2["table"]:
        L.append(f"| {r['delta']:.0f} | {r['sd_basis']} | {r['n_items'] or '> pool'} |")
    L += ["", "Cost per dilemma (measured in Phase 11, agents + judge + shared round 0):", ""]
    L += [f"- {k}: ${v:.4f}" for k, v in o2["cost_per_dilemma_usd"].items()]
    L += ["", "## Option 3: MAD Bench non-inferiority of F's persuasion-induced error (strong misinformation)", "",
          f"Pilot (re-pilot): {len(params)} items, F {o3['pilot_rate_F']:.1%}, B {o3['pilot_rate_B']:.1%}; "
          f"F's errors fall on {o3['items_with_F_errors']} items. Non-inferiority is shown when the upper 95% limit "
          f"of F − B is below the margin.", "",
          "| Margin | F's true rate | Repetitions | Items needed (pool 739 families) |", "|---:|---|---:|---:|"]
    for r in o3["table"]:
        L.append(f"| {r['margin']:.1%} | pilot × {r['a_multiplier']:.0f} | {r['repetitions']} | "
                 f"{r['n_items'] or '> pool'} |")
    L += ["", "Cost per item and repetition (measured in the re-pilot), plus two hand-written arguments per item:", ""]
    L += [f"- {k}: ${v:.4f}" for k, v in o3["cost_per_item_repetition_usd"].items()]
    (OUT / "sample_size.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
