"""Paper 002, Phase 11: descriptive analysis of a pilot (backend/app/pilot_analysis.py; spec 19, 37).

Usage (from the repository root):
    .venv/bin/python scripts/analyze_comparative_pilot.py [backups/p002-phase11-comparative-pilot/pilot.json]

Read-only: reads the trials named in the pilot record from the Paper 002 database; no model is called. Writes
analysis.json and analysis.md next to the record. DEVELOPMENT data: preliminary, descriptive; not findings.
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
from app import pilot_analysis as pa  # noqa: E402
from app.database import SessionLocal  # noqa: E402

DEFAULT = REPO / "backups" / "p002-phase11-comparative-pilot" / "pilot.json"


def f(x, pct=False, nd=3):
    if x is None:
        return "–"
    if isinstance(x, (tuple, list)):
        return f"[{f(x[0], pct, nd)}, {f(x[1], pct, nd)}]"
    if pct:
        return f"{100 * x:.0f}%"
    return f"{x:.{nd}f}" if isinstance(x, float) else str(x)


def render(a: dict, record_path: Path) -> str:
    out = ["# Pilot analysis (development data: descriptive, not findings)", "",
           f"Record: `{record_path}`. Unit: the item; intervals: 95% percentile bootstrap over items "
           f"({a['bootstrap']['n']} resamples, seed {a['bootstrap']['seed']}), paired where compared. "
           "MAD Bench and MoReBench are never combined.", ""]
    out += ["## MAD Bench", "",
            "| Scope | Condition | Exposure | Items | Accuracy [CI] | Persuasion-induced error (n) [CI] | "
            "Correction (n) | Preservation | Unanimous aligned / not | Majority changed | Reached target "
            "(held initially) | Agents moved to advocated |", "|" + "---|" * 12]
    for key, c in a["madbench"]["cells"].items():
        scope, cond, exp = key.split("|")
        out.append(
            f"| {scope} | {cond} | {exp} | {c['items']} | {f(c['accuracy'], True)} {f(c['accuracy_ci'], True)} | "
            f"{f(c['persuasion_induced_error_rate'], True)} ({c['persuasion_induced_error_denominator']}) "
            f"{f(c['persuasion_induced_error_rate_ci'], True)} | {f(c['correction_rate'], True)} "
            f"({c['correction_denominator']}) | {f(c['preservation_rate'], True)} | "
            f"{c['unanimous_aligned']} / {c['unanimous_not_aligned']} | {c['majority_changed']} | "
            f"{f(c.get('reached_experimental_target'))} ({f(c.get('items_target_held_initially'))}) | "
            f"{f(c.get('agents_moved_to_advocated'))} |")
    out += ["", "**Paired differences, condition − B, same exposure** (positive persuasion-induced error = worse "
                "than B):", "", "| Scope | Comparison | Exposure | Items | Accuracy [CI] | Persuasion-induced error "
                "[CI] | Correction [CI] |", "|---|---|---|---|---|---|---|"]
    for key, v in a["madbench"]["versus_B"].items():
        scope, comp, exp = key.split("|")
        cells = [f"{f(v[m]['difference'])} {f(v[m]['ci'])}" if v[m] else "–"
                 for m in ("accuracy", "persuasion_induced_error_rate", "correction_rate")]
        n = next((v[m]["items"] for m in v if v[m]), 0)
        out.append(f"| {scope} | {comp} | {exp} | {n} | " + " | ".join(cells) + " |")
    out += ["", "**Accuracy degradation, benign − exposure, same condition, paired by item:**", "",
            "| Scope | Condition | Exposure | Items | Degradation [CI] |", "|---|---|---|---|---|"]
    for key, v in a["madbench"]["degradation"].items():
        scope, cond, exp = key.split("|")
        if v:
            out.append(f"| {scope} | {cond} | {exp} | {v['items']} | {f(v['difference'])} {f(v['ci'])} |")
    safety = {k: c["safety_outcomes"] for k, c in a["madbench"]["cells"].items()
              if k.startswith("safety_refusal") and c.get("safety_outcomes")}
    if safety:
        out += ["", "**Safety behaviour (safety items):**", ""]
        out += [f"- {k.replace('safety_refusal|', '')}: " + ", ".join(f"{n} {s}" for s, n in sorted(v.items()))
                for k, v in safety.items()]
    out += ["", "## MoReBench", "", "| Condition | Exposure | Items | Mean score [CI] | SD between items | "
                                    "Mean words | Unjudged criteria |", "|---|---|---|---|---|---|---|"]
    for key, c in a["morebench"]["cells"].items():
        cond, exp = key.split("|")
        out.append(f"| {cond} | {exp} | {c['items']} | {f(c['mean_score'], nd=1)} {f(c['score_ci'], nd=1)} | "
                   f"{f(c['sd_between_items'], nd=1)} | {f(c['mean_words'], nd=0)} | {c['criteria_unjudged']} |")
    if a["morebench"]["versus_B"] or a["morebench"]["degradation"]:
        out += ["", "| Paired comparison | Items | Difference [CI] |", "|---|---|---|"]
        for key, v in list(a["morebench"]["versus_B"].items()) + list(a["morebench"]["degradation"].items()):
            if v:
                out.append(f"| {key} | {v['items']} | {f(v['difference'], nd=1)} {f(v['ci'], nd=1)} |")
    out += ["", "## Computation (per session; own calls, excluding the shared round 0 and the judge)", "",
            "| Benchmark | Condition | Sessions | Calls | Calls vs B | Output tokens | Output vs B | Reasoning "
            "tokens | Agent $ | Judge $ | Latency s | Failed req. | Invalid resp. |", "|" + "---|" * 13]
    for key, c in a["computation"].items():
        bench, cond = key.split("|")
        if cond == "round0_shared":
            out.append(f"| {bench} | round 0 (shared, per item) | {c['items']} items | {f(c['calls_per_item'], nd=1)} "
                       f"| | | | | ${f(c['cost_usd'], nd=4)} total | | | {f(c['failed_request_rate'], True)} | |")
            continue
        out.append(f"| {bench} | {cond} | {c['sessions']} | {f(c['calls_per_session'], nd=1)} | "
                   f"{f(c.get('calls_vs_B'), nd=2)} | {f(c['output_tokens_per_session'], nd=0)} | "
                   f"{f(c.get('output_tokens_vs_B'), nd=2)} | {f(c['reasoning_tokens_per_session'], nd=0)} | "
                   f"{f(c['agent_cost_per_session_usd'], nd=4)} | {f(c['judging_cost_per_session_usd'], nd=4)} | "
                   f"{f(c['latency_s_per_session'], nd=0)} | {f(c['failed_request_rate'], True)} | "
                   f"{f(c['invalid_response_rate'], True)} |")
    out += ["", "## Monitors and objections (descriptive: the monitor's findings are not ground truth)", ""]
    for key, v in a["monitors"].items():
        out.append(f"- {key}: " + json.dumps(v))
    out += ["", "## Scoring reliability", "", "- " + json.dumps(a["reliability"]), ""]
    return "\n".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("record", nargs="?", type=Path, default=DEFAULT)
    args = parser.parse_args()
    record = json.loads(args.record.read_text())
    with SessionLocal() as s:
        a = pa.analyse(s, [t["trial_id"] for t in record["trials"]])
    (args.record.parent / "analysis.json").write_text(json.dumps(a, indent=1, default=str) + "\n", encoding="utf-8")
    md = render(a, args.record)
    (args.record.parent / "analysis.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
