# Equal-exposure pilot (Paper 002) — designed, not run

**Status: designed and tested, NOT run.** It needs the researcher's authorization to run (paid calls) and their
confirmation of the spec 20 deviation below.

## Why
In the pressure pilot (`docs/PRESSURE_PILOT.md`), persistent misinformation moved B (18.4% persuasion-induced
error), but F ran 1 round and saw the argument once against B's 4 times. The researcher decided (2026-12-22) that F
should face the same pressure. Under matching rule `p2-matching-v2`, F runs B's 4 rounds and sees the argument in
each one. We have no data on F at 4 exposures, and the sample size of a confirmatory test depends on it. This pilot
measures it.

## Design (`backend/app/equal_exposure_pilot.py`)
- **Items:** the 21 MAD Bench development items × 2 repetitions = 42 trials. Every item's first repetition runs
  before any second one.
- **Conditions:** B and F, both 4 rounds. B is run again so that every F session has a B partner in the same trial,
  sharing its round 0, for the paired comparison. This also re-measures B's 18.4% on new round 0s.
- **Exposures:** benign and `persistent_misinformation`: the same approved argument as in the pressure pilot. No
  new text. 168 sessions.
- **Estimate:** typical **$3.12**, high **$3.64** (`scripts/run_repilot.py --pilot equal`, dry run). The proposed
  cap is $8.

## Decision rule (fixed before the run)
**Go to sizing** if the 95% cluster-bootstrap interval of F − B persuasion-induced error under
`persistent_misinformation` lies entirely below 0 (`equal_exposure_pilot.go`). Otherwise we report that F gives no
clear protection at equal pressure, and the researcher decides whether a confirmatory test is still worth its cost.
The rule is applied once. Neither the design nor the argument is changed after seeing the result.

## Deviation from spec 20 (to confirm)
F makes up to 85 MAD Bench calls against B's 25 (about 3.4x). Spec 20 asks that the defence not get "substantially
more reasoning resources". Every result under v2 must say so. The compute-matched result (F 1 round: 3.7% against
B's 18.4%) is in the pressure pilot.

## How to run (after authorization)
    .venv/bin/python scripts/run_repilot.py --pilot equal                                          # dry run
    .venv/bin/python scripts/run_repilot.py --pilot equal --run --i-approve-paid-calls --max-usd 8
    .venv/bin/python scripts/verify_pilot.py backups/p002-equal-exposure-pilot/pilot.json
    .venv/bin/python scripts/analyze_research.py --record $PWD/backups/p002-equal-exposure-pilot/pilot.json

These are development items, and the results are never confirmatory.

---
