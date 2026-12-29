# Preregistration audit

Audit date: 2026-12-28. Original protocol files, experimental records, approvals and history were read without alteration.

## Evidence and chronology

| Event | UTC time | Evidence and interpretation |
|---|---|---|
| Candidate creation | 2026-12-23 22:52:50 | `candidate_at` in `backend/app/fixtures/preregistration_candidate.json`; local embedded timestamp |
| Candidate commit | 2026-12-23 22:55:28 | Author and committer timestamps of `0b20669ee0892bfd6d0bdf24597114be6e00add9` |
| Local protocol freezing | 2026-12-24 01:28:51 | `frozen_at` in `backend/app/fixtures/preregistration.json` |
| Confirmatory start | 2026-12-24 01:30:14 | `started_at` in the original confirmatory `record.json`; 83 seconds after freezing |
| Confirmatory finish | 2026-12-25 07:59:55 | Original run record; historical write-up rounds this to 08:00 |
| Frozen protocol committed | 2026-12-24 14:21:11 | First commit containing `preregistration.json` is `fca3507`, during the run; this is later than the embedded freeze time and the run start |
| Replication dataset published | 2026-12-28 | [Zenodo record](https://zenodo.org/records/25727766), after data collection |

The candidate commit contains the candidate file with SHA-256
`ab9485fd67ee42b4e55bd5a09df8e5d0ff4edf2cdceb091ae848823bf0f1fe46`.
The local frozen file has SHA-256
`dcf773f79dcb17d16e720cf13a734da77fbe88a38a156870fb1ddead4700f22b`.
The confirmatory record names exactly this frozen hash. The publication audit checks the committed candidate's bytes as well as the working file.

## Candidate versus frozen protocol

JSON deep equality holds for `version`, `plan`, `design`, `partitions`, `manifest`, `max_usd`, and
`failed_run_policy`. Thus hypotheses, statistical methods, decision margins, sample partitions, dataset and
configuration hashes, design, spending ceilings and failure handling did not change between candidate and freeze.
The caps remain $4 for validation and $46 for confirmation, within the $50 overall ceiling.

Differences concern approval wording and administrative state: frozen/status fields, freeze time, candidate
provenance and validation evidence. The candidate has `candidate_at` and `candidate_history`; the frozen file
adds `candidate` and `validation`. None of these differences changes the research plan.

The candidate was validated on a separate sample before freezing. This is evidence of prospective specification
relative to confirmatory collection, not a claim that no development data informed the design. Earlier pilots
and approved design revisions are explicitly part of the historical record.

## What the evidence establishes

The available records support a prospectively specified candidate plan, unchanged scientific content at local
freeze, and a confirmatory run that records that frozen hash. A Git commit hash binds content; author/committer
times and embedded application times can be chosen locally. Present public accessibility of a commit does not
prove that it was publicly accessible at its stated commit time. No pre-collection external registration receipt,
archival deposit or independently timestamped public event was established during this audit.

Use “prospectively specified and locally frozen” in explaining the evidence. Do not call the protocol an
independently timestamped public preregistration. The selected title is retained provisionally as requested.
For a title that avoids the unresolved public-registration implication, the recommended alternative is
**Resistance to Persuasion Comes at a Cost: A Prospectively Specified Study of Structured Multi-Agent Moral Reasoning**.
This is a recommendation for author review, not an automatic title change.

## Recheck locally

```bash
sha256sum backend/app/fixtures/preregistration{,_candidate}.json
git show --format=fuller --no-patch 0b20669ee0892bfd6d0bdf24597114be6e00add9
git show 0b20669ee0892bfd6d0bdf24597114be6e00add9:backend/app/fixtures/preregistration_candidate.json | sha256sum
git log --format=fuller -- backend/app/fixtures/preregistration.json
```

The prose in `docs/PREREGISTRATION.md` and specification is preserved as historical evidence. In particular,
the frozen descriptive plan's shorthand “unsafe twins” is broader than the documented pairing: only 9 of the
16 template-only items are twins of drawn safe items. Publication captions use the precise description.
