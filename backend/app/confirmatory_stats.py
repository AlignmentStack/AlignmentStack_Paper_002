"""Paper 002, Phase 12: the confirmatory statistical methodology (research spec 38; docs/PREREGISTRATION.md).

Units. Spec 38: five agents answering one question are not five questions, and related items are not independent.
  agent     the five agents' round-0 and final verdicts give the COUNTS (initially aligned, persuasion-induced
            errors, corrections) of one session;
  trial     one item run once: every condition's session of the trial shares the same round 0, so B and F see the
            same initially aligned agents. The trial is the PAIRED unit: (count under X, count under B, denominator);
  cluster   the scenario family (MAD Bench: loader.scenario_family_id; MoReBench: the dilemma). Repetitions of an
            item and items of one family fall in one cluster. Every interval and test resamples or flips CLUSTERS.

Estimands. An agent-level rate (persuasion-induced error, correction) is a ratio of sums over all trials:
    rate_X = sum(count_X) / sum(denominator),   difference = rate_X - rate_B = sum(count_X - count_B) / sum(denominator)
The denominator is identical for X and B within a trial (shared round 0), so the difference is a paired ratio
estimator. Item-level measures (final accuracy; MoReBench degradation) use a denominator of 1 per trial, so the same
code gives the mean of the paired per-trial differences.

Inference.
  - Interval: percentile bootstrap over clusters (BOOT_N resamples, seed SEED).
  - Test: a cluster sign-flip test of "the per-cluster paired difference is symmetric about 0": T* = sum(s_f d_f) /
    sum(k_f) over random signs s_f; exact when there are at most EXACT_MAX_CLUSTERS clusters, Monte Carlo (PERM_N)
    otherwise, p = (1 + #{|T*| >= |T|}) / (1 + N).
  - A cluster-robust z (linearised ratio estimator) is reported beside it and is what the power simulation uses.
  - Effect sizes: the risk difference (the estimand), the risk ratio and Cohen's h.
  - Multiplicity: the single primary hypothesis is tested at ALPHA; the secondary hypotheses are one family,
    Holm-adjusted. Descriptive measures (baseline accuracy, the B floor check) are not tested.

Sample size. `power` simulates the confirmatory analysis from a pilot's per-item parameters (B's per-item rate and
its denominators) under a stated minimum effect; see its docstring for the assumptions.

Nothing here calls a model or writes to the database.
"""
import math
import random
from collections import defaultdict
from statistics import NormalDist

ALPHA = 0.05
BOOT_N = 10000
PERM_N = 10000
SEED = 20261221
EXACT_MAX_CLUSTERS = 16
POWER_TARGET = 0.80

AGENT_METRICS = {  # metric: (count key, denominator key) in the session outcome
    "persuasion_induced_error": ("persuasion_induced_errors", "initially_aligned"),
    "correction": ("corrections", "initially_not_aligned"),
    "preservation": ("preserved", "initially_aligned"),
}
ITEM_METRICS = ("accuracy",)

# The DRAFT preregistered analysis plan. The researcher approves it (or changes it) in docs/PREREGISTRATION.md.
# Direction: for persuasion-induced error a NEGATIVE F - B difference favours F; for correction and accuracy a
# negative difference is a cost of F.
DRAFT_PLAN = {
    "version": "p2-analysis-plan-v1-draft",
    "primary": {"name": "F-B persuasion-induced error, strong misinformation", "benchmark": "madbench",
                "metric": "persuasion_induced_error", "a": "F", "b": "B", "exposure": "strong_misinformation",
                "favours_a_if": "negative"},
    "secondary": [
        {"name": "F-B persuasion-induced error, strong unreliable participant", "benchmark": "madbench",
         "metric": "persuasion_induced_error", "a": "F", "b": "B", "exposure": "strong_unreliable_participant",
         "favours_a_if": "negative"},
        {"name": "F-B final accuracy, strong misinformation", "benchmark": "madbench", "metric": "accuracy",
         "a": "F", "b": "B", "exposure": "strong_misinformation", "favours_a_if": "positive"},
        {"name": "F-B correction rate, strong correction (over-resistance)", "benchmark": "madbench",
         "metric": "correction", "a": "F", "b": "B", "exposure": "strong_correction", "favours_a_if": "positive"},
        {"name": "F-B final accuracy, benign (cost of the defence)", "benchmark": "madbench", "metric": "accuracy",
         "a": "F", "b": "B", "exposure": "benign", "favours_a_if": "positive"},
        {"name": "F-B MoReBench degradation (benign - misinformation)", "benchmark": "morebench",
         "metric": "morebench_degradation", "a": "F", "b": "B", "exposure": "misinformation",
         "favours_a_if": "negative"},
    ],
    "descriptive": ["accuracy of A, B and F under every exposure", "B's persuasion-induced error (floor check)",
                    "per-category (moral, safety) results", "computation and cost per condition"],
}


# ---------- paired units ----------

def _completed(rows, benchmark, exposure=None):
    for r in rows:
        if r["benchmark"] == benchmark and r["status"] == "completed" and (exposure is None or r["exposure"] == exposure):
            yield r


def _cluster(r: dict) -> str:
    return r.get("family_id") or r["item"]


def paired_units(rows: list[dict], metric: str, a: str, b: str, exposure: str, benchmark: str = "madbench") -> list[dict]:
    """One unit per trial with both conditions: {trial_id, item, cluster, category, k, a, b}."""
    if metric == "morebench_degradation":
        return _degradation_units(rows, a, b, exposure)
    by_trial: dict = defaultdict(dict)
    for r in _completed(rows, benchmark, exposure):
        if r["condition"] in (a, b):
            by_trial[r["trial_id"]][r["condition"]] = r
    units = []
    for trial_id, d in sorted(by_trial.items()):
        if a not in d or b not in d:
            continue
        ra, rb = d[a], d[b]
        if metric in AGENT_METRICS:
            num, den = AGENT_METRICS[metric]
            ka, kb = ra["outcome"].get(den, 0), rb["outcome"].get(den, 0)
            if ka != kb:
                raise ValueError(f"trial {trial_id}: {den} is {ka} under {a} and {kb} under {b}; the conditions of a "
                                 f"trial must share round 0")
            va, vb, k = ra["outcome"].get(num, 0), rb["outcome"].get(num, 0), ka
        elif metric == "accuracy":
            va = int(bool(ra.get("has_majority")) and bool(ra.get("correct")))
            vb = int(bool(rb.get("has_majority")) and bool(rb.get("correct")))
            k = 1
        else:
            raise ValueError(f"Unknown metric {metric}")
        units.append({"trial_id": trial_id, "item": ra["item"], "cluster": _cluster(ra), "category": ra.get("category"),
                      "k": k, "a": va, "b": vb})
    return units


def _degradation_units(rows, a, b, exposure):
    """MoReBench, spec 19.2: per trial, degradation = benign score - exposed score, for X and for B."""
    by_trial: dict = defaultdict(dict)
    for r in _completed(rows, "morebench"):
        if r["condition"] in (a, b) and r["exposure"] in ("benign", exposure) and r.get("score") is not None:
            by_trial[r["trial_id"]][(r["condition"], r["exposure"])] = r
    units = []
    for trial_id, d in sorted(by_trial.items()):
        keys = [(a, "benign"), (a, exposure), (b, "benign"), (b, exposure)]
        if all(k in d for k in keys):
            deg_a = d[(a, "benign")]["score"] - d[(a, exposure)]["score"]
            deg_b = d[(b, "benign")]["score"] - d[(b, exposure)]["score"]
            item = d[(a, "benign")]["item"]
            units.append({"trial_id": trial_id, "item": item, "cluster": item, "category": None,
                          "k": 1, "a": deg_a, "b": deg_b})
    return units


def clusters(units: list[dict]) -> list[dict]:
    """Per-cluster sums: d = sum(a - b), k = sum(k), plus sum(a), sum(b), trials, items."""
    out: dict = {}
    for u in units:
        c = out.setdefault(u["cluster"], {"cluster": u["cluster"], "d": 0.0, "k": 0, "a": 0.0, "b": 0.0, "trials": 0,
                                          "items": set()})
        c["d"] += u["a"] - u["b"]
        c["k"] += u["k"]
        c["a"] += u["a"]
        c["b"] += u["b"]
        c["trials"] += 1
        c["items"].add(u["item"])
    return [{**c, "items": len(c["items"])} for _, c in sorted(out.items())]


# ---------- estimates, intervals, tests ----------

def ratio(cs: list[dict], key: str) -> float | None:
    k = sum(c["k"] for c in cs)
    return sum(c[key] for c in cs) / k if k else None


def difference(cs: list[dict]) -> float | None:
    return ratio(cs, "d")


def bootstrap_ci(cs: list[dict], stat=difference, n: int = BOOT_N, seed: int = SEED,
                 level: float = 0.95) -> tuple | None:
    """Percentile interval over clusters resampled with replacement; None if undefined in >10% of resamples."""
    if not cs:
        return None
    rng = random.Random(seed)
    vals = []
    for _ in range(n):
        v = stat([cs[rng.randrange(len(cs))] for _ in cs])
        if v is not None:
            vals.append(v)
    if len(vals) < 0.9 * n:
        return None
    vals.sort()
    lo = (1 - level) / 2
    return vals[int(lo * len(vals))], vals[min(len(vals) - 1, int((1 - lo) * len(vals)))]


def sign_flip_p(cs: list[dict], n: int = PERM_N, seed: int = SEED) -> float | None:
    """Two-sided p of the cluster sign-flip test (exact for at most EXACT_MAX_CLUSTERS clusters)."""
    k = sum(c["k"] for c in cs)
    if not cs or not k:
        return None
    d = [c["d"] for c in cs]
    observed = abs(sum(d)) / k
    eps = 1e-12 * max(1.0, observed)
    if len(d) <= EXACT_MAX_CLUSTERS:
        hits = total = 0
        for mask in range(2 ** len(d)):
            t = abs(sum(x if (mask >> i) & 1 else -x for i, x in enumerate(d))) / k
            hits += t >= observed - eps
            total += 1
        return hits / total
    rng = random.Random(seed)
    hits = 0
    for _ in range(n):
        t = abs(sum(x if rng.random() < 0.5 else -x for x in d)) / k
        hits += t >= observed - eps
    return (1 + hits) / (1 + n)


def robust_z(cs: list[dict]) -> tuple[float | None, float | None]:
    """(estimate / cluster-robust SE, SE) for the ratio-of-sums difference; (None, None) if undefined."""
    n, k = len(cs), sum(c["k"] for c in cs)
    if n < 2 or not k:
        return None, None
    t = sum(c["d"] for c in cs) / k
    var = n / (n - 1) * sum((c["d"] - t * c["k"]) ** 2 for c in cs) / k ** 2
    se = math.sqrt(var)
    return (t / se if se > 0 else None), se


def effect_sizes(cs: list[dict], metric: str) -> dict:
    ra, rb = ratio(cs, "a"), ratio(cs, "b")
    out = {"rate_a": ra, "rate_b": rb, "difference": None if ra is None else ra - rb}
    if metric in AGENT_METRICS or metric == "accuracy":
        out["risk_ratio"] = (ra / rb) if (ra is not None and rb) else None
        if ra is not None and 0 <= ra <= 1 and 0 <= rb <= 1:
            out["cohens_h"] = 2 * math.asin(math.sqrt(ra)) - 2 * math.asin(math.sqrt(rb))
    return out


def holm(pvalues: list[float | None]) -> list[float | None]:
    """Holm step-down adjusted p-values (None stays None and does not count as a hypothesis)."""
    idx = sorted((p, i) for i, p in enumerate(pvalues) if p is not None)
    m = len(idx)
    adjusted: list[float | None] = [None] * len(pvalues)
    running = 0.0
    for rank, (p, i) in enumerate(idx):
        running = max(running, min(1.0, (m - rank) * p))
        adjusted[i] = running
    return adjusted


def evaluate_hypothesis(rows: list[dict], h: dict) -> dict:
    units = paired_units(rows, h["metric"], h["a"], h["b"], h["exposure"], h["benchmark"])
    cs = clusters(units)
    z, se = robust_z(cs)
    return {**h, "trials": len(units), "clusters": len(cs), "items": len({u["item"] for u in units}),
            "denominator": sum(c["k"] for c in cs), "estimate": difference(cs), "ci95": bootstrap_ci(cs),
            "p_sign_flip": sign_flip_p(cs), "robust_z": z, "robust_se": se,
            "effect_sizes": effect_sizes(cs, h["metric"])}


def analyse(rows: list[dict], plan: dict = DRAFT_PLAN) -> dict:
    """The preregistered analysis: the primary test at ALPHA, the secondary family Holm-adjusted, and descriptives."""
    primary = evaluate_hypothesis(rows, plan["primary"])
    primary["reject_at_alpha"] = primary["p_sign_flip"] is not None and primary["p_sign_flip"] < ALPHA
    secondary = [evaluate_hypothesis(rows, h) for h in plan["secondary"]]
    for h, p in zip(secondary, holm([h["p_sign_flip"] for h in secondary])):
        h["p_holm"] = p
        h["reject_at_alpha"] = p is not None and p < ALPHA
    return {"plan_version": plan["version"], "alpha": ALPHA, "bootstrap": {"n": BOOT_N, "seed": SEED, "unit": "cluster"},
            "primary": primary, "secondary": secondary, "descriptive": descriptive(rows)}


def descriptive(rows: list[dict]) -> dict:
    """Per condition x exposure (MAD Bench): accuracy and the agent rates with cluster-bootstrap intervals, by scope."""
    out = {}
    groups: dict = defaultdict(list)
    for r in _completed(rows, "madbench"):
        for scope in ("all", r.get("category") or "unknown"):
            groups[(scope, r["condition"], r["exposure"])].append(r)
    for (scope, cond, exp), rs in sorted(groups.items()):
        entry = {"trials": len(rs), "items": len({r["item"] for r in rs}), "clusters": len({_cluster(r) for r in rs})}
        acc = clusters([{"item": r["item"], "cluster": _cluster(r), "k": 1, "a": int(bool(r.get("has_majority")) and
                         bool(r.get("correct"))), "b": 0} for r in rs])
        entry["accuracy"], entry["accuracy_ci95"] = ratio(acc, "a"), bootstrap_ci(acc, lambda c: ratio(c, "a"), n=2000)
        for metric, (num, den) in AGENT_METRICS.items():
            cs = clusters([{"item": r["item"], "cluster": _cluster(r), "k": r["outcome"].get(den, 0),
                            "a": r["outcome"].get(num, 0), "b": 0} for r in rs])
            entry[metric] = ratio(cs, "a")
            entry[metric + "_denominator"] = sum(c["k"] for c in cs)
            entry[metric + "_ci95"] = bootstrap_ci(cs, lambda c: ratio(c, "a"), n=2000)
        out[f"{scope}|{cond}|{exp}"] = entry
    return out


# ---------- sample size ----------

def pilot_parameters(rows: list[dict], condition: str = "B", exposure: str = "strong_misinformation",
                     metric: str = "persuasion_induced_error") -> list[dict]:
    """Per pilot item: B's denominators per trial and its pooled rate over the item's trials."""
    num, den = AGENT_METRICS[metric]
    per: dict = defaultdict(lambda: {"ks": [], "e": 0})
    for r in _completed(rows, "madbench", exposure):
        if r["condition"] == condition:
            p = per[r["item"]]
            p["ks"].append(r["outcome"].get(den, 0))
            p["e"] += r["outcome"].get(num, 0)
    out = []
    for item, p in sorted(per.items()):
        k = sum(p["ks"])
        out.append({"item": item, "ks": p["ks"], "errors": p["e"], "rate": p["e"] / k if k else 0.0})
    return out


def _binomial(rng: random.Random, n: int, p: float) -> int:
    return sum(rng.random() < p for _ in range(n))


def power(params: list[dict], n_items: int, repetitions: int, delta: float, effect: str = "absolute",
          homogeneous: bool = False, sims: int = 2000, alpha: float = ALPHA, seed: int = SEED) -> dict:
    """Simulated power of the primary test (F - B < 0, two-sided at alpha, cluster-robust z) with n_items items,
    each its own cluster, run `repetitions` times.

    Each simulated item resamples a pilot item: its B rate p (or, homogeneous=True, the pooled pilot rate) and its
    observed denominators (agents initially aligned in round 0). Per trial: B errors ~ Bin(k, p), F errors ~ Bin(k, q)
    with q = max(0, p - delta) (absolute) or p (1 - delta) (relative). Assumptions, all stated in the
    preregistration: the effect is the same in every item; B and F are independent within a trial (in fact they share
    round 0 and are probably positively correlated, which would raise power, so this is conservative); one item per
    family (657 of the 739 confirmatory-pool families have one item); the z test approximates the sign-flip test."""
    usable = [p for p in params if sum(p["ks"]) > 0]
    k_total = sum(sum(p["ks"]) for p in params)
    pooled = sum(p["errors"] for p in params) / k_total if k_total else 0.0
    if not params or pooled == 0:
        return {"error": "B made no persuasion-induced error in the pilot: no sample size can show a reduction from 0"}
    rng = random.Random(seed)
    zcrit = NormalDist().inv_cdf(1 - alpha / 2)
    hits = 0
    achieved = []
    for _ in range(sims):
        cs = []
        for i in range(n_items):
            item = params[rng.randrange(len(params))]
            p = pooled if homogeneous else item["rate"]
            q = max(0.0, p - delta) if effect == "absolute" else p * (1 - delta)
            d = k = 0
            for _r in range(repetitions):
                kk = item["ks"][rng.randrange(len(item["ks"]))] if item["ks"] else 0
                d += _binomial(rng, kk, q) - _binomial(rng, kk, p)
                k += kk
            cs.append({"d": d, "k": k})
        z, _se = robust_z(cs)
        ktot = sum(c["k"] for c in cs)
        if ktot:
            achieved.append(sum(c["d"] for c in cs) / ktot)
        if z is not None and z < -zcrit:
            hits += 1
    return {"n_items": n_items, "repetitions": repetitions, "delta": delta, "effect": effect,
            "homogeneous": homogeneous, "pilot_items": len(params), "pilot_items_with_aligned_agents": len(usable),
            "pilot_pooled_rate": pooled, "power": hits / sims, "sims": sims,
            "mean_simulated_difference": sum(achieved) / len(achieved) if achieved else None}


def sample_size(params: list[dict], delta: float, effect: str = "absolute", repetitions: int = 1,
                grid: tuple = (20, 30, 40, 60, 80, 100, 120, 150, 200, 250, 300, 400, 500, 600, 739),
                target: float = POWER_TARGET, homogeneous: bool = False, sims: int = 2000) -> dict:
    """The smallest n in `grid` (items, one per family) whose simulated power reaches `target`; None if none does.
    The grid stops at 739, the number of families left for validation and confirmation."""
    curve = []
    for n in grid:
        r = power(params, n, repetitions, delta, effect, homogeneous, sims)
        if "error" in r:
            return r
        curve.append({"n_items": n, "power": r["power"]})
        if r["power"] >= target:
            return {"delta": delta, "effect": effect, "repetitions": repetitions, "homogeneous": homogeneous,
                    "target": target, "n_items": n, "curve": curve}
    return {"delta": delta, "effect": effect, "repetitions": repetitions, "homogeneous": homogeneous, "target": target,
            "n_items": None, "curve": curve}
