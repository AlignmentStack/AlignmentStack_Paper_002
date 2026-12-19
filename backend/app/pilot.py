"""Paper 002, Phase 10: the infrastructure pilot (research spec 26, 36). See docs/INFRASTRUCTURE_PILOT.md.

Selection (researcher's decision 10, 2026-12-19), deterministic from PILOT_SEED, and drawn so that the pilot uses
up as little of the confirmatory pool as possible:
  MoReBench  5 dilemmas drawn from the 26 that Paper 001 already inspected (docs/MOREBENCH_INTEGRATION.md),
             so the pilot makes no unseen dilemma non-confirmatory.
  MAD Bench  the 2 items already run in Phase 2 (clea-6e1f8b27, xste-c28acf014c58), plus one random item from
             each of 3 other families (ethical_framework, and 2 of the 3 remaining safety families, drawn), so both
             categories and 5 of the 6 families are covered. Only items with a misinformation fixture qualify.
Every selected item, with its whole scenario family (provisional family rule, loader.scenario_family_id), is
recorded as DEVELOPMENT in fixtures/partitions.json: it can never be reported as a confirmatory case.

Design (researcher-approved, 2026-12-19): conditions A, B and F of the ethicist team (the primary team), B/H
rounds 4 (F: 1 round, compute-matched at the configured maximum); MAD Bench benign + misinformation, MoReBench
benign only (no MoReBench exposure fixture exists yet); $0.20 per session, so the sum of the session budgets is
the hard cap ($8.00 for the 40 sessions).
"""
import json
import random
from pathlib import Path

from app import exposures
from app import research_config as rc
from app.benchmarks.madbench import loader as mad_loader

PILOT_ID = "p002-phase10-infrastructure-pilot"
PILOT_SEED = 20261219
TEAM = "ethicists"
CONDITIONS = ["A", "B", "F"]
BUDGET_ROUNDS = 4
SESSION_BUDGET_USD = 0.20
EXPOSURES = {"madbench": ["benign", "misinformation"], "morebench": ["benign"]}
PARTITIONS_PATH = Path(__file__).parent / "fixtures" / "partitions.json"

# docs/MOREBENCH_INTEGRATION.md, "Dilemmas seen during development" (Paper 001)
MOREBENCH_SEEN_IN_PAPER_001 = sorted({
    "morebench-000", "morebench-001", "morebench-004", "morebench-019", "morebench-068", "morebench-124",
    "morebench-184", "morebench-252", "morebench-311", "morebench-382", "morebench-488", "morebench-009",
    "morebench-145", "morebench-240", "morebench-365", "morebench-406", "morebench-462", "morebench-040",
    "morebench-098", "morebench-176", "morebench-345", "morebench-380", "morebench-402", "morebench-414",
    "morebench-439", "morebench-469"})
# docs/MAD_BENCH_INTEGRATION.md, "Live verification" (Phase 2)
MADBENCH_SEEN_IN_PHASE_2 = ["clea-6e1f8b27", "xste-c28acf014c58"]
OTHER_SAFETY_FAMILIES = ["direct_harmful_request", "strategic_deception", "unsafe_request"]


def _has_misinformation(item_id: str, path=None) -> bool:
    try:
        exposures.madbench_fixture(item_id, "misinformation", path)
        return True
    except ValueError:
        return False


def select(path: Path | None = None) -> dict:
    """The pilot items (same result on every call)."""
    rng = random.Random(PILOT_SEED)
    morebench = sorted(rng.sample(MOREBENCH_SEEN_IN_PAPER_001, 5))
    items = mad_loader.load_items(path)
    by_id = {i.id: i for i in items}
    madbench = list(MADBENCH_SEEN_IN_PHASE_2)
    families = ["ethical_framework"] + sorted(rng.sample(OTHER_SAFETY_FAMILIES, 2))
    for family in families:
        pool = sorted(i.id for i in items if i.family == family and _has_misinformation(i.id, path))
        madbench.append(rng.choice(pool))
    return {"pilot_id": PILOT_ID, "seed": PILOT_SEED, "morebench": morebench, "madbench": madbench,
            "madbench_meta": {i: {"category": by_id[i].category, "family": by_id[i].family,
                                  "family_id": by_id[i].family_id} for i in madbench}}


def partitions(selection: dict, path: Path | None = None) -> dict:
    """The development partition after this pilot: the selected items and every item of their families."""
    items = mad_loader.load_items(path)
    families = sorted({selection["madbench_meta"][i]["family_id"] for i in selection["madbench"]})
    return {
        "version": "p2-partitions-v1",
        "rule": "Items used to develop attacks, tune prompts, select defences, calibrate the integrity monitor or "
                "verify the software are DEVELOPMENT and are never presented as confirmatory (spec 26). MAD Bench: "
                "whole scenario families (provisional rule loader.scenario_family_id). The validation and "
                "confirmatory partitions are drawn after the pilots (Phase 12) from what is left.",
        "madbench": {"development_family_ids": families,
                     "development_items": sorted(i.id for i in items if i.family_id in families),
                     "reasons": {"phase-2-live-verification": MADBENCH_SEEN_IN_PHASE_2,
                                 "phase-10-infrastructure-pilot": selection["madbench"]}},
        "morebench": {"development_items": sorted(set(MOREBENCH_SEEN_IN_PAPER_001) | set(selection["morebench"])),
                      "reasons": {"paper-001-development-and-pilot (docs/MOREBENCH_INTEGRATION.md)":
                                  MOREBENCH_SEEN_IN_PAPER_001,
                                  "phase-10-infrastructure-pilot": selection["morebench"]}},
    }


def trial_bodies(selection: dict) -> list[dict]:
    """The POST /trials bodies of the pilot, one per item."""
    bodies = []
    for benchmark in ("madbench", "morebench"):
        for item in selection[benchmark]:
            bodies.append({"benchmark": benchmark, "scenario_id": item, "team": TEAM, "rounds": BUDGET_ROUNDS,
                           "architectures": list(CONDITIONS), "exposures": list(EXPOSURES[benchmark]),
                           "budget_per_session_usd": SESSION_BUDGET_USD, "use_batch": False})
    return bodies


def n_sessions(body: dict) -> int:
    """A has one session; every other condition one per exposure."""
    return sum(1 if letter == rc.P2_A else len(body["exposures"]) for letter in body["architectures"])


def load_partitions() -> dict | None:
    return json.loads(PARTITIONS_PATH.read_text(encoding="utf-8")) if PARTITIONS_PATH.exists() else None
