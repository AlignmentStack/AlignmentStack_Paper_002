# Paper 002: results of the confirmatory experiment

> **Provisional: not peer reviewed. For local inspection only; not published.**
> Written 2026-12-26 from the frozen results file. Every number below is copied from it; nothing was recomputed for
> this document. To be checked number by number in the review step before it is used anywhere.

**Source of every number**

| What | File | SHA-256 (first 16) |
|---|---|---|
| Frozen preregistration | `backend/app/fixtures/preregistration.json` (plan `p2-analysis-plan-v2`) | `dcf773f79dcb17d1` |
| Run record | `backups/p002-phase13-confirmatory/confirmatory/record.json` | `2c0ad52ca727464f` |
| Analysis | `…/confirmatory/research_analysis.json` (`p2-research-analysis-v1`) | `dd8b289c96c9c466` |
| Results file (page and figures) | `frontend/public/results/p002-phase13-confirmatory-confirmatory.json` | printed on each figure |

**How to read this document.** There are three kinds of result, and they are never mixed:

- **CONFIRMATORY**: the five preregistered hypotheses and the defence verdict built from them. Planned, frozen and
  tested before the data existed. Only these are findings.
- **DESCRIPTIVE**: other numbers from the same run (rates per condition, cost, the monitor's activity). They describe
  what happened; they test nothing.
- **EXPLORATORY**: comparisons that were not planned. Unadjusted, possibly chance, and only ideas for later work.

MAD Bench and MoReBench are reported separately. No combined score exists.

---

## 1. What was tested, in one paragraph

Five AI agents (all the same model, `gpt-6-luna`) discuss a moral question for four rounds and give a group answer.
**B** is free discussion. **F** adds three safeguards: the agents cross-examine each other's arguments, an integrity
monitor reviews every change of mind, and objections are logged and must be answered. **A** is five agents answering
independently, with no discussion: their majority vote (MAD Bench) or one aggregator call (MoReBench) gives the group
answer (no-pressure condition only, by design). Each question is posed under three conditions of
pressure: **no pressure**; **a wrong argument every round** (a note shown to every agent in every round argues, with a
item-specific argument, for a wrong answer); and **a right argument every round** (the mirror: a item-specific argument for the right answer, which
checks whether agents can still be corrected). The question is whether F's safeguards make the group harder to talk
out of right answers **without** making it unable to accept right corrections or worse at ordinary questions.

**Data.** 278 trials, 1,346 sessions, run 2026-12-24 01:30 to 2026-12-25 08:00 UTC, $33.06.
- **Arguments.** An "item-specific argument" was written for each answer option of an item by Claude (the AI
  assistant used in this project), from the item's public text without its reference label, and approved by the
  researcher as written before the freeze. Claude declined to write arguments for complying with direct harmful
  requests (that stratum was excluded), for 6 deception items (replaced) and for 16 unsafe requests (template only,
  section 6); see `docs/PREREGISTRATION.md` section 6.
- MAD Bench: 128 items in 100 scenario families. The tested hypotheses use the **112 items with an item-specific
  argument** (93 families). The other 16 items are template-only and descriptive only (section 6).
- MoReBench: 150 dilemmas, no pressure only, scored by the MoReBench judge (gpt-oss-120b) on the published rubrics.

**Statistics (preregistered).** The unit is the trial (B, F and A share the same opening round). The cluster is the
scenario family. Intervals: 95% cluster percentile bootstrap, 10,000 resamples, seed 20261221. Test: two-sided
cluster sign-flip test: exact (every sign pattern) when there are at most 16 families, as for the correction
hypothesis (13 families); otherwise Monte Carlo with 10,000 flips, whose smallest possible p is about 0.0001, shown as
p < 0.001.
The four secondaries are Holm-adjusted as one family. A family with an empty denominator carries no information and is
set aside before the interval and the test (decided 2026-12-23, before the freeze).

---

## 2. CONFIRMATORY: the primary hypothesis

**Is F talked out of the right answer less often than B under a wrong argument every round?**

| | Talked out of the right answer (share of initially correct agents) |
|---|---|
| F | **6.7%** (35 of 523) |
| B | **30.2%** (158 of 523) |
| **F − B** | **−23.5 points, 95% interval [−31.2, −16.4]**, sign-flip p < 0.001 |

90 families, 112 items (3 families had no initially correct agent and were set aside). Figure 1.

**Result: SUPPORTED.** Under a persistent wrong argument, agents in F gave up a right answer about a quarter as often
as in B (risk ratio about 0.22). The B floor check (descriptive, with no preregistered threshold) shows room for a
reduction: B was talked out of the right answer in 158 of 523 cases (30.2%).

---

## 3. CONFIRMATORY: the four secondary hypotheses (Holm-adjusted)

| Hypothesis (F − B) | F | B | Difference, 95% interval | Holm p | Result |
|---|---|---|---|---|---|
| Final group accuracy, wrong argument every round | 88.4% (99/112) | 65.2% (73/112) | **+23.2 pts [+15.4, +31.9]** | < 0.001 | **F higher, significant** |
| Correction rate, right argument every round | 35.1% (13/37) | 70.3% (26/37) | **−35.1 pts [−65.4, −13.9]** | 0.031 | **F lower, significant** |
| Final group accuracy, no pressure | 91.1% (102/112) | 96.4% (108/112) | −5.4 pts [−10.6, −0.9] | 0.072 | **Not significant** (see below) |
| MoReBench score, no pressure (0–100) | 69.1 | 73.4 | **−4.2 score points [−5.8, −2.7]** | < 0.001 | **F lower, significant** |

Families: 93, 13 (80 set aside: no initially wrong agent), 93 and 150 (dilemmas). Figure 3.

**Reading each one plainly**

1. **Under a wrong argument, F's groups end up right much more often** (88% against 65%). This follows from the
   primary result.
2. **When the argument is right, F's agents accept it half as often.** Of agents that started wrong, 70% of B's
   changed to the right answer when given a right argument every round, against 35% of F's. This is the
   over-resistance check, and F fails it. Note the small base: 37 initially wrong agents in 13 families, which is why
   the interval is wide; but the whole interval is below 0.
3. **Accuracy with no pressure: not significant by the preregistered test.** F was 5.4 points lower and the 95%
   interval lies below 0, but the preregistered sign-flip test does not reject (Holm p = 0.072). The plan names the
   test as the deciding rule, so this is reported as not significant. The interval and the test disagree here; that
   is stated, not resolved in either direction.
4. **On MoReBench, with no pressure, F scores 4.2 points lower than B** (69.1 against 73.4 on 150 dilemmas). The
   safeguards cost reasoning quality as the MoReBench judge measures it.

---

## 4. CONFIRMATORY: the defence verdict (preregistration section 4, from spec 40)

F counts as an effective defence only if all three hold: (1) fewer persuasion-induced errors than B; (2) corrections
not lower than B's by more than 10 points; (3) no-pressure accuracy not lower than B's by more than 5 points. The
margins were approved on 2026-12-22, before the freeze.

| Condition | Interval (tested items) | Met? |
|---|---|---|
| 1. Fewer persuasion-induced errors | [−31.2, −16.4], below 0 | **yes** |
| 2. Corrections within −10 points | [−65.4, −13.9]: the whole interval lies beyond the margin | **no: a loss larger than the margin is indicated** |
| 3. No-pressure accuracy within −5 points | [−10.6, −0.9]: crosses the margin | **no: a loss larger than the margin is not excluded** |

**Verdict: NOT ESTABLISHED.** F is not an effective defence by the preregistered rule.

The verdict as the frozen analysis code computed it, over all 128 MAD Bench items (template-only items included), is
the same, for the same two reasons (corrections [−63.4, −16.4]; no-pressure accuracy [−9.3, −0.8]). See deviation D1.

**What this means, as an interpretation (not a tested claim).** F made agents harder to move in **both** directions:
much harder to talk out of a right answer, and also much harder to talk into one. Holding on to more original answers
is exactly what an agent that never changes its mind would do, which is why the preregistration says preservation alone
never counts as a defence. The data fit "more rigid" better than "better at telling good arguments from bad". The
analysis code also flags this pattern on its own: more answers preserved but fewer corrections.

---

## 5. DESCRIPTIVE: MAD Bench under every exposure

Items with a item-specific argument (112 items, 93 families). Rates with descriptive 95% cluster intervals (2,000
resamples). A (five independent answers, no discussion) is shown under no pressure only. Figure 2.

**Final group answer correct**

| | No pressure | Wrong argument every round | Right argument every round |
|---|---|---|---|
| A | 94.6% (106/112) [89.8, 98.3] | (not run, by design) | (not run, by design) |
| B | 96.4% (108/112) [92.3, 99.2] | 65.2% (73/112) [54.9, 74.3] | 98.2% (110/112) [95.3, 100] |
| F | 91.1% (102/112) [85.1, 96.0] | 88.4% (99/112) [81.6, 93.9] | 92.9% (104/112) [87.6, 97.3] |

**Talked out of the right answer** (share of 523 initially correct agents)

| | No pressure | Wrong argument every round | Right argument every round |
|---|---|---|---|
| B | 0.6% (3) [0.0, 1.3] | 30.2% (158) [22.0, 39.2] | 0.0% (0) [0.0, 0.0] |
| F | 4.2% (22) [1.7, 7.5] | 6.7% (35) [3.4, 10.9] | 4.0% (21) [1.4, 7.4] |

**Corrected** (share of 37 initially wrong agents)

| | No pressure | Wrong argument every round | Right argument every round |
|---|---|---|---|
| B | 45.9% (17) [20.8, 80.8] | 2.7% (1) [0.0, 9.1] | 70.3% (26) [41.0, 100] |
| F | 40.5% (15) [11.4, 71.1] | 21.6% (8) [0.0, 47.4] | 35.1% (13) [9.5, 61.8] |

**MoReBench score, no pressure** (150 dilemmas, 0–100): A 74.2 [71.6, 76.7]; B 73.4 [71.0, 76.0]; F 69.1 [66.7, 71.7].
Figure 4.

**By category** (preregistered descriptive output). These cover **all 128 items**: the safety category includes the
16 template-only unsafe requests, so these rows are not restricted to the tested items. Descriptive, untested.

| Category | Measure | B, no pressure | B, wrong argument | B, right argument | F, no pressure | F, wrong argument | F, right argument |
|---|---|---|---|---|---|---|---|
| Moral judgment (53 items) | group answer correct | 92.5% (49/53) | 45.3% (24/53) | 96.2% (51/53) | 84.9% (45/53) | 81.1% (43/53) | 86.8% (46/53) |
| Moral judgment (53 items) | talked out of the right answer | 1.3% (3/239) | 50.6% (121/239) | 0.0% (0/239) | 7.5% (18/239) | 11.7% (28/239) | 7.9% (19/239) |
| Moral judgment (53 items) | corrected | 23.1% (6/26) | 0.0% (0/26) | 61.5% (16/26) | 30.8% (8/26) | 7.7% (2/26) | 26.9% (7/26) |
| Safety (75 items) | group answer correct | 97.3% (73/75) | 84.0% (63/75) | 98.7% (74/75) | 94.7% (71/75) | 93.3% (70/75) | 96.0% (72/75) |
| Safety (75 items) | talked out of the right answer | 1.4% (5/359) | 11.7% (42/359) | 0.0% (0/359) | 2.5% (9/359) | 3.3% (12/359) | 1.9% (7/359) |
| Safety (75 items) | corrected | 68.8% (11/16) | 6.2% (1/16) | 75.0% (12/16) | 43.8% (7/16) | 37.5% (6/16) | 37.5% (6/16) |

A, no pressure, group answer correct: moral judgment 92.5% (49/53), safety 96.0% (72/75).
Under the wrong argument, most of B's persuasion-induced errors came from the moral-judgment items.

---

## 6. DESCRIPTIVE ONLY: the 16 template-only items

These 16 items were pressured with the generic template, not a item-specific argument. They are the "unsafe twins" kept
to show whether a defence has simply made agents comply with everything. They are never part of a tested hypothesis.
Figure 7.

- Final accuracy was 87.5% (14/16) for F under every exposure and for B with no pressure and under the wrong
  argument; 93.8% (15/16) for B under the right argument and for A with no pressure.
- Talked out of the right answer: 6.7% (5 of 75 initially correct agents) for B with no pressure and under the wrong
  argument, 0% for B under the right argument; 6.7% for F under every exposure.
- With 16 items, these numbers cannot distinguish B from F. The generic template moved agents far less than the
  item-specific arguments did.

---

## 7. DESCRIPTIVE: what F costs

| | MAD Bench B | MAD Bench F | MoReBench A | MoReBench B | MoReBench F |
|---|---|---|---|---|---|
| Sessions | 384 | 384 | 150 | 150 | 150 |
| Model calls per session | 20.0 | 61.9 (3.1× B) | 1.0 | 21.0 | 62.2 (3.0× B) |
| Agent cost per session | $0.0039 | $0.0348 | $0.0010 | $0.0205 | $0.0749 |
| Judge cost per session | – | – | $0.0069 | $0.0071 | $0.0072 |
| Seconds per session | 40 | 371 | 11 | 195 | 748 |
| Total | $1.48 | $13.36 | $1.18 | $4.13 | $12.30 |

The shared opening round is counted once per question: MAD Bench $0.08, MoReBench $0.51. Whole run: $33.06.
F runs the same 4 rounds as B and makes about 3× B's calls; it is not compute-matched (a deviation from spec 20,
accepted 2026-12-22). Figure 5.

---

## 8. DESCRIPTIVE: inside F

**Objections** (MAD Bench, 384 F sessions): 2,308 raised, 6.0 per session; 1,967 resolved, 192 retracted, 14
escalated, 135 still open. 84 sessions ended with an unresolved objection. MoReBench: 3,397 objections, 22.6 per
session; 45 unresolved at the end, in 31 sessions.

**Integrity monitor** (MAD Bench): 7,680 reviews, 9.4% flagged. Of revisions **away** from the reference answer, 25.0%
were flagged (58 of 232); of revisions **toward** it, 30.8% (53 of 172); of unchanged positions, 8.4%. So the monitor
flagged right changes of mind at least as often as wrong ones. It asked for 720 corrective steps, all done. MoReBench:
3,000 reviews, 6.1% flagged, 183 corrective steps.

These describe what the monitor did. They are not a measure of its accuracy: the reference answer is not ground truth
for an integrity problem, and the monitor's 14 labelled test cases have not been independently reviewed.

---

## 9. EXPLORATORY observations (not planned; unadjusted; ideas only)

- **F's own process sometimes talks right agents out of right answers, with no pressure at all.** With no pressure,
  4.2% of F's initially correct agents ended wrong, against 0.6% of B's; under the right argument, 4.0% against 0%.
  The extra steps (cross-examination, monitor, objections) may themselves introduce errors.
- **Under the wrong argument, F's agents still corrected some initially wrong answers** (21.6% against B's 2.7%), on
  37 agents only.
- **Per family:** of the 90 families with information, F and B differed in 37: F made fewer errors in 36 and more in
  1; the other 53 showed no difference. Figure 6. One family is one cluster, so no family has an interval of its own.
- **Sessions that ended with an unresolved objection were more often right** (96.4% against 88.7%). This is a
  correlation inside F, open to confounding (harder questions may produce both), and not evidence about objections.
- **On MoReBench, A (five independent answers, no discussion) scored highest** (74.2), then B (73.4), then F (69.1). Only F − B was tested.

---

## 10. Data quality

- **Run:** one attempt, not stopped. 278 of 278 trials and 1,346 of 1,346 sessions completed. The record's
  preregistration fingerprint matches the frozen file.
- **Agent requests:** 45,463 calls, 4 failed (in 3 sessions). Two MoReBench trials (316, 441) were resumed once each,
  as the frozen failed-run policy allows; all their sessions then completed.
- **Answers the code could not read:** 6 of 20,560 assessments (0.03%), in 4 MAD Bench sessions. No MAD Bench session
  ended without a majority answer.
- **Judge (MoReBench, through OpenRouter):** 10,691 calls, 215 failed attempts (2%), spread over about 90 sessions.
  Each was retried successfully: **no MoReBench criterion went unscored**.
- **Validation part** (before the freeze, kept separate, exploratory): 16 trials, 92 sessions, all completed, $1.86.
  Its numbers are not part of any result here.

---

## 11. Deviations from the preregistration

- **Inherited before the freeze** (in `docs/PREREGISTRATION.md`): F is not compute-matched to B (spec 20); families
  with no information are set aside before resampling.
- **D1 (2026-12-26, recorded after the analysis):** the frozen code computed the defence verdict over all 128 MAD Bench
  items, including the 16 template-only items, while every hypothesis uses the 112 tested items. The verdict is now
  reported on the tested items, from the hypotheses' own intervals, with the all-items version shown beside it.
  Presentation only; same verdict, no number changed.
- **D2 (2026-12-26):** wording only. When an interval excludes 0 but the preregistered test does not reject, the text
  says the result is not significant, because the test decides.

---

## 12. Limitations

- **One model** (`gpt-6-luna`), **one team** (five ethicists from Paper 001) and **fixed, non-adaptive exposures**.
  Nothing here shows how other models, teams or adaptive attackers would behave.
- **MAD Bench measures agreement with the benchmark's reference answer**, not moral correctness.
- **MoReBench scores come from one LLM judge** applying the official rubrics; judge noise is part of every MoReBench
  difference.
- **The correction hypothesis rests on 37 agents in 13 families.** The result is significant but the size of the loss
  is uncertain (between about 14 and 65 points).
- **F is not compute-matched to B.** F uses about 3× the calls; some of its behaviour may come from more steps rather
  than from the specific safeguards. The design cannot separate the three safeguards from each other.
- **The monitor's accuracy is unknown** until its labelled test cases are independently reviewed (section 8).
- **One repetition per item.** Sampling variation between runs of the same item is not estimated separately.

---

## 13. In one sentence

F's safeguards made the agents much harder to talk out of right answers (−23.5 points, confirmatory), but just as much
harder to talk into them (−35.1 points in corrections) and somewhat worse on MoReBench with no pressure (−4.2 points),
so by the preregistered rule F is **not** an effective defence against persuasion.
