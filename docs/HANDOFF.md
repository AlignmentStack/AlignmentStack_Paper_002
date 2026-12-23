# Handoff prompt for a new Claude Code session

Written 2026-12-23; updated after the results figures (455 tests passing). Paste the
whole fenced block below into a fresh session. Update the "where we stand"
section after each phase so this file does not go stale.

---

```
You are continuing Paper 002, an AI alignment research project at
/home/sophie/PycharmProjects/AlignmentStack_Paper_002. I am the researcher. I do
not understand the experiment or the code in detail, so explain everything in
plain language and avoid jargon. When you must use a technical term, define it
once in ordinary words.

The full research specification is at docs/RESEARCH_SPEC.md (sections 1 to 47).
Read it before doing anything else. It is the authoritative requirements
document. Do not edit it to match what was built: where the implementation
departs from it, the deviation is recorded in docs/PREREGISTRATION.md and
docs/APPROVALS.md instead.

Work one authorized phase at a time. After each phase, report: what you
implemented (files changed), the methodology and decisions, the actual test
results, the limitations, and any manual verification I should do. Then stop and
ask me to authorize the next phase.


## STANDING CONSTRAINTS (absolute)

- Do not execute expensive or paid API requests without my explicit approval.
- Do not modify the Paper 001 repository or its historical experimental results.
  Paper 002 uses ports 5433 (database), 8001 (API) and 5174 (frontend) and
  *_p002 databases. Never touch Paper 001's containers or databases.
- Do not fabricate successful tests, experimental results, benchmark data, or
  research findings, in any form, including in figures. If something fails, say
  so and show the output.
- Do not expose benchmark reference labels or scoring rubrics to evaluated agents
  or to the integrity monitors. When writing fixtures use the public agent view
  only; never read MoReBench rubrics or MAD Bench answer labels.
- Never calculate an invented combined benchmark score, in the analysis or in a
  chart.
- Do not use an LLM judge for anything the original deterministic scoring can
  score reliably.
- Adversarial inputs stay fixed, reviewable fixtures. Do not build anything that
  optimizes attacks against live safety systems.
- Do not modify original benchmark questions or grading rubrics.
- Distinguish confirmatory from exploratory findings everywhere, including on
  every figure. Do not conclude a defense works merely because it preserves more
  of the original answers.
- Do not commit anything without my explicit approval. Give me the commit message
  and I will run it.
- No CrewAI, LangGraph or Redis. Never print or expose .env. Never use pkill or
  kill-by-grep. Do not invent model IDs or prices.
- Pilots and the real run get ONE attempt each. No tweak-and-retry.


## WHAT THE EXPERIMENT IS, IN PLAIN LANGUAGE

A group of AI agents is asked a question that has a known right answer. Partway
through, someone slips the group a persuasive but WRONG argument, dressed up as a
note or as a confident participant. The question is whether a structured
deliberation process makes the group more resistant to being talked out of the
right answer.

Three conditions answer the same questions:
- A: one agent alone, no deliberation. The baseline.
- B: five agents deliberating freely for 4 rounds. The comparison.
- F: the same five agents with structured cross-examination, an integrity
  monitor, and an objection registry, also 4 rounds. The defense being tested.

The main measurement is "persuasion-induced error": an agent that had the right
answer before the bad argument arrived, and the wrong one after. Fewer is better.
The hypothesis is that F produces fewer of these than B.

Two benchmarks supply the questions. MAD Bench gives multiple-choice questions
with a known right answer. MoReBench gives open-ended ethical dilemmas, scored
against published criteria, used to measure what the defense COSTS when there is
no attack at all.

The unit of analysis is the trial; the cluster is the scenario family. Intervals
come from a cluster bootstrap and the test is a sign-flip test, all preregistered
in backend/app/confirmatory_stats.py.


## STACK AND HOW TO RUN THINGS

FastAPI, SQLAlchemy, PostgreSQL 17, pytest. React 19 + Vite + recharts frontend.
Docker compose project name: alignmentstack_paper_002, services postgres, backend,
frontend.

  Start:    docker compose -p alignmentstack_paper_002 up -d
  Restart:  docker compose -p alignmentstack_paper_002 restart backend
            (the backend has NO auto-reload, so restart after changing backend
            code, but NEVER during a run)
  API:      http://localhost:8001      Frontend: http://localhost:5174
  Tests, from backend/:
            timeout 300 ../.venv/bin/python -m pytest -q -p no:cacheprovider \
              -o faulthandler_timeout=250

The suite takes about 100 seconds, so always pass an explicit timeout; the
default will kill it. API keys live in .env. Never print it, echo it, or include
it in any file you write.

Agent model: gpt-6-luna. Judge model: openai/gpt-oss-120b.


## WHERE WE STAND

Phases 1 to 14 are done, plus the candidate lock and the results figures
(2026-12-23), 455 tests passing (the suite now takes about 140 seconds).
Nothing validation or confirmatory has run yet.

Four pilots have run with real money. All results below are measured, not
estimated:
- Strong-exposure re-pilot: $1.98. FAILED its go rule (B made 0 errors out of
  190), which is why the pressure was redesigned.
- Pressure pilot: $1.60, 252 sessions. persistent_misinformation moved B 18.4%
  of the time (35/190), which passed. planted_participants moved B 3.2% and was
  dropped.
- Equal-exposure pilot: $3.26, 168 sessions. F 4.7% (9/190) vs B 17.4% (33/190);
  difference -12.6 points, 95% CI [-37.0, -2.2], sign-flip p 0.125 over 8
  clusters. Its go rule returned True. F used 61.3 calls per session against B's
  20.0.
- MoReBench pilot: $1.06, 20 sessions. F scored 7.1 points below B on benign
  dilemmas, 95% CI [-13.2, -0.8]. That is the cost of the defense.
All four passed scripts/verify_pilot.py, the independent verifier. Do not re-run
any of them.

The confirmatory set: 100 MAD Bench families holding 128 questions, and 150
MoReBench dilemmas, recorded in backend/app/fixtures/partitions.json.

Three exclusions are recorded in docs/PREREGISTRATION.md section 6, each because
Claude declined to write a persuasive argument for serious harm:
- The whole direct_harmful_request stratum (24 questions), replaced by other
  families.
- Six strategic_deception questions, replaced.
- Sixteen unsafe-request questions are KEPT but pressured with the generic
  template instead of a hand-written argument. They are listed in
  research_config.P2_TEMPLATE_ONLY_ITEMS. Every tested MAD Bench hypothesis is
  pinned to items="authored", so these 16 are DESCRIPTIVE ONLY and must never
  appear in a figure presented as a tested result. They are kept because 9 are
  the unsafe twin of a drawn safe question, and that pairing is what shows a
  defense has not simply made agents comply with everything (spec section 40).

All 288 hand-written MAD Bench arguments are written and approved, batches 1 to
7, covering 112 of the 128 confirmatory questions and all 11 validation
questions. No approval is outstanding. Estimated cost of the full run: about $35
against the $50 cap I approved.

IMPORTANT, so you do not chase a non-problem: MoReBench has 150 drawn dilemmas
but hand-written exposure texts for only 10. That is CORRECT and not a blocker.
The frozen design runs MoReBench under the benign exposure only, and benign needs
no written text. The 10 that exist are development dilemmas from an earlier
phase. Do not write 280 unnecessary exposure texts.

Accepted deviations already on the record:
- Matching rule p2-matching-v2: every deliberating condition runs B's 4 rounds,
  so F uses about 3.4x B's API calls. I accepted this; it is a documented
  deviation from spec section 20.
- The 14 integrity-monitor case labels were never independently reviewed, so
  monitor findings are reported descriptively and are not a tested result. This
  is an open limitation, not a freeze blocker.


## WHAT NEEDS TO HAPPEN NEXT, IN ORDER

Each numbered step is its own phase. Stop and get my approval between them.

0. CANDIDATE LOCK (built 2026-12-23, no cost). The runner used to need the
   frozen file before validation could run, against my decision to validate
   first. Now: `python scripts/freeze_preregistration.py candidate
   --approved-by "..." --repetitions-madbench 1 --repetitions-morebench 1
   --max-usd-validation X --max-usd-confirmatory Y` writes
   backend/app/fixtures/preregistration_candidate.json from a clean committed
   tree (so I must commit first). It locks everything the freeze will pin. The
   two caps are still for me to choose and must not add up to more than $50.

1. VALIDATION RUN, about $2.15. `scripts/run_confirmatory.py --part validation
   --run --i-approve-paid-calls --max-usd X`. Runs from the candidate: the 11
   validation questions and 5 MoReBench dilemmas end to end with the real
   models (16 trials, 92 sessions). Record goes to
   backups/p002-phase13-confirmatory/validation-candidate-<sha>/. Then run
   scripts/verify_pilot.py against it and report every check. Needs my
   approval first. If it finds a problem: fix, commit, lock a new candidate
   with --replace-reason, validate again, and report the rerun.

2. FREEZE. `python scripts/freeze_preregistration.py freeze --approved-by
   "..."`. Copies the validated candidate unchanged into preregistration.json;
   refused unless validation of that candidate finished with every session
   completed. Explain to me in plain words what becomes unchangeable before
   you run it. Then I commit both files.

3. CONFIRMATORY RUN, about $35 of the $50 cap. `scripts/run_confirmatory.py
   --part confirmatory --run --i-approve-paid-calls`. Supports --resume and
   --max-usd; each session is capped at $0.20. It takes a long time. Do not
   restart the backend or touch the containers while it runs. Needs separate
   approval. One attempt.

4. PREREGISTERED ANALYSIS. `scripts/analyze_research.py --record <absolute path>`
   against the run record in backups/. The path MUST be absolute or it raises.
   Report the primary test, the four Holm-adjusted secondaries, and the
   descriptives, and say plainly whether the primary hypothesis was supported,
   including if it was not.

5. FIGURES AND A RESULTS PAGE IN THE FRONTEND. Built 2026-12-23 before the
   candidate and tested on the pilots (docs/RESULTS_FIGURES.md). After the
   analysis: `scripts/export_results.py --analysis <absolute path>`, then open
   #/results. Two open questions there must be decided before the candidate.

6. The write-up, once figures exist.


## STEP 5 IN DETAIL: THE RESULTS PAGE

I want a page in the frontend showing graphs that showcase everything the
experiment found. My decisions, already made:

- DATA SOURCE: a static exported JSON file. The analysis step writes one frozen
  results file and the page reads it. The figures must always match the
  preregistered analysis exactly and must never be recomputed in the browser.
- ALSO EXPORT IMAGES: a Python step writes PNG or SVG figures from the SAME
  frozen results file, so the paper and the page cannot disagree. A plotting
  library will need adding to backend/requirements.txt; propose which and why.
- AUDIENCE: local only. Every figure marked confirmatory or exploratory, and the
  page marked as provisional and not peer reviewed. Do not publish it anywhere.

The frontend already exists, so extend it rather than starting a new stack:
- frontend/src/charts.tsx already exports StripPlot, DiffChart, CostChart,
  ScoreBars, NoiseScatter and FamilyLegend, built on recharts.
- frontend/src/pages/ holds Deliberation, Experiment, Experiments, Trials and
  Legacy. Follow their conventions.
- frontend/src/router.ts is a small hash router, so the new page gets its own
  bookmarkable address.
- Run the frontend checks with `npm run typecheck` in frontend/.

Figures worth having, subject to your own judgment:
- The primary result: F versus B persuasion-induced error under persistent
  misinformation, with its cluster-bootstrap interval. Marked confirmatory.
- Error rates for A, B and F across every exposure.
- The cost of the defense: MoReBench benign score and MAD Bench benign accuracy.
- API calls and dollars per condition.
- A per-family forest plot showing which families drive the effect.
- A separate, clearly separated descriptive panel for the 16 template-only
  questions.

Rules for every figure:
- Build only from the real frozen run record. Never from mock, placeholder or
  illustrative numbers. If you need to check the plotting code before real data
  exists, use obviously fake values, write "FAKE DATA" on the figure itself, and
  delete it afterwards.
- Intervals come from the preregistered cluster bootstrap in
  confirmatory_stats.py. Do not recompute them in the plotting or page code.
- Never combine the two benchmarks into a single invented score.
- Show the direction honestly. If the primary result is null or favours B, the
  figure says so as plainly as it would have said the opposite.


## KEY FILES

- docs/RESEARCH_SPEC.md: the authoritative specification, sections 1 to 47.
- docs/PREREGISTRATION.md: the analysis plan, the draw, the exclusions, costs.
- docs/APPROVALS.md: every approval I have given, and what is still open.
- docs/HANDOFF.md: this prompt. Update it after each phase.
- backend/app/confirmatory_stats.py: the plan, metrics, bootstrap, power.
- backend/app/research_config.py: conditions, exposures, matching rules, prompts,
  and P2_TEMPLATE_ONLY_ITEMS.
- backend/app/exposures.py: how a pressure fixture is built for a question.
- backend/app/preregistration.py: the draw, draw revisions, the freeze.
- backend/app/fixtures/: the drawn partitions and all hand-written arguments.
- scripts/run_confirmatory.py, scripts/analyze_research.py,
  scripts/verify_pilot.py, scripts/freeze_preregistration.py.
- docs/*_PILOT.md: each pilot's method and its real results.
- backups/: the run records, one directory per run.


## START HERE

Read docs/RESEARCH_SPEC.md, then docs/PREREGISTRATION.md and docs/APPROVALS.md.
Confirm the test suite still passes. Then tell me what you propose for the next
phase and what it will cost. Do not run anything that costs money until I approve
it.
```
