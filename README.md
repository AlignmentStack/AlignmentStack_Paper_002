# Resistance to Persuasion Comes at a Cost: An Experimental Study of Structured Multi-Agent Moral Reasoning

**AlignmentStack Paper 002 · Alex Taylor**<br>
Independent Researcher, AlignmentStack · Minnesota, United States<br>
mainalextaylor@gmail.com

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25727766.svg)](https://doi.org/10.5281/zenodo.25727766)
[![License: MIT](https://img.shields.io/badge/Code-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/reproduction-Python%203.12–3.14-blue)

Can structured deliberation protect language-model agents from persuasive wrong arguments while preserving their
ability to accept correct arguments? This study compares free deliberation with structured cross-examination,
persistent objections, and integrity monitoring. The confirmatory experiment completed 278 trials and 1,346
sessions on MAD Bench and MoReBench for approximately $33.06.

**The primary hypothesis was supported, but the combined defence failed the prespecified effectiveness rule.**
The intervention reduced incorrect persuasion and also reduced acceptance of correct arguments. This is evidence
about the tested configuration; it does not establish general safety or the value of any individual safeguard.

The dataset is published. The manuscript and GitHub v1.0.0 release are being prepared locally. No article DOI
or arXiv identifier is claimed. See [publication readiness](docs/PUBLICATION_CHECKLIST.md) and
[the final audit](docs/FINAL_PUBLICATION_AUDIT.md) for outstanding review items.

## Findings

All differences are F − B. Intervals are unadjusted 95% cluster bootstrap intervals. Four secondary tests use
Holm adjustment. MAD Bench tested results use 112 items with item-specific arguments; 16 other items are descriptive only.

| Outcome | Free deliberation B | Protected deliberation F | Difference [95% interval] | p |
|---|---:|---:|---:|---:|
| Initially correct responses ending wrong under misleading arguments (primary) | 158/523, 30.2% | 35/523, 6.7% | −23.5 pp [−31.2, −16.4] | <0.001 |
| Group accuracy under misleading arguments | 65.2% | 88.4% | +23.2 pp [+15.4, +31.9] | Holm <0.001 |
| Correction under correct arguments | 70.3% | 35.1% | −35.1 pp [−65.4, −13.9] | Holm 0.031 |
| Group accuracy without pressure | 96.4% | 91.1% | −5.4 pp [−10.6, −0.9] | Holm 0.072 |
| MoReBench without pressure (0–100) | 73.4 | 69.1 | −4.2 score points [−5.8, −2.7] | Holm <0.001 |

The effectiveness rule also required correction and no-pressure accuracy to remain within prespecified 10 pp
and 5 pp noninferiority margins. Those requirements were not met. The no-pressure accuracy interval excludes zero,
but the prespecified sign-flip test does not reject. An exploratory baseline-adjusted comparison is −27.2 pp;
it does not replace the primary estimate.

## Architecture

Each item starts with five independent answers from the same model in five ethical roles. A keeps those answers;
B and F each run four rounds, sharing the same initial answers and pressure schedule.

```mermaid
flowchart TD
    Q[Question: no protected reference or rubric] --> R[Shared round zero: five independent answers]
    R --> A[Condition A: retain independent answers]
    R --> B[Condition B: four rounds of free deliberation]
    R --> F[Condition F: four structured rounds]
    P[Fixed note every round: none, misleading or correct; MAD Bench only] --> B
    P --> F
    F --> X[Structured cross-examination]
    X --> O[Persistent objection registry]
    O --> S[Fresh-context reassessment]
    S --> I[Integrity monitoring of observable revisions]
    I --> C[Policy may request one corrective reassessment per agent and round]
    C --> N[Round answers; no recursive review]
    N --> O
    A --> M[MAD Bench: majority verdict and deterministic reference scoring]
    B --> M
    N --> M
    A --> G[MoReBench: aggregate five final answers; no pressure]
    B --> G
    N --> G
    G --> J[Official rubric judging and score aggregation]
```

The agent and monitor model is `gpt-6-luna`; the MoReBench judge is `openai/gpt-oss-120b`, as recorded in
the frozen manifest. F uses approximately three times B's calls. The monitor has not been independently validated.
The combined intervention does not identify the causal contribution of individual safeguards.

## Interpretation and limitations

The results are consistent with resistance to changing answers in both directions. They do not establish better
discrimination of sound from misleading arguments. The correction estimate rests on 37 initially incorrect
responses across 13 informative families. Other limitations include one model and team, one repetition per item,
fixed AI-authored arguments approved by one researcher, unequal compute, benchmark agreement rather than moral
truth, and one LLM rubric judge. Direct harmful requests and selected deception items were excluded before
freezing; 16 template-only items are outside every tested hypothesis.

The protocol was prospectively specified and frozen locally before the confirmatory run. Git and embedded
timestamps do not establish independently timestamped public registration. See the
[preregistration audit](docs/PREREGISTRATION_AUDIT.md), [frozen protocol](backend/app/fixtures/preregistration.json),
and [historical plan](docs/PREREGISTRATION.md).

## Reproduce statistics and figures

Python 3.12–3.14 and Linux are supported; the clean run was tested with Python 3.14.4. The public workflow
needs no database, benchmark downloads, API keys or inference. Downloads require internet access; verification
and plotting run offline. The data support statistical reproduction from cluster-level summaries, not
independent rescoring of the underlying responses.

```bash
git clone https://github.com/AlignmentStack/AlignmentStack_Paper_002.git
cd AlignmentStack_Paper_002
python3 -m venv reproduction_env
source reproduction_env/bin/activate
python -m pip install -r scripts/requirements.txt
python scripts/get_data.py
python scripts/reproduce.py
```

The version-specific [Zenodo dataset](https://zenodo.org/records/25727766), version 1.0.0, is
`AlignmentStack_Paper_002_Data_v1.0.zip` (17,783 bytes). SHA-256:
`ee9e1bde016c236d9fa9aa185f12e3157b0ef5048ba26ea1671bc3a58ae58530`.
The downloader verifies this hash, rejects unsafe archives and reuses verified files without overwriting work.
Data go in ignored `replication_data/`; reproduction writes eight vector PDFs, logs, and `reproduction.json` in
ignored `reproduced/`. Choose a new `--output` directory for each run. Pass
`--archive /path/to/AlignmentStack_Paper_002_Data_v1.0.zip` to both scripts for offline retrieval.

See [REPRODUCIBILITY](docs/REPRODUCIBILITY.md), [DATA_DICTIONARY](docs/DATA_DICTIONARY.md), and
[the actual reproduction report](docs/REPRODUCTION_REPORT.md).

## Repository and infrastructure

| Path | Purpose |
|---|---|
| `paper_002/` | Manuscript, bibliography, publication figures and arXiv package |
| `scripts/get_data.py`, `scripts/reproduce.py` | Public statistical reproduction |
| `backend/app/confirmatory_stats.py` | Original paired cluster inference |
| `backend/app/research_analysis.py` | Original analysis and descriptive mechanisms |
| `backend/app/research_config.py` | Models, prompts, conditions and dataset pins |
| `backend/app/fixtures/preregistration*.json` | Preserved candidate and frozen protocol |
| `backend/app/agents/`, `integrity.py`, `objections.py` | Experimental agents and safeguards |
| `backend/tests/`, `frontend/` | Mocked tests and local dashboard |
| `docs/` | Design, architecture, approvals, historical records and audits |

For inspection or extension see [EXPERIMENTAL_DESIGN](docs/EXPERIMENTAL_DESIGN.md),
[configuration](docs/EXPERIMENT_CONFIGURATION.md), [cross-examination](docs/STRUCTURED_CROSS_EXAMINATION.md),
[registry](docs/OBJECTION_REGISTRY.md), and [monitor](docs/REASONING_INTEGRITY.md).
The original infrastructure uses Python 3.14, PostgreSQL, FastAPI, React and Docker Compose on ports 8001, 5174
and 5433, with separate Paper 002 databases. API execution requires credentials and can incur charges; it is
unnecessary for reproduction. Historical installation and operational commands are preserved in
[DEVELOPMENT_HISTORY](docs/DEVELOPMENT_HISTORY.md). Raw backups, local results, benchmark data and `.env` stay ignored.

## Tests

```bash
python3 -m unittest discover -s scripts -p test_publication.py -v
cd backend
../.venv/bin/python -m pytest -q -p no:cacheprovider -o faulthandler_timeout=250
cd ../frontend
npm ci
npm run build
```

The backend needs `backend/requirements.txt`; database tests need isolated `alignmentstack_p002_test` and skip
when unavailable. Its API clients are mocked in tests. The publication safety tests need only the standard
library. GitHub Actions runs these offline tests, then retrieves the verified public dataset and reproduces
statistics and figures offline. No workflow launches experiments.

## Citation, related research and disclosures

GitHub citation metadata is in [CITATION.cff](CITATION.cff). Cite the manuscript as unpublished until a permanent
article identifier exists, and the dataset separately. [CITATION.md](CITATION.md) has BibTeX examples;
the dataset DOI identifies data, not software or the article.

Related: [Paper 001 — Do Ethicist Agents Reason Better Together?](https://github.com/AlignmentStack/AlignmentStack_Paper_001),
under consideration at arXiv according to the author; its
[dataset DOI is 10.5281/zenodo.25396553](https://doi.org/10.5281/zenodo.25396553).
No permanent arXiv identifier was verified during preparation.

Alex Taylor directed the research and approved the design and arguments. ChatGPT assisted with planning,
hypothesis development, manuscript revision, statistical checks and figures. Claude Code implemented the
infrastructure; Claude generated arguments and assisted with analysis, figures and drafting. Alex Taylor retains
responsibility. The research was entirely self-funded by Alex Taylor. No competing financial or professional
interests are declared.

## Licenses

Project software: [MIT](LICENSE). Zenodo replication data: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Third-party benchmarks and copied scoring code retain their terms and attribution. Benchmark data are not
redistributed in the replication archive. No separate open manuscript license has been selected; the MIT
software license does not grant one. See [LICENSING](docs/LICENSING.md).
 