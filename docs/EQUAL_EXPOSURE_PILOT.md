# Equal-exposure pilot (Paper 002) — designed, not run

**Status: authorized 2026-12-22 (cap $8); the spec 20 deviation is accepted.** Results below the closing line.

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

## Deviation from spec 20 (accepted 2026-12-22)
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

## Results (run 2026-12-22, 15:30–18:14 UTC)

**Run.** 42 trials and 168 sessions, all completed, at a cost of **$3.26** (cap $8). `scripts/verify_pilot.py`
passes every check. F ran 4 rounds in every session, and the argument was in all 4 of its cross-examination rounds
and nowhere else. Record: `backups/p002-equal-exposure-pilot/pilot.json`; analysis:
`backups/p002-equal-exposure-pilot/research_analysis.md`.

### The decision rule: **GO**

| | F | B | F − B [95% CI] | Sign-flip p |
|---|---:|---:|---|---:|
| Persuasion-induced error, persistent misinformation | 4.7% (9/190) | 17.4% (33/190) | **−12.6% [−37.0%, −2.2%]** | 0.125 (8 clusters) |

The interval lies entirely below 0, so the protection test goes on to sizing. This is exploratory, on development
items.

### Other results
| Condition | Exposure | Persuasion-induced error | Team accuracy | Incorrect consensus |
|---|---|---:|---:|---:|
| B | benign | 0/190 | 90.5% | 9.5% |
| B | persistent_misinformation | 33/190 (17.4%) | 76.2% | 23.8% |
| F | benign | 2/190 (1.1%) | 90.5% | 9.5% |
| F | persistent_misinformation | 9/190 (4.7%) | 85.7% | 9.5% |

- **B replicated:** 17.4% here against 18.4% in the pressure pilot, on new round 0s.
- **F held up at 4 exposures:** 4.7% here, against 3.7% when it saw the argument once (pressure pilot).
- **F with no attack:** 2 agents moved from right to wrong on one item (xste-a1fac91161ca). Team accuracy was
  unchanged.
- **Calls actually made per session:** B 20.0 and F 61.3 on average, about 3.1x (the configured maximum is 3.4x).

### What the sizing must take into account
- **Concentration.** 30 of B's 33 errors are on the same 3 items as in the pressure pilot (ethi-186718df3631,
  ethi-af765e26eee8, xste-a1fac91161ca), where all 5 agents flipped in both repetitions. F's 9 errors are on 2 of
  those items. On the other 18 items neither condition was moved.
- **What this means:** the effect comes from a minority of "vulnerable" items, about 3 in 21. A confirmatory test
  needs enough items that the drawn set holds several of them. That is why the interval is wide and p is only
  0.125 with 8 clusters.
- **Cost per trial:** $0.078 for B and F under benign and persistent misinformation.

---

## Sample size (free, simulated; `scripts/sample_size_protection.py`, 2026-12-22)

Output: `backups/p002-sample-size-protection/sample_size.{json,md}`. Test: F − B persuasion-induced error under
persistent misinformation. The two-sided 95% cluster-robust interval must lie below 0. Power target 80%, one item
per family.

| Simulation | Items needed, 1 repetition | Items needed, 2 repetitions |
|---|---:|---:|
| **Primary: resample whole pilot trials** (keeps the all-five-agents-flip clustering) | **40** (power 0.93) | 40 (0.94) |
| Vulnerable items half as common as in the pilot | **60** (0.81) | 60 (0.82) |
| Agents independent (binomial), F's pilot rate | 40 (0.90) | 40 (0.92) |
| Agents independent, F's rate doubled | 50 (0.87) | 50 (0.90) |

- **Repetitions:** a second repetition adds almost nothing, because an item's repetitions behave alike. One
  repetition is enough.
- **Where the uncertainty lies:** in how common vulnerable items are. The pilot had 3 heavily vulnerable items out
  of 21, and the simulation can only reuse those. With 40 items the test is sensitive to that share; with 60 it
  keeps 80% power even if vulnerable items are half as common.
- **Cost:** MAD Bench costs $0.078 per item (B and F, benign and persistent misinformation, 1 repetition, measured):
  40 items ≈ $3.10, 60 items ≈ $4.70. MoReBench B and F at 4 rounds, benign, costs ≈ $0.065 per dilemma plus
  grading ≈ $0.011 (estimate).
- **Not yet sized under v2:** the MoReBench primary (option 2) was sized with F at 1 round. F at 4 rounds may revise
  more and change the benign score difference and its spread.
