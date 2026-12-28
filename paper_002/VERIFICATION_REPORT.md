# Manuscript verification — 2026-12-28

**Technically buildable publication candidate; not submitted. Final reconciliation with the missing revised
`Paper002_arXiv_v1.zip` remains required.** The starting manuscript actually available was the repository's
`main.tex`. The eight publication PDFs come from the unmodified published Zenodo `figures.py`, not from the
unavailable revision. Original PNGs and their original manifest remain unchanged and are outside the ZIP.

## Scientific checks

Title retained exactly as requested, provisionally. Author: Alex Taylor, Independent Researcher, AlignmentStack,
Minnesota, United States; contact: mainalextaylor@gmail.com. Current dataset bibliography author: Taylor, Alex,
verified against Zenodo. DOI: 10.5281/zenodo.25727766; identifies replication data, not the article.
No permanent Paper 001 arXiv identifier was verified or invented.

All five numerical comparisons agree with original source summaries and independent released statistical
recomputation. All 439 public cluster rows agree with aggregates from original sessions. The primary is
supported; the combined defence fails the recorded effectiveness rule. The broader all-item decision check is
distinguished from the tested-item application, preserving the historical D1/D2 presentation deviations.

Equations were checked against the original ratio-of-sums estimands and decision margins. The MAD Bench
proportion-to-percentage-point conversion explicitly includes the factor 100; MoReBench stays in score points.
The exploratory equation `100*((35-22)-(158-3))/523 = -27.151...` pp is separate from the primary, without a new
confirmatory interval/test. No experimental statistical implementation was edited.

The monitor description matches observable inputs, evidence-ID checks, bounded corrective policy and lack
of independent validation. The unequal-compute limitation and uncertainty over 37 initially incorrect
responses in 13 families are retained. No individual safeguard's causal effect is claimed. Funding, competing
interests, author-confirmed AI contributions and public statistical reproduction limits are stated.

## Build and visual checks

Local build used TeX Live 2025/Debian, pdfTeX 1.40.28, BibTeX 0.99d, standard packages and Latin Modern fonts.
Commands: pdflatex main.tex, bibtex main, pdflatex main.tex, pdflatex main.tex, each with noninteractive
error handling and shell escape disabled. The temporary TeX installation exposes BibTeX as `bibtex.original`;
it is the same supported BibTeX engine.

- 16 pages, 8 figures, 3 tables.
- All citations and cross-references resolved; no overfull boxes.
- 39 font entries, all embedded; no font substitution failure.
- Every rendered page visually inspected; no overlapping figures or clipped tables observed.
- No manuscript placeholders, TODOs, provisional figure footers or internal publication instructions.
- Only remaining LaTeX warning: epstopdf says shell escape is disabled. All included graphics are already PDFs.

| Publication figure | Content | Inferential status |
|---|---|---|
| `figure_01.pdf` | Design | No data |
| `figure_02.pdf` | Primary protection estimate | Confirmatory |
| `figure_03.pdf` | Four secondary estimates | Confirmatory; Holm tests in text/table |
| `figure_04.pdf` | Authored-item rates by exposure | Descriptive |
| `figure_05.pdf` | Ranked family differences | Descriptive decomposition of the primary |
| `figure_06.pdf` | Benign performance | Descriptive; only F−B comparisons tested |
| `figure_07.pdf` | Post-round-zero calls and cost | Descriptive; costs in US cents |
| `figure_08.pdf` | Template-only items | Descriptive only |

Captions were reconciled with vector figures: primary count order, secondary panel names, ranked-family
display, benign panel order, and cents/shared-start cost accounting. Public plots contain no original family
identifiers or benchmark text. Figure hashes are in `publication_figures_manifest.json`.

## Source archive and current arXiv guidance

`arxiv_submission.zip` contains exactly `main.tex`, `main.bbl`, `references.bib` and eight `figures/*.pdf` files.
It contains no compiled article PDF, metadata instructions, logs, private data, original PNGs or backups.
A fresh extraction compiled independently through the full BibTeX sequence. Extracted PDF text is identical
to `main.pdf`; all citations/references resolve there too. Hashes are in `build_verification.json`.

Official guidance checked: [TeX submission](https://info.arxiv.org/help/submit_tex.html),
[metadata](https://info.arxiv.org/help/prep.html), and [submission overview](https://info.arxiv.org/help/submit/index.html).
The archive supplies a matching `main.bbl`; standard source and local PDF figures suffice. Metadata uses ASCII,
the supplied author/title and cs.AI suggestion. The abstract is 1,644 characters, below the current 1,920-character
limit; article DOI, journal reference, report number and classification fields remain blank. The dataset DOI is
in its separate data-link field. Current guidance lists TeX Live 2025 as default, matching the local engine family.

No claim is made about arXiv's unexecuted server processing or moderation outcome. The author must choose
the distribution license and complete self-submission after review. No submission was performed.
