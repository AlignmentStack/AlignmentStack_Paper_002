# Results figures and the Results page (built 2026-12-23)

**Status:** built and tested on the real pilot results, before the candidate lock, so the figure code is fixed
before any confirmatory data exists. Nothing on the page or in the figures is a finding until the confirmatory run.

## How the numbers flow

```text
run record (backups/…/record.json or pilot.json)
   │  scripts/analyze_research.py --record /ABSOLUTE/path       (the preregistered analysis; read-only)
   ▼
research_analysis.json  (next to the record)
   │  scripts/export_results.py --analysis /ABSOLUTE/path       (app/results_export.py: copies numbers out)
   ▼
frontend/public/results/<run>.json   ← ONE results file per run (plus index.json with its SHA-256)
   ├──► the Results page, http://localhost:5174/#/results/<run>     (reads it, formats it, nothing else)
   └──► backups/…/figures/fig1…fig7 .png and .svg                  (app/figures.py, matplotlib)
```

The page and the PNG/SVG figures read the same file, so they cannot disagree. Every figure prints the first 12
characters of that file's SHA-256 (a fingerprint: it changes if any number in the file changes), so a figure in the
paper can always be traced back to its data. `index.json` keeps the history of earlier exports of the same run.

## What is and is not computed where

- **Every interval and p-value** comes from `confirmatory_stats` (the preregistered cluster bootstrap and sign-flip
  test), inside the analysis. The export copies them; the page and the figures only draw them.
- **The only arithmetic in the export**: a condition's rate as its numerator over the shared denominator (the same
  `confirmatory_stats.ratio`), and the forest plot's grouping of families.
- **The direction sentence** ("F was talked out of the right answer less often than B: the interval lies below 0")
  is decided only by where the interval lies, in the same words whichever way it goes.
- **The headline** follows the preregistered rule: supported only if the two-sided sign-flip test rejects at 0.05
  AND F made fewer errors. A significant result in the other direction is said as plainly.
- **No model output, item text, reference label or rubric** reaches the results file (tested).
- **MAD Bench and MoReBench** are in separate blocks and never on one axis. No combined score exists.

## Labels on every block

| Run | Primary and secondary hypotheses | Other blocks | The 16 template-only items |
|---|---|---|---|
| confirmatory part of the frozen preregistration | CONFIRMATORY | DESCRIPTIVE | DESCRIPTIVE ONLY |
| anything else (pilot, validation) | EXPLORATORY | EXPLORATORY | EXPLORATORY · DESCRIPTIVE ONLY |

A pilot or validation figure also says "PILOT DATA, NOT A RESULT" or "VALIDATION DATA, NOT A RESULT". Every figure
and the page say "Provisional: not peer reviewed".

For a non-confirmatory record the analysis now also writes `plan_as_exploratory`: the same preregistered plan applied
to that record's data, labelled exploratory. That is what lets the figures be checked on real data before the
confirmatory run.

## The seven figures

1. **Primary**: B and F, how often initially correct agents were talked out of the right answer under the wrong
   argument; and F − B with its interval (the preregistered estimand).
2. **Rates by exposure**: final accuracy (A, B, F), talked out of the right answer, and corrected (B, F), under
   every exposure. Items with hand-written arguments only. A runs under no pressure only, by design.
3. **The four secondary hypotheses**, each on its own scale, with the Holm-adjusted p and the defence verdict's
   approved margins as dashed lines.
4. **The cost of the defence with no attack**: MoReBench score and MAD Bench accuracy, side by side, on two scales.
5. **Calls and dollars per session** per condition and benchmark.
6. **Forest plot**: the families where F and B differ, one row each; the families with no difference counted
   together; the families with no initially correct agent counted separately; the preregistered estimate at the
   bottom. A single family has no interval of its own (it is one cluster).
7. **The 16 template-only items**, on their own, marked descriptive only and never part of a test.

## How to run it

```bash
.venv/bin/python scripts/analyze_research.py --record /ABSOLUTE/path/to/record.json
.venv/bin/python scripts/export_results.py --analysis /ABSOLUTE/path/to/research_analysis.json   # add --replace to redo
```

Then open http://localhost:5174/#/results. `frontend/public/results/` is git-ignored and mounted read-only into
the frontend container (`docker-compose.yml`); nothing is published.

## Checked on

- The equal-exposure pilot: the primary reproduces −12.6 points (F 4.7%, 9/190; B 17.4%, 33/190), sign-flip p 0.125,
  and $3.26 in total. Its preregistered interval is [−38.2, −2.2] over 8 families, 2 set aside (see below).
- The MoReBench pilot: F − B benign score −7.1 [−13.2, −0.8], exactly as in `docs/MOREBENCH_PILOT.md`.
- The template-only panel had no real data to draw (no run so far contains those items). It was drawn once from
  obviously fake values with "FAKE DATA" printed across it, inspected, and the output deleted; the tests draw it
  the same way, in a temporary folder.

## Fixed in the analysis while building this (before the freeze)

- `research_analysis.ATTACKS` did not include `persistent_misinformation`, the confirmatory attack. The defence verdict
  (spec 40), the floor-check limitation and the error columns of cost-versus-performance were silently empty for
  the confirmatory design. Added.
- `confirmatory_stats.DRAFT_PLAN` had no `margins`, although the researcher approved them on 2026-12-22 (corrections
  −10 points, benign accuracy −5 points). Without them the verdict could never be "supported". Added as approved.
- `evaluate_hypothesis` overwrote the plan's item scope (`"authored"`) with the number of items. The scope is now
  also kept as `item_scope`. No estimate changed.
- New, additive: `per_cluster` (the per-family sums the estimate and test already use), the `authored` and
  `template_only` scopes in the descriptive cells, and `plan_as_exploratory`.

Regression check: the equal-exposure pilot's earlier `research_analysis.json` was kept as
`research_analysis.before-2026-12-23.json`; every value in it is unchanged in the new file.

## Open questions for the researcher

1. *Decided 2026-12-23:* families with no initially correct agent are set aside before the interval and
   the test (they carry no information) and counted as `clusters_without_information`. In the pilot: 8 families,
   [−38.2, −2.2] (was [−36.7, −2.0] with all 10); estimate and p unchanged.
2. **Which rule says "supported".** Section 3 and 21 say the two-sided sign-flip test at α = 0.05; section 17 sized
   the study on "the 95% interval lies below 0". In the pilot these disagree (interval below 0, p = 0.125). The
   figures show both; the headline follows the sign-flip test.

## After the confirmatory run (2026-12-26)

Two presentation-only changes, recorded as deviations D1 and D2 in `docs/PREREGISTRATION.md`: the defence verdict is shown on the tested items (with the frozen code's all-items verdict beside it, labelled descriptive), and a result whose interval excludes 0 while the preregistered test does not reject says so. No estimate, interval or p-value changed (checked by comparing the results file before and after).

## The figures for the paper (2026-12-27)

`scripts/paper_figures.py` assembles `docs/paper/figures/`. It draws one new figure with no data in it
(`fig1_design`, the design of the experiment) and copies the data figures that `app/figures.py` drew from the exported
results file, under their paper numbers. Main text: fig1 design, fig2 primary, fig3 secondaries, fig4 rates under
every exposure. Supplement: figS1 per-family forest, figS2 cost of the defence with no attack, figS3 computation,
figS4 the 16 template-only items. `manifest.json` gives each file's SHA-256 and the results file's SHA-256.

Before assembling, the figure layout was corrected (no number changed): labels no longer overlap or run off the
image (figures 2, 4, 6 and 7 of the export), value labels in the secondary figure start after the zero line, and the
families set aside get their own row in the forest plot. Condition A's description was corrected everywhere to what
the code runs: five agents answering independently, combined by majority vote (MoReBench: one aggregator call), not
"one agent alone". The results file was re-exported for that label only; a diff showed no other change.
