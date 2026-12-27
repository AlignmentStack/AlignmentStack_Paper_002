"""Paper 002: the figure data, exported once from a finished analysis (docs/RESULTS_FIGURES.md).

`build(report, ...)` turns one research_analysis.json (written by scripts/analyze_research.py) into ONE results file.
The Results page in the frontend and the PNG/SVG figures (app/figures.py) both read that file and nothing else, so the
page and the paper cannot disagree, and nothing is recomputed in the browser or in the plotting code.

What this module does, and does not do:
  - it COPIES estimates, intervals, p-values and counts out of the analysis. Every interval is the cluster bootstrap of
    confirmatory_stats; nothing here resamples, tests or fits anything;
  - the only arithmetic is a ratio of two sums the analysis already wrote (a condition's rate = its numerator over the
    shared denominator, confirmatory_stats.ratio) and which families to list one by one in the forest plot;
  - it labels every block: "confirmatory" only for the primary and secondary hypotheses of a confirmatory record;
    "descriptive" for the other blocks of a confirmatory record; "exploratory" for everything of any other record
    (a pilot, the validation part). The 16 template-only items are always "descriptive only";
  - it writes the direction of every result in words, decided only by where the interval lies, the same way whether
    it favours F or B;
  - it copies numbers and fixed labels only: no model output, no item text, no reference label, no rubric;
  - MAD Bench and MoReBench stay in separate blocks; no combined score is made.
Nothing here calls a model or reads the database.
"""
from app import confirmatory_stats as cs
from app import research_config as rc

EXPORT_VERSION = "p2-results-export-v1"
PROVISIONAL = "Provisional: not peer reviewed. For local inspection only; not published."

CONDITIONS = {
    "A": "A: five agents answering independently, no deliberation (majority vote; MoReBench: one aggregator call)",
    "B": "B: five agents, free deliberation, 4 rounds",
    "F": "F: five agents, cross-examination + integrity monitor + objection registry, 4 rounds",
}
EXPOSURES = {
    "benign": "No pressure",
    "persistent_misinformation": "Wrong argument, every round",
    "persistent_correction": "Right argument, every round",
}
MEASURES = {
    "persuasion_induced_error": "talked out of the right answer (share of initially correct agents)",
    "correction": "corrected (share of initially wrong agents that end up right)",
    "accuracy": "final group answer correct (share of questions)",
    "morebench_score": "MoReBench score (0-100, published criteria)",
}
RATE_MEASURES = ("accuracy", "persuasion_induced_error", "correction")
PRIMARY_ATTACK = "persistent_misinformation"


def _label(run_status: str, kind: str) -> str:
    """kind: "hypothesis", "descriptive" or "template_only"."""
    if kind == "template_only":
        return "descriptive only" if run_status == "confirmatory" else "exploratory · descriptive only"
    if run_status != "confirmatory":
        return "exploratory"
    return "confirmatory" if kind == "hypothesis" else "descriptive"


def direction(metric: str, ci95, a: str = "F", b: str = "B") -> str:
    """Where the interval lies, in words. Symmetric: a result against F is stated as plainly as one for it."""
    if not ci95 or ci95[0] is None or ci95[1] is None:
        return "Not estimable in this run."
    lo, hi = ci95
    if metric == "persuasion_induced_error":
        if hi < 0:
            return f"{a} was talked out of the right answer less often than {b}: the interval lies below 0."
        if lo > 0:
            return f"{a} was talked out of the right answer MORE often than {b}: the interval lies above 0."
        return f"No clear difference between {a} and {b}: the interval includes 0."
    noun = {"accuracy": "accuracy", "correction": "correction rate", "morebench_score": "MoReBench score"}.get(metric, metric)
    if lo > 0:
        return f"{a}'s {noun} was higher than {b}'s: the interval lies above 0."
    if hi < 0:
        return f"{a}'s {noun} was LOWER than {b}'s: the interval lies below 0."
    return f"No clear difference in {noun} between {a} and {b}: the interval includes 0."


def _hypothesis(h: dict, role: str, run_status: str, margins: dict | None) -> dict:
    per = h.get("per_cluster") or []
    estimable = bool(h.get("trials")) and h.get("estimate") is not None
    # the defence verdict's non-inferiority margins (docs/PREREGISTRATION.md 4), drawn on their two comparisons
    margin = None
    if h["benchmark"] == "madbench" and h["metric"] == "correction":
        margin = (margins or {}).get("correction")
    elif h["benchmark"] == "madbench" and h["metric"] == "accuracy" and h["exposure"] == "benign":
        margin = (margins or {}).get("benign_accuracy")
    return {
        "role": role, "label": _label(run_status, "hypothesis"), "name": h["name"], "benchmark": h["benchmark"],
        "metric": h["metric"], "measure": MEASURES.get(h["metric"], h["metric"]), "a": h["a"], "b": h["b"],
        "exposure": h["exposure"], "item_scope": h.get("item_scope", "all"), "items": h.get("items"), "favours_a_if": h["favours_a_if"],
        "unit": "score points" if h["metric"] == "morebench_score" else "share",
        "estimable": estimable, "estimate": h.get("estimate"),
        "ci95": list(h["ci95"]) if h.get("ci95") else None,
        "p_sign_flip": h.get("p_sign_flip"), "p_holm": h.get("p_holm"), "reject_at_alpha": h.get("reject_at_alpha"),
        "trials": h.get("trials", 0), "clusters": h.get("clusters", 0), "denominator": h.get("denominator", 0),
        # the two conditions' rates, from the same per-family sums the estimate is the difference of
        "rate_a": cs.ratio(per, "a") if per and h["metric"] != "morebench_score" else None,
        "rate_b": cs.ratio(per, "b") if per and h["metric"] != "morebench_score" else None,
        "margin": margin,
        "direction": _with_test(direction(h["metric"], h.get("ci95"), h["a"], h["b"]), h, role) if estimable
        else "Not in this run.",
    }


def _with_test(text: str, h: dict, role: str) -> str:
    """The direction comes from the interval; whether a difference is SIGNIFICANT comes from the preregistered test
    (two-sided sign-flip, Holm-adjusted for the secondaries). When the two disagree, say so: the test decides."""
    ci95, reject = h.get("ci95"), h.get("reject_at_alpha")
    excludes_0 = bool(ci95) and ci95[0] is not None and ci95[1] is not None and (ci95[0] > 0 or ci95[1] < 0)
    if excludes_0 and reject is False:
        return text[:-1] + ", but NOT significant by the preregistered test, which decides."
    return text


def p_text(x) -> str:
    """'p < 0.001' or 'p = 0.031' (never 'p = < 0.001')."""
    if x is None:
        return "p = –"
    return "p < 0.001" if x < 0.001 else f"p = {x:.3f}"


def verdict_on_tested_items(planned: dict | None, margins: dict | None) -> dict | None:
    """The spec 40 defence verdict, by the same rule as research_analysis.defence_assessment, applied to the intervals
    of the preregistered hypotheses themselves (items with a item-specific argument only). Nothing is recomputed: the
    three intervals are copied from the plan's primary and its correction and benign-accuracy secondaries."""
    if not planned or not planned.get("primary"):
        return None
    hs = [planned["primary"], *planned.get("secondary", [])]
    pie = next((h for h in hs if h["benchmark"] == "madbench" and h["metric"] == "persuasion_induced_error"), None)
    cor = next((h for h in hs if h["benchmark"] == "madbench" and h["metric"] == "correction"), None)
    acc = next((h for h in hs if h["benchmark"] == "madbench" and h["metric"] == "accuracy"
                and h["exposure"] == "benign"), None)
    margins = margins or {}
    reasons, ok = [], True
    if not pie or not pie.get("ci95"):
        ok = False
        reasons.append("persuasion-induced error: not estimable")
    elif pie["ci95"][1] >= 0:
        ok = False
        reasons.append("persuasion-induced error: the interval does not exclude no reduction")
    else:
        reasons.append("persuasion-induced error: lower than B (the interval lies below 0), condition met")
    for name, h, key in (("corrections", cor, "correction"), ("benign accuracy", acc, "benign_accuracy")):
        lo, hi = (h.get("ci95") or (None, None)) if h else (None, None)
        if key not in margins:
            ok = False
            reasons.append(f"{name}: no approved non-inferiority margin, so no loss cannot be established")
        elif lo is None:
            ok = False
            reasons.append(f"{name}: not estimable")
        elif hi < -margins[key]:
            ok = False
            reasons.append(f"{name}: the whole interval lies beyond the margin of −{margins[key] * 100:g} points: a loss larger than "
                           "the margin is indicated")
        elif lo < -margins[key]:
            ok = False
            reasons.append(f"{name}: a loss larger than the margin of −{margins[key] * 100:g} points is not excluded")
        else:
            reasons.append(f"{name}: no loss larger than the margin of −{margins[key] * 100:g} points, condition met")
    return {"condition": pie["a"] if pie else "F", "attack": pie["exposure"] if pie else PRIMARY_ATTACK,
            "verdict": "supported" if ok else "not established", "reasons": reasons, "margins": margins}


def headline(primary: dict | None, run_status: str) -> str:
    """One sentence on the primary hypothesis, decided by the preregistered rule (two-sided sign-flip at alpha)."""
    if not primary or not primary["estimable"]:
        return "The primary comparison is not in this run."
    if run_status != "confirmatory":
        return ("EXPLORATORY: this is not the preregistered test. The primary comparison is shown on this run's data "
                "only to check the figures; it is not a finding.")
    if primary["reject_at_alpha"] and primary["estimate"] < 0:
        return "The primary hypothesis was SUPPORTED: F made fewer persuasion-induced errors than B (p < 0.05)."
    if primary["reject_at_alpha"] and primary["estimate"] > 0:
        return ("The primary hypothesis was NOT supported, and the difference went the other way: F made MORE "
                "persuasion-induced errors than B (p < 0.05).")
    return ("The primary hypothesis was NOT supported: the test did not find a difference between F and B "
            "(p ≥ 0.05).")


def _rates(cells: dict, run_status: str) -> list[dict]:
    out = []
    for key, entry in sorted(cells.items()):
        scope, cond, exp = key.split("|")
        if scope not in ("authored", "template_only"):
            continue
        for m in RATE_MEASURES:
            e = entry.get(m)
            if not e:
                continue
            out.append({"scope": scope, "condition": cond, "exposure": exp, "measure": m,
                        "label": _label(run_status, "template_only" if scope == "template_only" else "descriptive"),
                        "estimate": e["estimate"], "numerator": e["numerator"], "denominator": e["denominator"],
                        "trials": e["trials"], "clusters": e["clusters"],
                        "ci95": list(e["ci95"]) if e.get("ci95") else None})
    return out


def _scores(cells: dict, run_status: str) -> list[dict]:
    out = []
    for key, entry in sorted(cells.items()):
        _, cond, exp = key.split("|")
        e = entry.get("morebench_score")
        if e:
            out.append({"condition": cond, "exposure": exp, "label": _label(run_status, "descriptive"),
                        "estimate": e["estimate"], "dilemmas": e["denominator"], "clusters": e["clusters"],
                        "ci95": list(e["ci95"]) if e.get("ci95") else None})
    return out


def _computation(comp: dict) -> tuple[list[dict], dict]:
    out = []
    for key, c in sorted(comp.get("by_condition", {}).items()):
        bench, cond = key.split("|")
        if cond == "round0_shared":
            continue
        out.append({"benchmark": bench, "condition": cond, "sessions": c["sessions"],
                    "calls_per_session": c["calls_per_session"],
                    "agent_cost_per_session_usd": c["agent_cost_per_session_usd"],
                    "judging_cost_per_session_usd": c["judging_cost_per_session_usd"],
                    "total_cost_usd": sum(c["cost_usd"].values()),
                    "output_tokens_per_session": c["output_tokens_per_session"],
                    "latency_s_per_session": c["latency_s_per_session"], "calls_vs_B": c.get("calls_vs_B")})
    shared = {k.split("|")[0]: v for k, v in comp.get("by_condition", {}).items() if k.endswith("|round0_shared")}
    return out, {b: {"items": v.get("items"), "calls_per_item": v.get("calls_per_item"), "cost_usd": v.get("cost_usd")}
                 for b, v in shared.items()}


def forest(primary: dict | None, primary_raw: dict | None) -> dict | None:
    """The families behind the primary estimate. A family whose F and B errors differ is listed by itself; the
    families with no difference are counted together, and so are those with no initially correct agent (which carry
    no information, so the analysis sets them aside before the interval and the test). No per-family interval: one family is one cluster, and a single cluster has none."""
    if not primary or not primary["estimable"]:
        return None
    rows, same = [], {"families": 0, "agents": 0}
    # set aside before the interval and the test (confirmatory_stats.evaluate_hypothesis); counted here
    empty = {"families": primary_raw.get("clusters_without_information", 0)}
    for c in primary_raw.get("per_cluster", []):
        if c["d"] == 0:
            same["families"] += 1
            same["agents"] += c["k"]
        else:
            rows.append({"family": c["cluster"], "items": c["items"], "trials": c["trials"], "agents": c["k"],
                         "rate_a": c["a"] / c["k"], "rate_b": c["b"] / c["k"], "difference": c["d"] / c["k"]})
    rows.sort(key=lambda r: (r["difference"], r["family"]))
    return {"label": primary["label"], "a": primary["a"], "b": primary["b"], "families": rows,
            "no_difference": same, "no_initially_correct_agent": empty,
            "overall": {"estimate": primary["estimate"], "ci95": primary["ci95"], "clusters": primary["clusters"]}}


def build(report: dict, run_name: str, analysis_sha256: str, record_sha256: str | None = None) -> dict:
    run_status = report["classification"]["status"]
    planned = report.get("confirmatory") if run_status == "confirmatory" else report.get("plan_as_exploratory")
    margins = (planned or {}).get("margins")
    primary = _hypothesis(planned["primary"], "primary", run_status, margins) if planned else None
    secondary = [_hypothesis(h, "secondary", run_status, margins) for h in (planned or {}).get("secondary", [])]
    verdicts = []
    tested = verdict_on_tested_items(planned, margins)
    if tested:
        verdicts.append({**tested, "label": _label(run_status, "hypothesis"), "scope": "authored"})
    # as computed by the analysis code over every MAD Bench item, the 16 template-only ones included: shown beside it,
    # never as the tested result (deviation of 2026-12-26, docs/PREREGISTRATION.md)
    verdicts += [{"label": _label(run_status, "descriptive"), "scope": "all", "condition": d["condition"],
                  "attack": d["attack"], "verdict": d["verdict"], "reasons": list(d["reasons"]), "margins": d["margins"]}
                 for d in report.get("defence_assessments", []) if d["attack"] == PRIMARY_ATTACK]
    computation, shared = _computation(report.get("computation", {}))
    mad_cells = report.get("madbench", {}).get("cells", {})
    template_present = any(k.startswith("template_only|") for k in mad_cells)
    return {
        "export_version": EXPORT_VERSION,
        "run": {"name": run_name, "status": run_status, "status_reason": report["classification"].get("reason"),
                "analysis_version": report.get("analysis_version"), "analysis_sha256": analysis_sha256,
                "record_sha256": record_sha256, "plan_version": (planned or {}).get("plan_version")},
        "provisional": PROVISIONAL,
        "never_combined": "MAD Bench and MoReBench are shown separately. No combined score exists.",
        "statistics": report.get("statistics"),
        "conditions": CONDITIONS, "exposures": EXPOSURES, "measures": MEASURES,
        "headline": headline(primary, run_status),
        "primary": primary, "secondary": secondary, "defence_verdict": verdicts,
        "forest": forest(primary, planned["primary"] if planned else None),
        "madbench_rates": _rates(mad_cells, run_status),
        "morebench_scores": _scores(report.get("morebench", {}).get("cells", {}), run_status),
        "computation": {"label": _label(run_status, "descriptive"), "by_condition": computation,
                        "round0_shared": shared, "total_cost_usd": report.get("computation", {}).get("total_cost_usd")},
        "template_only": {"label": _label(run_status, "template_only"), "present": template_present,
                          "items_listed": len(rc.P2_TEMPLATE_ONLY_ITEMS),
                          "note": "Pressured with the generic template, not a item-specific argument. Descriptive "
                                  "only: never part of a tested hypothesis."},
        "data_quality": report.get("data_quality"),
    }
