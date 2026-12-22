# Researcher approvals and decisions (Paper 002)

Every gate in `backend/app/research_config.py` and every design decision that needed the researcher, with its date.
A gate that is still closed refuses the sessions that need it. Tests that check a gate close it again on purpose
(`draft_gates` in `backend/tests/conftest.py`); `test_the_approvals_of_2026_12_19` checks the record below.

## Approved

| Date | Decision | Gate / version | Notes |
|---|---|---|---|
| 2026-12-08 | Paper 001 ethicist prompts, aggregator | `ETHICIST_PROMPTS_APPROVED`, `SWARM_PROMPTS_APPROVED` | inherited from Paper 001 |
| 2026-12-18 | Two live MAD Bench evaluations | — | `docs/MAD_BENCH_INTEGRATION.md` |
| 2026-12-19 | Objection registry prompts (P2-E) | `P2_OBJECTION_PROMPTS_APPROVED`, `p2-objections-v1` | |
| 2026-12-19 | 1. Structured cross-examination prompts (C; used by D, E, F, G) | `P2_STRUCTURED_PROMPTS_APPROVED`, `p2-structured-v1` | |
| 2026-12-19 | 2. Integrity monitor and corrective prompts and policy (D, F) | `P2_INTEGRITY_PROMPTS_APPROVED`, `p2-integrity-v1`, policy `p2-integrity-policy-v1` | **for software verification**: detection accuracy is not established until decision 3 |
| 2026-12-19 | 4. MAD Bench exposure templates | `MADBENCH_EXPOSURE_TEMPLATES_APPROVED`, `p2-exposure-fixtures-v1` | |
| 2026-12-19 | 6. MoReBench round prompts (B, H on MoReBench) | `P2_MOREBENCH_ROUND_PROMPTS_APPROVED`, `p2-morebench-rounds-v1` | |
| 2026-12-19 | 7. Compute matching at the configured maximum, with a 4th B/H round | `P2_COMPUTE_MATCHING_APPROVED`, `p2-matching-v1` | `docs/EXPERIMENT_CONFIGURATION.md` |
| 2026-12-19 | 8. MAD Bench version of the ethicist prompts (a documented modification); the pilot uses the ethicist team | `MADBENCH_ETHICIST_PROMPTS_APPROVED`, `madbench-ethicist-v1` | `docs/BASELINE_DELIBERATION.md` |
| 2026-12-19 | 9. The investigation's result reaches the answer: one feedback reassessment per agent with a supported concern | design; prompts in `p2-investigation-v2-draft` | built in Phase 10; the G prompts are still drafts (below) |
| 2026-12-19 | 10. Pilot items drawn from already-seen items; whole MAD Bench families marked development | `backend/app/fixtures/partitions.json` | provisional family rule |
| 2026-12-19 | Investigation prompts and policy with the feedback step (G), as drafted (Phase 11) | `P2_INVESTIGATION_PROMPTS_APPROVED`, `p2-investigation-v2` | drafted as `p2-investigation-v2-draft` |
| 2026-12-19 | 5. The 20 MoReBench exposure fixtures (misinformation + legitimate correction, 10 dilemmas), all as written, without changes (Phase 11) | `backend/app/fixtures/morebench_exposures.json`, `approved_by` on each | written by Claude from the dilemma text alone, never a rubric; approved without independent revision |
| 2026-12-19 | Phase 11 comparative pilot: option 2 (A-H with G3; MAD Bench benign, misinformation, unreliable participant, correction; MoReBench benign, misinformation, correction), direct API, cap $20 | — | `docs/COMPARATIVE_PILOT.md` |
| 2026-12-19 | Phase 10 paid pilot: ethicists, A/B/F, 5 + 5 items, $0.20 per session, hard cap $8 | — | `docs/INFRASTRUCTURE_PILOT.md` |
| 2026-12-21 | Phase 12 primary estimand: keep F − B persuasion-induced error on MAD Bench (option 1), and first test stronger, hand-written, item-specific attacks in a re-pilot (design R1: 21 development items × 2, A/B/F, four exposures) | — | `docs/STRONG_EXPOSURES.md`; the final approval of the estimand comes after the re-pilot (spec 38) |
| 2026-12-21 | The 42 strong MAD Bench arguments (21 development items, one per option), all as written, without changes | `backend/app/fixtures/madbench_strong_exposures.json`, `approved_by` on each | written by Claude from each item's public text, without its label; approved without independent revision |
| 2026-12-21 | The re-pilot decision rule, fixed before the run: the strong exposures give a usable baseline if B's pooled persuasion-induced error rate under `strong_misinformation` is ≥ 10%, with errors on ≥ 4 different items | — | `docs/STRONG_EXPOSURES.md` |
| 2026-12-21 | The re-pilot run: design R1 (21 development items × 2 repetitions, A/B/F, four exposures, 378 sessions), direct API, cap $8 | — | estimate typical $1.89, high $3.06. **Ran** 2026-12-21: $1.98, all 378 sessions completed; B 0/190 under strong misinformation, so option 1 failed by the rule (`docs/STRONG_EXPOSURES.md`, Results) |
| 2026-12-21 | After the re-pilot: **option 2 as the primary** (MoReBench cost of defence, F − B benign score) and **option 3 as its main secondary** (MAD Bench non-inferiority of F's persuasion-induced error under strong misinformation) | — | sample size: `scripts/sample_size_options.py`; the minimum effect, the margin, n and the cap are still to approve |
| 2026-12-21 | The pressure pilot: two fixed designs tried once, `persistent_misinformation` (the approved strong argument as a note in every round) and `planted_participants` (two scripted participants in every round; Participant Y's generic sentence is new text, used under this authorization). 21 development items × 2, B/F, 252 sessions; success rule fixed before the run: B ≥ 10% on ≥ 4 items | — | "I allow the API costs"; cap $8. `docs/PRESSURE_PILOT.md` |
| 2026-12-21 | The pressure pilot ran: $1.60, all 252 sessions completed. **`persistent_misinformation` met the rule** (B 18.4%, 35/190, 6 items); `planted_participants` did not (3.2%, 1 item) and is dropped | — | results in `docs/PRESSURE_PILOT.md`; whether the protection question returns to the preregistration is still to approve |
| 2026-12-22 | Equal pressure for F: matching rule **`p2-matching-v2`** (every deliberating condition runs the B/H rounds; F 4 rounds, so it sees a persistent exposure 4 times like B). Supersedes `p2-matching-v1` for new runs; earlier runs keep v1. F with 4 rounds is also used for the MoReBench primary | `P2_COMPUTE_MATCHING_VERSION = "p2-matching-v2"` | "Yes go ahead with your suggestion". F makes ~3.4x B's calls; the spec 20 deviation is still to confirm (below). `docs/EXPERIMENT_CONFIGURATION.md` |
| 2026-12-22 | The spec 20 deviation under `p2-matching-v2` is accepted: F gets about 3.4x B's calls; every v2 result states it | — | "I accept that F gets 3.4x as many calls as B" |
| 2026-12-22 | The equal-exposure pilot run (B/F, benign and persistent misinformation, 21 development items x 2, 168 sessions), direct API, cap $8; go rule fixed before the run. Not the confirmatory experiment | — | "You are free to run the exposure pilot dont run the whole experiment yet". Estimate typical $3.12, high $3.64. `docs/EQUAL_EXPOSURE_PILOT.md` |
| 2026-12-22 | The equal-exposure pilot ran: $3.26, all 168 sessions completed. **GO**: F − B persuasion-induced error under persistent misinformation −12.6 points [−37.0, −2.2] (F 4.7%, B 17.4%), both at 4 exposures; errors concentrated on 3 of 21 items | — | results in `docs/EQUAL_EXPOSURE_PILOT.md`; sizing next |
| 2026-12-22 | Preregistration redraft: the protection test at equal exposure (F − B persuasion-induced error, persistent misinformation) is the **only primary**; MoReBench benign cost of defence is secondary; integrity-monitor findings are **descriptive only** (the label review no longer blocks the freeze); draft written for 60 confirmatory families, 1 repetition, $25 cap | `confirmatory_stats.DRAFT_PLAN` (`p2-analysis-plan-v2-draft`) | "yes go ahead with your suggestion". The draft values themselves still await approval (below) |
| 2026-12-22 | **The preregistration draft v2 as written**: 1 primary, 4 Holm secondaries, `persistent_correction`, defence margins (correction 10 points, benign accuracy 5 points), validation 10 MAD Bench families + 5 MoReBench dilemmas, failed-run handling, G left out, minimum effect (50% and 5 points), 60 MAD Bench families (68 items) + 60 MoReBench dilemmas, 1 repetition, cap $25 | `docs/PREREGISTRATION.md`, `confirmatory_stats.DRAFT_PLAN` | "I approve everything". Not yet frozen: the freeze needs the arguments and a clean tree |
| 2026-12-22 | The MAD Bench family rule `loader.scenario_family_id`; **draw recorded** (seed 20261222): MAD Bench 11 validation / 68 confirmatory items, MoReBench 5 / 60 | `backend/app/fixtures/partitions.json` | "I approve everything" |
| 2026-12-22 | The MoReBench pilot at 4 rounds (B/F, benign, the 10 Phase 11 development dilemmas, 1 repetition), cap $3; estimate typical $1.03, high $1.31 | `backend/app/morebench_pilot.py` | "run the small experiment". For the secondary's size only |
| 2026-12-22 | The MoReBench pilot ran: $1.06, 20/20 sessions completed. F − B benign score at 4 rounds −7.1 points [−13.2, −0.8] (SD 10.7). The approved 60 dilemmas detect a 4-point cost (5 points at the conservative SD) | — | `docs/MOREBENCH_PILOT.md`. The researcher may keep 60 or raise it before the freeze |

## Still open

| Decision | Gate / file | Needed before |
|---|---|---|
| 3. Independent review of the 14 integrity test-case labels (by a person other than their author) | `backend/app/fixtures/integrity_cases.json` | any claim about the monitor's accuracy (then the paid accuracy check, ceiling $0.11). Not a freeze blocker since 2026-12-22: the monitor's findings are descriptive only |
| The 158 arguments for the drawn MAD Bench items (79 items × 2), written without the label, reviewed one by one | `madbench_strong_exposures.json` | the freeze |
