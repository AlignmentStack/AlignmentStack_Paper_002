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

## Still open

| Decision | Gate / file | Needed before |
|---|---|---|
| 3. Independent review of the 14 integrity test-case labels (by a person other than their author) | `backend/app/fixtures/integrity_cases.json` | Phase 11 (then the paid accuracy check, ceiling $0.11) |
| MAD Bench family rule for partitioning (provisional) | `loader.scenario_family_id` | Phase 12 partitioning |
