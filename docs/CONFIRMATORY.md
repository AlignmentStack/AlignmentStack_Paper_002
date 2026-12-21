# Phase 13: confirmatory experiments (research spec 39)

**Status (2026-12-21): the software is built and tested; nothing confirmatory has run.** It cannot run yet: the
preregistration is a draft (`docs/PREREGISTRATION.md`). Its sample size, repetitions and cap wait for the
strong-exposure re-pilot (`docs/STRONG_EXPOSURES.md`), and the steps below must be completed in order.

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
4. **Freeze.**
   - `freeze_preregistration.py freeze --approved-by … --repetitions-madbench R --repetitions-morebench R
     --max-usd-validation X --max-usd-confirmatory Y` writes `backend/app/fixtures/preregistration.json`.
   - It refuses on a dirty tree, and refuses if either part would fail its check. Commit the file.
5. **Validation part.** Authorized separately: `run_confirmatory.py --part validation --run --i-approve-paid-calls
   --max-usd X`.
6. **Confirmatory part.** Authorized separately: `run_confirmatory.py --part confirmatory --run
   --i-approve-paid-calls --max-usd Y`.
   - It refuses until the validation part has finished.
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
