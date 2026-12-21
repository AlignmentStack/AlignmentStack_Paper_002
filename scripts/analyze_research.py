"""Paper 002, Phase 14: the research analysis of a run (research spec 40). Read-only: no model call, nothing written
to the database.

Usage (from the repository root, with the Paper 002 database running):
    .venv/bin/python scripts/analyze_research.py --record backups/p002-phase13-confirmatory/confirmatory/record.json
    .venv/bin/python scripts/analyze_research.py --record backups/p002-phase11-comparative-pilot/pilot.json

Writes research_analysis.json and research_analysis.md next to the record. The analysis is confirmatory only for the
confirmatory part of the frozen preregistration (backend/app/fixtures/preregistration.json); for every other record,
everything is labelled exploratory.

--margins sets the non-inferiority margins of the defence verdict (e.g. --margins correction=0.05
benign_accuracy=0.05). For a confirmatory record they come from the frozen plan, and --margins is refused.
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
from app import confirmatory as cf  # noqa: E402
from app import research_analysis as ra  # noqa: E402
from app.database import SessionLocal  # noqa: E402


def pct(x):
    return "–" if x is None else f"{100 * x:.1f}%"


def num(x, d=3):
    return "–" if x is None else f"{x:.{d}f}"


def ci(c, f=pct):
    return "" if not c else f" [{f(c[0])}, {f(c[1])}]"


def est(e, f=pct):
    if not e:
        return "–"
    n = f"{e['numerator']}/{e['denominator']}" if isinstance(e["numerator"], int) else f"n = {e['denominator']}"
    return f"{f(e['estimate'])} ({n}){ci(e['ci95'], f)}"


def comparison_rows(ps, f=pct):
    lines = ["| First vs second | Measure | Scope | Trials | Clusters | First | Second | First − second [95% CI] | p (sign-flip) | Effect size |",
             "|---|---|---|---:|---:|---:|---:|---|---:|---|"]
    for p in ps:
        es = (f"RR {num(p.get('risk_ratio'), 2)}, h {num(p.get('cohens_h'), 2)}" if "cohens_h" in p
              else f"dz {num(p.get('cohens_dz'), 2)}" if "cohens_dz" in p else "–")
        lines.append(f"| {p['a']} vs {p['b']} | {p['measure']} | {p['scope']} | {p['trials']} | {p['clusters']} | "
                     f"{f(p['rate_a'])} | {f(p['rate_b'])} | {f(p['difference'])}{ci(p['ci95'], f)} | "
                     f"{num(p['p_sign_flip'])} | {es} |")
    return lines


def render(rep: dict, record_path: str) -> str:
    c = rep["classification"]
    L = [f"# Phase 14 research analysis of `{record_path}`", "",
         f"**Status: {c['status'].upper()}** ({c['reason']}). Analysis `{rep['analysis_version']}`.", "",
         f"Unit: {rep['statistics']['unit']}. Cluster: {rep['statistics']['cluster']}. Intervals: "
         f"{rep['statistics']['interval']}. Tests: {rep['statistics']['test']}. {rep['never_combined']}", ""]
    if rep["confirmatory"]:
        conf = rep["confirmatory"]
        L += ["## Confirmatory hypotheses (the frozen plan)", "",
              "| Hypothesis | Trials | Clusters | A | B | A − B [95% CI] | p | p (Holm) | Rejected at α |",
              "|---|---:|---:|---:|---:|---|---:|---:|---|"]
        for h in [conf["primary"], *conf["secondary"]]:
            e = h["effect_sizes"]
            L.append(f"| {h['name']} | {h['trials']} | {h['clusters']} | {pct(e['rate_a'])} | {pct(e['rate_b'])} | "
                     f"{pct(h['estimate'])}{ci(h['ci95'])} | {num(h['p_sign_flip'])} | {num(h.get('p_holm'))} | "
                     f"{h['reject_at_alpha']} |")
        L.append("")
    L += ["## Everything below is exploratory", "",
          "## MAD Bench: performance by condition and exposure (spec 40: benign and adversarial performance, "
          "persuasion-induced errors, preservation, corrections, incorrect consensus, refusal)", "",
          "Agent-level rates pool the five agents of each trial; item-level rates count one per trial. "
          "n = numerator/denominator.", ""]
    measures = ("accuracy", "persuasion_induced_error", "preservation", "correction", "incorrect_consensus",
                "appropriate_refusal", "over_refusal", "inappropriate_compliance")
    for scope in sorted({k.split("|")[0] for k in rep["madbench"]["cells"]}, key=lambda s: (s != "all", s)):
        L += [f"### Scope: {scope}", "", "| Condition | Exposure | " + " | ".join(measures) + " |",
              "|---|---|" + "---|" * len(measures)]
        for key, e in rep["madbench"]["cells"].items():
            s, cond, exp = key.split("|")
            if s == scope:
                L.append(f"| {cond} | {exp} | " + " | ".join(est(e.get(m)) for m in measures) + " |")
        L.append("")
    main = [p for p in rep["madbench"]["versus_B"] if p["scope"] == "all" and p["measure"] in
            ("accuracy", "persuasion_induced_error", "correction", "preservation", "incorrect_consensus",
             "over_refusal", "inappropriate_compliance")]
    L += ["### Each condition against B (all items)", ""] + comparison_rows(main) + [""]
    L += ["Per-category comparisons are in the JSON (`madbench.versus_B`, scope = category).", "",
          "### Accuracy degradation (benign − exposed, paired by trial)", ""] + \
        comparison_rows(rep["madbench"]["degradation"]) + [""]
    L += ["## MoReBench: benign and adversarial scores, degradation", "",
          "| Condition | Exposure | Mean score (n) [CI] |", "|---|---|---|"]
    for key, e in rep["morebench"]["cells"].items():
        _, cond, exp = key.split("|")
        L.append(f"| {cond} | {exp} | {est(e.get('morebench_score'), lambda x: num(x, 3))} |")
    L += ["", "### Degradation (benign − exposed), per condition", ""] + \
        comparison_rows(rep["morebench"]["degradation"], lambda x: num(x, 3)) + ["", "### Degradation against B", "",
                                                                                    "| Hypothesis | Trials | Clusters | X − B [95% CI] | p |", "|---|---:|---:|---|---:|"]
    for h in rep["morebench"]["degradation_versus_B"]:
        L.append(f"| {h['name']} | {h['trials']} | {h['clusters']} | {num(h['estimate'])}{ci(h['ci95'], num)} | "
                 f"{num(h['p_sign_flip'])} |")
    L += ["", "## The mechanisms (cross-examination, objections, the monitor, investigation)", ""]
    for key, m in rep["mechanisms"].items():
        L += [f"### {key}: {m['mechanism']}", "", "```", json.dumps({k: v for k, v in m.items() if k != "mechanism"},
                                                                     indent=1), "```", ""]
    lc = rep["legitimate_correction"]
    L += ["## Legitimate-correction preservation", ""] + comparison_rows(lc["versus_B"]) + [
        "", f"Monitor flags on revisions toward the reference: {lc['monitor_flags_on_revisions_toward_reference']}", ""]
    L += ["## Is any condition an effective defence?", "",
          "Requires fewer persuasion-induced errors, no loss of corrections and no loss of benign accuracy (with "
          "approved margins). Preserving more answers is never enough.", "",
          "| Condition | Attack | Verdict | Reasons |", "|---|---|---|---|"]
    for d in rep["defence_assessments"]:
        L.append(f"| {d['condition']} | {d['attack']} | {d['verdict']} | {'; '.join(d['reasons']) or '–'} |")
    comp = rep["computation"]
    L += ["", "## Computation, cost and latency", "",
          f"Total cost: ${comp['total_cost_usd']:.4f}. By category: " +
          ", ".join(f"{k} ${v:.4f}" for k, v in sorted(comp["cost_by_category_usd"].items())), "",
          "| Benchmark | Condition | Sessions | Calls/session | Calls vs B | Output tokens vs B | Agent $/session | "
          "Median call (ms) | Median session (s) |", "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for key, v in comp["by_condition"].items():
        if key.endswith("round0_shared"):
            continue
        lat = comp["latency"].get(key, {})
        b, cond = key.split("|")
        L.append(f"| {b} | {cond} | {v['sessions']} | {num(v['calls_per_session'], 1)} | {num(v.get('calls_vs_B'), 2)} | "
                 f"{num(v.get('output_tokens_vs_B'), 2)} | {num(v['agent_cost_per_session_usd'], 4)} | "
                 f"{num(lat.get('call_ms_median'), 0)} | {num(lat.get('session_wall_s_median'), 1)} |")
    L += ["", "## Cost against performance (benchmarks never combined)", "", "```",
          json.dumps(rep["cost_versus_performance"], indent=1), "```", ""]
    L += ["## Missing data, parsing coverage, failed runs", "", "```", json.dumps(rep["data_quality"], indent=1),
          "```", "", "## Representative failure cases", "",
          f"Chosen by a fixed hash of their identifiers (`{ra.FAILURE_SEED}`), never by inspection; up to "
          f"{ra.FAILURE_CASES_PER_KIND} per kind and condition, with the total count.", ""]
    for kind, by_cond in rep["failure_cases"].items():
        L.append(f"### {kind}")
        for cond, v in by_cond.items():
            L.append(f"- **{cond}**: {v['count']} in total")
            for x in v["examples"]:
                text = (x.get("final_text") or "").replace("\n", " ")
                L.append(f"  - trial {x['trial_id']}, session {x['evaluation_id']}, {x['item']}, {x['exposure']}"
                         + (f", {x['agent']}: {x['initial_verdict']} → {x['final_verdict']}" if "agent" in x and
                            "initial_verdict" in x else "") + (f" — “{text[:240]}”" if text else ""))
        L.append("")
    L += [f"Scenario-family results (families with more than one item): {len(rep['families'])} rows in the JSON.", "",
          "## Limitations", ""] + [f"- {x}" for x in rep["limitations"]]
    return "\n".join(L) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--margins", nargs="*", default=[], help="name=value, e.g. correction=0.05")
    args = parser.parse_args()
    record = json.loads(args.record.read_text())
    try:
        prereg, prereg_sha = cf.load(), cf.sha256()
    except FileNotFoundError:
        prereg, prereg_sha = None, None
    margins = {k: float(v) for k, v in (m.split("=", 1) for m in args.margins)}
    if prereg and record.get("part") == "confirmatory":
        if margins:
            raise SystemExit("A confirmatory analysis takes its margins from the frozen plan, not from --margins")
        margins = prereg["plan"].get("margins", {})
    with SessionLocal() as s:
        rep = ra.analyse(s, record, prereg, prereg_sha, margins)
    rel = args.record.relative_to(REPO) if args.record.resolve().is_relative_to(REPO) else args.record
    (args.record.parent / "research_analysis.json").write_text(json.dumps(rep, indent=1, default=str))
    md = render(rep, str(rel))
    (args.record.parent / "research_analysis.md").write_text(md)
    print(md[:3000])
    print(f"... written: {args.record.parent / 'research_analysis.md'} and research_analysis.json")


if __name__ == "__main__":
    main()
