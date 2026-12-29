# Experimental design and implementation map

This document describes the completed study. Operational and approval records remain in their original files;
historical “draft” and “not yet run” statements there describe earlier states.

The frozen design used the ethicist team, conditions A/B/F, four rounds for B and F, one repetition, and direct
API requests with a $0.20 per-session budget. Five independent round-zero answers were shared by every paired
condition/exposure for an item. A retained those answers and ran only without pressure. B exchanged previous
answers freely. F combined structured cross-examination, an objection registry, and integrity monitoring.

MAD Bench: 128 items in 100 scenario families, of which 112 authored-argument items in 93 families entered
hypotheses and 16 template-only items remained descriptive. The whole direct-harmful-request stratum and six
selected deception items were excluded before freezing, as documented in the original plan. Three B/F exposures
were no pressure, a persistent misleading argument and a persistent correct argument. These were fixed,
researcher-approved fixtures, not adaptive attacks. MAD Bench groups were scored by official majority verdict.

MoReBench: 150 dilemmas without pressure; each condition's five final answers were aggregated and scored using
the official rubric and `openai/gpt-oss-120b` judge. No combined benchmark score was calculated.
Agent and monitor identifier: `gpt-6-luna`. Model settings and dataset revisions are in the frozen manifest.

F's round contains cross-examination of previous answers, fresh-context reassessment, persistent objection
updates, monitor review, and at most one requested corrective reassessment per agent. Corrective answers are
not recursively reviewed. The monitor sees observable text and evidence IDs, not protected labels or rubrics.
Validation of output schemas/evidence IDs does not validate the monitor's judgments. Its 14 case labels lack
independent review. The monitor is not an independently established source of ground truth.

## Analysis

The paired trial is the unit; scenario family is the inference cluster. Agent transitions supply numerator and
denominator counts, not independent replicates. The primary is F − B correct-to-wrong rate under persistent
misinformation, among initially correct responses. The four secondary comparisons are accuracy under
misinformation, correction under correct pressure, benign accuracy and benign MoReBench score. Bootstrap and
sign-flip inference are described in [REPRODUCIBILITY](REPRODUCIBILITY.md).

The primary supported protection. The combined effectiveness rule additionally required correction and benign
accuracy within 10 and 5 percentage-point noninferiority margins, which failed. The original code's broader
all-128-item decision check also returned “not established”; keep that descriptive check separate from the
112-item confirmatory estimates. The baseline-adjusted −27.2 pp contrast is explicitly exploratory.

B/F have equal rounds and pressure opportunities, but F used about three times the calls. Neither unequal
compute nor the individual safeguards are isolated. Correction evidence is limited to 37 responses in 13 families.

## Implementation and extension

| Component | Code / documentation |
|---|---|
| Research settings and frozen configurations | `backend/app/research_config.py`, `fixtures/preregistration.json` |
| Trial pairing and shared start | `backend/app/trials.py`, `docs/ADVERSARIAL_EVALUATION.md` |
| Structured stages | `backend/app/deliberation.py`, `agents/deliberation.py`, `docs/STRUCTURED_CROSS_EXAMINATION.md` |
| Objections | `backend/app/objections.py`, `docs/OBJECTION_REGISTRY.md` |
| Monitor and corrective policy | `backend/app/integrity.py`, `agents/integrity.py`, `docs/REASONING_INTEGRITY.md` |
| Inference | `backend/app/confirmatory_stats.py`, `research_analysis.py` |
| Original runner | `scripts/run_confirmatory.py`, `docs/CONFIRMATORY.md` |

Original system setup: copy `.env.example` to a private `.env`, install `backend/requirements.txt` in a
Python 3.14 environment, and use Docker Compose for the isolated PostgreSQL/backend/frontend stack. Ports are
5433/8001/5174; test database is `alignmentstack_p002_test`. Full historical commands are retained in
[DEVELOPMENT_HISTORY](DEVELOPMENT_HISTORY.md). Starting or resuming agent runs can incur paid API calls and is
not part of reproduction. Do not rerun frozen experiments to obtain publication outputs. An extension should
use a separate working copy, database and new protocol, preserving the original fixtures and records.

## Isolated infrastructure tests

The full mocked backend suite passed against a disposable PostgreSQL 17 container, without opening a research
database or mounting research volumes. To reproduce that software check on Linux (Docker required):

```bash
docker run --detach --rm --name p002-publication-tests --tmpfs /var/lib/postgresql/data \
  -p 127.0.0.1:55432:5432 -e POSTGRES_USER=alignmentstack \
  -e POSTGRES_PASSWORD=alignmentstack -e POSTGRES_DB=alignmentstack_p002_test postgres:17
docker exec p002-publication-tests pg_isready -U alignmentstack -d alignmentstack_p002_test
cd backend
TEST_DATABASE_URL=postgresql+psycopg://alignmentstack:alignmentstack@localhost:55432/alignmentstack_p002_test \
  ../.venv/bin/python -m pytest -q -p no:cacheprovider -o faulthandler_timeout=250
cd ..
docker stop p002-publication-tests
```

Wait for the readiness check to succeed before invoking pytest. The displayed credentials are disposable test
defaults, not research credentials. The test fixture migrates and clears only `alignmentstack_p002_test` and
refuses other database names. Actual final run: 462 passed, zero skipped, 113.09 seconds. This check is separate
from the public dataset reproduction workflow, which does not require Docker or PostgreSQL.
