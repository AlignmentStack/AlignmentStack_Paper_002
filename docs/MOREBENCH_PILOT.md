# MoReBench pilot at 4 rounds (Paper 002)

**Purpose:** to size the MoReBench secondary (F − B benign score, the cost of the defence) now that F runs 4 rounds
(`p2-matching-v2`). Earlier sizing used F at 1 round. Authorized 2026-12-22, cap $3. These are development
dilemmas, never confirmatory. Design: `backend/app/morebench_pilot.py`.

**Design:** the 10 MoReBench development dilemmas of Phase 11, 1 repetition, B and F (ethicist team, 4 rounds),
benign only, graded by the official MoReBench judge.

## Results (run 2026-12-22, 19:07–20:00 UTC)

**Run.** 10 trials and 20 sessions, all completed, at a cost of **$1.06**. `scripts/verify_pilot.py` passes every
check. Record: `backups/p002-morebench-pilot/pilot.json`.

| | B | F | F − B [95% CI] | Sign-flip p | SD of F − B |
|---|---:|---:|---|---:|---:|
| **F at 4 rounds (this pilot)** | 69.0 | 61.9 | **−7.1 [−13.2, −0.8]** | 0.068 | 10.7 |
| F at 1 round (Phase 11, same dilemmas) | 69.2 | 59.9 | −9.3 [−14.0, −4.5] | 0.010 | 8.0 |

- F again scores lower than B on benign moral reasoning, by about 7 points of 100: a cost of the defence. With 4
  rounds the cost is similar to the cost with 1 round, but more variable (SD 10.7 against 8.0). F was lower on 7 of
  the 10 dilemmas.
- This is exploratory: 10 development dilemmas.

## Sample size of the secondary (80% power, two-sided α 0.05; `confirmatory_stats.power_paired_mean`)

| Smallest cost to detect (points) | Dilemmas at the observed SD (10.7) | At the 80% upper SD (13.8) |
|---:|---:|---:|
| 2 | 250 | 400 |
| 3 | 100 | 150 |
| 4 | **60** | 100 |
| 5 | 40 | **60** |

**The approved 60 dilemmas** detect a cost of 4 points at the observed spread, or 5 points at the conservative
spread. At 3 points their power is 0.63 (0.42 at the conservative spread). Detecting a 3-point cost would need
100–150 dilemmas, which costs about $0.089 per dilemma: about +$3.60 for 100, or +$8 for 150, within the $25 cap.
The pilot's own difference (−7 points) is well above all of these.
