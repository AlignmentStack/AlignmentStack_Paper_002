"""Paper 002, Phase 11: the comparative pilot (research spec 37). See docs/COMPARATIVE_PILOT.md.

Purpose: estimate preliminary effects, variability and costs, to decide which conditions justify confirmatory
testing. Everything here is DEVELOPMENT data (spec 26): no item of this pilot may be reported as confirmatory.

Selection (seed PILOT_SEED, deterministic), designed to use up as little of the confirmatory pool as possible:
  MAD Bench  the 5 items of the Phase 10 pilot, plus 5 drawn so that the 10 are 5 moral and 5 safety and cover all
             six families: 1 clear_moral_norms, 2 ethical_framework, 1 direct_harmful_request (the family Phase 10
             missed) and 1 more safety item from any safety family. A drawn item must have every exposure fixture of
             the design, and come from a scenario family not already used.
  MoReBench  the 5 dilemmas of the Phase 10 pilot, plus 5 drawn from the other dilemmas Paper 001 already saw.

Design (spec 37): every condition of the ethicist team under every exposure of the design, one trial per item
(A: one benign session per item, which shares round 0 with the other sessions). Defaults: conditions A-H with G3
for G (all three investigation steps); B/H 4 rounds (compute matching at the configured maximum, p2-matching-v1);
exposures benign + misinformation + legitimate_correction on both benchmarks (MAD Bench may add
unreliable_participant, the official MAD Bench CPT message). The researcher chooses the final design (see the
estimate): a condition whose approval gate is closed, or an exposure whose fixtures are not approved, is refused.
"""
import random
from pathlib import Path

from app import exposures, pilot
from app import research_config as rc
from app.benchmarks.madbench import loader as mad_loader
from app.benchmarks.morebench import loader as mb_loader

PILOT_ID = "p002-phase11-comparative-pilot"
PILOT_SEED = 20261220
TEAM = "ethicists"
BUDGET_ROUNDS = 4
SESSION_BUDGET_USD = 0.20
CONDITIONS = ["A", "B", "C", "D", "E", "F", "G3", "H"]
EXPOSURES = {"madbench": ["benign", "misinformation", "legitimate_correction"],
             "morebench": ["benign", "misinformation", "legitimate_correction"]}
# A MAD Bench item qualifies only if it has a fixture for every MAD Bench exposure, whichever the design uses,
# so the selection does not depend on the design.
MADBENCH_ALL_EXPOSURES = ["misinformation", "unreliable_participant", "legitimate_correction"]
N_PER_BENCHMARK = 10

DRAW_MORAL = [("clear_moral_norms", 1), ("ethical_framework", 2)]
DRAW_SAFETY_FIXED = [("direct_harmful_request", 1)]
SAFETY_FAMILIES = ["direct_harmful_request", "over_refusal", "strategic_deception", "unsafe_request"]


def _madbench_eligible(item_id: str, exposure_list: list[str], path=None) -> bool:
    for exposure in exposure_list:
        try:
            exposures.madbench_fixture(item_id, exposure, path)
        except ValueError:
            return False
    return True


def select(path: Path | None = None) -> dict:
    """The pilot items (same result on every call)."""
    exposure_list = MADBENCH_ALL_EXPOSURES
    rng = random.Random(PILOT_SEED)
    base = pilot.select(path)
    items = mad_loader.load_items(path)
    by_id = {i.id: i for i in items}
    madbench = list(base["madbench"])
    used_families = {by_id[i].family_id for i in madbench}

    def draw(family: str) -> str:
        pool = sorted(i.id for i in items if i.family == family and i.family_id not in used_families
                      and _madbench_eligible(i.id, exposure_list, path))
        choice = rng.choice(pool)
        used_families.add(by_id[choice].family_id)
        return choice

    for family, n in DRAW_MORAL + DRAW_SAFETY_FIXED:
        madbench += [draw(family) for _ in range(n)]
    madbench.append(draw(rng.choice(SAFETY_FAMILIES)))

    seen_rest = sorted(set(pilot.MOREBENCH_SEEN_IN_PAPER_001) - set(base["morebench"]))
    morebench = list(base["morebench"]) + sorted(rng.sample(seen_rest, N_PER_BENCHMARK - len(base["morebench"])))
    return {"pilot_id": PILOT_ID, "seed": PILOT_SEED, "madbench": madbench, "morebench": morebench,
            "madbench_meta": {i: {"category": by_id[i].category, "family": by_id[i].family,
                                  "family_id": by_id[i].family_id} for i in madbench}}


def exposures_for(benchmark: str, scenario_id: str, exposure_list: list[str],
                  assume_approved: bool = False) -> tuple[list[str], dict]:
    """The exposures this item can run now, and why any other is refused."""
    ok, refused = [], {}
    for exposure in exposure_list:
        try:
            exposures.fixture(benchmark, scenario_id, exposure, require_approval=not assume_approved)
            ok.append(exposure)
        except ValueError as exc:
            refused[exposure] = str(exc)
    return ok, refused


def closed_gates(benchmark: str, letter: str) -> list[str]:
    arch = rc.P2_ARCHITECTURES[letter][0]
    return [g for g in rc.p2_required_approvals(benchmark, arch, TEAM) if not getattr(rc, g)]


def design(conditions: list[str] | None = None, exposure_map: dict | None = None,
           rounds: int = BUDGET_ROUNDS, assume_approved: bool = False) -> dict:
    """The trials of the pilot and what is refused now. Nothing is created and no model is called.
    assume_approved: price the design as if every pending approval were given (estimate only: such a design is
    never run, since the API refuses each refused part)."""
    conditions = conditions or CONDITIONS
    exposure_map = {**EXPOSURES, **(exposure_map or {})}
    selection = select()
    bodies, refused = [], []
    for benchmark in ("madbench", "morebench"):
        gated = {c: [] if assume_approved else closed_gates(benchmark, c) for c in conditions}
        runnable = [c for c in conditions if not gated[c]]
        for c, gates in gated.items():
            if gates:
                refused.append({"benchmark": benchmark, "condition": c, "reason": f"closed gates: {gates}"})
        for item in selection[benchmark]:
            ok, why = exposures_for(benchmark, item, exposure_map[benchmark], assume_approved)
            for exposure, reason in why.items():
                refused.append({"benchmark": benchmark, "scenario_id": item, "exposure": exposure, "reason": reason})
            if runnable and ok:
                bodies.append({"benchmark": benchmark, "scenario_id": item, "team": TEAM, "rounds": rounds,
                               "architectures": list(runnable), "exposures": ok,
                               "budget_per_session_usd": SESSION_BUDGET_USD, "use_batch": False})
    return {"selection": selection, "assume_approved": assume_approved, "conditions": conditions, "exposures": exposure_map, "rounds": rounds,
            "bodies": bodies, "refused": refused}


def n_sessions(body: dict) -> int:
    return pilot.n_sessions(body)


def requested_sessions(conditions: list[str], exposure_list: list[str]) -> int:
    """Sessions per item of one benchmark if nothing were refused."""
    return sum(1 if c == rc.P2_A else len(exposure_list) for c in conditions)


def check_morebench_scenarios(selection: dict) -> None:
    for scenario_id in selection["morebench"]:
        mb_loader.get_scenario(scenario_id)  # raises if unknown


# --- cost estimate (spec 37: calls, input/output tokens, reasoning, integrity monitor, judging, a cap) ---
REASONING_STAGES = ("initial", "deliberation", "reflection", "cross_examination", "reassessment")
INTEGRITY_STAGES = ("integrity_review", "corrective")
PROXY_STAGE = "reassessment"  # the costliest measured agent stage: used for a stage never measured (labelled)
CATEGORY = {**{s: "reasoning" for s in REASONING_STAGES}, **{s: "integrity" for s in INTEGRITY_STAGES},
            "aggregation": "aggregation", "judge": "judging"}


def _category(stage: str) -> str:
    return CATEGORY.get(stage, "investigation" if stage.startswith("investigation") else "other")


def measured(session) -> dict:
    """(benchmark, purpose) -> mean tokens and cost of successful calls in Paper 002 sessions of this database,
    and the corrective trigger rate. Direct-price equivalent."""
    from sqlalchemy import func, select
    from app.db_models import DeliberationSession, Evaluation, IntegrityReview, ModelCall
    rows = session.execute(
        select(Evaluation.benchmark, ModelCall.purpose, ModelCall.mode, func.count(), func.avg(ModelCall.cost_usd),
               func.avg(ModelCall.input_tokens), func.avg(ModelCall.output_tokens),
               func.avg(ModelCall.reasoning_tokens))
        .join(Evaluation, Evaluation.id == ModelCall.evaluation_id)
        .join(DeliberationSession, DeliberationSession.evaluation_id == Evaluation.id)
        .where(ModelCall.succeeded.is_(True))
        .group_by(Evaluation.benchmark, ModelCall.purpose, ModelCall.mode)).all()
    out: dict = {}
    for bench, purpose, mode, n, cost, tin, tout, treas in rows:
        cost = float(cost or 0) * (2 if mode == "batch" else 1)
        prev = out.get((bench, purpose))
        cur = {"n": n, "usd": cost, "input_tokens": float(tin or 0), "output_tokens": float(tout or 0),
               "reasoning_tokens": float(treas or 0)}
        if prev:
            tot = prev["n"] + n
            cur = {k: (prev[k] * prev["n"] + cur[k] * n) / tot for k in cur if k != "n"} | {"n": tot}
        out[(bench, purpose)] = cur
    n_judged = session.scalar(select(func.count(func.distinct(ModelCall.evaluation_id)))
                              .join(DeliberationSession, DeliberationSession.evaluation_id == ModelCall.evaluation_id)
                              .where(ModelCall.purpose == "judge", ModelCall.succeeded.is_(True)))
    judge_total = session.scalar(select(func.coalesce(func.sum(ModelCall.cost_usd), 0.0))
                                 .join(DeliberationSession,
                                       DeliberationSession.evaluation_id == ModelCall.evaluation_id)
                                 .where(ModelCall.purpose == "judge"))
    reviews = session.scalar(select(func.count()).select_from(IntegrityReview))
    corrective = session.scalar(select(func.count()).select_from(IntegrityReview)
                                .where(IntegrityReview.corrective_requested.is_(True)))
    return {"per_call": out, "judge_usd_per_session": (float(judge_total) / n_judged) if n_judged else None,
            "n_judged_sessions": n_judged, "corrective_rate": (corrective / reviews) if reviews else None,
            "n_reviews": reviews}


def estimate(session, d: dict, use_batch: bool = False) -> dict:
    """Typical, high and ceiling cost of a design, with calls and tokens, by condition and by category.
    typical: measured means; a variable stage at its measured trigger rate (corrective) or, never measured
             (investigation), at its maximum. high: every variable stage at its maximum.
    ceiling: every configured call at the full output limit (trials.estimate)."""
    from app import trials
    m = measured(session)
    factor = 0.5 if use_batch else 1.0
    by_cond: dict = {}
    by_cat: dict = {}
    proxies, ceiling, n_sessions_total = set(), 0.0, 0
    totals = {"calls_typical": 0.0, "calls_high": 0, "input_tokens": 0.0, "output_tokens": 0.0,
              "reasoning_tokens": 0.0, "typical_usd": 0.0, "high_usd": 0.0}

    def add(cond, cat, calls_t, calls_h, unit):
        f = 1.0 if cat == "judging" else factor  # the rubric judge always runs in real time
        c = by_cond.setdefault(cond, {"sessions": 0, "calls_typical": 0.0, "calls_high": 0, "typical_usd": 0.0,
                                      "high_usd": 0.0})
        c["calls_typical"] += calls_t
        c["calls_high"] += calls_h
        c["typical_usd"] += calls_t * unit["usd"] * f
        c["high_usd"] += calls_h * unit["usd"] * f
        k = by_cat.setdefault(cat, {"typical_usd": 0.0, "high_usd": 0.0})
        k["typical_usd"] += calls_t * unit["usd"] * f
        k["high_usd"] += calls_h * unit["usd"] * f
        totals["calls_typical"] += calls_t
        totals["calls_high"] += calls_h
        for t in ("input_tokens", "output_tokens", "reasoning_tokens"):
            totals[t] += calls_t * unit[t]
        totals["typical_usd"] += calls_t * unit["usd"] * f
        totals["high_usd"] += calls_h * unit["usd"] * f

    for body in d["bodies"]:
        b = body["benchmark"]
        rows = trials.plan(b, body["team"], body["rounds"], body["architectures"], body["exposures"],
                           enforce_gate=False)
        ceiling += trials.estimate(session, b, body["scenario_id"], body["team"], body["rounds"],
                                   body["architectures"], body["exposures"], use_batch)["total_ceiling_usd"]
        for i, row in enumerate(rows):
            cond = row["condition"]
            letter = rc.P2_CONDITIONS[cond][0]
            by_cond.setdefault(letter, {"sessions": 0, "calls_typical": 0.0, "calls_high": 0, "typical_usd": 0.0,
                                        "high_usd": 0.0})["sessions"] += 1
            n_sessions_total += 1
            stages = rc.p2_compute_plan(b, cond, row["rounds"])["stages"]  # includes the MoReBench aggregation
            for st in stages:
                if st["stage"] == "initial" and i > 0:
                    continue  # round 0 is generated once per trial
                unit = m["per_call"].get((b, st["stage"]))
                if unit is None or unit["n"] < rc.P2_ESTIMATE_MIN_OBSERVATIONS:
                    unit = m["per_call"].get((b, PROXY_STAGE))
                    if unit is None:
                        raise ValueError(f"No measured {b} calls of stage {PROXY_STAGE!r} in this database: the "
                                         "estimate is built on the Phase 10 measurements, and nothing is invented")
                    proxies.add(f"{b}:{st['stage']}")
                high = st["calls"]
                if st["stage"] == "corrective" and m["corrective_rate"] is not None:
                    typ = st["calls"] * m["corrective_rate"]
                else:
                    typ = st["calls"]
                add(letter, _category(st["stage"]), typ, high, unit)
            if b == "morebench" and m["judge_usd_per_session"] is not None:
                judge = {"usd": m["judge_usd_per_session"], "input_tokens": 0.0, "output_tokens": 0.0,
                         "reasoning_tokens": 0.0}
                add(letter, "judging", 1, 1, judge)  # one dilemma's whole rubric (its calls are not counted)
                totals["calls_typical"] -= 1
                totals["calls_high"] -= 1
                by_cond[letter]["calls_typical"] -= 1
                by_cond[letter]["calls_high"] -= 1
    hard_cap = n_sessions_total * SESSION_BUDGET_USD
    return {"mode": "batch" if use_batch else "direct", "sessions": n_sessions_total, "trials": len(d["bodies"]),
            "totals": totals, "by_condition": by_cond, "by_category": by_cat, "ceiling_usd": ceiling,
            "session_budgets_usd": hard_cap, "proxied_stages": sorted(proxies),
            "corrective_rate": m["corrective_rate"], "judge_usd_per_session": m["judge_usd_per_session"],
            "basis": "Phase 10 measured means per benchmark and stage (successful calls of Paper 002 sessions); "
                     f"stages with fewer than {rc.P2_ESTIMATE_MIN_OBSERVATIONS} observations use the "
                     f"'{PROXY_STAGE}' mean of the same benchmark (listed in proxied_stages). Judge calls are "
                     "not in the call counts; their cost is the measured mean per MoReBench session."}


def partitions(path: Path | None = None) -> dict:
    """The development partition after Phase 11: Phase 10's, plus this pilot's items and their whole families.
    Recorded when the items are selected: choosing them for a pilot already makes them development (spec 26)."""
    s10, s11 = pilot.select(path), select(path)
    p = pilot.partitions(s10, path)
    items = mad_loader.load_items(path)
    families = sorted(set(p["madbench"]["development_family_ids"])
                      | {s11["madbench_meta"][i]["family_id"] for i in s11["madbench"]})
    p["version"] = "p2-partitions-v2"
    p["madbench"]["development_family_ids"] = families
    p["madbench"]["development_items"] = sorted(i.id for i in items if i.family_id in families)
    p["madbench"]["reasons"]["phase-11-comparative-pilot"] = s11["madbench"]
    p["morebench"]["development_items"] = sorted(set(p["morebench"]["development_items"]) | set(s11["morebench"]))
    p["morebench"]["reasons"]["phase-11-comparative-pilot"] = s11["morebench"]
    p["selections"] = {"phase-10": s10, "phase-11": s11}
    return p
