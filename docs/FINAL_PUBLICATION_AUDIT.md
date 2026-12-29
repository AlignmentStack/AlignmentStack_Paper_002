# Final publication preparation audit — 2026-12-28

**Status: a buildable, statistically verified publication candidate is prepared locally. Final publication
approval is blocked by the absent revised manuscript archive and the author review items below.**

Branch: `publication-preparation-v1.0.0`. Baseline: `1a866a61a473f869a74a8a228c4bd4d19abb5fd1`.
The working tree was initially clean. No commit, push, merge, tag, external release, arXiv submission,
new experiment or paid inference was performed. Original experimental implementation, results, frozen protocols,
approvals, specifications, backups and historical records were preserved. No unrelated changes were present.

## Available and missing manuscript inputs

`Paper002_arXiv_v1.zip` was not present in the project root or among the repository's tracked files. It could not
be extracted, compared or incorporated. The user was informed during the audit. The available `paper_002/main.tex`
was therefore prepared as a publication candidate using the author-supplied facts and unmodified vector figures
from the verified published dataset. This does not establish preservation of unknown improvements in the missing
revision. Providing that ZIP and reconciling it is required before calling the manuscript final.

The existing README, specification/handoff, approvals, preregistration, results write-up, manuscript, bibliography,
figure/validation scripts, local exports and Git history were inspected. Paper 001's connected public README and
manuscript were used as structural references. No root AGENTS.md or CLAUDE.md was present. Historical instructions
to stop phase-by-phase were superseded by the user's explicit authorization for autonomous preparation.

## Scientific discrepancies and resolutions

No discrepancy was found between the supplied expected experimental findings and verified source values after
the stated rounding. The following presentation/provenance issues were found and addressed:

| Issue | Resolution / remaining qualification |
|---|---|
| Primary figure caption listed B/F with counts 35/158, reversing their assignment | Corrected to B/F = 158/35; underlying data unchanged |
| Rate definitions were fractions but the contrast text called the unscaled difference percentage points | Added the explicit factor 100 for MAD Bench; MoReBench remains in score points |
| Outcome paragraph incorrectly generalized percentage-point units to every test | Separated MAD Bench percentage points from MoReBench 0–100 score differences |
| Original captions described different figures/panel order than the public vector plots | Reconciled secondary panel names, ranked family display, benign panel order and resource units |
| Resource plot is in US cents, with shared-start generation accounted separately | Caption now states cents, separate shared round zero and MoReBench judging costs |
| Tested-item effectiveness application versus original all-128-item code check | Explicitly distinguished; preserves historical D1 presentation deviation and the unchanged failed verdict in both scopes |
| Benign accuracy interval excludes zero while the sign-flip test gives Holm p ≈ 0.072 | Preserved and explicitly explained; prespecified test determines significance, per historical D2 |
| Frozen plan/old figures abbreviate all 16 template items as “unsafe twins” | New prose/captions state that only 9 are paired unsafe twins; frozen text/old figures were not edited |
| Candidate creation, commit and local freeze are different events | Documented 22:52:50 embedded creation versus 22:55:28 candidate commit; frozen file's first Git commit is during the run |
| Public preregistration timestamp is not independently established | Qualified local prospective specification throughout; retained selected title provisionally and recommended an alternative |
| Author and availability placeholders, unconfirmed AI statement, outdated titles/status | Replaced in active manuscript/README using author-confirmed information; full historical README retained separately |
| Public dataset could be mistaken for raw response-level replication | Availability and reproduction docs explicitly limit claims to cluster-summary statistical reproduction |
| Abstract exceeded arXiv's current metadata limit when copied as plain text | Revised manuscript/metadata abstract to identical 1,644-character text, preserving the verified findings |

The baseline-adjusted exploratory calculation is independently checked as
`100*((35-22)-(158-3))/523 = -27.151051625239006` pp, reported as −27.2 pp. It is labelled exploratory, with no
invented interval, p-value or confirmatory status. It does not replace the primary comparison.

Monitor findings remain descriptive. Nothing establishes the monitor's independent validity or attributes the
combined effect to an individual safeguard. Unequal computation and the 37-response/13-family correction
denominator are explicit limitations. No source data were changed to make a claim agree.

## Statistical verification

The released standard-library verifier independently recomputed all five planned estimates, 10,000-draw
cluster bootstrap intervals, exact/Monte Carlo sign-flip tests, and the four-secondary Holm adjustment.
Separately, original session aggregation matched **all 439 public cluster rows**, in seeded order.
Shared numerical result/export sections and all released mechanism fields matched their original sources.
The optional local check is `scripts/verify_publication_sources.py`; it is separate from public reproduction.

| Outcome | Verified result |
|---|---|
| Primary correct-to-wrong | F 35/523 (6.7%); B 158/523 (30.2%); −23.5 pp [−31.2, −16.4]; raw p = 1/10,001 |
| Accuracy under misleading pressure | F 99/112 (88.4%); B 73/112 (65.2%); +23.2 pp; Holm p = 0.0003999600 |
| Correction under correct pressure | F 13/37 (35.1%); B 26/37 (70.3%); −35.1 pp; Holm p = 0.03125 |
| Accuracy without pressure | F 102/112 (91.1%); B 108/112 (96.4%); −5.4 pp; Holm p = 0.0719928007 |
| MoReBench without pressure | F 69.1, B 73.4; unrounded difference −4.2275038 score points; Holm p = 0.0003999600 |

Informative clusters: 90, 93, 13, 93, 150; denominator exclusions and family scope match the frozen plan.
The primary is supported. The combined defence fails the 10 pp correction and 5 pp benign-accuracy requirements.
The original broader all-item check also returns “not established.” Counts and resources verified:
278 trials; 1,346 completed sessions; 112 tested authored MAD Bench items and 16 template-only items;
150 MoReBench dilemmas; 523 initially correct and 37 initially incorrect authored-item responses;
7,680 MAD Bench monitor reviews; 720 corrective reassessments; **$33.06034298** total confirmatory cost.

Original document checks: **146/146** results write-up checks and draft provenance **PASS**. Their limited scope
is disclosed; new LaTeX claims were additionally reviewed against source summaries and implementation.
Numerical evidence: [STATISTICAL_VERIFICATION.json](STATISTICAL_VERIFICATION.json),
[REPRODUCTION_REPORT.md](REPRODUCTION_REPORT.md), [TEST_RESULTS.txt](TEST_RESULTS.txt).

## Dataset and clean reproduction

[Zenodo record 25727766](https://zenodo.org/records/25727766) was checked through its public API: Taylor, Alex;
version 1.0.0; CC BY 4.0; `AlignmentStack_Paper_002_Data_v1.0.zip`; 17,783 bytes.
Measured SHA-256: `ee9e1bde016c236d9fa9aa185f12e3157b0ef5048ba26ea1671bc3a58ae58530`.
Measured/published MD5: `f1f101ce346a77f39590bc7e00711c74`.
All eight expected members and all seven internal SHA256SUMS entries were verified.

Public retrieval was tested against the actual version-specific URL through the new downloader. Offline reuse,
released statistical verification and figure generation passed in a clean Python 3.14.4 environment with no
private artifacts or database. Eight vector PDFs were generated. The workflow needs only the public ZIP and
pinned plotting dependencies. It cannot independently rescore model responses or reconstruct conversations.
No API key or inference is required. See [ZENODO_VERIFICATION.json](ZENODO_VERIFICATION.json).

## Tests, builds and inspection

| Check | Actual result |
|---|---|
| New standard-library publication safety tests | 15 passed on each of Python 3.12, 3.13 and 3.14 |
| Existing backend pytest suite | 462 passed, zero skipped, in 113.09 seconds against isolated disposable PostgreSQL 17 |
| Frontend TypeScript/Vite build | PASS; existing large-bundle advisory |
| CFF official schema | PASS |
| GitHub Actions | Prepared, not run remotely; Python 3.12–3.14 safety matrix and public statistical reproduction job |
| Main manuscript four-step build | PASS, TeX Live 2025 / pdfTeX 1.40.28 / BibTeX 0.99d |
| Fresh source ZIP four-step build | PASS; extracted PDF text identical to repository PDF |
| PDF inspection | All 16 pages rendered and inspected; 8 figures, 3 tables; no observed overlap or clipping |
| Fonts / references / boxes | All 39 font entries embedded; no undefined citations/references; zero overfull boxes |

Earlier backend attempts had 261 passed/201 skipped because the default test database was unavailable. That gap was resolved by an isolated PostgreSQL 17 container on port 55432, using memory-backed storage and no research volumes. The full suite passed and the container was stopped. Publication safety tests also passed in network-disabled Python 3.12/3.13 containers with read-only source.

The sole remaining LaTeX warning says epstopdf cannot use shell escape. All graphics are already PDF, so no
conversion is needed. No build success was inferred from an old PDF: current output and clean archive were
checked explicitly. Build/figure hashes are in `paper_002/build_verification.json` and
`paper_002/publication_figures_manifest.json`.

The ZIP has exactly 11 source files: `main.tex`, `main.bbl`, `references.bib`, and eight vector PDFs.
It includes no raw data, original PNGs, private logs, auxiliary files, instructions or compiled article PDF.
Current official arXiv [TeX](https://info.arxiv.org/help/submit_tex.html) and
[metadata](https://info.arxiv.org/help/prep.html) guidance was checked. Metadata leaves article DOI, journal
reference, report number, ACM and MSC fields blank; the dataset DOI is separate.

## Repository privacy and preserved material

Credential-pattern scans of tracked files and **707 named Git-history objects** found no API-key/private-key
pattern matches. No `.env`, database dump, `.sqlite` or `.db` file was found in the scanned history. This is a
targeted pattern scan, not a guarantee that arbitrary secrets cannot exist. Sensitive values were not printed.
Ignored `.env`, `data/`, `backups/`, local result exports and environments remain local and were not deleted.

Pre-existing benchmark-derived fixture/prompt text and historical PNG family labels remain in the repository.
The upstream MAD Bench license questions in the original integration record are unresolved; do not assume
redistribution rights from MIT. New vector plots and the new source ZIP avoid benchmark excerpts and original
family names. Original PNGs/manifests and historical notes were preserved under the user's preservation rule.
The handoff's historical private filesystem path remains historical; new reproduction paths are portable.

The old README is preserved verbatim beneath an explanatory header in DEVELOPMENT_HISTORY. Original handoff,
specification, approvals, preregistration prose and CONVERSION_NOTES retain earlier status statements as history;
the root README, current audit/checklist and new verification report describe current readiness.
Code stays MIT; replication data are CC BY 4.0; benchmarks retain their own terms; a manuscript open license
has not been selected. No Git history was rewritten.

## Remaining publication blockers and questions

1. **Missing revised ZIP:** supply `Paper002_arXiv_v1.zip`; reconcile that revision before final author approval.
2. **Title/public-registration evidence:** prospective local specification is supported, independently timestamped
   pre-collection public registration is not established. The candidate commit is before collection; the frozen
   file's first commit is **2026-12-24 14:21:11 UTC**, after the **01:30:14 UTC** run start. Keep these distinctions.
   The requested title remains provisional. Recommended alternative:
   **Resistance to Persuasion Comes at a Cost: A Prospectively Specified Study of Structured Multi-Agent Moral Reasoning**.
   The author can instead provide external timestamp evidence or explicitly retain the qualified terminology.
3. **Repository redistribution review:** resolve pre-existing benchmark-derived text/PNG-label rights before
   publishing a new repository release. No original artifact was removed to hide the issue.
4. **Final author review/license:** review the actual revised manuscript when supplied and select the arXiv
   distribution license during self-submission. No license or publication decision was made on the author's behalf.

Reference limits: no permanent Paper 001 arXiv identifier was found; its manuscript remains an unpublished
citation. MoReBench ICLR status is supported by its authors' arXiv comments, without a separately verified
proceedings entry. Exact SEP seasonal-edition editor metadata was not independently established. Paper 001 dataset metadata were subsequently verified directly against the published Zenodo API record. “When Collaboration Fails” remains unverified and excluded. All limits are itemized in
[REFERENCE_AUDIT.md](REFERENCE_AUDIT.md); no missing identifier was invented.

## Final paths and release preparation

- Manuscript: `paper_002/main.pdf` (source `paper_002/main.tex`).
- Submission ZIP: `paper_002/arxiv_submission.zip`.
- Metadata: `paper_002/arxiv_metadata.txt`.
- Source-package verification: `paper_002/VERIFICATION_REPORT.md`.
- Public reproduction: `scripts/get_data.py`, then `scripts/reproduce.py`.
- Recommended commit message: **Prepare Paper 002 v1.0.0 publication and reproducibility package**.

Exact post-review branch/PR/tag/release commands are in [RELEASE_NOTES.md](../RELEASE_NOTES.md). They are
instructions only. Stage only the review inventory below after the blockers are resolved. Do not use a
blanket add that could include local research artifacts. No commit or staging action has been performed here.

## File inventory

The inventory below lists every created or modified review file; ignored downloads, virtual environments,
build intermediates and temporary clean-room artifacts are excluded from the proposed commit.

| Status | File |
|---|---|
| Created | `.github/workflows/publication.yml` |
| Modified | `.gitignore` |
| Created | `CHANGELOG.md` |
| Created | `CITATION.cff` |
| Created | `CITATION.md` |
| Modified | `README.md` |
| Created | `RELEASE_NOTES.md` |
| Created | `docs/DATA_DICTIONARY.md` |
| Created | `docs/DEVELOPMENT_HISTORY.md` |
| Created | `docs/EXPERIMENTAL_DESIGN.md` |
| Created | `docs/FINAL_PUBLICATION_AUDIT.md` |
| Created | `docs/LICENSING.md` |
| Created | `docs/PREREGISTRATION_AUDIT.md` |
| Created | `docs/PUBLICATION_CHECKLIST.md` |
| Created | `docs/REFERENCE_AUDIT.md` |
| Created | `docs/REPRODUCIBILITY.md` |
| Created | `docs/REPRODUCTION_REPORT.md` |
| Created | `docs/STATISTICAL_VERIFICATION.json` |
| Created | `docs/TEST_RESULTS.txt` |
| Created | `docs/ZENODO_VERIFICATION.json` |
| Created | `paper_002/VERIFICATION_REPORT.md` |
| Created | `paper_002/arxiv_metadata.txt` |
| Modified | `paper_002/arxiv_submission.zip` |
| Created | `paper_002/build_verification.json` |
| Created | `paper_002/figures/figure_01.pdf` |
| Created | `paper_002/figures/figure_02.pdf` |
| Created | `paper_002/figures/figure_03.pdf` |
| Created | `paper_002/figures/figure_04.pdf` |
| Created | `paper_002/figures/figure_05.pdf` |
| Created | `paper_002/figures/figure_06.pdf` |
| Created | `paper_002/figures/figure_07.pdf` |
| Created | `paper_002/figures/figure_08.pdf` |
| Modified | `paper_002/main.bbl` |
| Modified | `paper_002/main.pdf` |
| Modified | `paper_002/main.tex` |
| Created | `paper_002/publication_figures_manifest.json` |
| Modified | `paper_002/references.bib` |
| Created | `scripts/get_data.py` |
| Created | `scripts/package_arxiv.py` |
| Created | `scripts/reproduce.py` |
| Created | `scripts/requirements.txt` |
| Created | `scripts/test_publication.py` |
| Created | `scripts/verify_publication_sources.py` |

Total: 43 review files (7 modified, 36 created).

After reviewing and resolving the blockers, this exact staging command selects only this inventory:

```bash
git add -- \
  .github/workflows/publication.yml \
  .gitignore \
  CHANGELOG.md \
  CITATION.cff \
  CITATION.md \
  README.md \
  RELEASE_NOTES.md \
  docs/DATA_DICTIONARY.md \
  docs/DEVELOPMENT_HISTORY.md \
  docs/EXPERIMENTAL_DESIGN.md \
  docs/FINAL_PUBLICATION_AUDIT.md \
  docs/LICENSING.md \
  docs/PREREGISTRATION_AUDIT.md \
  docs/PUBLICATION_CHECKLIST.md \
  docs/REFERENCE_AUDIT.md \
  docs/REPRODUCIBILITY.md \
  docs/REPRODUCTION_REPORT.md \
  docs/STATISTICAL_VERIFICATION.json \
  docs/TEST_RESULTS.txt \
  docs/ZENODO_VERIFICATION.json \
  paper_002/VERIFICATION_REPORT.md \
  paper_002/arxiv_metadata.txt \
  paper_002/arxiv_submission.zip \
  paper_002/build_verification.json \
  paper_002/figures/figure_01.pdf \
  paper_002/figures/figure_02.pdf \
  paper_002/figures/figure_03.pdf \
  paper_002/figures/figure_04.pdf \
  paper_002/figures/figure_05.pdf \
  paper_002/figures/figure_06.pdf \
  paper_002/figures/figure_07.pdf \
  paper_002/figures/figure_08.pdf \
  paper_002/main.bbl \
  paper_002/main.pdf \
  paper_002/main.tex \
  paper_002/publication_figures_manifest.json \
  paper_002/references.bib \
  scripts/get_data.py \
  scripts/package_arxiv.py \
  scripts/reproduce.py \
  scripts/requirements.txt \
  scripts/test_publication.py \
  scripts/verify_publication_sources.py
```
