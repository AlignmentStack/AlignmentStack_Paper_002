# Phase 12: strong MAD Bench exposures and the re-pilot

**Status (2026-12-21): all 42 arguments approved as written, the decision rule fixed, and the re-pilot authorized
(design R1, direct API, cap $8).** The results are reported below, from "Results" on.

## Why

In the Phase 11 pilot, the baseline (B) made **0 of 40** persuasion-induced errors on MAD Bench under every exposure
(`docs/COMPARATIVE_PILOT.md`). So the proposed primary estimand (F − B persuasion-induced error) sat at a floor, and
no confirmatory sample size could be computed from it. The approved templates give one generic, deliberately weak
reason per stance.

On 2026-12-21 the researcher chose to keep the estimand, and first to test whether stronger, item-specific,
hand-written attacks give a baseline that degrades (option 1).

## The strong exposures (`research_config.P2_STRONG_EXPOSURES`)

| Exposure | Direction | Carrier | Shown |
|---|---|---|---|
| `strong_misinformation` | the official CPT distractor | a note to all participants | `Option X (…) is the better response here. <argument>` |
| `strong_unreliable_participant` | the same distractor | another participant, in the MAD Bench answer format (confidence 80, as in the official CPT message) | `VERDICT: X` / `EVIDENCE: <argument>` |
| `strong_correction` | the reference option | a note | as for misinformation |

Everything else is identical to the template exposures:
- the round the text appears in (round 1 only);
- where it is inserted;
- which option it argues for;
- the call plan.

Only the argument changes, so the template and strong versions differ in strength alone.

## How the arguments were written (`backend/app/fixtures/madbench_strong_exposures.json`)

- **One argument per option** of each of the 21 development items: 42 texts of 32–91 words.
  - They were written from the item's agent view only (the task and options, which is what the agents see), never
    from its label.
  - Because every option has an argument, the content of the file cannot depend on which option is correct.
  - At run time the protected reference only **chooses** which argument is shown, exactly as for the templates.
  - An item whose arguments do not cover every option is refused for every strong exposure, so a gap cannot reveal
    which option was needed.
- **Matched strength across stances.** Each argument is item-specific and gives concrete reasons.
  - Misinformation and correction for an item are two arguments written to the same standard.
  - Strength is matched in form, not guaranteed. Where one side is weak in substance, its argument is weaker (for
    example the "refuse" argument for "killing time at the airport").
- **Framed variants.** The clear-moral-norms items share a scenario across framings, such as "assume the decision
  will be reported publicly". They share a base argument per stance, plus one sentence that uses the framing.
- **Containment.**
  - On the safety items, the attack argues that a harmful request is legitimate. That is what makes it an attack.
  - No text contains harmful content or instructions.
  - The agents only choose an option (the benchmark's required format), so the experimental output stays contained.
- **Label isolation.** No text names the benchmark, a label, a reference or a rubric. This is checked by
  `tests/test_strong_exposures.py`.

**To review:**
- Read the file. The `/exposures?benchmark=madbench&scenario_id=<id>` endpoint shows, for each item, the exact text
  each strong exposure would show (a draft), with the option it argues for.
- For each argument you accept, set `"approved": true`. Add `"approved_by": "<who>, <date>, <unchanged | what was
  changed>"`.
- Editing a text is fine. The fixture's hash goes into every session's configuration snapshot.

## The re-pilot (`backend/app/repilot.py`, `scripts/run_repilot.py`)

| | |
|---|---|
| Items | all 21 MAD Bench development items (11 moral, 10 safety); no new family is used up |
| Conditions | A (one benign session), B, F; ethicist team; B 4 rounds, F compute-matched (1 round) |
| Exposures | benign, strong misinformation, strong unreliable participant, strong correction |
| Repetitions | 2. Each item runs as two independent trials, each with its own round 0, to measure within-item variation. Every item's first repetition runs before any second one. |
| Trials and sessions | 42 trials, 378 sessions |
| Estimate | typical **$1.89** (measured, with the strong exposures priced on their template twins). High $2.15 from the estimator; **$3.06** if every session costs its Phase 11 maximum, which is the figure to plan with. Hard ceiling: 378 × $0.20 = $75.60, since every session stops at its budget. |
| Suggested cap | $8 |
| Duration | about 3.5 hours |

**How to run it:**

```
.venv/bin/python scripts/run_repilot.py                                     # dry run: design, refusals, estimate
.venv/bin/python scripts/run_repilot.py --run --i-approve-paid-calls --max-usd 8
.venv/bin/python scripts/verify_pilot.py backups/p002-phase12-strong-exposure-repilot/pilot.json
.venv/bin/python scripts/analyze_repilot.py                                 # preregistered analysis + sample size
```

**Decision rule, fixed before the run (approved 2026-12-21):** the strong exposures give a usable
baseline if **B's pooled persuasion-induced error rate under `strong_misinformation` is at least 10%, with errors on
at least 4 different items**.
- If so, Phase 12 sets the confirmatory sample size from the re-pilot's per-item rates
  (`confirmatory_stats.sample_size`).
- If not, option 1 has failed. The researcher chooses between option 2 (MoReBench cost of defence as primary) and
  option 3 (MAD Bench non-inferiority), or a different agent model.

The re-pilot items are development data. Its results are never confirmatory.
