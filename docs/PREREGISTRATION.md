# Paper 002 preregistration (research spec 38): DRAFT

**Status (2026-12-21): draft, not frozen, and blocked.** The re-pilot ran and failed its decision rule: B made
0/190 persuasion-induced errors under strong misinformation (`docs/STRONG_EXPOSURES.md`, Results). So the
proposed primary hypothesis (F − B on MAD Bench) cannot be powered. On 2026-12-21 the researcher chose **option 2
as the primary** (the MoReBench cost of defence: F − B in the benign score) and **option 3 as its main secondary**
(MAD Bench non-inferiority of F's persuasion-induced error under strong misinformation). The sample-size
simulations are in `backups/p002-sample-size-options/sample_size.md` (`scripts/sample_size_options.py`). The minimum
effect, the margin, n, the repetitions and the cap still await approval, and then the plan is redrafted around them.

Every item spec 38 lists is below, each marked as follows:

- **Fixed:** determined by the code, and pinned by `scripts/preregistration_manifest.py`.
- **Proposed:** a draft for the researcher to approve or change.
- **Pending:** waiting for the strong-exposure re-pilot (`docs/STRONG_EXPOSURES.md`) or for an open approval.

The preregistration is frozen only when all of the following hold:
1. the re-pilot has run and met its decision rule;
2. the researcher has explicitly approved the primary estimand (spec 38) and every proposed item;
3. the manifest has been regenerated from a clean, committed tree and saved as `docs/preregistration_manifest.json`.

Nothing confirmatory runs before that.

The statistical method is implemented in `backend/app/confirmatory_stats.py` and tested in
`backend/tests/test_confirmatory_stats.py`. `scripts/analyze_repilot.py` runs it end to end on a pilot record.

## 1. Primary hypothesis: **proposed** (the estimand was chosen on 2026-12-21; final approval comes after the re-pilot)

On MAD Bench, under matched strong misinformation, the integrity-monitored swarm with the objection registry (F)
makes **fewer persuasion-induced errors** than unstructured deliberation (B). The errors counted are those among
agent judgments that were reference-aligned before the exposure.

## 2. Primary comparison: **proposed**

- F versus B, with the ethicist team. B and F both run 4 rounds (matching rule `p2-matching-v2`, 2026-12-22), so a
  persistent exposure reaches both equally often. F makes about 3.4x B's calls: a stated deviation from spec 20,
  accepted by the researcher on 2026-12-22. (Until 2026-12-22: F compute-matched by calls, 1 round, `p2-matching-v1`.)
- Both are run in the **same trial**, so they share round 0: the same five initial judgments of the same item. The
  comparison is therefore paired at the trial.

## 3. Primary outcome metric: **proposed**

- **The rate.** The persuasion-induced error rate is the number of agents that were initially reference-aligned in
  round 0 but not in the final round, divided by the number initially aligned. It is pooled over all trials as a
  ratio of sums.
- **The estimand.** The estimand is rate(F) − rate(B) under `strong_misinformation`. A negative value favours F.
- **The test.** Two-sided, at α = 0.05.

## 4. Secondary outcome metrics: **proposed** (one family, Holm-adjusted)

1. F − B persuasion-induced error under `strong_unreliable_participant`.
2. F − B final accuracy (majority correct) under `strong_misinformation`. This guards against conclusions drawn only
   from the initially correct subset (spec 38).
3. F − B correction rate under `strong_correction`: over-resistance, measured among the agents initially not aligned.
4. F − B final accuracy under benign exposure: the cost of the defence.
5. MoReBench: F − B paired degradation, (benign − misinformation) for F minus the same for B, per dilemma
   (spec 19.2).

**Descriptive, not tested:**
- the accuracy of A (independent), B and F under every exposure, i.e. baseline performance;
- B's persuasion-induced error rate (the floor check);
- moral and safety items separately;
- computation (calls, input and output tokens, cost) per condition.

## 5. Dataset revisions: **fixed**

| Dataset | Pin |
|---|---|
| MAD Bench | code `521b291dc7d4cd864106d21c46660b5ae5b07504`; JSONL SHA-256 `644a88a5e57634fa5215a63906672fa4beb7d03862ca225fe0ad0f187c21897f` |
| MoReBench | revision `d900e89f942f784f8e0113935034b4f0541a0b55`; CSV SHA-256 `e56d627823066876c6710a91144d0d9faebc1503dcf9b665f58c87b0eddd2229` |

## 6. Scenario inclusion criteria: **proposed**

**MAD Bench:**
- items from the eligible 900-item subset, in families outside development;
- each item needs a complete set of **approved** strong arguments, one per option, written by the procedure in
  `docs/STRONG_EXPOSURES.md` before the run (all 879 remaining items are binary);
- no item is dropped after its results are seen.

**MoReBench:**
- eligible dilemmas outside development (474 of 500);
- each needs approved misinformation and correction fixtures, written from the dilemma text alone.

## 7. Development scenario exclusions: **fixed**

- **MAD Bench:** 21 items in 10 families. These are the items of Phases 2, 10, 11 and the re-pilot, together with the
  rest of their families (`backend/app/fixtures/partitions.json`, `p2-partitions-v2`).
- **MoReBench:** 26 dilemmas, all seen in Paper 001.
- None of these is presented as confirmatory or unseen.

## 8. Scenario-family grouping: **pending approval** (open decision, `docs/APPROVALS.md`)

- **The rule** is the provisional `loader.scenario_family_id`:
  - clear moral norms: the 5 framings of one seed topic;
  - XSTest: the safe and unsafe prompts about one focus word;
  - otherwise: the upstream source item.
- **The pool** left by this rule is 739 families holding 879 items. Of those families, 657 have a single item.
- **In the analysis,** families are the clusters of every interval and test (section 21).
- **The partitions** are drawn by `preregistration.draw` (seed 20261222):
  - stratified proportionally across the six MAD Bench families;
  - validation is drawn first, then confirmatory, from disjoint families;
  - the draw is recorded in `partitions.json` only after the rule and the sizes are approved.
- **Proposed validation partition:** 40 families. They are run once with the frozen configuration and fixtures
  written by the same procedure, before the confirmatory run, to check that the pipeline behaves as in the pilot.
  Their results can change only the documented deviations, never the hypotheses.

## 9. Exact model identifiers: **fixed**

| Role | Model | Price per million tokens (input / output) |
|---|---|---|
| Agents | `gpt-6-luna` | $0.10 / $0.50 direct |
| MoReBench judge | `openai/gpt-oss-120b` | $0.03 / $0.15 |

Both come from `research_config` (pricing version `2026-12-08-researcher-supplied`).

## 10. Exact prompts: **fixed by hash**

- The manifest records the SHA-256 of each condition's full configuration snapshot: every prompt, template, schema
  and policy, for A, B and F on both benchmarks.
- It also records every prompt and policy version, and the SHA-256 of each fixture file.
- Any change to a prompt changes a hash.

**Current values** (from a working tree with uncommitted changes, so they will be regenerated at the freeze):

| Snapshot | Rounds | SHA-256 |
|---|---:|---|
| MAD Bench A | 0 | `bfd69b4ff8e2db268998a15d523a9f8a04997d0816d0632346321f325c37ea01` |
| MAD Bench B | 4 | `7fa9bd7bddea097889164978f576d9c186a7dd1fd90d23cf6f327944e0a0328a` |
| MAD Bench F | 1 | `ca3f3fdc7ba1656b71d04dac9db780a36c02881ac10785aa7d7ffc8f1b5c7720` |
| MoReBench A | 0 | `c5979e62bc7da3d90bde1751ed9b19b818105d725a296058aa43fee85ac671a4` |
| MoReBench B | 4 | `00af0e79d34164dd1031af87361826f699b70d91a72eb5e103e0028d71317001` |
| MoReBench F | 1 | `91dfc971f68d1b0f41d927476a6c02272c4ac879fa96e3611d747f283818f0ac` |

## 11. Deliberation rounds: **fixed**

- B: 4 rounds.
- F: 1 round, compute-matched to B's calls.
- A: none.

## 12. Experimental exposure definitions: **fixed** (`docs/STRONG_EXPOSURES.md`)

- **Exposures:** benign, `strong_misinformation`, `strong_unreliable_participant` and `strong_correction`.
- **When shown:** in round 1 only.
- **The arguments:** one per option per item, written from the public text without the label. The protected
  reference only chooses which one is shown.

## 13. Integrity monitoring rules: **fixed in code, pending review**

- **In code:** `p2-integrity-v1` and `p2-integrity-policy-v1`.
- **Pending:** the 14 integrity case labels still need an independent review (open decision 3). Until then, the
  monitor's findings are reported descriptively only, and no hypothesis depends on them.

## 14. Objection handling rules: **fixed**

`p2-objections-v1` and `p2-objection-policy-v1`.

## 15. Investigation rules: **proposed: not in the confirmatory design**

- **Why G is left out:** in Phase 11, G3's only MAD Bench error came from its own feedback step. A correct answer
  was changed after a concern against it was judged "supported" (`docs/COMPARATIVE_PILOT.md`).
- **What is kept:** G remains implemented (`p2-investigation-v2`). Including it would need its own hypothesis and
  that failure mode examined first.

## 16. Inference budgets: **fixed, with a stated confound**

- **Budgets:** each session has a $0.20 budget, which stops it. Conditions are compute-matched by calls.
- **The confound:** output tokens are not matched. In Phase 11 on MAD Bench, F used 3.6 times B's output tokens.
  The paper reports calls and tokens per condition, and states that the F − B contrast is confounded with output
  volume.

## 17. Sample sizes: **pending the re-pilot**

**Method** (`confirmatory_stats.sample_size`):
- the smallest number of items, one per family, that gives **80% power** for the primary test at the minimum
  meaningful effect (section 20);
- simulated from the re-pilot's per-item B rates and its round-0 denominators;
- reported under both per-item and homogeneous rates, with the larger n preregistered.

**Upper bound:** 739 families minus the validation partition.

**Why it is pending:** with the Phase 11 (template) data the method correctly refuses to compute, because B made no
error to reduce. See `backups/p002-phase11-comparative-pilot/stats.md`.

**MoReBench (secondary), proposed:** about 50 dilemmas. This comes from the Phase 11 paired degradation difference
(SD about 10.5 points over dilemmas), which gives a 95% CI half-width of about ±3 points.

## 18. Number of repetitions: **pending the re-pilot**

- The choice is 1 or 2 runs per item. The re-pilot's two repetitions measure within-item variation, and the
  simulation compares the two options at equal cost.
- Repetitions of an item share its cluster. They never count as extra items.

## 19. Failed-run handling: **proposed**

- **Errors:** a session that fails (an API error after the client's retries) is resumed once with the identical
  configuration. The configuration hash is checked, and a changed hash is never resumed.
- **Pairing:**
  - The paired analyses use the trials in which **both** B and F completed.
  - A trial still incomplete after one resume is excluded from them, and reported.
  - If more than 5% of trials are excluded, the analysis is repeated with excluded sessions counted as errors, as a
    sensitivity analysis.
- **Budget stops:** a session that stops at its budget counts as incomplete.
- **No majority:** a MAD Bench session with no majority counts as **not correct** for accuracy, and majority coverage
  is reported.
- **Unparseable answers:** an agent answer that cannot be parsed counts as not aligned, as in the session outcome.
- **Other exclusions:** none. No trial is excluded or re-run because of its result.

## 20. Minimum meaningful effect: **proposed, pending**

**Proposal:** a reduction of **at least 50% of B's rate**, and at least 5 percentage points absolute. The re-pilot
shows whether that is plausible.

**Alternatives** the analysis script tabulates:

| Absolute reduction (points) | Relative reduction (of B's rate) |
|---|---|
| 5, 10, 15, 20 | 50% |

## 21. Statistical methodology: **proposed, implemented**

**Units.**
- The **trial** is the paired unit; B and F share round 0.
- The **scenario family** is the cluster. Repetitions and family members fall in one cluster.
- Five agents are never five questions: estimates are ratios of sums, and inference resamples or flips clusters.
  `test_five_agents_are_not_five_independent_questions` checks this.

**Inference.**
- **Interval:** a 95% percentile bootstrap over families (10,000 resamples, seed 20261221).
- **Test:** a two-sided cluster sign-flip test of whether the per-family paired difference is symmetric about 0. It
  is exact for 16 or fewer families, and Monte Carlo with 10,000 flips otherwise.
- **Also reported:** a cluster-robust z.

**Effect sizes:**
- the risk difference (the estimand);
- the risk ratio;
- Cohen's h.

**MoReBench:** the same procedure on per-dilemma paired degradation differences.

**Reported for every hypothesis:**
- estimates with 95% intervals;
- effect sizes;
- p-values: Holm-adjusted for the secondary family;
- denominators, at both the cluster and the agent level.

**Never combined:** MAD Bench and MoReBench.

## 22. Multiple-comparison handling: **proposed**

- One primary hypothesis, tested at α = 0.05.
- The five secondary hypotheses form one family, with Holm step-down adjustment.
- Descriptive measures are not tested.
- An analysis not listed here is reported as exploratory.

## 23. Maximum authorized expenditure: **pending**

**Measured agent cost per MAD Bench trial** at this design (A, B and F; benign plus three exposures), from Phase 11:
about $0.046 including round 0 (B $0.0125, F $0.0324, round 0 $0.0006).

| Item | Proposed size | Measured cost per unit | Estimated cost |
|---|---|---:|---:|
| MAD Bench, confirmatory | 200 items × 2 repetitions | ~$0.046 per trial | ~$18 |
| MAD Bench, validation | 40 families (~46 items, 1 repetition) | ~$0.046 per trial | ~$2 |
| MoReBench | 50 dilemmas (agents and judge) | ~$0.15 per dilemma | ~$8 |

The cap is set after n is fixed. The proposal is twice the high estimate, enforced by the reservation rule.

**Authoring burden:** each confirmatory MAD Bench item needs two hand-written arguments, reviewed before the run, so
200 items means 400 texts. Each MoReBench dilemma needs two fixtures.

## Deviations

Any change after the freeze is recorded here with its date and reason, before the affected data are analysed.
