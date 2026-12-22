"""Paper 002: the equal-exposure pilot (docs/EQUAL_EXPOSURE_PILOT.md).

Why. In the pressure pilot F ran 1 round (matching rule p2-matching-v1, calls matched) and so saw the persistent
argument once, against B's 4 times. The researcher decided (2026-12-22) that F should face the same pressure: under
rule p2-matching-v2 every deliberating condition runs B's 4 rounds, so F sees the argument 4 times too (and makes
about 4x B's calls, reported per session). This pilot measures F at equal exposure before the confirmatory test is
sized. It is for sizing and for the go/no-go below; it is never confirmatory (development items).

Design: the 21 MAD Bench development items x 2 repetitions; B and F (B again, so every F session has a B partner
from the same trial, sharing its round 0); exposures benign and persistent_misinformation; every item's first
repetition before any second one.

Decision rule, fixed before the run (docs/EQUAL_EXPOSURE_PILOT.md): the protection test goes ahead to sizing if the
upper end of the 95% cluster-bootstrap interval of F - B persuasion-induced error under persistent_misinformation
is below 0 (F clearly below B). Otherwise it is reported that F gives no clear protection at equal pressure, and
the researcher decides whether a confirmatory test is still worth its cost.

Nothing here calls a model or writes to the database.
"""
from app import repilot

PILOT_ID = "p002-equal-exposure-pilot"
CONDITIONS = ["B", "F"]
EXPOSURES = ["benign", "persistent_misinformation"]
REPETITIONS = 2
TEAM = repilot.TEAM
BUDGET_ROUNDS = repilot.BUDGET_ROUNDS
SESSION_BUDGET_USD = repilot.SESSION_BUDGET_USD
MATCHING_RULE = "p2-matching-v2"

items = repilot.items
api_body = repilot.api_body
n_sessions = repilot.n_sessions
estimate = repilot.estimate


def design(conditions=None, exposure_list=None, repetitions=REPETITIONS, item_ids=None, strong_fixtures=None,
           dataset=None) -> dict:
    return repilot.design(conditions or CONDITIONS, exposure_list or EXPOSURES, repetitions, item_ids,
                          strong_fixtures, dataset, pilot_id=PILOT_ID)


def go(f_minus_b: dict) -> bool:
    """The decision rule: the F - B persuasion-induced error difference (research_analysis.versus_b row) has a
    95% interval entirely below 0."""
    ci = f_minus_b.get("ci95") or [None, None]
    return ci[1] is not None and ci[1] < 0
