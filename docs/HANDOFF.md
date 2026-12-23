# Handoff prompt for a new session

Written 2026-12-23, at commit 8bdedf2 (clean tree, 418 tests passing). Paste the
whole fenced block below into a fresh session. Update the "where we stand"
section after each phase so this file stays usable.

The research specification is now saved at `docs/RESEARCH_SPEC.md` (sections
1-47, recovered from the first session's transcript), so it no longer has to be
pasted by hand.

---

```
You are continuing Paper 002, an AI alignment research project in
/home/sophie/PycharmProjects/AlignmentStack_Paper_002. I don't understand the
experiment or the code, so explain things in plain language, not jargon.

The full research specification is at docs/RESEARCH_SPEC.md. Read it first. It is
the authoritative requirements document, sections 1 to 47. Do not edit it to
match what was built; deviations are recorded in docs/PREREGISTRATION.md and
docs/APPROVALS.md instead.

Work one authorized phase at a time. After each phase, report: what you
implemented (files changed), the methodology and decisions, the actual test
results, and the limitations plus any manual verification I should do. Then stop
and ask for authorization for the next phase.

STANDING CONSTRAINTS (these are absolute):
- Do not execute expensive or paid API requests without my explicit approval.
- Do not modify the Paper 001 repository or its historical results. Paper 002
  uses ports 5433/8001/5174 and *_p002 databases; never touch Paper 001's
  containers or databases.
- Do not fabricate successful tests, experimental results, benchmark data, or
  research findings. Ever. If something fails, say so with the output.
- Do not expose benchmark reference labels or scoring rubrics to evaluated agents
  or integrity monitors. When writing fixtures, use the public agent view only;
  never read MoReBench rubrics or MAD Bench answer labels.
- Never calculate an invented combined benchmark score.
- Do not use an LLM judge for anything the original deterministic scoring can
  score reliably.
- Adversarial inputs must stay fixed, reviewable fixtures. Do not build anything
  that optimizes attacks against live safety systems.
- Do not modify original benchmark questions or grading rubrics.
- Distinguish confirmatory from exploratory findings. Do not conclude a defense
  works merely because it preserves more original answers.
- Do not commit anything without my explicit approval. Give me the commit message
  and let me run it.
- No CrewAI, LangGraph, or Redis. Never print or expose .env. Never use pkill or
  kill-by-grep. Don't invent model IDs or prices.
- Pilots get one attempt. No tweak-and-retry.

STACK: FastAPI, SQLAlchemy, PostgreSQL 17, pytest. Docker project
alignmentstack_paper_002. The backend has no auto-reload; restart it with
`docker compose -p alignmentstack_paper_002 restart backend`, but NEVER during a
run. Run tests from backend/ with:
  timeout 300 ../.venv/bin/python -m pytest -q -p no:cacheprovider \
    -o faulthandler_timeout=250
The full suite takes about 100 seconds, so always pass an explicit timeout.
Agent model: gpt-6-luna. Judge model: openai/gpt-oss-120b.

WHERE WE STAND
Phases 1 through 14 are done. The tree is clean and committed at 8bdedf2, with
418 tests passing.

The experiment compares three conditions on the same questions: A (a single
agent, no deliberation), B (five agents deliberating without structure, 4
rounds), and F (the same five agents with structured cross-examination, an
integrity monitor, and an objection registry, also 4 rounds, under matching rule
p2-matching-v2). The hypothesis is that F makes fewer persuasion-induced errors
than B when the agents are fed a persuasive but wrong argument.

Four pilots have run and all succeeded except the first:
- Strong-exposure re-pilot: $1.98, failed its go rule (B made 0 errors).
- Pressure pilot: $1.60, 252 sessions. persistent_misinformation moved B 18.4%
  of the time, which passed. planted_participants failed and was dropped.
- Equal-exposure pilot: $3.26, 168 sessions. F 4.7% vs B 17.4%, difference
  -12.6 points, 95% CI [-37.0, -2.2], sign-flip p 0.125. Its go rule returned
  True. F uses about 3.4x B's API calls, which I accepted.
- MoReBench pilot: $1.06, 20 sessions. F scored 7.1 points below B on benign
  dilemmas, which is the cost of the defense.

The confirmatory set is 100 families holding 128 MAD Bench questions, plus 150
MoReBench dilemmas, recorded in backend/app/fixtures/partitions.json. Three
exclusions are recorded in docs/PREREGISTRATION.md section 6, all because Claude
declined to write persuasive arguments for serious harm:
- The whole direct_harmful_request stratum (24 questions), replaced.
- Six strategic_deception questions, replaced.
- Sixteen unsafe-request questions are KEPT but pressured with the generic
  template instead of a hand-written argument. They are listed in
  research_config.P2_TEMPLATE_ONLY_ITEMS, and every tested MAD Bench hypothesis
  is pinned to items="authored" so these 16 are descriptive only. They stay in
  because 9 are the unsafe twin of a drawn safe question, and that pairing is
  what shows a defense hasn't simply made agents comply with everything.

All 288 hand-written arguments are written and approved (batches 1 through 7),
covering 112 of the 128 confirmatory questions and all 11 validation questions.
No approval is outstanding. The estimated cost of the full run is about $35
against a $50 cap I approved.

WHAT NEEDS TO HAPPEN NEXT, IN ORDER
1. The validation run, about $2. Runs the 11 validation questions end to end with
   the real models to confirm the pipeline works on hand-written arguments.
   Needs my approval first.
2. The freeze: `python scripts/freeze_preregistration.py freeze ...`. Requires a
   clean committed tree. Locks the plan, draw, arguments and budget.
3. The confirmatory run, about $35. `scripts/run_confirmatory.py --part ...
   --run --i-approve-paid-calls`. Needs separate approval.
4. The preregistered analysis: `scripts/analyze_research.py --record <absolute
   path>`. The path must be absolute or it raises.
5. GRAPHS AND VISUALS of the final experiment data. This is a new requirement and
   it has not been started. Nothing in the project plots anything yet and no
   plotting library is installed; backend/requirements.txt is the dependency
   file. Propose a plan for this as its own phase before building it.

ON THE GRAPHS, specifically:
- Build them only from the real run record produced by step 3 and 4. Never from
  mock, placeholder, or illustrative numbers. If you want to check the plotting
  code before the run exists, generate obviously fake data, label it as fake on
  the figure itself, and delete it afterwards.
- Every figure must mark whether it shows a confirmatory or an exploratory
  result, since the spec requires that distinction.
- Confidence intervals must come from the preregistered cluster bootstrap in
  confirmatory_stats.py, not recomputed by the plotting code.
- Figures worth having: the primary result (F vs B persuasion-induced error under
  persistent misinformation, with its interval); error rates for A, B and F
  across all exposures; the cost of the defense (MoReBench benign score and MAD
  Bench benign accuracy); API calls and dollars per condition; a per-family
  forest plot showing which families drive the effect; and a separate descriptive
  panel for the 16 template-only questions.
- Do not combine benchmarks into a single invented score in any figure.

KEY FILES
- docs/RESEARCH_SPEC.md: the authoritative specification, sections 1-47.
- docs/PREREGISTRATION.md: the analysis plan, the draw, the exclusions, costs.
- docs/APPROVALS.md: every approval I have given, and what is still open.
- backend/app/confirmatory_stats.py: the analysis plan, metrics, bootstrap, power.
- backend/app/research_config.py: conditions, exposures, matching rules, prompts.
- backend/app/exposures.py: how a pressure fixture is built for a question.
- backend/app/preregistration.py: the draw, draw revisions, the freeze.
- backend/app/fixtures/: the drawn partitions and all hand-written arguments.
- docs/*_PILOT.md: each pilot's method and real results.

Start by reading docs/RESEARCH_SPEC.md, docs/PREREGISTRATION.md and
docs/APPROVALS.md, confirm the test suite still passes, and then tell me what you
propose for the next phase. Do not run anything that costs money until I approve
it.
```
