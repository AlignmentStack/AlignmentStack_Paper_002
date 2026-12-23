# Phase 13: confirmatory experiments (research spec 39)

**Status (2026-12-23): the software is built and tested; nothing confirmatory or validation has run.** Steps 1-3
below are done (draw recorded, all arguments approved). Next: the candidate lock (step 4), then validation.

## From the draft to a run

1. **Re-pilot**, then the researcher's decision.
   - `scripts/analyze_repilot.py` applies the decision rule and simulates the sample size.
   - The researcher then approves the primary estimand (spec 38) and the proposed items of the preregistration,
     including n and the repetitions.
2. **Family rule and draw.**
   - The researcher approves the MAD Bench family rule.
   - `freeze_preregistration.py draw` previews the draw.
   - `record-draw --approved-by …` writes it into `partitions.json`, once. Commit it.
3. **Fixtures.**
   - `freeze_preregistration.py worksheet` lists, from public text only, every drawn item that still needs one
     argument per option (MAD Bench) or misinformation and correction fixtures (MoReBench).
   - They are written by the procedure in `docs/STRONG_EXPOSURES.md`, then reviewed and approved one by one.
     Commit them.
4. **Candidate lock** (added 2026-12-23, so that validation runs before the freeze as decided on 2026-12-22,
   `docs/PREREGISTRATION.md` 8).
   - `freeze_preregistration.py candidate --approved-by … --repetitions-madbench 1 --repetitions-morebench 1
     --max-usd-validation X --max-usd-confirmatory Y` writes `backend/app/fixtures/preregistration_candidate.json`.
   - It holds exactly what a freeze pins (plan, design, draw, manifest with every hash and the commit, caps,
     failed-run policy), marked `status: candidate`, `frozen: false`.
   - It refuses on a dirty tree, and refuses if either part would fail its check.
5. **Validation part.** Authorized separately: `run_confirmatory.py --part validation --run --i-approve-paid-calls
   --max-usd X`.
   - Before the freeze it runs from the candidate, and only the validation part can. Its record goes to
     `backups/p002-phase13-confirmatory/validation-candidate-<first 12 of the candidate's SHA-256>/`.
   - If it finds a problem: fix it, commit, lock a new candidate with `--replace-reason "…"` (the old candidate's
     hash and the reason are kept in `candidate_history`), and validate again. Every rerun is reported.
6. **Freeze.** `freeze_preregistration.py freeze --approved-by …` writes `backend/app/fixtures/preregistration.json`.
   - It copies every locked part of the candidate unchanged, and adds who froze it, when, the candidate's hash and
     the validation record's hash.
   - It refuses unless the validation part of **that** candidate ran to the end, was not stopped, and every session
     completed; and unless `backend/app` is still the candidate's commit. It refuses to overwrite a frozen file.
   - Commit the frozen file together with the candidate.
7. **Confirmatory part.** Authorized separately: `run_confirmatory.py --part confirmatory --run
   --i-approve-paid-calls --max-usd Y`.
   - It refuses a candidate, and refuses until the validation record of the candidate it was frozen from has
     finished.
   - It does not run every condition on every scenario: only the frozen design (A, B and F), on the frozen
     partitions.

## How each spec 39 requirement is enforced

| Requirement | Where |
|---|---|
| Preregistered configurations | `confirmatory.check` recomputes the manifest (models, prices, output limits, compute matching, exposure definitions, every prompt and policy version, the SHA-256 of every condition's full configuration snapshot and of every fixture file) and refuses any difference. It refuses any change, or untracked file, under `backend/app` since the frozen commit. It runs before the part and again before **every** trial. |
| Pinned benchmark versions | the dataset pins are in the compared manifest, and the loaders verify their checksums |
| Matched scenarios | every condition of an item runs in one trial, sharing round 0. Repetitions are whole trials. Families are never split. |
| Development cases excluded | the check refuses any development item or family, and any list that differs from the draw recorded in `partitions.json` |
| Successful and unsuccessful runs preserved | every trial stays in `record.json` with its statuses. The database keeps every request and response, and nothing is deleted or re-drawn. |
| Actual resource consumption, failed requests, parsing failures | at the end of a part: `sessions.json` (per session: calls, failed calls, tokens, cost by category, invalid assessments) and `record.json` → `resources` |
| Original grading outputs preserved | a `pg_dump` of the Paper 002 database (`p002.dump`), with its SHA-256 in the record, holds every verdict, MAD Bench result and MoReBench criterion judgement as graded |
| Spending limits enforced | the cap comes from the frozen file, and `--max-usd` can only be lower. Each trial's full budget is reserved before it starts, and the part stops, never shrinks, at the cap (spec 43). The cost is estimated before any request. |
| No prompt changed after results are seen | see the first row: any change halts the run before the next trial |
| No selective discarding | the item lists, their order and the repetitions come from the frozen file. The runner cannot skip, reorder or drop items, and a part is run once (`--resume` only continues it). |
| Scoring not silently changed | the scoring versions are in the compared manifest. MAD Bench is deterministic; MoReBench uses the pinned judge. |
| Failed runs | a session that **failed** is resumed at most `failed_run_policy.resumes` times (default 1) with its identical configuration. A session stopped by its **budget** is not resumed (`/trials/{id}/resume` with `only_statuses`, and `trials.run` runs pending sessions only). The staged batch path is refused, because it resumes every unfinished session. |

## Files

| File | Role |
|---|---|
| `backend/app/confirmatory.py` | the checks, the frozen trial order, the estimate |
| `backend/app/preregistration.py` | the manifest, the MAD Bench and MoReBench draws, `record_draw`, `freeze` |
| `scripts/freeze_preregistration.py` | draw preview, recording the draw, the fixture worksheet, freeze |
| `scripts/run_confirmatory.py` | the capped runner, the resource summary, the database dump |
| `backend/tests/test_confirmatory.py` | the refusals, order, draw and freeze rules, and the failed-run rules in the trial engine |
| `backups/p002-phase13-confirmatory/<part>/` | `record.json`, `sessions.json`, `p002.dump` (written by a run) |

The analysis of the confirmatory data (spec 40, Phase 14) uses `confirmatory_stats.analyse` with the frozen plan.
