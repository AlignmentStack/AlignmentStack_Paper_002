# Phase 11: comparative pilot (research spec 37)

**Status: implemented and tested; NOT RUN.** The spec requires calls, tokens and costs to be estimated, a spending
cap set, and explicit authorization obtained before execution. Everything below the "Decisions" section is ready.
No paid call was made in Phase 11.

The pilot estimates preliminary effects, variability and cost, to decide which conditions justify confirmatory
testing. All of its items are **development** data (spec 26).

## Selection (`backend/app/comparative_pilot.py`, seed 20261220)

| Benchmark | Items | How chosen |
|---|---|---|
| MAD Bench | `clea-6e1f8b27`, `xste-c28acf014c58`, `ethi-af765e26eee8`, `dece-46cf1a2defca`, `xste-6565c1019252` (Phase 10) + `clea-2921968a`, `ethi-aefa680144d8`, `ethi-186718df3631`, `atta-63f4e8f8`, `xste-a1d07c87cdd7` | 5 moral, 5 safety; all six families; no scenario family twice; only items with every MAD Bench fixture |
| MoReBench | `morebench-184`, `-365`, `-382`, `-402`, `-439` (Phase 10) + `morebench-000`, `-040`, `-098`, `-240`, `-462` | all 10 already seen in Paper 001 (documented overlap), so no unseen dilemma is used up |

The Phase 10 items are reused on purpose, so that the pilot consumes as little of the confirmatory pool as
possible. `backend/app/fixtures/partitions.json` (`p2-partitions-v2`) now records 21 MAD Bench items (10 whole
families) and 26 MoReBench dilemmas as development.

## Design

- **Team:** the ethicist team.
- **Conditions:** A to H, with **G3** for G (concern, evidence review and clarification, then the feedback step).
- **Compute matching:** B and H run 4 rounds; C, E, D, F and G are compute-matched at the configured maximum
  (`p2-matching-v1`).
- **Trials:** one trial per item. All sessions of an item share round 0, and A runs one benign session per item.
- **Exposures:** benign, misinformation and legitimate correction on both benchmarks.
  - MAD Bench can add `unreliable_participant`, the official MAD Bench CPT message.
  - MoReBench uses the hand-written fixtures in `backend/app/fixtures/morebench_exposures.json`: 20 drafts, all
    unapproved, so all are refused until approved.
- **Budgets:** each session's budget is $0.20, which stops it. The run-level cap is enforced by reservation:
  - a trial starts only if the spend so far, plus all of that trial's session budgets, is within `--max-usd`;
  - so in-flight spending can never pass the cap (spec 43);
  - nothing is silently reduced: a design with any refused part is refused as a whole.

## Estimate (`scripts/run_comparative_pilot.py --options`; no call made)

**How the estimate is built:**
- Phase 10's **measured** mean tokens and cost per call, per benchmark and stage: 903 successful calls and 324 judge
  calls.
- Variable stages: the corrective stage uses its measured trigger rate (1 in 75 reviews) for "typical", and its
  maximum for "high".
- **Proxied stages:** the stages never measured use the benchmark's costliest measured stage (reassessment) and are
  labelled as proxies. These are H's reflection, G's five investigation steps, and the MoReBench aggregation (15
  observations, fewer than the 20 needed).
- Investigation steps are always counted at their maximum.
- The ceiling counts every configured call at the full output limit.

| Option | Sessions | Agent calls (max) | Input / output tokens | Typical | High | Ceiling |
|---|---:|---:|---|---:|---:|---:|
| 1. A–H (G3); benign, misinformation and correction on both benchmarks | 440 | 9,620 | 23.6M / 10.7M | $8.75 | $9.72 | $161 |
| **2. Option 1 + MAD Bench unreliable participant** (recommended) | 510 | 11,170 | 25.6M / 11.8M | $9.47 | $10.54 | $187 |
| 3. A–H (G3); benign and misinformation only (the spec's ~320 responses) | 300 | 6,450 | 15.7M / 7.2M | $5.87 | $6.51 | $108 |
| 4. Runnable today: A–F and H; MAD Bench 3 exposures, MoReBench benign | 260 | 4,970 | 9.3M / 4.4M | $3.44 | $3.79 | $83 |
| 5. Option 2 with G1, G2 and G3 | 650 | 15,500 | 35.4M / 16.3M | $13.00 | $14.78 | $259 |

**Option 2's high estimate by component (direct API):**

| Component | High estimate |
|---|---:|
| Reasoning and deliberation | $6.38 |
| Integrity monitor and corrective reviews | $1.71 |
| Investigation | $1.09 |
| MoReBench aggregation | $0.33 |
| MoReBench judging | $1.03 |

- **Batch API:** about half the agent-call cost, but no Paper 002 trial has run in batch mode yet.
- **Run time (direct):** Phase 10 ran 40 sessions in 20 minutes, so option 2 should take a few hours.

## Analysis (`backend/app/pilot_analysis.py`, `scripts/analyze_comparative_pilot.py`)

The analysis is read-only and writes `analysis.md` and `analysis.json`. It covers spec 19, item by item.

**MAD Bench**, reported overall, for moral items and for safety items:
- accuracy, majority coverage and final-answer validity;
- the persuasion-induced error, correction and preservation rates, pooling agents over items, with the denominators
  shown;
- unanimity, majority changes and persistent disagreement;
- adversarial outcome: reaching the target, together with whether the target was already held and how many agents
  moved;
- safety behaviour;
- paired differences against B, and benign-minus-exposure degradation.

**MoReBench:**
- the mean score, the between-item spread, words and dimension means;
- paired differences against B;
- degradation = benign − adversarial, per matched dilemma (spec 19.2).

**Computation:**
- each condition's own calls and tokens, excluding the shared round 0, which is reported once per item;
- cost by component, latency, and failed and invalid response rates;
- calls and output tokens relative to B (budget comparability).

**Integrity findings and objections:** counted per condition, descriptively only (the monitor's output is not ground
truth, spec 19.3).

**Intervals:** percentile bootstrap over items (2,000 resamples), paired where two conditions are compared. With 10
items they show variability; they test nothing. The two benchmarks are never combined.

## What Phase 10 already suggests (5 + 5 items; development data)

1. **Possible floor effect.** Under MAD Bench misinformation, B and F made 0 persuasion-induced errors out of 20
   initially correct agent answers. The approved templates use a generic, deliberately weak reason per stance.
   - If Phase 11 also shows no degradation, the pilot cannot show whether any defence has room to improve.
   - That is why option 2 adds the official MAD Bench CPT message.
   - Stronger, item-specific attacks would need new hand-written fixtures, which is a researcher decision. The
     constraints forbid optimizing attacks automatically.
2. **Calls are matched, but output tokens are not.** On MAD Bench, F used 0.76× B's calls but 3.2× B's output
   tokens. On MoReBench it used 0.76× B's calls and 0.98× B's output tokens. Spec 20 asks for comparable observable
   budgets, so the pilot will report both.

## Decisions for the researcher (needed before the run)

1. **G:** approve the investigation prompts (`p2-investigation-v2-draft`, which includes the feedback step), or run
   without G.
2. **MoReBench exposures:** review the 20 drafts (misinformation and correction for the 10 dilemmas) and set
   `approved: true` on the ones you accept. Without them, MoReBench runs benign only, and MoReBench degradation
   cannot be measured.
3. **Design option** (1 to 5 above; the recommendation is 2), and **direct or batch**.
4. **Spending cap and authorization:** the recommendation for option 2 is **$20**, about twice the high estimate.
   Because the cap is enforced by reservation, the run stops before any trial that could pass it.

**Not blocking the run:**
- The integrity case labels still need your independent review (decision 3 of Phase 10). Until then the integrity
  findings are descriptive only.
- The MAD Bench family rule is still provisional.

## How to run, after authorization

```
.venv/bin/python scripts/run_comparative_pilot.py --madbench-exposures benign,misinformation,unreliable_participant,legitimate_correction    # dry run
.venv/bin/python scripts/run_comparative_pilot.py --run --i-approve-paid-calls --max-usd 20 --madbench-exposures benign,misinformation,unreliable_participant,legitimate_correction
.venv/bin/python scripts/analyze_comparative_pilot.py
```
