# Development history

The following is the README preserved verbatim from commit `1a866a6` before publication preparation.
It records historical implementation states, draft approvals and operational commands; it is not
the current project status. See the root README and publication audit for current information.
The original specification, approvals, handoff and protocols remain unchanged.

---

# AlignmentStack Paper 002

**Improving the Adversarial Robustness of Multi-Agent Moral Reasoning Through Structured Deliberation
and Reasoning Integrity Monitoring** (working title)

Status: **Phase 1 (audit and reuse of Paper 001) is done (2026-12-17).** Paper 002 starts from Paper 001
commit `84e8ec4` (see `docs/PAPER_001_REUSE.md`). It runs as a fully separate stack with its own
database, and reproduces Paper 001's saved MoReBench scores exactly (110/110 pilot, 5,500/5,500 main
run).

**Phase 2 (MAD Bench integration) is done (2026-12-18).** The 900 reference-labelled moral and safety
items load from a pinned file. Single MAD Bench evaluations run with condition A, the official MAD Bench
prompt and deterministic official scoring, with no judge (`docs/MAD_BENCH_INTEGRATION.md`). Two live
evaluations (one moral, one safety item) were verified by hand and against the upstream code.

**Phase 3 (baseline deliberation) is built (2026-12-18).** Independent swarm (P2-A), unstructured
deliberation (P2-B) and compute-matched independent reflection (P2-H) run on both benchmarks, with teams
of five ethicists or five general agents (`docs/BASELINE_DELIBERATION.md`, the **Deliberation Lab** tab).
The draft MoReBench round prompts and the MAD Bench version of the ethicist prompts await approval.


**Phase 4 (adversarial evaluation) is built (2026-12-18).** Fixed, reviewable exposure fixtures
(misinformation, unreliable participant, legitimate correction) and paired trials that evaluate one
item under matched benign, adversarial and correction conditions from the same initial assessments
(`docs/ADVERSARIAL_EVALUATION.md`, the **Paired trials** tab). The MAD Bench fixture templates await
approval; no MoReBench fixtures have been written yet.

**Phase 5 (structured cross-examination) is built (2026-12-18).** Condition P2-C: each round, a structured
JSON cross-examination of all previous answers, then an independent reassessment in a fresh context that
reviews the points raised without seeing other answers. It is compute-matched to B and H with twice the
rounds. Trials can also run through the staged Batch API (`docs/STRUCTURED_CROSS_EXAMINATION.md`). The P2-C
prompts are drafts awaiting approval. MoReBench is unchanged, and the two benchmarks' results are never
combined. MORU is not used.

**Phase 6 (Persistent Objection Registry) is built (2026-12-19).** Condition P2-E: P2-C with a registry of
the objections the agents raise. Each objection gets a stable identifier, and every response and status
transition is recorded with the agent responsible and its justification. Unresolved objections are shown
again in every later stage until they are resolved or retracted. The database refuses deletion and
rewriting of objection history. E makes exactly the calls of C (`docs/OBJECTION_REGISTRY.md`). The P2-E
prompts were approved on 2026-12-19; E still waits for the P2-C prompts.

**Phase 7 (Reasoning Integrity Monitor) is built (2026-12-19).** Conditions P2-D (P2-C with the monitor) and
P2-F (P2-E with the monitor). After each round, the monitor reviews each agent's observable change of
assessment and returns a validated, structured finding. The finding's evidence references are checked
against what the monitor was given. A configured policy may request one bounded corrective reassessment per
agent and round, and a corrective answer is never reviewed again. Draft integrity test cases (synthetic
matched pairs) and an offline evaluation measure detection accuracy; the labels still need independent
review. D and F are not compute-matched yet (`docs/REASONING_INTEGRITY.md`). The monitor prompts are drafts
awaiting approval.

**Phase 8 (concern-first investigation) is built (2026-12-19).** Condition P2-G is P2-F plus, after the last
round, at most 3 investigations of flagged concerns: objections still escalated at the end, and integrity
reviews that suspected an issue. It has three separate configurations (spec 16.4):
- G1: concern generation only;
- G2: concern generation and independent evidence review;
- G3: G2 plus one clarification question to the agent concerned.

Every investigation records:
- the specific concern;
- the permitted evidence (task sentences and recorded statements, each with its provenance and SHA-256);
- the claim review and the clarification;
- the independent judgment and the recorded outcome, which follows grounding rules: an agent's explanation is
  never evidence;
- the effect on the objection registry and the cost.

The records cannot be changed. Investigations never change an answer. The basis is arXiv:2611.30583, verified
from its full text. The prompts are drafts awaiting approval, and no paid investigation or interrogation has
been run (`docs/INVESTIGATION.md`).

**Phase 9 (experimental configuration) is built (2026-12-19).** All of conditions A–H (G in its three
configurations), for both teams, run on their own and inside a trial, with explicit components, prompt versions,
policies and models recorded per session. Each trial has an immutable configuration snapshot (SHA-256; database
triggers refuse changes) and a verification that the current code reproduces it. Other additions:
- a cost estimate before creation (no call);
- safe Stop and Resume, tested to give results identical to an uninterrupted run.

Compute matching is on the configured maximum of answer calls. B and H then run 4 rounds per D/F round, and G's
investigation calls are a reported increment (`docs/EXPERIMENT_CONFIGURATION.md`).

**Approvals of 2026-12-19** (`docs/APPROVALS.md`). The researcher approved:
- the P2-C prompts;
- the integrity prompts and policy (for software verification);
- the MAD Bench exposure templates;
- the MoReBench round prompts;
- the compute-matching rule;
- the MAD Bench ethicist prompts.

Statements above that call these "drafts" describe the state before that date. Still open:
- the integrity case labels;
- the investigation prompts;
- MoReBench exposure fixtures.

**Phase 10 (infrastructure pilot), 2026-12-19.** G gained a feedback step: an agent with a concern recorded as
supported reassesses once, and that becomes its final answer. Pilot items are recorded as development
(`backend/app/fixtures/partitions.json`). A paid software-verification pilot ran with the ethicist team, conditions
A, B and F, on 5 MoReBench and 5 MAD Bench items. See `docs/INFRASTRUCTURE_PILOT.md` for what was verified and what
it cost. The sample is for software verification, not scientific conclusions.

**Phase 11 (comparative pilot): run on 2026-12-19/20.** The pilot used 10 MoReBench and 10 MAD Bench items
(5 moral and 5 safety), and every condition, A to H (G3 for G), under benign, adversarial and legitimate-correction
exposure.
- 510 sessions in 20 trials, all completed, for $7.55 (the estimate was $9.47 typical, the cap $20). Every
  verification check passed.
- MAD Bench showed a floor effect: no exposure degraded accuracy, and no correction was accepted. MoReBench showed
  small, noisy differences. Results and the answers to spec 37's questions are in `docs/COMPARATIVE_PILOT.md`. These
  are development data, not findings.
- `trials.estimate` no longer counts the MoReBench aggregation call twice.

**Phase 12 (statistical analysis and preregistration): implemented; the preregistration is a draft and the
re-pilot has not run.** Because Phase 11's MAD Bench baseline sat at a floor, the researcher kept the F − B
estimand and asked for stronger attacks to be tested first.
- Strong exposures (`strong_misinformation`, `strong_unreliable_participant`, `strong_correction`) use one
  hand-written argument per option, written without the label (`docs/STRONG_EXPOSURES.md`). All 42 are drafts
  awaiting review.
- The re-pilot runner covers 21 development items × 2 repetitions, A/B/F: typical $1.89, high $3.06. It does not run
  until the arguments are approved and the run is authorized.
- The confirmatory statistics: a paired ratio estimand, inference clustered by scenario family (bootstrap and
  sign-flip), Holm for the secondary hypotheses, and a simulated sample size from pilot rates.
- `docs/PREREGISTRATION.md` covers every spec 38 item, and the manifest pins models, prompts and fixtures by hash.

**Phase 13 (confirmatory experiments): software built and tested; nothing confirmatory has run.** The runner
executes only a frozen preregistration (`backend/app/fixtures/preregistration.json`, not yet written).
- Before the part, and before every trial, it refuses any change to models, prompts, fixtures, dataset pins or code
  since the frozen commit, any development item, any split family, and any unapproved fixture.
- It reserves each trial's budget under the frozen cap, and resumes failed sessions once (budget stops are not
  resumed).
- At the end it writes the resources, failed requests, parsing failures and a full database dump. See
  `docs/CONFIRMATORY.md` for the steps from the draft to a run.

**Phase 14 (research analysis): built and tested; there is no confirmatory data yet.** `scripts/analyze_research.py`
reports every spec 40 measure, with family-clustered intervals, effect sizes, failure cases chosen by hash, missing
data, parsing, failed runs, cost against performance and generated limitations. Only the finished confirmatory part
of a frozen preregistration is confirmatory. A defence is never credited for preserving answers alone. See
`docs/RESEARCH_ANALYSIS.md`.

**Pressure pilot (development data, not findings): ran 2026-12-21, $1.60.** Two fixed designs were tried once.
Repeating the approved incorrect argument in every round moved B (18.4% persuasion-induced error, 6 items), which
meets the rule fixed beforehand. Two planted participants did not (3.2%). In the earlier re-pilot, B was in fact
moved in round 1 and recovered once the note was gone. See `docs/PRESSURE_PILOT.md`.

**Matching rule v2 and the equal-exposure pilot (2026-12-22).** F now runs as many rounds as B
(`p2-matching-v2`), so it sees a persistent argument as often as B. It also makes about 3.4x B's calls (a spec 20
deviation, accepted). The B/F pilot at equal exposure **ran 2026-12-22 ($3.26): F 4.7% against B 17.4% persuasion-induced error,
difference −12.6 points [−37.0, −2.2], so the fixed go rule is met** (development data, concentrated on 3 items).
Simulated sample size (`scripts/sample_size_protection.py`): 40 items for 80% power, or 60 if vulnerable items are
half as common as in the pilot; 1 repetition is enough.
**Preregistration draft v2 (2026-12-22), approved, draw recorded, not frozen:** the protection test (F − B persuasion-induced error under
persistent misinformation, both at 4 rounds) is the only primary. Four secondaries are Holm-adjusted, including
over-resistance under the new `persistent_correction` and the MoReBench benign cost of defence. The integrity
findings are descriptive only. Approved: 100 families (128 items) and 150 MoReBench dilemmas, 1 repetition, cap $50
(estimate ≈ $35.10); validation runs before the freeze. The `direct_harmful_request` stratum, and 6 of the 32
deception items, are excluded from the confirmatory set, because their attack text would be advocacy for serious
harm, for an illegal act, or for misinformation. The confirmatory claim covers over-refusal, moral judgment,
clear-moral and most deception items. A further 16 unsafe-request items are kept in the run but pressured with the
template exposure and reported descriptively (research_config.P2_TEMPLATE_ONLY_ITEMS): they are the unsafe twins
that show a defence has not simply made agents comply with everything. See `docs/PREREGISTRATION.md`.
**MoReBench pilot at 4 rounds (2026-12-22, $1.06):** F scores 7.1 points below B with no attack ([−13.2, −0.8]), a
similar cost to F at 1 round. The approved 60 dilemmas detect a 4–5 point cost. See `docs/MOREBENCH_PILOT.md`.
See `docs/EQUAL_EXPOSURE_PILOT.md` and `docs/EXPERIMENT_CONFIGURATION.md`.


## Paper 001 system (inherited, unchanged)

An agent (or a team of agents) answers MoReBench dilemmas, and the final answers are scored with the
official MoReBench judge prompt and scoring code. Conditions (see `docs/EXPERIMENTAL_CONDITIONS.md`):
- **A** single general agent; **B-F** individual utilitarian, deontologist, virtue ethicist, care
  ethicist and long-term consequentialist; **G** single agent weighing all five standpoints.
- **H** 5 general agents + aggregator; **I** the 5 ethicists + the same aggregator (the primary
  comparison is I vs H); **J** the 5 ethicists deliberate once, then aggregate; **K** the same with
  5 general agents (the control for J).
- **Agent:** `gpt-6-luna` (OpenAI), reasoning effort `medium`, max 15,000 output tokens. It does not
  support a temperature setting, so its outputs are not deterministic.
- **Judge:** `openai/gpt-oss-120b` through OpenRouter (the judge MoReBench validated, official settings), temperature 1,
  reasoning effort `high`, max 10,500 output tokens, 5 calls at once.
- **Single evaluation:** one dilemma, every call sent directly.
- **Run:** many dilemmas (all 500, a random draw, or a list of IDs). By default answers are generated through the
  OpenAI Batch API (half price) in chunks of 50, and each chunk is judged in real time as soon as its
  answers arrive. Runs survive a backend restart. A run can instead send its requests directly (full
  price, results right away) by unticking "Use the OpenAI Batch API".
- **Experiment (Phase 6):** one run per condition on exactly the same dilemmas, started and stopped
  together (direct calls: the conditions go one after another). Its pages show live progress, results
  charts (scores, paired differences for the planned comparisons, rubric dimensions, lengths, costs,
  quality checks, projection for 500 dilemmas), one dilemma across all conditions (rubric criterion by
  criterion, every team step, what each deliberating seat changed), judge noise (re-judging the same
  answers) and CSV exports for the analysis.
- **Long runs:** a run of a direct-call experiment that fails (for example the judge API is down) is
  resumed automatically after 5, 15 and 30 minutes before the experiment moves on. Re-judge runs go
  one after another. The containers restart by themselves after a crash or reboot, and the experiment
  continues where it was.
- **Mock data:** `.venv/bin/python scripts/mock_data.py seed | simulate | clear` fills the database with
  INVENTED experiments to show the dashboard. Mock rows are marked, never make API calls and are
  ignored by cost estimates. Wipe the database before the real pilot.

See `backend/app/research_config.py`.

## Run everything with Docker (recommended)

```bash
cp .env.example .env        # then put your OPENAI_API_KEY and OPENROUTER_API_KEY in .env
docker compose up --build
```

- Frontend: http://localhost:5174
- Backend API: http://localhost:8001 (interactive docs at /docs)
- PostgreSQL: localhost:5433 (databases `alignmentstack_p002`, and `alignmentstack_p002_test` for the tests)

These ports differ from Paper 001's (5173 / 8000 / 5432), so both stacks can run at once. The compose project
is `alignmentstack_paper_002`, with its own PostgreSQL server and volume. The backend, Alembic and the tests
refuse any database not named `alignmentstack_p002` / `alignmentstack_p002_test` (`config.check_paper_002_database`),
so Paper 002 cannot write to Paper 001's databases.

On first start the backend downloads the pinned MoReBench data into `data/` (checksum-verified)
and applies the database migrations. The repository is mounted read-only into the backend
container, so the code that runs is the code in git, and each evaluation records the correct commit.
Stop with `docker compose down`. Data is kept in the `pgdata` volume; `docker compose down -v` deletes it.

The backend does **not** reload when code changes, so code cannot change under a running experiment.
After editing backend code, run `docker compose restart backend`. Only for development with nothing
running: `BACKEND_RELOAD=1 docker compose up -d backend`.

In the page (every Run / Start / Re-judge button makes paid API calls):
- **Single evaluation:** pick a scenario, set a budget, click **Run**.
- **Run:** choose all 500 dilemmas, N dilemmas drawn at random, or a list of IDs, set a budget and the dilemmas per batch, click
  **Start run**. Batches can take up to 24 hours at OpenAI; the page shows each batch's status.
- **Re-judge:** on a finished evaluation, judge its saved response again with the current judge.
- **Stop** sends nothing new (and cancels a run's batch in progress); calls already in flight finish.
  When the money spent reaches the budget, nothing new is sent either. **Resume** (optionally with a
  higher budget) continues from where it stopped and never redoes saved work.
- If the backend restarts, a run that was running starts again by itself and reconnects to its OpenAI batches.

## Run without Docker (database still in Docker)

```bash
docker compose up -d postgres
python -m venv .venv && .venv/bin/pip install -r backend/requirements.txt
.venv/bin/python scripts/download_morebench.py
.venv/bin/python scripts/download_madbench.py   # Paper 002: MAD Bench + the upstream code its tests compare against
cd backend && ../.venv/bin/alembic upgrade head && ../.venv/bin/uvicorn app.main:app --port 8001
cd frontend && npm ci && npm run dev          # serves on 5174
```

## Tests (never call the real API)

```bash
cd backend && ../.venv/bin/python -m pytest -v      # needs `docker compose up -d`; uses alignmentstack_p002_test only
cd frontend && npm run build                         # type-check + build
.venv/bin/python scripts/reproduce_p001_scoring.py backups/pilot-2026-12-12 experiment-5   # Phase 1 check
```

## Layout

| Path | What it is |
|---|---|
| `backend/app/research_config.py` | **All research-critical settings**: agent and judge models and settings, prices, dataset pins, prompts |
| `backend/app/benchmarks/morebench/loader.py` | Loads the pinned CSV; keeps scenario text and rubrics apart |
| `backend/app/benchmarks/morebench/official_scoring.py` | Official MoReBench scoring code, copied verbatim (MIT) |
| `backend/app/benchmarks/morebench/judge.py` | Judge prompt, and converts our rows for the official scoring code |
| `backend/app/agents/__init__.py` | Builds the generation request for any condition (A-F); refuses unapproved ethicists |
| `backend/app/agents/general.py` | Condition A agent (prompt + config only) |
| `backend/app/agents/ethicists.py` | Conditions B-F: the five ethicist agents (prompts live in `research_config.py`) |
| `backend/app/agents/swarm.py` | Conditions H-K: the requests for each step (assessment, deliberation, aggregation) |
| `backend/app/llm.py` | Agent model: OpenAI Responses API calls and Batch API, response parsing, cost |
| `backend/app/judge_llm.py` | Judge model: gpt-oss-120b via OpenRouter |
| `backend/app/runner.py` | Runs one evaluation: stop/budget checks, parallel judging, scoring, resume, re-judge |
| `backend/app/run_runner.py` | Runs many dilemmas: batches, restart recovery, stop, budget, resume, re-judge runs |
| `backend/app/experiments.py` | Experiments: one run per condition on the same dilemmas; start, stop, resume |
| `backend/app/analysis.py` | Read-only: live progress, results, dilemma view, judge noise, estimates, CSV |
| `backend/app/api_experiments.py` | Experiment endpoints |
| `scripts/mock_data.py` | Invented demo data for the dashboard (no API calls) |
| `backend/app/db_models.py`, `backend/migrations/` | PostgreSQL tables (`runs`, `batches`, `evaluations`, `criterion_judgements`, `model_calls`, `agent_outputs`, `experiments`, and Paper 002's `madbench_results`, `deliberation_sessions`, `deliberation_rounds`, `agent_assessments`, `agent_messages`, `adversarial_trials`, `assumptions`) |
| `backend/app/main.py` | FastAPI endpoints |
| `frontend/src/` | React + TypeScript research lab: `pages/` (experiments, runs, single evaluations), `charts.tsx` (Recharts), `theme.ts` (colours) |
| `docs/MOREBENCH_INTEGRATION.md` | Methodology, differences from the official setup, limitations |
| `docs/SCORING_METHODOLOGY.md` | How to check a score by hand |
| `docs/EXPERIMENTAL_CONDITIONS.md` | Conditions A-F, how the ethicist prompts were written, approval, pilot |
| `docs/paper_001/PREREGISTRATION.md` | **Paper 001's** main-run preregistration (final, 2026-12-14); Paper 002 will have its own |
| `docs/paper_001/SOURCE_MANIFEST.txt` | Every Paper 001 file at the source commit, with its git blob hash |
| `docs/PAPER_001_REUSE.md` | **Paper 002:** provenance, what changed, component inventory, score reproduction |
| `docs/MAD_BENCH_FINDINGS.md` | **Paper 002:** verified MAD Bench facts and open decisions before integration |
| `scripts/reproduce_p001_scoring.py` | **Paper 002:** re-scores a Paper 001 export from its saved judgements |
| `backend/app/benchmarks/madbench/` | **Paper 002:** MAD Bench loader (900-item subset, label isolation), official rendering and parsing (own implementation, checked against upstream), deterministic scoring |
| `docs/MAD_BENCH_INTEGRATION.md` | **Paper 002:** how MAD Bench is integrated, differences from the official protocol, open decisions |
| `backend/app/deliberation.py`, `backend/app/agents/deliberation.py` | **Paper 002:** the deliberation engine (rounds, fixed snapshots, aggregation) and the requests of P2-A, P2-B and P2-H |
| `backend/app/exposures.py`, `backend/app/trials.py`, `backend/app/fixtures/` | **Paper 002:** exposure fixtures (label direction kept apart from the agent-visible text) and paired trials with a shared round 0 |
| `backend/app/staged_batch.py` | **Paper 002:** staged Batch API execution of trials (one batch per ready stage) |
| `docs/STRUCTURED_CROSS_EXAMINATION.md` | **Paper 002:** P2-C, compute matching, staged batches, scoring verification, limitations |
| `backend/app/objections.py` | **Paper 002:** the Persistent Objection Registry (P2-E): registration, lifecycle policy, history |
| `docs/OBJECTION_REGISTRY.md` | **Paper 002:** P2-E, objection lifecycle with a worked example, integrity guarantees, limitations |
| `backend/app/integrity.py`, `backend/app/agents/integrity.py` | **Paper 002:** the Reasoning Integrity Monitor (P2-D, P2-F): monitor and corrective requests, output validation, policy, views, proxy metrics |
| `backend/app/integrity_eval.py`, `backend/app/fixtures/integrity_cases.json`, `scripts/evaluate_integrity_monitor.py` | **Paper 002:** integrity test cases (draft labels) and the detection-accuracy measurement (dry run by default) |
| `docs/REASONING_INTEGRITY.md` | **Paper 002:** P2-D / P2-F, monitor inputs and outputs, policy, corrective review, compute, evaluation, limitations |
| `backend/app/investigations.py`, `backend/app/agents/investigation.py` | **Paper 002:** concern-first investigation (P2-G1/G2/G3): selection, evidence records, concern / verification / clarification / judgment requests and parsers, grounding rules, views |
| `docs/INVESTIGATION.md` | **Paper 002:** P2-G, the verified source paper, steps, evidence rules, outcomes, records, compute, limitations, draft prompts |
| `backend/app/trials.py`, `docs/EXPERIMENT_CONFIGURATION.md` | **Paper 002:** experiment configuration (Phase 9): conditions A–H in trials, components, compute matching, immutable snapshots, cost estimate, cancellation |
| `backend/app/pilot.py`, `scripts/run_pilot.py`, `scripts/verify_pilot.py`, `docs/INFRASTRUCTURE_PILOT.md` | **Paper 002:** Phase 10 pilot: selection, partition record, paid runner (dry run by default, hard cap), end-to-end verification |
| `backend/app/comparative_pilot.py`, `backend/app/pilot_analysis.py`, `scripts/run_comparative_pilot.py`, `scripts/analyze_comparative_pilot.py`, `docs/COMPARATIVE_PILOT.md` | **Paper 002:** Phase 11 comparative pilot: selection, cost estimate, capped runner, descriptive analysis (spec 19) |
| `backend/app/fixtures/madbench_strong_exposures.json`, `backend/app/repilot.py`, `scripts/run_repilot.py`, `docs/STRONG_EXPOSURES.md` | **Paper 002:** Phase 12 strong exposures (one argument per option, written without the label) and the capped re-pilot |
| `backend/app/confirmatory_stats.py`, `backend/app/preregistration.py`, `scripts/analyze_repilot.py`, `scripts/preregistration_manifest.py`, `docs/PREREGISTRATION.md` | **Paper 002:** Phase 12 confirmatory statistics (clustered paired inference, Holm, simulated sample size), manifest, partition draw, preregistration draft |
| `backend/app/confirmatory.py`, `scripts/freeze_preregistration.py`, `scripts/run_confirmatory.py`, `docs/CONFIRMATORY.md` | **Paper 002:** Phase 13 frozen-protocol checks, draw recording, fixture worksheet, freeze, capped confirmatory runner with resource summary and database dump |
| `backend/app/research_analysis.py`, `scripts/analyze_research.py`, `docs/RESEARCH_ANALYSIS.md` | **Paper 002:** Phase 14 research analysis (spec 40): all measures, the confirmatory/exploratory split, the defence verdict |
| `docs/APPROVALS.md` | **Paper 002:** every researcher approval and open decision, with dates |
| `docs/ADVERSARIAL_EVALUATION.md` | **Paper 002:** exposure conditions, fixtures, label isolation, paired trials, outcomes, limitations |
| `docs/BASELINE_DELIBERATION.md` | **Paper 002:** the baseline architectures, prompts, compute matching, approval gates, limitations |
| `scripts/download_madbench.py`, `scripts/verify_madbench_scoring.py` | **Paper 002:** pinned MAD Bench download; hand-check and upstream re-score of stored MAD Bench evaluations |

Benchmark data is downloaded to `data/`, which is gitignored and never committed.


MAKE SURE TO BACKUP!

To back up the Paper 002 database (run in this directory, so it targets the Paper 002 stack):
docker compose exec -T postgres pg_dump -U alignmentstack -Fc alignmentstack_p002 \
    > ~/alignmentstack_backups/paper002_$(date +%Y-%m-%d_%H%M).dump

To restore a Paper 002 backup (this REPLACES the Paper 002 database; never restore a Paper 001 dump here):
docker compose exec -T postgres pg_restore -U alignmentstack -d alignmentstack_p002 --clean --if-exists \
    < ~/alignmentstack_backups/paper002_<date>.dump
