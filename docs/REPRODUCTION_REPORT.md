# Reproduction report — 2026-12-28

## Public workflow

**PASS on Linux, Python 3.14.4, in a fresh virtual environment and separate temporary working directory.**
Only `get_data.py`, `reproduce.py`, `requirements.txt` and the downloaded public ZIP were copied into the
working directory. The workflow had no original backups, database, benchmark content, model responses or API keys.
NumPy 2.5.5 and Matplotlib 3.11.2 were installed from the pinned requirements. The 15 standard-library safety tests also passed under locally available Python 3.12 and 3.13 containers with network disabled and read-only source. Figure reproduction was tested with Python 3.14.4; the CI safety matrix covers 3.12–3.14.

Both actual HTTPS retrieval through the new downloader and offline reuse of a separately downloaded ZIP passed.
SHA-256 and Zenodo MD5 match the supplied values. The eight internal filenames match the documented release,
and all seven entries in SHA256SUMS verified. The published record lists Taylor, Alex, version 1.0.0 and CC BY 4.0.
See [ZENODO_VERIFICATION.json](ZENODO_VERIFICATION.json).

Clean invocation, after copying the three scripts and public archive:

```bash
python scripts/get_data.py --data-dir data --archive AlignmentStack_Paper_002_Data_v1.0.zip
python scripts/reproduce.py --data-dir data --archive AlignmentStack_Paper_002_Data_v1.0.zip --output outputs
```

The released verifier passed with assertions enabled. It recomputed all five planned estimates, intervals,
sign-flip tests and the four-test Holm family, and checked released rate arithmetic. The released figure
generator produced eight nonempty vector PDFs. Those PDFs were used as the manuscript's publication figures.
Logs and `reproduction.json` were produced in the clean output directory. Generated files are intentionally
not committed as a second copy of the dataset. The verifier's actual output is retained in [TEST_RESULTS.txt](TEST_RESULTS.txt).

| Test | Informative clusters | Shared denominator | Estimate F − B | Raw p | Holm p |
|---|---:|---:|---:|---:|---:|
| Correct-to-wrong, misleading note | 90 | 523 responses | −23.5181644 pp | 0.0000999900 | — |
| Group accuracy, misleading note | 93 | 112 items | +23.2142857 pp | 0.0000999900 | 0.0003999600 |
| Correction, correct note | 13 | 37 responses | −35.1351351 pp | 0.015625 | 0.03125 |
| Group accuracy, no note | 93 | 112 items | −5.3571429 pp | 0.0719928007 | 0.0719928007 |
| MoReBench, no note | 150 | 150 dilemmas | −4.2275038 score points | 0.0000999900 | 0.0003999600 |

The primary interval is [−31.1740891, −16.3873371] pp. All expected values supplied for publication agree
after stated rounding. The exploratory baseline adjustment is −27.1510516 pp, reported as −27.2 pp. No interval
or significance test was added for that exploratory arithmetic. The combined effectiveness rule fails.

## Comparison with original local records

This separate author audit required private original exports and is not a public reproduction claim.
`scripts/verify_publication_sources.py` reconstructed paired cluster aggregates from original `sessions.json`
using the preserved original aggregation functions. Every one of the 439 released rows matched, in seeded order.
All shared hypothesis, rates, score, computation, quality and configuration summary sections matched the local
results export exactly. Every released mechanism field matched the original analysis; the release omits a
narrative `mechanism` field. Monitor counts match: 7,680 MAD Bench reviews and 720 requested/completed corrective
reassessments. The source run has 278 trials, 1,346 completed sessions and cost $33.06034298.

Original write-up check: **146/146 passed**. Original draft provenance check: **PASS**. These are historical
document checks and do not by themselves verify all new LaTeX prose. New manuscript claims were reviewed against
those records, public aggregates and implementation; see [STATISTICAL_VERIFICATION.json](STATISTICAL_VERIFICATION.json).

## Software checks

- New offline retrieval/extraction/reproduction safety suite: **15 passed on each of Python 3.12, 3.13 and 3.14**.
- Existing backend suite: **462 passed, zero skipped, in 113.09 seconds** against a disposable PostgreSQL 17 test container on a separate port (55432), with memory-backed storage and no research volumes. Earlier attempts had 261 passed/201 skipped; the full isolated run resolved that coverage gap. The container was stopped afterward. No research database was opened.
- Frontend `npm run build`: **PASS**, with its existing large-chunk advisory.
- CITATION.cff: **PASS** against the official CFF JSON schema.
- New workflow: prepared with immutable action SHAs, `contents: read`, standard-library tests and a separate public-data reproduction job. It has not run on GitHub because nothing was pushed.

## Manuscript and archive

The standard pdflatex/BibTeX/pdflatex/pdflatex sequence passed in a temporary TeX Live 2025 environment.
System-wide installation was unavailable; downloaded TeX packages were extracted into `/tmp` without changing
the system. The generated paper has 16 pages, eight figures, three tables, resolved citations/references,
embedded fonts and no overfull boxes. Every page was rendered and visually inspected.

The allowlisted 11-file arXiv source ZIP was extracted into a new directory and compiled independently using
the same four-step sequence. Its PDF has identical extracted text to the repository PDF. This tests source
self-containment apart from standard TeX packages/fonts. See [the manuscript verification report](../paper_002/VERIFICATION_REPORT.md).

## Limits

Public data reproduce statistics from summaries, not underlying response scoring. Descriptive plots render
stored estimates/intervals; the public archive does not recompute every descriptive interval from item data.
No new experiments, inference, independent monitor validation or benchmark redistribution occurred.
The requested revised `Paper002_arXiv_v1.zip` was absent, so comparison/incorporation of that specific revision
remains blocked. The prepared manuscript is a reviewed publication candidate based on the existing source
and released vector figures, not a claim that the missing ZIP was incorporated.
