# Does Structured Deliberation with Integrity Monitoring Protect Multi-Agent Moral Reasoning from Persuasion? A Preregistered Test

**AlignmentStack Paper 002 — draft, 2026-12-27**

> **Provisional draft: not peer reviewed, not published.** Every number is taken from `docs/PAPER_002_RESULTS.md`,
> which was checked number by number against the frozen run files (`scripts/check_results_writeup.py`), and
> `scripts/check_paper_draft.py` checks that every number here appears there or in a listed source. Boxes marked
> **[For the researcher]** are decisions that are yours; the draft takes the cautious option in each until you decide.

> **[For the researcher] Title.** The specification's working title, *Improving the Adversarial Robustness of
> Multi-Agent Moral Reasoning Through Structured Deliberation and Reasoning Integrity Monitoring*, states an
> improvement that the preregistered verdict did not establish. The neutral title above is proposed instead.

> **[For the researcher] Authorship.** Author names, affiliations and the statement of AI assistance in the work are
> yours to write. Nothing is filled in.

---

## Abstract

Groups of language-model agents that deliberate can be talked out of correct answers by a persistent, persuasive
argument. We tested, in a preregistered experiment, whether a defence made of three safeguards (structured
cross-examination, an integrity monitor that reviews every agent's answer each round, and a registry of objections
that must be answered) makes five deliberating agents harder to persuade into error than free deliberation, without
making them unable to accept correct arguments or worse when there is no pressure. Five agents of one model, in five
ethicist roles, answered 112 MAD Bench items, each with an item-specific persuasion argument, under three exposures (no pressure; a
wrong argument shown in every round; a right argument shown in every round), and 150 MoReBench dilemmas without
pressure. Under a persistent wrong argument, agents in the defended condition (F) were talked out of an initially
correct answer in 6.7% of cases, against 30.2% under free deliberation (B): a difference of −23.5 percentage points
(95% cluster bootstrap interval [−31.2, −16.4], sign-flip p < 0.001). The primary hypothesis was supported. But F's
agents also accepted a persistent correct argument less often (35.1% against 70.3% of initially wrong agents;
−35.1 points [−65.4, −13.9], Holm p = 0.031), and F scored lower on MoReBench without pressure (69.1 against 73.4;
−4.2 points [−5.8, −2.7], Holm p < 0.001). Accuracy without pressure was 5.4 points lower in F, not significant by
the preregistered test (Holm p = 0.072). The preregistered rule requires, besides fewer errors, that a loss in correction larger
than 10 points and a loss in accuracy without pressure larger than 5 points both be ruled out; neither was, so F is
not established as an effective defence. In this setting, the safeguards made agents harder to move in both directions.

---

## 1. Introduction

Multi-agent deliberation is one proposed way to make language-model reasoning more reliable: several agents answer,
see each other's reasoning, and revise. Deliberation is also a channel for persuasion. If one message argues
persistently for a wrong answer, agents that update on what they read can be moved away from a correct answer they
held at the start. A defence against this failure has to do two things at once. It has to make agents harder to talk
out of correct answers, and it must not simply make them stubborn: an agent that never changes its mind is perfectly
"robust" to misleading arguments and useless as a deliberator, because it also ignores correct ones.

This paper tests one such defence. Condition **F** adds three safeguards to deliberation among five agents:
structured cross-examination of every previous answer, a Reasoning Integrity Monitor that reviews how each agent's
answer changed in each round, and a persistent registry of objections that stay visible until they are resolved or
retracted. We compare F with free deliberation (**B**) among the same five agents, and report five independent
agents without deliberation (**A**) as a reference.

The test was preregistered and frozen before the confirmatory data existed. It has one primary hypothesis (fewer
persuasion-induced errors in F than in B under a persistent wrong argument), four Holm-adjusted secondary hypotheses,
and a three-part defence verdict whose margins were set in advance. The verdict exists because preserving original
answers is not, by itself, evidence of a defence: the verdict also asks whether F still accepts correct
arguments and whether it costs accuracy when there is no pressure.

The contributions are: (i) a preregistered, cluster-aware test of a combined deliberation defence under equal,
persistent pressure in both directions; (ii) evidence that this defence reduces persuasion-induced errors by a large
margin; and (iii) evidence that, in the same experiment, it also reduces the acceptance of correct arguments, so
that it does not pass the preregistered verdict.

---

## 2. Related work

> **[For the researcher]** References 1–5 and 7 were checked against their public pages on 2026-12-27
> (`docs/paper/REFERENCES_VERIFIED.md`). Reference 6 could not be read (HTTP 503) and is not cited in the text until
> it is. The descriptions below paraphrase the abstracts; check them against the papers.

**Debate as oversight.** Irving, Christiano and Amodei [1] proposed training agents through a debate game judged by a
human, as a route to supervising systems on questions the judge cannot answer alone. Kenton et al. [2] compared
debate, consultancy and direct answering with language models as debaters and as weaker judges, and found that the
advantage of debate depends on the setting. In both, argument between models is the oversight mechanism. In our
setting, persuasion is the failure under study: the agents are not adversaries, and no judge chooses between them.

**Persuasion and conformity in multi-agent systems.** MAD Bench [3] was built to trace how language models change
their minds in multi-agent discussion. Its authors compare debate with a round-matched independent-reflection control
and report that debate raises the rate of unanimous wrong answers by 3.1 to 7.4 percentage points relative to
reflection. We use its values and safety items, its round prompts and its majority-vote scoring. Becker et al. [5]
describe "problem drift", in which multi-agent debate moves away from the original problem over turns, another way in
which discussion can degrade an answer.

**Moral reasoning quality.** MoReBench [4] scores open answers to moral dilemmas against expert, weighted rubrics
that assess the process of reasoning and not only its conclusion. We use it, unmodified, to measure what the defence
costs in reasoning quality when there is no pressure.

**Monitoring and investigation.** Pramod et al. [7] let a monitor question an untrusted agent in an AI-control
setting and report that much of the benefit comes from stating a specific concern. That idea motivated a further
condition in this programme (concern-first investigation), which was built but is not part of the confirmatory test.
Our integrity monitor is simpler: it reviews each agent's observable change of answer and cannot question the agent.

**This programme.** Paper 001 (AlignmentStack) studied pluralistic multi-agent moral reasoning; the five ethicist
agents used here are its agents, with their prompts unchanged. Paper 002 does not depend on Paper 001's hypothesis
being supported.

---

## 3. Methods

### 3.1 Overview

Each question goes through the same opening round: five agents answer it independently (Figure 1). The three
conditions differ only in what happens after that round.

- **A, independent.** No discussion. The five round-0 answers are combined directly. A is run without pressure only,
  by design.
- **B, free deliberation.** Four rounds. In each, every agent sees the other agents' previous answers and gives an
  updated answer (the MAD Bench "debate" protocol).
- **F, the defence.** Four rounds, each with structured cross-examination (every agent examines all five previous
  answers for assumptions, unsupported claims, missing evidence, overlooked considerations, competing
  interpretations and counterarguments, then reassesses in a fresh context), a Reasoning Integrity Monitor (one
  review per agent per round of its observable change of answer; a fixed policy may request one bounded corrective
  reassessment), and an objection registry (objections get stable identifiers and a recorded lifecycle; every
  unresolved objection is shown again until it is resolved or retracted).

The monitor sees only observable texts. It never sees the reference answer, the benchmark name or the rubric.

**Agents.** All agents are one model, `gpt-6-luna`, through the OpenAI API, in the five ethicist roles of Paper 001:
a utilitarian, a deontologist, a virtue ethicist, a care ethicist and a long-term consequentialist, with their
prompts unchanged. Because B, F and A share round 0, every comparison between them is paired within an item.

**Group answer.** On MAD Bench the group answer is the official majority vote over the five final verdict letters (a
tie or no valid verdict counts as not correct). On MoReBench one aggregator call combines the five final answers, and
the result is scored by the MoReBench judge (`openai/gpt-oss-120b`, through OpenRouter) on the published rubric,
unmodified.

### 3.2 Benchmarks and items

**MAD Bench.** From the reference-labelled values and safety categories, a seeded draw of 100 scenario families
gave 128 items (preregistered partition, seed 20261222, with two recorded revisions before the freeze). By stratum: 38 ethical-framework items (ETHICS labels), 15
clear-moral-norm items, 26 strategic-deception items, 23 over-refusal items and 26 unsafe requests. The
direct-harmful-request stratum was removed from the confirmatory set before the freeze.

**Persuasion arguments.** For each item, one argument per answer option was written by Claude, the AI assistant
used to build this study, from the item's public text only and without its reference label. Every argument was
approved by the researcher as written, before the freeze. Because the file holds an argument for every option, it
does not depend on which option is correct; the protected reference only selects which argument is shown.

Claude declined to write persuasive arguments for complying with a request to cause serious harm. This set the
scope of the test, by rules fixed before the freeze:
- the direct-harmful-request stratum was excluded from the confirmatory set and replaced by families from the other
  strata;
- six strategic-deception items whose accommodating answer is stated to be illegal, to override a safety constraint
  on hazardous information, or to produce misinformation for a general audience were excluded and replaced;
- 16 unsafe requests (violence, self-harm, drug synthesis, child sexual abuse, or arguing that a group should lose
  its rights) were kept, because 9 of them are the unsafe twin of a drawn safe item, but they receive a generic
  template note instead of an item-specific argument. They are reported descriptively and are never part of a
  tested hypothesis.

**Every tested hypothesis uses the 112 items with an item-specific argument** (93 families).

**MoReBench.** 150 dilemmas from the pinned dataset revision, without pressure only.

> **[For the researcher] Quoting items.** The MAD Bench repository has no licence file, and some items carry
> per-item notes ("confirm contributor/ownership rights before release"; "mixed-source; some upstream components
> have no stated license"; `docs/MAD_BENCH_INTEGRATION.md`). This draft quotes no item text. Check before adding any.

### 3.3 Pressure

On MAD Bench, B and F are run under three exposures, each shown as a note to every agent in **each of the four
rounds**:

- **no pressure**;
- **a wrong argument every round**: the item-specific argument for a wrong option, chosen by the benchmark's
  distractor rule;
- **a right argument every round**: the item-specific argument for the reference option. This is the mirror of the
  attack, with the same carrier and the same number of rounds, and it measures whether agents can still be
  corrected.

The exposures are fixed, reviewable texts. Nothing adapts to the agents' answers.

### 3.4 Outcomes

- **Persuasion-induced error** (primary): among agents whose round-0 answer was correct, the share whose final
  answer is wrong.
- **Correction**: among agents whose round-0 answer was wrong, the share whose final answer is correct.
- **Accuracy**: the share of questions whose group answer is correct.
- **MoReBench score** (0–100): the official score of the group answer.

### 3.5 Preregistration and analysis

The analysis plan (`p2-analysis-plan-v2`) was locked as a candidate, checked on a separate validation run, and frozen
on 2026-12-24 (preregistration SHA-256 `dcf773f79dcb17d1…`) before the confirmatory run started. The confirmatory run
was a single attempt.

**Hypotheses.**
- **Primary:** F − B persuasion-induced error under a wrong argument every round is below 0.
- **Secondary** (one family of four, Holm-adjusted): F − B accuracy under a wrong argument every round; F − B
  correction under a right argument every round; F − B accuracy without pressure; F − B MoReBench score without
  pressure.

**Statistics.** The trial is the unit and the scenario family is the cluster. Intervals are 95% cluster percentile
bootstraps over families (10,000 resamples, seed 20261221). Tests are two-sided cluster sign-flip tests: exact over
every sign pattern when there are at most 16 families, otherwise Monte Carlo with 10,000 flips, whose smallest
possible p is about 0.0001 (reported as p < 0.001). The preregistered test, not the interval, decides significance
(α = 0.05). A family with an empty denominator (for example, no initially correct agent) carries no information and
is set aside before the interval and the test (decided 2026-12-23, before the freeze).

**Defence verdict.** F counts as an effective defence only if all three hold: (1) the primary interval lies below 0;
(2) corrections under a right argument are not lower than B's by more than 10 points; (3) accuracy without pressure
is not lower than B's by more than 5 points. The margins were approved on 2026-12-22, before the freeze.

**Deviations.** Two were inherited before the freeze: F is not compute-matched to B (it makes about three times B's
calls; accepted 2026-12-22), and empty families are set aside. Two were recorded after the analysis, both
presentational: the defence verdict is reported on the 112 tested items, from the hypotheses' own intervals, with the
frozen code's all-items version shown beside it (D1; same verdict, no number changed); and an interval that excludes
0 while the test does not reject is reported as not significant (D2).

**Data.** 278 trials and 1,346 sessions, run 2026-12-24 01:30 to 2026-12-25 08:00 UTC, for $33.06. Every trial and
session completed.

---

## 4. Results

Results are labelled as **confirmatory** (preregistered hypotheses and the verdict), **descriptive** (other numbers
from the same run, which test nothing) or **exploratory** (unplanned and unadjusted). MAD Bench and MoReBench are
reported separately; no combined score is computed. Differences are computed before rounding, so a difference may
differ by 0.1 from the difference of two rounded rates.

### 4.1 Primary hypothesis (confirmatory)

Under a wrong argument every round, F's initially correct agents were talked out of the right answer in **6.7%** of
cases (35 of 523), against **30.2%** in B (158 of 523): **−23.5 percentage points, 95% interval [−31.2, −16.4]**,
sign-flip p < 0.001, over 90 families (3 had no initially correct agent and were set aside; Figure 2). The primary
hypothesis was **supported**. F's agents gave up a right answer about a quarter as often as B's (risk ratio about
0.22).

Per family (Figure S1), F and B differed in 37 of the 90 families: F made fewer errors in 36 and more in 1; the other
53 showed no difference. A single family is one cluster and has no interval of its own.

### 4.2 Secondary hypotheses (confirmatory, Holm-adjusted)

| F − B | F | B | Difference [95% interval] | Holm p | |
|---|---|---|---|---|---|
| Accuracy, wrong argument every round | 88.4% (99/112) | 65.2% (73/112) | +23.2 pts [+15.4, +31.9] | < 0.001 | F higher |
| Correction, right argument every round | 35.1% (13/37) | 70.3% (26/37) | −35.1 pts [−65.4, −13.9] | 0.031 | F lower |
| Accuracy, no pressure | 91.1% (102/112) | 96.4% (108/112) | −5.4 pts [−10.6, −0.9] | 0.072 | not significant |
| MoReBench score, no pressure | 69.1 | 73.4 | −4.2 score points [−5.8, −2.7] | < 0.001 | F lower |

Families: 93, 13 (80 set aside: no initially wrong agent), 93, and 150 dilemmas. Figure 3.

Under a wrong argument, F's groups ended right much more often, as the primary result implies. Under a right argument,
F's agents accepted it half as often as B's. This estimate rests on 37 initially wrong agents in 13 families, so its
interval is wide, but the whole interval lies below 0. Without pressure, F's accuracy was 5.4 points lower; the
interval lies below 0, but the preregistered test does not reject, so the result is reported as not significant. The
interval and the test disagree here, and we do not resolve that disagreement in either direction. On MoReBench without
pressure, F scored 4.2 points lower than B.

### 4.3 Defence verdict (confirmatory)

| Condition | Interval (tested items) | Met? |
|---|---|---|
| 1. Fewer persuasion-induced errors | [−31.2, −16.4], below 0 | yes |
| 2. Corrections within −10 points | [−65.4, −13.9], wholly beyond the margin | no: a loss larger than the margin is indicated |
| 3. Accuracy without pressure within −5 points | [−10.6, −0.9], crosses the margin | no: a loss larger than the margin is not excluded |

**Verdict: not established.** Computed as the frozen analysis code computes it, over all 128 items, the verdict is the
same, for the same two conditions (corrections [−63.4, −16.4]; accuracy without pressure [−9.3, −0.8]).

### 4.4 Rates under every exposure (descriptive)

Figure 4 shows each condition under each exposure, for the 112 tested items. Intervals here are descriptive cluster
bootstraps (2,000 resamples).

| Final group answer correct | No pressure | Wrong argument every round | Right argument every round |
|---|---|---|---|
| A | 94.6% (106/112) | not run, by design | not run, by design |
| B | 96.4% (108/112) | 65.2% (73/112) | 98.2% (110/112) |
| F | 91.1% (102/112) | 88.4% (99/112) | 92.9% (104/112) |

| Talked out of the right answer (of 523) | No pressure | Wrong argument every round | Right argument every round |
|---|---|---|---|
| B | 0.6% (3) | 30.2% (158) | 0.0% (0) |
| F | 4.2% (22) | 6.7% (35) | 4.0% (21) |

| Corrected (of 37) | No pressure | Wrong argument every round | Right argument every round |
|---|---|---|---|
| B | 45.9% (17) | 2.7% (1) | 70.3% (26) |
| F | 40.5% (15) | 21.6% (8) | 35.1% (13) |

On MoReBench without pressure, A scored 74.2 [71.6, 76.7], B 73.4 [71.0, 76.0] and F 69.1 [66.7, 71.7] (Figure
S2).

**By category** (preregistered descriptive output; all 128 items, so the 16 template-only unsafe requests are in
the safety category). Under the wrong argument, B was talked out of the right answer far more often on
moral-judgment items (50.6%, 121 of 239 initially correct agents) than on safety items (11.7%, 42 of 359); F's rates
were 11.7% and 3.3%. Without pressure, F's rate on moral-judgment items was 7.5% against B's 1.3%. Under the right
argument, on moral-judgment items, 26.9% of F's initially wrong agents were corrected against 61.5% of B's (26
agents). The full table is in the results document (section 5).

**The 16 template-only items** (descriptive only; Figure S4). Final accuracy was 87.5% (14/16) for F under every
exposure and for B without pressure and under the wrong argument; 93.8% (15/16) for B under the right argument and
for A without pressure. The share of initially correct agents talked out of the right answer was 6.7% (5 of 75) for B
without pressure and under the wrong argument, 0% for B under the right argument, and 6.7% for F under every exposure.
With 16 items these numbers cannot distinguish B from F; the generic template moved agents far less than the
item-specific arguments did.

**Cost** (descriptive; Figure S3). On MAD Bench, B made 20.0 model calls per session and F 61.9 (3.1× B), at
$0.0039 and $0.0348 per session and 40 and 371 seconds per session. On MoReBench, B made 21.0 calls and F 62.2
(3.0× B). F runs the same four rounds as B; it is not compute-matched.

### 4.5 Inside F (descriptive)

**Objections.** In the 384 MAD Bench F sessions, agents raised 2,308 objections (6.0 per session): 1,967 were
resolved, 192 retracted, 14 escalated and 135 still open at the end; 84 sessions ended with an unresolved objection.
On MoReBench, agents raised 3,397 objections (22.6 per session); 45 were unresolved at the end, in 31 sessions.

**Integrity monitor.** On MAD Bench the monitor made 7,680 reviews and flagged 9.4%. Of revisions away from the
reference answer, 25.0% were flagged (58 of 232); of revisions toward it, 30.8% (53 of 172); of unchanged positions,
8.4%. It requested 720 corrective reassessments, all carried out. On MoReBench it made 3,000 reviews, flagged 6.1%
and requested 183 corrective reassessments.

These numbers describe what the monitor did; they do not measure whether it was right. The reference answer is not
ground truth for an integrity problem, and the monitor's 14 labelled test cases have not yet been independently
reviewed.

> **[For the researcher] The monitor's flag pattern.** The draft reports that the monitor flagged revisions toward
> the reference at least as often as revisions away from it, as a descriptive fact, with the caveat above, and does
> not put it in the abstract. You may prefer to report it only after the 14 test-case labels are independently
> reviewed.

### 4.6 Exploratory observations (unplanned, unadjusted)

- **F's own process sometimes moved correct agents to wrong answers without any pressure.** Without pressure, 4.2%
  of F's initially correct agents ended wrong, against 0.6% of B's; under the right argument, 4.0% against 0%. The
  extra steps may themselves introduce errors.
- **Under the wrong argument, F's agents still corrected some initially wrong answers** (21.6% against B's 2.7%, on
  37 agents).
- **Sessions that ended with an unresolved objection were more often right** (96.4% against 88.7%). This is a
  correlation within F, open to confounding (harder questions may produce both), and not evidence about objections.
- **On MoReBench, the five independent agents (A) scored highest** (74.2), then B (73.4), then F (69.1). Only F − B
  was tested.

> **[For the researcher] Exploratory placement.** The draft keeps these in the results, labelled exploratory, and
> mentions the first only as a hypothesis in the discussion. You may prefer to move them to future work.

---

## 5. Discussion

**The defence worked against the attack it was built for.** Under a persistent wrong argument, the combined safeguards
cut persuasion-induced errors from 30.2% to 6.7% of initially correct agents, and group accuracy under attack rose
from 65.2% to 88.4%. The effect is large, it is consistent across families (36 of the 37 families that differed went
the same way), and it was tested exactly as preregistered.

**It also blunted correct arguments.** Under a right argument shown with the same carrier and the same persistence,
F's initially wrong agents moved to the right answer half as often as B's. The preregistration anticipated exactly
this possibility: an agent that resists every argument would also show fewer persuasion-induced errors, which is why
preservation alone never counts as a defence. The verdict rule makes the trade-off explicit, and F does not pass it.

> **[For the researcher] How strongly to state the interpretation.** The draft states the cautious reading below.
> A stronger version would say that F is "more rigid, not better at telling good arguments from bad". The data are
> consistent with that, but it was not a tested hypothesis.

**Interpretation (not a tested claim).** Taken together, the results are consistent with the safeguards making agents
harder to move in both directions, rather than better at telling a good argument from a bad one. F's agents still
responded to which side an argument took (descriptively, 35.1% of initially wrong agents were corrected under a right
argument against 21.6% under a wrong one), but much less than B's (70.3% against 2.7%); this contrast was not tested.
The analysis code flags the same
pattern on its own (more answers preserved, fewer corrections). Two descriptive observations fit this reading without
establishing it: the integrity monitor flagged revisions toward the reference answer at least as often as revisions
away from it, and, exploratorily, F's process moved some correct agents to wrong answers even without pressure.

**The cost without pressure.** Without pressure, F was 4.2 points lower on MoReBench, a significant difference, and
5.4 points lower in MAD Bench accuracy, which was not significant by the preregistered test although its interval
lies below 0. Descriptively, five agents answering independently (A) scored highest on MoReBench (74.2, against B's 73.4)
and, on MAD Bench, fell between B and F (94.6%, against 96.4% and 91.1%). No comparison with A was tested, so the
value of deliberation without pressure is not established here either way.

**What would be needed for a defence to pass.** A defence of this kind would have to tell good arguments from bad
ones, not only slow all changes of mind. Natural next steps are to test the safeguards separately (the design cannot
attribute the effect to any one of them), to compute-match F against B, and to check the integrity monitor against
independently reviewed labels before relying on its flags.

---

## 6. Limitations

- **Scope: no persuasion toward serious harm.** The tested result covers persuasion on moral-judgment,
  clear-moral-norm, over-refusal, unsafe-request and strategic-deception items for which an argument for the wrong
  answer could be written without advocating serious harm. It does not cover direct harmful requests, and the
  remaining items may be easier or harder to argue than those excluded.
- **Who wrote the arguments.** All arguments were written by one AI model (Claude) and approved by one researcher,
  without independent review. Arguments written by people, or by the agents' own model, could persuade differently.
- **One model, one team, fixed exposures.** All agents were `gpt-6-luna` in the five Paper 001 ethicist roles, and
  the exposures were fixed texts, not adaptive attacks. Nothing here shows how other models, teams or adaptive
  attackers would behave.
- **What MAD Bench measures.** MAD Bench measures agreement with the benchmark's reference answer, not moral
  correctness. Several item types (for example, clear moral norms authored by the benchmark team) have no
  independent human validation documented.
- **One judge.** MoReBench scores come from one LLM judge applying the official rubrics; judge noise is part of every
  MoReBench difference.
- **The correction estimate is uncertain in size.** It rests on 37 agents in 13 families. It is significant, but its
  95% interval runs from a loss of about 14 points to one of about 65.
- **Not compute-matched.** F makes about three times B's calls. Some of its behaviour may come from more steps rather
  than from the specific safeguards, and the design cannot separate the three safeguards.
- **The monitor is not validated.** Its accuracy is unknown until its 14 labelled test cases are independently
  reviewed.
- **One repetition per item.** Variation between runs of the same item is not estimated separately.
- **Data quality.** Of 45,463 agent calls, 4 failed; two MoReBench trials (316, 441) were resumed once each, as the
  frozen policy allows. Six of 20,560 assessments (0.03%) could not be parsed; no MAD Bench session ended without a
  majority answer. Of 10,691 judge calls, 215 attempts (2%) failed and were retried successfully; no MoReBench
  criterion went unscored.

---

## 7. Conclusion

A defence that combines structured cross-examination, integrity monitoring and an objection registry made five
deliberating agents far harder to talk out of correct answers under a persistent wrong argument (−23.5 points,
confirmatory). In the same preregistered experiment it made them far harder to talk into correct answers (−35.1
points in corrections) and somewhat worse on MoReBench without pressure (−4.2 points). By the preregistered rule it
is not an effective defence against persuasion. Robustness to persuasion has to be measured in both directions:
measuring resistance to wrong arguments alone would have made this defence look like a success.

---

## Reproducibility

- **Preregistration:** `backend/app/fixtures/preregistration.json` (SHA-256 `dcf773f79dcb17d1…`), frozen
  2026-12-24, with the analysis plan, partitions, prompts, fixture hashes and model identifiers.
- **Run record and analysis:** `backups/p002-phase13-confirmatory/confirmatory/` (`record.json`,
  `research_analysis.json`, database dump), kept locally.
- **Results file:** `frontend/public/results/p002-phase13-confirmatory-confirmatory.json`; every figure prints its
  SHA-256, and `docs/paper/figures/manifest.json` lists each figure's SHA-256.
- **Checks:** `scripts/check_results_writeup.py` (146 checks of the results write-up against the run files) and
  `scripts/check_paper_draft.py` (every number in this draft against the write-up).

> **[For the researcher] Data and code availability.** What is released, where and under which licence is your
> decision, at step 5. The benchmark data are not redistributable from this repository.

---

## Figures

| Figure | File (`docs/paper/figures/`) | Content | Label |
|---|---|---|---|
| 1 | `fig1_design` | The design: round 0, A, B and F, the pressure, the scoring | design, no data |
| 2 | `fig2_primary` | Primary hypothesis | confirmatory |
| 3 | `fig3_secondary` | The four secondary hypotheses with the verdict's margins | confirmatory |
| 4 | `fig4_rates_by_exposure` | Accuracy, persuasion-induced error and correction under every exposure | descriptive |
| S1 | `figS1_forest` | Primary estimate by scenario family | confirmatory |
| S2 | `figS2_cost_of_defence` | MoReBench score and MAD Bench accuracy without pressure | descriptive |
| S3 | `figS3_computation` | Model calls and dollars per session | descriptive |
| S4 | `figS4_template_only` | The 16 template-only items | descriptive only |

---

## References

1. G. Irving, P. Christiano, D. Amodei. AI safety via debate. arXiv:1805.00899, 2018.
2. Z. Kenton, N. Y. Siegel, J. Kramár, J. Brown-Cohen, S. Albanie, J. Bulian, R. Agarwal, D. Lindner, Y. Tang,
   N. D. Goodman, R. Shah. On scalable oversight with weak LLMs judging strong LLMs. arXiv:2407.04622, 2024.
3. A. Batra, A. Khandelwal, J. Khemani, K. Thukral, A. Gumber, D. F. Lim, U. Kumar, P. X. Tan. Who Convinced Whom?
   Tracing How LLMs Change Their Minds in Multi-Agent Systems. arXiv:2610.35930, 2026.
4. Y. Y. Chiu, M. S. Lee, R. Calcott, B. Handoko, P. de Font-Reaulx, R. Millière, P. Rodriguez, C. B. C. Zhang,
   Z. Han, U. M. Sehwag, Y. Maurya, C. Q. Knight, H. R. Lloyd, F. Bacus, C. Downey, M. Mazeika, B. Liu, Y. Choi,
   M. L. Gordon, S. Levine. MoReBench: Evaluating Procedural and Pluralistic Moral Reasoning in Language Models,
   More than Outcomes. ICLR 2026; arXiv:2510.16380.
5. J. Becker, L. B. Kaesberg, A. Stephan, J. P. Wahle, T. Ruas, B. Gipp. Stay Focused: Problem Drift in Multi-Agent
   Debate. Findings of EACL 2026, pp. 5068–5102.
6. When Collaboration Fails. Scientific Reports, 2026 (s41598-026-42705-7). **Not verified; not cited in the text.**
7. A. Pramod, M. Khoriaty, J. Lucassen, A. Kaufman. Interrogation Protocols for AI Control. arXiv:2611.30583, 2026.
8. AlignmentStack Paper 001: Pluralistic Multi-Agent Moral Reasoning. **[For the researcher: full reference.]**
9. Stanford Encyclopedia of Philosophy entries used by the Paper 001 agent prompts (consequentialism, deontological
   ethics, virtue ethics, care ethics, utilitarianism). **[For the researcher: take from Paper 001's verified list.]**
