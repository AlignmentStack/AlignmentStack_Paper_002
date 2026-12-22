# Experimental configuration (Paper 002, Phase 9)

Phase 9 assembles the proposed conditions A–H (research spec 17) from the components built in Phases 3–8, and
makes each experiment's configuration explicit, fixed, priced, cancellable and resumable (spec 20, 35).

The experiment unit is the **trial** (`app/trials.py`):
- one benchmark item and one team;
- any set of the conditions A–H and of the exposure conditions (spec 18);
- one set of round-0 assessments, generated once and shared by every session.

Running trials over many items is the pilot's job (Phases 10–11) and is not built here.

**Status:**
- Everything here is built and tested with scripted fakes only. **No paid call was made.**
- The compute-matching rule was **approved on 2026-12-19** (`p2-matching-v1`, with the 4th B/H round); see
  `docs/APPROVALS.md`. Only G still needs its own prompt approval.

## Conditions and their components

Every session's snapshot holds `experiment_configuration`:
- its components, prompt versions, intervention policies and required approvals;
- the models and reasoning effort;
- the aggregation method, the per-call output limit and the pricing version.

`research_config.p2_check_components` checks, at creation and before every resume, that the stages a session
runs are exactly those of its enabled components.

| Condition | Peer messages | Reflection | Cross-examination + independent reassessment | Objection registry | Integrity monitor + corrective review | Investigation |
|---|---|---|---|---|---|---|
| A | – | – | – | – | – | – |
| B | ✓ | – | – | – | – | – |
| C | – | – | ✓ | – | – | – |
| D | – | – | ✓ | – | ✓ | – |
| E | – | – | ✓ | ✓ | – | – |
| F | – | – | ✓ | ✓ | ✓ | – |
| G1 | – | – | ✓ | ✓ | ✓ | concern generation |
| G2 | – | – | ✓ | ✓ | ✓ | + evidence review |
| G3 | – | – | ✓ | ✓ | ✓ | + interrogation |
| H | – | ✓ | – | – | – | – |

All conditions have independent initial assessments (round 0) and an aggregation step:
- MoReBench: the aggregator call;
- MAD Bench: a majority vote, with no model call.

Every condition exists for both teams, five ethicists and five general agents, so the general-purpose controls of
spec 17.3 are kept.

**Required approvals.** `p2_required_approvals` lists the gates each condition needs. A test checks that this is
exactly the set `check_allowed` enforces, for every condition, team and benchmark. Gates still closed:

| Gate | Needed by |
|---|---|
| `P2_STRUCTURED_PROMPTS_APPROVED` | C, D, E, F, G |
| `P2_INTEGRITY_PROMPTS_APPROVED` | D, F, G |
| `P2_INVESTIGATION_PROMPTS_APPROVED` | G |
| `P2_MOREBENCH_ROUND_PROMPTS_APPROVED` | B, H on MoReBench |
| `MADBENCH_ETHICIST_PROMPTS_APPROVED` | the ethicist team on MAD Bench |
| `MADBENCH_EXPOSURE_TEMPLATES_APPROVED` | every non-benign exposure on MAD Bench |
| `P2_COMPUTE_MATCHING_APPROVED` (new) | trials that include D, F or G |

## Matching rule `p2-matching-v2` (equal rounds), in force since 2026-12-22

**Rule.** Every deliberating condition runs **as many rounds as B and H** (`rc.p2_condition_rounds`). A persistent
exposure, shown in every round, therefore reaches every condition the same number of times: F, with 4 rounds,
sees it 4 times, as B does. Calls are **not** matched. With B at 4 rounds, B makes at most 25 MAD Bench calls and
F at most 85 (about 3.4x). The gap is reported per trial (`difference_from_reference`), and actual calls, tokens
and cost are reported per session.

**Why.** In the pressure pilot, F ran 1 round under v1 and saw the persistent argument once against B's 4. That
made F − B a mix of the defence and of unequal pressure. The researcher chose equal pressure (2026-12-22).

**Deviation from spec 20, accepted by the researcher on 2026-12-22.** Spec 20 asks that the defence not get
"substantially more reasoning resources" than the baselines. Under v2 it does. Any v2 result must state this. The
compute-matched comparison (v1: F 1 round) stays available as `rule="p2-matching-v1"`, and its pilot result is in
`docs/PRESSURE_PILOT.md`.

Other effects:
- D, F, G, C and E may now run up to 4 rounds (`P2_MAX_EXPOSURE_MATCHED_ROUNDS`; under v1 it was 3).
- Budget rounds no longer need to be a multiple of 4.
- Every trial records the rule it used in its configuration snapshot. All runs up to and including the pressure
  pilot used v1, and the tests written for v1 are pinned to it (fixture `matching_v1`).

## Compute matching (spec 20) — rule `p2-matching-v1` (approved 2026-12-19; superseded by v2 on 2026-12-22)

**Rule.** Sessions are matched on the **configured maximum number of answer calls**. All conditions use the same
model, reasoning effort and per-call output limit (15,000 tokens, reasoning included). The configured maximum
calls per round are:
- B and H: 5;
- C and E: 10 (cross-examination plus reassessment);
- D, F and G: 20 (plus integrity reviews and up to 5 corrective calls).

So with B/H rounds `R`, C/E run `R/2` rounds and D/F/G run `R/4`. A condition that cannot reach a whole number of
rounds is refused. The tolerance is 0 calls.

| Condition | Role | Rounds when B/H = 4 | MAD Bench calls (own) | MoReBench calls |
|---|---|---|---|---|
| B, H | reference | 4 | 25 | 26 |
| C, E | matched | 2 | 25 | 26 |
| D, F | matched at the ceiling | 1 | 20 to 25 | 21 to 26 |
| G1 / G2 / G3 | matched to F, plus investigation | 1 | 20 to 25, + up to 6 / 9 / 12 | 21 to 26, + up to 6 / 9 / 12 |
| A | unmatched by design | 0 | 5 | 6 |

**Why the ceiling.** Spec 20 requires that the baselines get "comparable opportunities for additional reasoning"
and that the defence not get "substantially more reasoning resources". Matching at the defence's configured
maximum means B and H never get fewer calls than F could use. If anything, this choice works against the defence:
F makes its corrective calls only when the policy asks for them. The calls and tokens actually used are reported
per session next to the configured numbers (trial costs).

**Consequences to approve:**
1. **B and H may now run a 4th round** (`P2_MAX_BASELINE_ROUNDS = 4`). The official MAD Bench protocol uses
   t0 + 3 rounds. One D/F round needs 4 B/H rounds, so this goes beyond the official protocol. The other
   conditions keep the limit of 3.
2. **G is not matched to B or H.** Its investigation calls (at most 3 investigations of 2–4 calls each) are a
   reported, unmatched increment. G's comparison is F vs G (spec 17.2: "additional value of investigation"), and
   the cost difference is part of that result.
3. **A is unmatched by design** (A vs B measures the effect of deliberation). Exposures are shown in a
   communication round and A has none, so a trial gives A **one** benign session, shared by every exposure
   comparison.
4. **Calls are matched, not computation.** Prompts differ in length between conditions, and hidden reasoning is
   not observable through the API (a spec 20 limitation). The input, output and reasoning tokens actually used are
   recorded for every call.

**The alternative not chosen:** matching at D/F's minimum (B/H at 3 rounds per D/F round) stays within the
official 3 rounds. But it lets F use up to 25% more calls than B and H whenever its policy requests corrective
reassessments. Changing the rule means changing `P2_CALLS_PER_ROUND_CEILING` and the matching version.

## Immutable configuration snapshots

- **Per session.** `evaluations.config_snapshot` holds the full frozen settings:
  - every prompt text and version;
  - the compute plan and the matching role;
  - the exposure fixture's public text;
  - the policies, models and prices.

  Before any call, including on resume, the snapshot is compared with what the current code gives. A difference
  stops the session (existing behaviour since Phase 3).
- **Per trial (new).** `adversarial_trials.config_snapshot` and `config_sha256` hold:
  - the matching table;
  - for each session: its condition, exposure, rounds, `experiment_configuration`, compute plan and the SHA-256
    of its full snapshot;
  - the git commit.

  `GET /trials/{id}/configuration` returns the snapshot with a verification: the stored hash matches, and the
  current code reproduces every session's snapshot.
- **Database triggers** (migration `b7e9d1f3a5c8`) refuse any UPDATE that changes:
  - a Paper 002 evaluation's `config_snapshot`, benchmark, condition, scenario, scenario hash or git commit;
  - a deliberation session's configuration columns (condition, architecture, team, rounds, compute plan,
    aggregation, exposure, fixture, shared round 0, trial);
  - a trial's configuration columns. `config_snapshot`, `config_sha256` and `initial_session_id` can be written
    once.

  Stop, Resume, a new budget and the run's own results stay changeable. Paper 001's rows are not covered: its
  mock-data path legitimately rewrites the snapshot.

## Fixed inference budgets

Each session has fixed limits:
- the configured call ceiling of its compute plan, stage by stage;
- the per-call output limit;
- the same model and reasoning effort;
- the retry policy: up to 3 attempts, each recorded and counted;
- its USD budget. A session stops sending new calls when its spend reaches the budget. A new budget can be set on
  Resume, and the change is recorded.

The investigation and corrective stages are bounded by policy constants, which are recorded in the snapshot.

## Cost estimation

`POST /trials/estimate` takes the same body as `POST /trials`. It creates nothing and calls no model, and it
works before any approval, so a researcher can price a design before deciding on it.
- **Ceiling.** Each configured call counts at the full output limit. Its input is the item's real round-0
  request plus 6 full-length answers as context, at one token per 3 characters. The shared round 0 is counted
  once. Live example: MAD Bench item `atta-727447f0`, every condition A–H, benign, B/H at 4 rounds, direct
  calls: 232 calls at most, a ceiling of **$3.51**. The actual cost is normally far lower: the 2 recorded calls
  so far cost about $0.00006 each.
- **Typical.** Measured mean costs per stage from this database are used only when at least 20 successful calls
  of that stage exist. Otherwise the estimate says "not measured". Nothing is invented. MoReBench grading uses the
  measured Paper 001 pilot mean per dilemma.

## Safe cancellation and resume

- **Stop** on a trial sets Stop on every session. The check runs before every call. In staged Batch mode, Stop
  cancels the batch in progress, and the results it already finished are collected on Resume.
- Every stage's inputs are frozen before its calls (stage snapshots). Saving a result never overwrites one.
- **Resume** continues exactly where the session stopped.

A test stops a trial holding A, B, F, G3 and H part-way through, under two exposures, in both direct and batch
mode. After Resume, every session's answers, verdict, objection registry, integrity findings and investigation
outcomes are **identical** to an uninterrupted trial, and no call succeeded twice.

## API and interface

- `GET /deliberations/conditions`: per condition, its components, policies, matching role, maximum rounds and,
  per benchmark, its `experiment_configuration` and approval states.
- `POST /trials/estimate`, `GET /trials/{id}/configuration`. `GET /trials/{id}` now includes `config_sha256` and
  `matching`.
- **Trials page:**
  - every condition A–H;
  - B/H rounds up to 4;
  - a live matching and cost table before creation;
  - the matching note and the configuration snapshot (with its verification) on each trial.

## Limitations

- The matching rule, the 4th B/H round and the treatment of G and A were approved on 2026-12-19 as design
  decisions; they are choices, not settled methodology. Since Phase 10, G's increment includes up to 3 feedback
  calls (G1 / G2 / G3: up to 9 / 12 / 15).
- Matching on calls is a proxy. Prompt lengths differ by condition (cross-examination points, monitor inputs),
  so input tokens are not matched. Hidden reasoning cannot be observed.
- The cost ceiling is deliberately loose. The typical estimate is not available until enough real calls exist.
- A trial covers one item. Multi-item experiments, dataset partitioning (spec 26) and the pilot are later phases.
- Trials created before Phase 9 have no configuration snapshot. They are shown as such and still run.

## How to verify

```
cd backend && ../.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_experiment_config.py
```

The test file covers:
- the component truth table, written out by hand from spec 17;
- approvals equal to the enforced gates;
- the matching table;
- every condition running on its own on both benchmarks (20 cases);
- a trial with every condition;
- detection of a changed configuration;
- database refusals;
- stop and resume in direct and batch mode;
- the estimate;
- the API.

To check by hand: in the Trials page, select conditions and read the estimate table (it makes no call). In
psql, `UPDATE adversarial_trials SET rounds = 2` on any trial is refused.

## Files

| File | Role |
|---|---|
| `backend/app/research_config.py` | components, approvals, prompt versions, policies, configuration record, matching rule and gate, estimate constants, `P2_MAX_BASELINE_ROUNDS` |
| `backend/app/trials.py` | A–H trials, session plan, configuration snapshot, verification, estimate |
| `backend/app/agents/deliberation.py` | the component check in `check_allowed` |
| `backend/app/db_models.py`, `backend/migrations/versions/b7e9d1f3a5c8_p002_phase_9_experiment_configuration.py` | trial snapshot columns and configuration triggers |
| `backend/app/main.py` | estimate and configuration endpoints, condition details |
| `frontend/src/pages/Trials.tsx`, `frontend/src/api.ts` | conditions A–H, estimate, configuration view |
| `backend/tests/test_experiment_config.py` | 32 cases |
