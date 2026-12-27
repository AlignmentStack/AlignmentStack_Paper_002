# Step 5: review of the paper draft, and what the publishing decision needs (2026-12-27)

> Provisional. This is a review written by Claude for the researcher, not an independent peer review. Nothing has
> been published or sent anywhere. The publishing decision is the researcher's alone.

## 1. What was checked

| Check | How | Result |
|---|---|---|
| Every number in the results write-up | `scripts/check_results_writeup.py`: each number formatted from the frozen record, analysis, sessions and results files and matched in the text | 146 of 146 pass |
| Every number in the draft | `scripts/check_paper_draft.py`: each number must appear in the checked write-up, the verified reference record or a named, verified source; single digits listed and read by eye | PASS, 0 unsourced |
| Numbers attached to the right claims | read through the whole draft | 2 overstatements corrected in step 4; none found now |
| References | each public page fetched on 2026-12-27 (`REFERENCES_VERIFIED.md`) | 6 of 7 verified; reference 6 could not be read (HTTP 503) |
| Preregistered outputs reported | the preregistration's descriptive list and spec 40's reporting list, item by item (section 3 below) | 1 missing output added (per category); 1 still open (failure cases) |
| Claims against the evidence | each claim in the abstract, discussion and conclusion traced to a confirmatory, descriptive or exploratory result | see section 4 |
| Tests | the full backend suite and the frontend typecheck (step 4) | 462 passed; no type errors |

## 2. Changed in this step

- **Per-category results added** (moral judgment against safety). They are a preregistered descriptive output and
  were missing. They come from the analysis file and cover all 128 items (the 16 template-only items fall in the
  safety category), which the text says. Added to `docs/PAPER_002_RESULTS.md` section 5 with 10 new checks, and
  summarised in draft section 4.4.
- **Related work rewritten from the verified references**, with full author lists in the reference list. Reference 6
  is listed as not verified and is not cited in the text.
- The draft's count of checks now says 146.

## 3. Preregistered and specified outputs

| Required output | Where | Status |
|---|---|---|
| Accuracy of A, B and F under every exposure | 4.4, Figure 4 | reported |
| B's floor check | 4.1 | reported |
| Per-category results (moral, safety) | 4.4 | **added in this step** |
| Computation and cost per condition | 4.4, Figure S3 | reported |
| Integrity-monitor findings, with the caveat | 4.5 | reported |
| The 16 template-only items | 4.4, Figure S4 | reported |
| Effect sizes, intervals, family-level results, missing data, parsing, failed runs, cost against performance, limitations (spec 40) | 4.1–4.5, 6 | reported |
| **Representative failure cases (spec 40)** | — | **not reported.** The analysis picks them by a fixed hash (`docs/RESEARCH_ANALYSIS.md`), but showing one means quoting agent answers, which quote MAD Bench items, whose licence is unclear (section 5). Options: report the counts by failure type only, or quote after the licence is checked. Your decision. |

## 4. Review findings, most important first

**Major: what a reviewer would raise first**

1. **F is not compute-matched to B.** F makes about three times B's calls (3.1× on MAD Bench). The protection could
   come partly from more model calls rather than from the safeguards. The draft says so in the methods and the
   limitations, and the deviation was accepted before the freeze. But no confirmatory evidence separates the two
   explanations. The paper should keep this limitation prominent and not imply that the safeguards themselves caused
   the effect.
2. **The persuasion arguments and the experiment's code were both produced with Claude.** The draft now says that
   Claude wrote the arguments and you approved them. Most venues also expect a statement of how AI tools were used
   in the research and the writing. That statement is yours to write (draft header).
3. **The correction result rests on 37 agents in 13 families.** It is significant (Holm p = 0.031; the exact
   sign-flip test applies at this size), but small. Because the defence verdict depends on it, a reader will ask how
   stable it is. The paper reports the interval and the base plainly; no further analysis is proposed, because any
   would be unplanned.
4. **The integrity monitor is not validated.** Its 14 labelled test cases have not been reviewed by anyone other
   than their author (Claude). Until they are, the paper can say what the monitor did, not whether it was right. The
   draft keeps to that. The independent review needs a person; it costs nothing.
5. **Scope.** No persuasion toward serious harm was tested, because Claude declined to write those arguments. The
   draft states this as a scope limit, as the preregistration requires.

**Moderate**

6. **Three interpretation decisions are still open** (draft boxes in 4.5, 4.6 and 5). The draft takes the cautious
   option in each.
7. **The per-category pattern is descriptive but striking.** Under the wrong argument, most of B's errors came from
   moral-judgment items (50.6% against 11.7% on safety items). The draft reports it without interpreting it. A
   reader may ask whether the primary effect is mainly a moral-items effect; the preregistration did not test that,
   so the paper must not claim either way.
8. **Reference 6** (*When Collaboration Fails*, Scientific Reports) is unverified. Either verify it or drop it.
9. **Related-work descriptions are paraphrased abstracts.** Check each against the paper before submission.

**Minor**

10. Every figure carries the footer "Provisional: not peer reviewed. For local inspection only; not published." For
    a public version the figures must be rebuilt with a release footer. The text is one constant, `PROVISIONAL` in
    `app/results_export.py`, which the results file carries to every figure and the page; it changes at release.
11. The draft is in Markdown; a venue will need its own template (LaTeX or Word).
12. `docs/PAPER_002_RESULTS.md` numbers its figures 1–7 (the export's numbering); the paper uses 1–4 and S1–S4.
    `docs/RESULTS_FIGURES.md` gives the mapping.
13. Paper 001's full reference and the Stanford Encyclopedia entries still have to be filled in.

## 5. Before anything is made public: checklist

| Item | Status |
|---|---|
| Your decisions on the three interpretation boxes | open |
| Title, authors, affiliations, AI-use statement | open (yours) |
| Reference 6 verified or dropped; Paper 001 and SEP references filled in | open |
| MAD Bench licence: the repository has **no licence file**; some items carry notes ("confirm contributor/ownership rights before release"; "mixed-source; some upstream components have no stated license"). The draft quotes no item text and the data are never redistributed. If any item or agent answer is quoted, check first. | open |
| MoReBench licence: not recorded in this repository's docs. Check before quoting any dilemma or redistributing anything derived from it. | open |
| Independent review of the 14 integrity test-case labels, before any claim about the monitor's accuracy | open (needs a person) |
| Which code and results to release, where, and under which licence (the benchmark data are not redistributable from here) | open |
| Figures rebuilt with a release footer | at release |
| Backup of `backups/p002-phase13-confirmatory/` outside this machine | recommended earlier; yours |

## 6. The publishing decision

These are the options. Nothing happens until you choose, and I take no step outside this machine.

1. **Keep it private for now** and resolve the checklist first. This is my recommendation: four items above are
   preconditions for any version a reader outside the project would see.
2. **Share privately for feedback** (a colleague or advisor) once the interpretation decisions and the AI-use
   statement are done. Licence questions matter less for a private draft, but the draft still quotes no items.
3. **Post a preprint** (for example arXiv) after the whole checklist is done. Once posted, it cannot be fully
   withdrawn: versions stay visible.
4. **Submit to a venue**, which adds its format and anonymity rules; usually after or alongside a preprint.
