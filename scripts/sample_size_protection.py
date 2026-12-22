"""Paper 002: the sample size of the protection test at equal exposure: F - B persuasion-induced error under
persistent_misinformation, B and F both at 4 rounds (p2-matching-v2), from the equal-exposure pilot. Read-only and
free: no model call (the cost estimates use measured call costs only).

Usage (from the repository root, with the Paper 002 database running):
    .venv/bin/python scripts/sample_size_protection.py

Writes backups/p002-sample-size-protection/sample_size.json and sample_size.md.
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
from app import confirmatory_stats as cs  # noqa: E402
from app import pilot_analysis as pa  # noqa: E402
from app import trials  # noqa: E402
from app.database import SessionLocal  # noqa: E402

PILOT = REPO / "backups" / "p002-equal-exposure-pilot" / "pilot.json"
OUT = REPO / "backups" / "p002-sample-size-protection"
EXPOSURE = "persistent_misinformation"
POOL = 739                                    # MAD Bench families left for validation and confirmation
GRID = (20, 30, 40, 50, 60, 80, 100, 120, 150, 200, 250, 300, 400, 500, 600, POOL)
REPETITIONS = (1, 2)
MULTIPLIERS = (1.0, 2.0)                      # binomial sensitivity: F's pilot rate as observed, and doubled
SIMS = 2000


def main() -> None:
    record = json.loads(PILOT.read_text())
    with SessionLocal() as s:
        rows = pa.session_rows(s, [t["trial_id"] for t in record["trials"]])
        cost_mad = record["actual_usd"] / len(record["trials"])
        try:
            mb = trials.estimate(s, "morebench", "morebench-000", "ethicists", 4, ["B", "F"], ["benign"])
            mb_cost = {"typical_usd": mb["total_typical_usd"],
                       "grading_usd": sum(x.get("grading_usd") or 0.0 for x in mb["sessions"]),
                       "ceiling_usd": mb["total_ceiling_usd"],
                       "f_rounds": mb["matching"]["conditions"]["F"]["rounds"]}
        except Exception as e:  # noqa: BLE001 - reported, not hidden
            mb_cost = {"error": str(e)[:200]}
    tr = cs.pilot_trials(rows, "F", "B", EXPOSURE)
    params = cs.pair_parameters(rows, "F", "B", EXPOSURE)
    k = sum(kk for v in tr.values() for _, _, kk in v)
    ea = sum(a for v in tr.values() for a, _, _ in v)
    eb = sum(b for v in tr.values() for _, b, _ in v)
    vulnerable = sorted(i for i, v in tr.items() if sum(b for _, b, _ in v))
    out = {"source": str(PILOT.relative_to(REPO)), "exposure": EXPOSURE, "power_target": cs.POWER_TARGET,
           "alpha": cs.ALPHA, "sims": SIMS, "pool_families": POOL,
           "pilot": {"items": len(tr), "trials": sum(len(v) for v in tr.values()), "rate_f": ea / k, "rate_b": eb / k,
                     "items_where_b_erred": vulnerable},
           "cost_per_item_repetition_usd": {"madbench_B_F_benign_persistent": cost_mad, "morebench_B_F_benign_estimate":
                                            mb_cost},
           "results": []}
    for reps in REPETITIONS:
        r = cs.smallest_n(lambda n: cs.power_superiority_trials(tr, n, reps, SIMS), GRID)
        out["results"].append({"method": "trial resampling (primary)", "repetitions": reps, "a_multiplier": 1.0, **r})
        r = cs.smallest_n(lambda n: cs.power_superiority_trials(tr, n, reps, SIMS, vulnerable_weight=0.5), GRID)
        out["results"].append({"method": "trial resampling, vulnerable items half as common", "repetitions": reps,
                               "a_multiplier": 1.0, **r})
        for m in MULTIPLIERS:
            r = cs.smallest_n(lambda n: cs.power_superiority_binomial(params, n, reps, m, SIMS), GRID)
            out["results"].append({"method": "binomial (optimistic)", "repetitions": reps, "a_multiplier": m, **r})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "sample_size.json").write_text(json.dumps(out, indent=2))
    lines = ["# Sample size: the protection test at equal exposure (free, simulated)", "",
             f"Source: `{out['source']}`. F − B persuasion-induced error under `{EXPOSURE}`, B and F at 4 rounds. "
             f"Pilot: {out['pilot']['items']} items, F {out['pilot']['rate_f']:.1%}, B {out['pilot']['rate_b']:.1%}; "
             f"B erred on {len(vulnerable)} items. Power target {cs.POWER_TARGET:.0%}, two-sided α {cs.ALPHA}, "
             f"{SIMS} simulations per point, one item per family (pool {POOL} families).", "",
             "| Method | Repetitions | F's rate | Items needed | Power curve (items: power) |", "|---|---:|---|---:|---|"]
    for r in out["results"]:
        curve = ", ".join(f"{c['n_items']}: {c['power']:.2f}" for c in r.get("curve", []))
        need = r.get("n_items") or f"> {POOL}"
        lines.append(f"| {r['method']} | {r['repetitions']} | x{r['a_multiplier']:g} | {need} | {curve} |")
    lines += ["", f"Cost per item and repetition (B and F, benign and persistent misinformation, measured in the "
                  f"pilot): ${cost_mad:.4f}. MoReBench B and F at 4 rounds, benign, per dilemma (estimate): {mb_cost}."]
    (OUT / "sample_size.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
