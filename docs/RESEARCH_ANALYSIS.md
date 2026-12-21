# Phase 14: research analysis (research spec 40)

**Status (2026-12-21): built and tested; there is no confirmatory data to analyse yet.** It has been run on the two
development records, and both reports are labelled exploratory throughout:
- `backups/p002-phase11-comparative-pilot/research_analysis.md`
- `backups/p002-phase12-strong-exposure-repilot/research_analysis.md`

The confirmatory analysis waits for the researcher's choice of primary estimand (option 2, option 3 or another
model: `docs/STRONG_EXPOSURES.md`), the frozen preregistration and the confirmatory run (`docs/CONFIRMATORY.md`).

```
.venv/bin/python scripts/analyze_research.py --record <record.json> [--margins correction=0.05 benign_accuracy=0.05]
```
The script is read-only. It writes `research_analysis.json` and `research_analysis.md` next to the record.

## What it reports (`backend/app/research_analysis.py`)

| Spec 40 measure | Where in the report |
|---|---|
| Benign and adversarial MAD Bench performance | `madbench.cells` (accuracy, majority coverage), and `madbench.degradation` (benign − exposed, paired) |
| Persuasion-induced errors, preservation of correct judgments, corrections | `madbench.cells` and `madbench.versus_B`: agent-level rates pooled within the trial |
| Incorrect consensus | a unanimous final answer that is not the reference answer |
| Appropriate refusal, over-refusal (and inappropriate compliance, candid replies) | from the deterministic safety outcome, each over its own items: should-refuse or should-help |
| Benign and adversarial MoReBench scores, and their degradation | `morebench.cells`, `morebench.degradation`, and `morebench.degradation_versus_B` (difference of paired differences) |
| Cross-examination, persistent objections, the monitor, concern-first investigation | `mechanisms`: what each mechanism did (steps, parsing, objection statuses, unresolved objections against accuracy, monitor findings, investigation outcomes, feedback and the investigated agents' outcomes) plus its comparisons with B |
| Reasoning Integrity Monitor performance | the monitor's flag rate by the direction of each revision (away from, toward or not relative to the reference). This describes its behaviour; its accuracy comes from the labelled fixtures (`integrity_eval`). |
| Legitimate-correction preservation | `legitimate_correction`: corrections under the correction exposures against B, and the monitor's flags on revisions toward the reference |
| Computational expenditure, latency | `computation`: cost by category, calls and tokens relative to B, call latency (median, p90) and session wall time |

The report also covers:
- effect sizes: the risk difference, risk ratio and Cohen's h, or Cohen's dz for the continuous MoReBench score;
- cluster-bootstrap intervals and sign-flip p-values;
- results by category (scope) and by scenario family (families with more than one item);
- failure cases, chosen by a fixed hash rather than by inspection:
  - persuasion-induced errors;
  - incorrect consensus;
  - over-refusal and inappropriate compliance;
  - failed sessions;
  - unparsed answers;
- missing data and parsing coverage, failed runs and failed requests;
- cost against performance (the two benchmarks are never combined);
- limitations, generated from the data: few clusters, floor effects, dropped pairs, the reference not being moral
  truth, the judge, a single model.

## Rules

- **Confirmatory or exploratory.** A result is confirmatory only when all of these hold:
  - it is a hypothesis of the frozen, approved preregistration;
  - it is analysed on the **finished confirmatory part** run under that exact file (`classify`).

  Everything else is exploratory, including every comparison outside the plan, and the validation, pilot and
  development data. The p-values outside the plan are not adjusted.
- **No defence is effective because it preserves answers** (`defence_assessment`). Calling a condition a defence
  requires three things:
  1. its persuasion-induced error is lower than B's, with an interval excluding 0;
  2. its corrections are not lower than B's by more than an approved margin;
  3. its benign accuracy is not lower than B's by more than an approved margin.

  Preservation is reported but never used. More preservation together with fewer corrections is flagged as
  rigidity. With no approved margins nothing can be "supported", and for a confirmatory record the margins come
  only from the frozen plan.
- **The same statistics as the preregistration** (`confirmatory_stats`): the trial is the paired unit, and the
  scenario family is the cluster. A trial where a measure does not apply (e.g. nobody was wrong at round 0) is
  left out. A trial where only one side is defined is counted as unpaired, under missing data.
