# Paper 002 foundation: what was taken from Paper 001, and how it was checked (Phase 1)

## Source

| Item | Value |
|---|---|
| Paper 001 repository | github.com/AlignmentStack/AlignmentStack_Paper_001 |
| Source commit | `84e8ec4cc28a3e6d768dea86ada9589f2541b65a` ("Preregistration: final, before the 500-dilemma main run", 2026-12-14) |
| Recorded in code | `research_config.PAPER_001_SOURCE_COMMIT`, copied into every config snapshot (`paper_001_source_commit`), so every Paper 002 run and evaluation records it |
| File manifest | `docs/paper_001/SOURCE_MANIFEST.txt`: all 72 files of that commit with their git blob hashes |

Paper 002's first commit (`786c766`, "INIT") was a copy of that commit **without its history**, and 8 of
its 72 files were missing: `frontend/.dockerignore`, `frontend/package.json`,
`frontend/package-lock.json`, `frontend/tsconfig.json`, `frontend/vite.config.ts`,
`scripts/create_test_db.sql`, `scripts/download_morebench.py`, `scripts/mock_data.py`. On 2026-12-17
they were restored with `git show 84e8ec4:<path>` from the Paper 001 repository. After that, all 72
files were byte-identical to Paper 001 (checked with `git hash-object` against `git ls-tree`).
The Paper 001 repository, its database and its results were only read, never changed.

To check any file yourself:

```bash
git hash-object backend/app/benchmarks/morebench/official_scoring.py
grep official_scoring docs/paper_001/SOURCE_MANIFEST.txt      # same hash = unchanged from Paper 001
```

## What Paper 002 changed in Phase 1 (and nothing else)

| File | Change | Why |
|---|---|---|
| `docker-compose.yml` | Compose project `alignmentstack_paper_002`; host ports 5433 (PostgreSQL), 8001 (backend), 5174 (frontend); database `alignmentstack_p002` | Paper 002 has its own PostgreSQL server, volume and database, and can run beside Paper 001 (5432 / 8000 / 5173) |
| `scripts/create_test_db.sql` | Creates `alignmentstack_p002_test` instead of `alignmentstack_test` | Separate test database |
| `.env.example` (and the local `.env`) | Database URLs point at port 5433, `alignmentstack_p002` and `alignmentstack_p002_test` | The copied `.env` pointed at Paper 001's live database |
| `backend/app/config.py` | Default URL changed; new `check_paper_002_database()` | **Guard:** refuses any database not named `alignmentstack_p002` or `alignmentstack_p002_test` |
| `backend/app/database.py`, `backend/migrations/env.py` | Call the guard before connecting / migrating | The backend, Alembic and `scripts/mock_data.py` cannot touch Paper 001's databases |
| `backend/tests/conftest.py` | Default test URL changed; refuses any test database other than `alignmentstack_p002_test` | The tests empty their database, so they must never run on results |
| `backend/app/main.py` | CORS origin `localhost:5174` | New frontend port |
| `frontend/vite.config.ts` | Local defaults: serve on 5174, backend on 8001 | Same (Docker is unaffected: it passes its own port and API_TARGET) |
| `backend/app/research_config.py` | Docstring; `PAPER_001_SOURCE_COMMIT`; `paper_001_source_commit` added to every config snapshot | Provenance. **No research setting, prompt, model, price or condition changed.** |
| `docs/PREREGISTRATION.md` → `docs/paper_001/PREREGISTRATION.md` | Moved, content unchanged | It is Paper 001's preregistration, not Paper 002's |
| New: `scripts/reproduce_p001_scoring.py`, `backend/tests/test_paper002_setup.py`, this file, `docs/MAD_BENCH_FINDINGS.md`, `docs/paper_001/SOURCE_MANIFEST.txt`; README rewritten | Phase 1 success criterion, provenance and guard tests, documentation |

**Locked files.** `backend/tests/test_paper002_setup.py` fails if any of these differ from Paper 001:
`official_scoring.py`, MoReBench `judge.py` and `loader.py`, `judge_llm.py`, and the six inherited
Alembic migrations. A later phase may change one only with a documented, approved reason (update this
file and the test in the same commit). Migrations are never edited; new ones are added.

## Phase 1 success criterion: Paper 001 scores reproduce from saved data

`scripts/reproduce_p001_scoring.py` reads a Paper 001 experiment export (the evaluations and criteria
CSVs from the results page). For every completed evaluation it re-scores the **saved raw judge replies**
with Paper 002's scoring path (`judge.score_task` → the verbatim official MoReBench functions). No
model and no database are used. Results on 2026-12-17:

| Paper 001 data | Evaluations | Total score identical | Per-dimension identical (1 decimal, as exported) |
|---|---:|---:|---:|
| Pilot, experiment 5 (`backups/pilot-2026-12-12/`) | 110 | 110 (max difference 0.0) | 110 |
| Main run, experiment 1 (exported read-only from Paper 001's API; not stored in this repository) | 5,500 | 5,500 (max difference 0.0) | 5,500 |

Run it yourself:

```bash
.venv/bin/python scripts/reproduce_p001_scoring.py backups/pilot-2026-12-12 experiment-5
```

What this shows: Paper 002 computes **exactly** the scores Paper 001 recorded, from the same
judgements. What it does not show: that a new live evaluation would give the same score. Agent
outputs (gpt-6-luna, no temperature control) and judge verdicts (temperature 1, several OpenRouter hosts)
are stochastic. The Paper 001 pilot measured about 90% per-criterion agreement when the same answer was judged twice.

## Component inventory (verified in the code, 2026-12-17)

Categories: **1** reuse unchanged · **2** reuse with minor changes · **3** extend for Paper 002 ·
**4** replace (needs a demonstrated research reason) · **5** new.

| Component | Where | Cat. | Notes |
|---|---|---|---|
| Official MoReBench scoring | `benchmarks/morebench/official_scoring.py` | 1 | Verbatim upstream (MIT); locked |
| MoReBench loader, rubric isolation | `benchmarks/morebench/loader.py` | 1 | Pinned CSV + SHA-256; locked |
| MoReBench judge prompt and scoring adapter | `benchmarks/morebench/judge.py`, `research_config.build_judge_prompt` | 1 | Official prompt; locked |
| Judge client (gpt-oss-120b via OpenRouter) | `judge_llm.py` | 1 | Real time (no batch API there); locked |
| Agent client (gpt-6-luna, Responses + Batch API) | `llm.py` | 1 | Request building, batches, parsing, cost |
| General agent, five ethicists, pluralistic agent | `agents/`, `research_config.py` | 1 for MoReBench | The ethicist and aggregator prompts refer to the MoReBench "around 500 words" instruction, so MAD Bench needs a documented variant (researcher approval) |
| Ethicist sources | `research_config.ETHICISTS` | 1 | Three cite the Stanford Encyclopedia of Philosophy (Consequentialism, Deontological Ethics, Virtue Ethics). **Care ethics cites the Internet Encyclopedia of Philosophy** (Sander-Staudt), and **long-term consequentialism cites Greaves & MacAskill, GPI Working Paper 5-2021**. |
| Retries, stop, budget, resume | `runner.py`, `run_runner.py` | 1 | |
| Config snapshot, refuse-resume-on-change | `research_config.config_snapshot`, runners | 2 | Snapshot now also records the Paper 001 source commit |
| Infrastructure | `docker-compose.yml`, `config.py`, `.env*`, `conftest.py` | 2 | See the change table above |
| Team pipeline (assessment → deliberation → aggregation, one batch per step) | `agents/swarm.py`, `run_runner.py`, `research_config.PIPELINES` | 3 | Generalise to configurable stages (reflection, structured cross-examination, reassessment, monitor, corrective review) |
| Answer ownership | `agent_outputs` (one row belongs to one evaluation) | 3 (4 if needed) | Paper 001 regenerates every answer per condition. Paper 002 needs initial assessments **shared** across paired conditions, which calls for a new shared-assessment table (Phase 3) |
| Experiments | `experiments.py` | 3 | Add exposure conditions (benign / adversarial / legitimate correction) and pairing |
| Analysis | `analysis.py` | 3 | Has paired differences and projections; **no bootstrap code was found**, although the Paper 001 preregistration specifies bootstrap confidence intervals |
| API | `main.py`, `api_experiments.py` | 3 | `_require_morebench` allows only MoReBench: a benchmark registry is needed |
| Database | 7 tables, 6 migrations | 1 + 3 | Extended with new migrations only |
| Frontend | `frontend/src/pages/` (Experiments, Experiment, Legacy) | 3 | |
| MAD Bench loader, item view, parser, scorer | — | 5 | See `docs/MAD_BENCH_FINDINGS.md` |
| Adversarial fixtures, objection registry, integrity monitor, investigation, compute-matching accounting | — | 5 | Later phases |

No component needed replacing in Phase 1.

## Environment notes

- Python 3.14.4 in both `.venv`s. Every pinned package in `backend/requirements.txt` has the same
  version as in Paper 001's environment. Five unpinned transitive packages resolved to newer patch or
  minor versions (idna, jiter, opentelemetry-api, PyYAML, uvloop). This was already true of Paper 001,
  whose requirements also pin only direct dependencies.
- The frontend was installed with `npm ci` from Paper 001's lockfile.
