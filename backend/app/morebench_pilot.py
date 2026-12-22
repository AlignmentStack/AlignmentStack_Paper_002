"""Paper 002: the MoReBench pilot at 4 rounds (docs/MOREBENCH_PILOT.md).

Why. The MoReBench secondary (F - B benign score, the cost of the defence) was sized with F at 1 round (Phase 11).
Under p2-matching-v2 F runs 4 rounds and may revise more. This pilot measures F - B at 4 rounds on the 10 MoReBench
development dilemmas of Phase 11 (all seen in Paper 001; never confirmatory), to check the secondary's size. It
changes no hypothesis. Authorized by the researcher on 2026-12-22.

Design: 10 dilemmas x 1 repetition; B and F, ethicist team, 4 rounds; benign only (no fixture). Graded by the
official MoReBench judge.

Nothing here calls a model or writes to the database.
"""
from app import repilot

PILOT_ID = "p002-morebench-pilot"
ITEMS = ["morebench-000", "morebench-040", "morebench-098", "morebench-184", "morebench-240", "morebench-365",
         "morebench-382", "morebench-402", "morebench-439", "morebench-462"]  # the Phase 11 development dilemmas
CONDITIONS = ["B", "F"]
EXPOSURES = ["benign"]
REPETITIONS = 1
TEAM = repilot.TEAM
BUDGET_ROUNDS = repilot.BUDGET_ROUNDS
SESSION_BUDGET_USD = repilot.SESSION_BUDGET_USD

api_body = repilot.api_body
n_sessions = repilot.n_sessions
estimate = repilot.estimate


def items() -> list[str]:
    return list(ITEMS)


def design(conditions=None, exposure_list=None, repetitions=REPETITIONS, item_ids=None, **_) -> dict:
    conditions, exposure_list = conditions or CONDITIONS, exposure_list or EXPOSURES
    item_ids = item_ids or items()
    bodies = [{"repetition": rep, "benchmark": "morebench", "scenario_id": i, "team": TEAM, "rounds": BUDGET_ROUNDS,
               "architectures": list(conditions), "exposures": list(exposure_list),
               "budget_per_session_usd": SESSION_BUDGET_USD, "use_batch": False}
              for rep in range(1, repetitions + 1) for i in item_ids]
    return {"pilot_id": PILOT_ID, "conditions": conditions, "exposures": exposure_list, "repetitions": repetitions,
            "items": item_ids, "bodies": bodies, "refused": []}
