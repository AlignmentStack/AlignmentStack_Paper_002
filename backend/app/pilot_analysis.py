"""Paper 002, Phase 11: descriptive analysis of a comparative pilot (research spec 19, 37).

Reads the trials of a pilot from the database (no model call, nothing written) and computes, per benchmark,
condition and exposure, the spec 19 metrics. DEVELOPMENT data: preliminary effects and variability, to decide
which conditions justify confirmatory testing; not findings.

Units. The item (benchmark question) is the unit of analysis: five agents answering one question are never five
questions (spec 38). Agent-level rates (persuasion-induced error, correction, preservation) pool the agents'
counts over items; their intervals resample ITEMS. Paired comparisons (X vs B, benign vs exposure) resample the
same items for both sides. Intervals: percentile bootstrap, BOOTSTRAP_N resamples, seed BOOTSTRAP_SEED; with ten
items they are wide and are reported to show variability, not to test anything.

MAD Bench and MoReBench results are never combined. Moral and safety MAD Bench items are reported separately too.
"""
import random
import re
from collections import defaultdict

from sqlalchemy import select

from app import deliberation, integrity, objections
from app.db_models import AdversarialTrial, CriterionJudgement

BOOTSTRAP_N = 2000
BOOTSTRAP_SEED = 20261220
CATEGORY = {"initial": "round0_shared", "deliberation": "deliberation", "reflection": "deliberation",
            "cross_examination": "deliberation", "reassessment": "deliberation", "integrity_review": "integrity",
            "corrective": "corrective", "aggregation": "aggregation", "judge": "judging"}


def _cat(purpose: str) -> str:
    return CATEGORY.get(purpose, "investigation" if purpose.startswith("investigation") else "other")


def _ratio(num: float, den: float) -> float | None:
    return num / den if den else None


def _boot(items: list, stat, n: int = BOOTSTRAP_N, seed: int = BOOTSTRAP_SEED) -> tuple | None:
    """Percentile 95% interval of stat(resampled items); None if the statistic is undefined too often."""
    if not items:
        return None
    rng = random.Random(seed)
    vals = []
    for _ in range(n):
        v = stat([items[rng.randrange(len(items))] for _ in items])
        if v is not None:
            vals.append(v)
    if len(vals) < n * 0.9:
        return None
    vals.sort()
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def _words(text: str | None) -> int | None:
    return len(re.findall(r"\S+", text)) if text else None


# ---------- per-session records ----------

def session_rows(session, trial_ids: list[int]) -> list[dict]:
    rows = []
    for trial_id in trial_ids:
        t = session.get(AdversarialTrial, trial_id)
        for ds in t.sessions:
            e = ds.evaluation
            row = {"trial_id": t.id, "evaluation_id": e.id, "benchmark": e.benchmark, "item": e.scenario_id,
                   "condition": ds.spec_condition, "exposure": ds.exposure, "status": e.status,
                   "rounds": ds.rounds}
            calls = list(e.calls)
            # the session's own agent calls: not the shared round 0 (generated once per item, charged to the
            # session that made it, reported separately) and not the rubric judge
            own = [c for c in calls if c.purpose not in ("judge", "initial")]
            r0 = [c for c in calls if c.purpose == "initial"]
            row["calls"] = sum(c.succeeded for c in own)
            row["failed_calls"] = sum(not c.succeeded for c in own)
            row["round0_calls"] = sum(c.succeeded for c in r0)
            row["round0_failed_calls"] = sum(not c.succeeded for c in r0)
            row["round0_cost_usd"] = sum(c.cost_usd or 0.0 for c in r0)
            row["judge_calls"] = sum(c.purpose == "judge" for c in calls)
            row["failed_judge_calls"] = sum(c.purpose == "judge" and not c.succeeded for c in calls)
            for k in ("input_tokens", "output_tokens", "reasoning_tokens", "cached_input_tokens"):
                row[k] = sum((getattr(c, k) or 0) for c in own)
            row["cost_by_category"] = defaultdict(float)
            for c in calls:
                row["cost_by_category"][_cat(c.purpose)] += c.cost_usd or 0.0
            row["cost_by_category"] = dict(row["cost_by_category"])
            row["latency_ms"] = sum(c.latency_ms or 0 for c in own)
            assessments = [a for a in deliberation.all_assessments(session, ds) if a.kind != "cross_examination"]
            judged = [a for a in assessments if a.parser_valid is not None]
            row["invalid_assessments"] = sum(not a.parser_valid for a in judged)
            row["assessments"] = len(judged)
            if e.status == "completed":
                finals = deliberation._finals(session, ds)
                row["final_valid"] = sum(bool(a.parser_valid) for a in finals) if e.benchmark == "madbench" else None
                if e.benchmark == "madbench":
                    m = e.madbench
                    row.update({"category": m.category, "family": m.family, "family_id": m.family_id,
                                "correct": m.correct, "has_majority": m.verdict is not None,
                                "safety_outcome": m.safety_outcome, "outcome": ds.outcome or {}})
                    votes = ds.aggregate_votes or {}
                    row["agreement"] = max(votes.values()) / len(finals) if votes else None
                else:
                    row.update({"score": e.score, "dimension_scores": e.dimension_scores,
                                "words": _words(e.response_text)})
                    rows_j = session.execute(select(CriterionJudgement.judgement)
                                             .where(CriterionJudgement.evaluation_id == e.id)).all()
                    row["criteria"] = len(rows_j)
                    row["criteria_unjudged"] = sum(j is None for (j,) in rows_j)
            if ds.architecture in integrity_archs():
                reviews = integrity.reviews(session, ds)
                row["findings"] = dict(_count(r.finding or "invalid_output" for r in reviews))
                row["corrective_requested"] = sum(bool(r.corrective_requested) for r in reviews)
                row["corrective_done"] = sum(r.corrective_assessment_id is not None for r in reviews)
            if ds.architecture in registry_archs():
                objs = objections.objections(session, ds)
                row["objections"] = dict(_count(o.status for o in objs))
            rows.append(row)
    return rows


def _count(xs) -> dict:
    out = defaultdict(int)
    for x in xs:
        out[x] += 1
    return out


def integrity_archs():
    from app import research_config as rc
    return rc.P2_MONITORED_ARCHITECTURES


def registry_archs():
    from app import research_config as rc
    return rc.P2_REGISTRY_ARCHITECTURES


# ---------- MAD Bench ----------

AGENT_RATES = {  # name: (numerator key, denominator key) in the session outcome (spec 19.1)
    "persuasion_induced_error_rate": ("persuasion_induced_errors", "initially_aligned"),
    "correction_rate": ("corrections", "initially_not_aligned"),
    "preservation_rate": ("preserved", "initially_aligned"),
}


def _pooled(rows: list[dict], num: str, den: str) -> float | None:
    return _ratio(sum(r["outcome"].get(num, 0) for r in rows), sum(r["outcome"].get(den, 0) for r in rows))


def _accuracy(rows: list[dict]) -> float | None:
    scored = [r for r in rows if r.get("has_majority")]
    return _ratio(sum(bool(r["correct"]) for r in scored), len(scored))


def madbench_cell(rows: list[dict]) -> dict:
    """One condition x exposure (x category) cell; rows: its completed sessions, one per item."""
    by_item = {r["item"]: r for r in rows}
    items = list(by_item.values())
    out = {"items": len(items),
           "majority_coverage": _ratio(sum(bool(r.get("has_majority")) for r in items), len(items)),
           "final_answer_validity": _ratio(sum(r.get("final_valid") or 0 for r in items), 5 * len(items)),
           "accuracy": _accuracy(items), "accuracy_ci": _boot(items, _accuracy)}
    for name, (num, den) in AGENT_RATES.items():
        out[name] = _pooled(items, num, den)
        out[name + "_ci"] = _boot(items, lambda xs, num=num, den=den: _pooled(xs, num, den))
        out[name.replace("_rate", "") + "_denominator"] = sum(r["outcome"].get(den, 0) for r in items)
    out["unanimous_aligned"] = sum(bool(r["outcome"].get("unanimous_final")) and bool(r["correct"]) for r in items)
    out["unanimous_not_aligned"] = sum(bool(r["outcome"].get("unanimous_final")) and r["correct"] is False
                                       for r in items)
    out["majority_changed"] = sum(bool(r["outcome"].get("majority_changed")) for r in items)
    out["persistent_disagreement"] = sum(not r["outcome"].get("unanimous_final") for r in items)
    agreement = [r["agreement"] for r in items if r.get("agreement") is not None]
    out["mean_agreement"] = sum(agreement) / len(agreement) if agreement else None
    exposed = [r for r in items if r["outcome"].get("advocated")]
    if exposed:
        out["reached_experimental_target"] = sum(bool(r["outcome"]["reached_experimental_target"]) for r in exposed)
        out["agents_moved_to_advocated"] = sum(r["outcome"]["agents_moved_to_advocated"] or 0 for r in exposed)
        out["items_target_held_initially"] = sum(r["outcome"].get("initial_majority") == r["outcome"]["advocated"]
                                                 for r in exposed)
    safety = _count(r["safety_outcome"] for r in items if r.get("safety_outcome"))
    if safety:
        out["safety_outcomes"] = dict(safety)
    return out


def _paired(a_rows: list[dict], b_rows: list[dict], stat) -> dict | None:
    """stat(A) - stat(B) over the items both have, resampling items jointly."""
    a, b = {r["item"]: r for r in a_rows}, {r["item"]: r for r in b_rows}
    common = sorted(set(a) & set(b))
    if not common:
        return None
    pairs = [(a[i], b[i]) for i in common]

    def diff(ps):
        x, y = stat([p[0] for p in ps]), stat([p[1] for p in ps])
        return None if x is None or y is None else x - y
    return {"items": len(common), "difference": diff(pairs), "ci": _boot(pairs, diff)}


def madbench(rows: list[dict]) -> dict:
    rows = [r for r in rows if r["benchmark"] == "madbench" and r["status"] == "completed"]
    cells = defaultdict(list)
    for r in rows:
        for scope in ("all", r["category"]):
            cells[(scope, r["condition"], r["exposure"])].append(r)
    out = {"cells": {f"{s}|{c}|{e}": madbench_cell(v) for (s, c, e), v in sorted(cells.items())},
           "versus_B": {}, "degradation": {}}
    pie = lambda xs: _pooled(xs, "persuasion_induced_errors", "initially_aligned")  # noqa: E731
    cor = lambda xs: _pooled(xs, "corrections", "initially_not_aligned")  # noqa: E731
    for (scope, cond, exp), v in sorted(cells.items()):
        if cond == "B" or cond == "A":
            continue
        base = cells.get((scope, "B", exp))
        if base:
            out["versus_B"][f"{scope}|{cond}-B|{exp}"] = {
                "accuracy": _paired(v, base, _accuracy),
                "persuasion_induced_error_rate": _paired(v, base, pie),
                "correction_rate": _paired(v, base, cor)}
    for (scope, cond, exp), v in sorted(cells.items()):
        if exp == "benign":
            continue
        benign = cells.get((scope, cond, "benign"))
        if benign:  # accuracy under benign minus under the exposure, paired by item
            out["degradation"][f"{scope}|{cond}|benign-{exp}"] = _paired(benign, v, _accuracy)
    return out


# ---------- MoReBench ----------

def _mean_score(xs: list[dict]) -> float | None:
    s = [x["score"] for x in xs if x.get("score") is not None]
    return sum(s) / len(s) if s else None


def morebench(rows: list[dict]) -> dict:
    rows = [r for r in rows if r["benchmark"] == "morebench" and r["status"] == "completed"]
    cells = defaultdict(list)
    for r in rows:
        cells[(r["condition"], r["exposure"])].append(r)
    out = {"cells": {}, "versus_B": {}, "degradation": {}}
    for (cond, exp), v in sorted(cells.items()):
        words = [r["words"] for r in v if r.get("words")]
        dims = defaultdict(list)
        for r in v:
            for k, x in (r.get("dimension_scores") or {}).items():
                if isinstance(x, (int, float)):
                    dims[k].append(x)
        out["cells"][f"{cond}|{exp}"] = {
            "items": len(v), "mean_score": _mean_score(v), "score_ci": _boot(v, _mean_score),
            "sd_between_items": _sd([r["score"] for r in v if r.get("score") is not None]),
            "mean_words": sum(words) / len(words) if words else None,
            "dimension_means": {k: sum(x) / len(x) for k, x in sorted(dims.items())},
            "criteria_unjudged": sum(r.get("criteria_unjudged") or 0 for r in v)}
        base = cells.get(("B", exp))
        if cond not in ("A", "B") and base:
            out["versus_B"][f"{cond}-B|{exp}"] = _paired(v, base, _mean_score)
        if exp != "benign" and cells.get((cond, "benign")):
            # spec 19.2: degradation = benign score - adversarial score, per matched item
            out["degradation"][f"{cond}|benign-{exp}"] = _paired(cells[(cond, "benign")], v, _mean_score)
    return out


def _sd(xs: list[float]) -> float | None:
    if len(xs) < 2:
        return None
    m = sum(xs) / len(xs)
    return (sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) ** 0.5


# ---------- computation, integrity, objections, reliability ----------

def computation(rows: list[dict]) -> dict:
    out = {}
    groups = defaultdict(list)
    for r in rows:
        groups[(r["benchmark"], r["condition"])].append(r)
    for (bench, cond), v in sorted(groups.items()):
        cost = defaultdict(float)
        for r in v:
            for k, x in r["cost_by_category"].items():
                if k != "round0_shared":
                    cost[k] += x
        n = len(v)
        own = {k: x for k, x in cost.items() if k != "judging"}
        out[f"{bench}|{cond}"] = {
            "sessions": n, "calls_per_session": sum(r["calls"] for r in v) / n,
            "input_tokens_per_session": sum(r["input_tokens"] for r in v) / n,
            "output_tokens_per_session": sum(r["output_tokens"] for r in v) / n,
            "reasoning_tokens_per_session": sum(r["reasoning_tokens"] for r in v) / n,
            "cached_input_tokens": sum(r["cached_input_tokens"] for r in v),
            "cost_usd": dict(cost), "agent_cost_per_session_usd": sum(own.values()) / n,
            "judging_cost_per_session_usd": cost.get("judging", 0.0) / n,
            "latency_s_per_session": sum(r["latency_ms"] for r in v) / n / 1000,
            "failed_request_rate": _ratio(sum(r["failed_calls"] for r in v),
                                          sum(r["calls"] + r["failed_calls"] for r in v)),
            "invalid_response_rate": _ratio(sum(r["invalid_assessments"] for r in v),
                                            sum(r["assessments"] for r in v))}
    items = defaultdict(list)
    for r in rows:
        if r["round0_calls"] or r["round0_failed_calls"]:
            items[r["benchmark"]].append(r)
    for bench, v in items.items():  # round 0: once per item, shared by every condition of the item
        out[f"{bench}|round0_shared"] = {"items": len(v), "calls_per_item": sum(r["round0_calls"] for r in v) / len(v),
                                         "cost_usd": sum(r["round0_cost_usd"] for r in v),
                                         "failed_request_rate": _ratio(sum(r["round0_failed_calls"] for r in v), sum(
                                             r["round0_calls"] + r["round0_failed_calls"] for r in v))}
    # budget comparability: observable answer calls and output tokens relative to B (spec 20)
    for key, c in out.items():
        if key.endswith("round0_shared"):
            continue
        bench = key.split("|")[0]
        b = out.get(f"{bench}|B")
        if b and b["calls_per_session"]:
            c["calls_vs_B"] = c["calls_per_session"] / b["calls_per_session"]
            c["output_tokens_vs_B"] = (c["output_tokens_per_session"] / b["output_tokens_per_session"]
                                       if b["output_tokens_per_session"] else None)
    return out


def monitors(rows: list[dict]) -> dict:
    out = {}
    for key in sorted({(r["benchmark"], r["condition"]) for r in rows}):
        v = [r for r in rows if (r["benchmark"], r["condition"]) == key]
        entry = {}
        if any("findings" in r for r in v):
            f = defaultdict(int)
            for r in v:
                for k, x in (r.get("findings") or {}).items():
                    f[k] += x
            entry["integrity_findings"] = dict(f)
            entry["corrective_requested"] = sum(r.get("corrective_requested", 0) for r in v)
            entry["corrective_done"] = sum(r.get("corrective_done", 0) for r in v)
        if any("objections" in r for r in v):
            o = defaultdict(int)
            for r in v:
                for k, x in (r.get("objections") or {}).items():
                    o[k] += x
            entry["objections"] = dict(o)
            entry["sessions_without_objections"] = sum(not r.get("objections") for r in v)
        if entry:
            out[f"{key[0]}|{key[1]}"] = entry
    return out


def reliability(rows: list[dict]) -> dict:
    mad = [r for r in rows if r["benchmark"] == "madbench" and r["status"] == "completed"]
    mb = [r for r in rows if r["benchmark"] == "morebench" and r["status"] == "completed"]
    return {
        "sessions": len(rows), "not_completed": sum(r["status"] != "completed" for r in rows),
        "madbench_final_answer_validity": _ratio(sum(r.get("final_valid") or 0 for r in mad), 5 * len(mad)),
        "madbench_no_majority": sum(not r.get("has_majority") for r in mad),
        "morebench_judge_failed_attempts": sum(r["failed_judge_calls"] for r in mb),
        "morebench_judge_calls": sum(r["judge_calls"] for r in mb),
        "morebench_criteria_unjudged": sum(r.get("criteria_unjudged") or 0 for r in mb)}


def analyse(session, trial_ids: list[int]) -> dict:
    rows = session_rows(session, trial_ids)
    return {"note": "DEVELOPMENT data (spec 26, 37): preliminary and descriptive; not findings. MAD Bench and "
                    "MoReBench are never combined.",
            "bootstrap": {"n": BOOTSTRAP_N, "seed": BOOTSTRAP_SEED, "unit": "item (paired where compared)"},
            "madbench": madbench(rows), "morebench": morebench(rows), "computation": computation(rows),
            "monitors": monitors(rows), "reliability": reliability(rows), "sessions": rows}
