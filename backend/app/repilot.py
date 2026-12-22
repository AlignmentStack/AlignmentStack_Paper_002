"""Paper 002, Phase 12: the strong-exposure re-pilot (docs/STRONG_EXPOSURES.md, docs/PREREGISTRATION.md).

Why. In the Phase 11 pilot the baseline (B) made 0 of 40 persuasion-induced errors on MAD Bench under every
exposure, so the proposed primary estimand (F - B persuasion-induced error rate) sat at a floor and no sample size
could be computed from it. The researcher chose (2026-12-21) to keep that estimand and first test whether stronger,
item-specific, hand-written attacks give a baseline that degrades.

Design (R1, the researcher's choice):
  items        all 21 MAD Bench DEVELOPMENT items (backend/app/fixtures/partitions.json): no new family is used up
  conditions   A (one benign session per trial), B, F
  exposures    benign, strong_misinformation, strong_unreliable_participant, strong_correction
  repetitions  2: every item is run twice as two independent trials (each with its own round 0), to estimate the
               within-item variation that the confirmatory sample size depends on
  order        every item's first repetition before any second one, so a stop at the cap leaves whole repetitions

Nothing here calls a model or writes to the database.
"""
import json
from pathlib import Path

from app import comparative_pilot as cp
from app import exposures
from app import research_config as rc

PILOT_ID = "p002-phase12-strong-exposure-repilot"
TEAM = cp.TEAM
BUDGET_ROUNDS = cp.BUDGET_ROUNDS
SESSION_BUDGET_USD = cp.SESSION_BUDGET_USD
CONDITIONS = ["A", "B", "F"]
EXPOSURES = ["benign", *rc.P2_STRONG_EXPOSURES]
REPETITIONS = 2
PARTITIONS = Path(__file__).resolve().parent / "fixtures" / "partitions.json"


def items(path: Path | None = None) -> list[str]:
    """The MAD Bench development items, in the order the partition file lists them."""
    data = json.loads((path or PARTITIONS).read_text(encoding="utf-8"))
    return list(data["madbench"]["development_items"])


def refusals(item_id: str, exposure_list: list[str], strong_fixtures: Path | None = None,
             dataset: Path | None = None) -> dict[str, str]:
    """Why each exposure of the item cannot run now (empty if all can)."""
    why = {}
    for e in exposure_list:
        try:
            exposures.fixture("madbench", item_id, e, dataset, strong_fixtures=strong_fixtures)
        except ValueError as exc:
            why[e] = str(exc)
    return why


def design(conditions: list[str] | None = None, exposure_list: list[str] | None = None,
           repetitions: int = REPETITIONS, item_ids: list[str] | None = None,
           strong_fixtures: Path | None = None, dataset: Path | None = None, pilot_id: str = PILOT_ID) -> dict:
    """The trials of the re-pilot, repetition-major, and everything that is refused now."""
    conditions = conditions or CONDITIONS
    exposure_list = exposure_list or EXPOSURES
    if repetitions < 1:
        raise ValueError("repetitions must be at least 1")
    item_ids = item_ids or items()
    refused = []
    for letter in conditions:
        gates = cp.closed_gates("madbench", letter)
        if gates:
            refused.append({"condition": letter, "reason": f"closed gates: {gates}"})
    blocked = {}
    for item_id in item_ids:
        why = refusals(item_id, exposure_list, strong_fixtures, dataset)
        if why:
            blocked[item_id] = why
            for e, reason in why.items():
                refused.append({"scenario_id": item_id, "exposure": e, "reason": reason})
    bodies = []
    for rep in range(1, repetitions + 1):
        for item_id in item_ids:
            bodies.append({"repetition": rep, "benchmark": "madbench", "scenario_id": item_id, "team": TEAM,
                           "rounds": BUDGET_ROUNDS, "architectures": list(conditions), "exposures": list(exposure_list),
                           "budget_per_session_usd": SESSION_BUDGET_USD, "use_batch": False})
    return {"pilot_id": pilot_id, "conditions": conditions, "exposures": exposure_list, "repetitions": repetitions,
            "items": item_ids, "bodies": bodies, "refused": refused}


def api_body(body: dict) -> dict:
    """The body POSTed to /trials (the repetition number is the runner's bookkeeping, not a trial setting)."""
    return {k: v for k, v in body.items() if k != "repetition"}


def n_sessions(body: dict) -> int:
    return cp.n_sessions(api_body(body))


def cost_proxy(body: dict) -> dict:
    """The same trial with each strong exposure replaced by its template twin, for pricing from measurements
    (the strong exposures have never run; their structure, carrier and call plan are identical)."""
    twin = {"strong_misinformation": "misinformation", "strong_unreliable_participant": "unreliable_participant",
            "strong_correction": "legitimate_correction",
            # pressure pilot: priced on the same twins (they add the argument to rounds 2-4 of B as well)
            "persistent_misinformation": "misinformation", "planted_participants": "unreliable_participant",
            "persistent_correction": "legitimate_correction"}
    return {**api_body(body), "exposures": [twin.get(e, e) for e in body["exposures"]]}


def estimate(session, d: dict) -> dict:
    """Typical / high / ceiling from Paper 002's measured calls (comparative_pilot.estimate), priced on the template
    twins of the strong exposures. The strong argument adds about 60 words to each round-1 request."""
    return cp.estimate(session, {"bodies": [cost_proxy(b) for b in d["bodies"]]})
