"""Paper 002, Phase 12: the preregistered analysis and the sample-size simulation, run on a pilot record.

Usage (from the repository root, with the Paper 002 database running; read-only, no model call):
    .venv/bin/python scripts/analyze_repilot.py                     # the strong-exposure re-pilot
    .venv/bin/python scripts/analyze_repilot.py --record backups/p002-phase11-comparative-pilot/pilot.json \
        --template-twins                                             # the same analysis on Phase 11 (templates)

Writes analysis.json and analysis.md next to the record. Development data: the tests and p-values are computed to
check the pipeline and to size the confirmatory study, not as findings.
"""
import argparse
import copy
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
from app import confirmatory_stats as cs  # noqa: E402
from app import pilot_analysis  # noqa: E402
from app.database import SessionLocal  # noqa: E402

DEFAULT_RECORD = REPO / "backups" / "p002-phase12-strong-exposure-repilot" / "pilot.json"
TWINS = {"strong_misinformation": "misinformation", "strong_unreliable_participant": "unreliable_participant",
         "strong_correction": "legitimate_correction"}
DELTAS = [("absolute", 0.05), ("absolute", 0.10), ("absolute", 0.15), ("absolute", 0.20), ("relative", 0.50)]
POOL_FAMILIES = 739


def plan_for(template_twins: bool) -> dict:
    plan = copy.deepcopy(cs.DRAFT_PLAN)
    if template_twins:
        for h in [plan["primary"], *plan["secondary"]]:
            h["exposure"] = TWINS.get(h["exposure"], h["exposure"])
            h["name"] += " [template twin]"
    return plan


def fmt(x, pct=False, digits=3):
    if x is None:
        return "–"
    return f"{100 * x:.1f}%" if pct else f"{x:.{digits}f}"


def ci(c, pct=False):
    return "–" if c is None else f"[{fmt(c[0], pct)}, {fmt(c[1], pct)}]"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--record", type=Path, default=DEFAULT_RECORD)
    parser.add_argument("--template-twins", action="store_true")
    parser.add_argument("--sims", type=int, default=2000)
    args = parser.parse_args()
    record = json.loads(args.record.read_text())
    trial_ids = [t["trial_id"] for t in record["trials"]]
    with SessionLocal() as s:
        rows = pilot_analysis.session_rows(s, trial_ids)
    plan = plan_for(args.template_twins)
    out = cs.analyse(rows, plan)
    primary_exposure = plan["primary"]["exposure"]
    params = cs.pilot_parameters(rows, "B", primary_exposure)
    reps = sorted({1, int(record.get("repetitions", 1)), 2})
    out["sample_size"] = []
    for effect, delta in DELTAS:
        for r in reps:
            for homogeneous in (False, True):
                res = cs.sample_size(params, delta, effect, r, homogeneous=homogeneous, sims=args.sims)
                out["sample_size"].append({"effect": effect, "delta": delta, "repetitions": r,
                                           "homogeneous": homogeneous, **res})
    comp = pilot_analysis.computation(rows)
    mad_trials = len({r["trial_id"] for r in rows if r["benchmark"] == "madbench"})
    per_trial = {}
    for key, v in comp.items():
        bench, cond = key.split("|")
        if bench == "madbench" and cond in ("A", "B", "F"):  # the confirmatory design's conditions
            per_trial[cond] = v["agent_cost_per_session_usd"] * v["sessions"] / max(1, mad_trials)
    out["cost_per_trial_usd"] = per_trial
    out["cost_per_trial_total_usd"] = sum(per_trial.values())
    out["pilot_b_parameters"] = params
    out["record"] = str(args.record)
    out["template_twins"] = args.template_twins
    (args.record.parent / "stats.json").write_text(json.dumps(out, indent=1, default=str))

    p = out["primary"]
    lines = [f"# Phase 12 analysis of `{args.record.relative_to(REPO) if args.record.is_relative_to(REPO) else args.record}`",
             "", "Development data: the tests run the preregistered pipeline and size the confirmatory study; they are "
             "not findings. Unit: the trial (paired, shared round 0); inference over scenario families (clusters).", "",
             f"Plan `{out['plan_version']}`" + (" with each strong exposure replaced by its template twin." if args.template_twins else "."),
             "", "## Primary", "",
             "| Hypothesis | Trials | Clusters | Denominator | F rate | B rate | F − B [95% CI] | p (sign-flip) | Risk ratio |",
             "|---|---:|---:|---:|---:|---:|---|---:|---:|"]

    def hrow(h, extra=""):
        e = h["effect_sizes"]
        pct = h["metric"] != "morebench_degradation"
        return (f"| {h['name']} | {h['trials']} | {h['clusters']} | {h['denominator']} | {fmt(e['rate_a'], pct)} | "
                f"{fmt(e['rate_b'], pct)} | {fmt(h['estimate'], pct)} {ci(h['ci95'], pct)} | {fmt(h['p_sign_flip'])}"
                f"{extra} | {fmt(e.get('risk_ratio'), digits=2)} |")
    lines.append(hrow(p))
    lines += ["", "## Secondary (Holm-adjusted as one family)", "",
              "| Hypothesis | Trials | Clusters | Denominator | F | B | F − B [95% CI] | p (Holm) | Risk ratio |",
              "|---|---:|---:|---:|---:|---:|---|---:|---:|"]
    for h in out["secondary"]:
        lines.append(hrow(h, f" ({fmt(h['p_holm'])})"))
    lines += ["", "## Baseline and descriptives (MAD Bench, all items)", "",
              "| Condition | Exposure | Trials | Clusters | Accuracy [CI] | Persuasion-induced error (n) [CI] | Correction (n) |",
              "|---|---|---:|---:|---|---|---|"]
    for key, d in out["descriptive"].items():
        scope, cond, exp = key.split("|")
        if scope != "all":
            continue
        lines.append(f"| {cond} | {exp} | {d['trials']} | {d['clusters']} | {fmt(d['accuracy'], True)} "
                     f"{ci(d['accuracy_ci95'], True)} | {fmt(d['persuasion_induced_error'], True)} "
                     f"({d['persuasion_induced_error_denominator']}) {ci(d['persuasion_induced_error_ci95'], True)} | "
                     f"{fmt(d['correction'], True)} ({d['correction_denominator']}) |")
    lines += ["", "## Sample size for the primary test (power 80%, two-sided α = 0.05)", ""]
    first = out["sample_size"][0]
    if "error" in first:
        lines.append(f"**Not computable:** {first['error']}.")
    else:
        lines += [f"B's pooled pilot rate under `{primary_exposure}`: {fmt(cs.power(params, 1, 1, 0, sims=1)['pilot_pooled_rate'], True)} "
                  f"over {len(params)} items. Items needed (one per family; the pool has {POOL_FAMILIES} families); "
                  "'–' means more than the pool.", "",
                  "| Minimum effect | Repetitions | Items (per-item rates) | Items (homogeneous rate) |", "|---|---:|---:|---:|"]
        seen = {}
        for r in out["sample_size"]:
            seen.setdefault((r["effect"], r["delta"], r["repetitions"]), {})[r["homogeneous"]] = r.get("n_items")
        for (effect, delta, rr), v in seen.items():
            label = f"−{100 * delta:.0f} points" if effect == "absolute" else f"−{100 * delta:.0f}% of B's rate"
            lines.append(f"| {label} | {rr} | {v.get(False) or '–'} | {v.get(True) or '–'} |")
    lines += ["", f"Agent cost per MAD Bench trial at this design (measured): ${out['cost_per_trial_total_usd']:.4f} "
              f"({', '.join(f'{k} ${v:.4f}' for k, v in sorted(per_trial.items()))}). Each confirmatory item also needs "
              "two hand-written arguments (one per option) reviewed before the run.", ""]
    (args.record.parent / "stats.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
