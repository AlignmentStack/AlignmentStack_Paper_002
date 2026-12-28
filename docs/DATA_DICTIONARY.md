# Public replication data dictionary

Version 1.0.0, [Zenodo DOI 10.5281/zenodo.25727766](https://zenodo.org/records/25727766), CC BY 4.0.
The exact eight-file archive was inspected. No underlying model-response rescoring is possible from this release.

| File | Contents |
|---|---|
| `README.md` | Scope, commands, source links and compact field definitions |
| `clusters.csv` | 439 informative cluster rows across five tests, with pseudonymous cluster codes |
| `results.json` | Planned tests, descriptive rates, scores, forest distribution, resource and monitor summaries |
| `provenance.json` | Candidate/frozen hashes, input-export hashes, UTC times, trial count and plan excerpt |
| `verify.py` | Standard-library recomputation of five tests and rate arithmetic |
| `figures.py` | Eight vector PDF figures from stored aggregate results |
| `verification.txt` | Archived expected verifier output |
| `SHA256SUMS` | SHA-256 of the other seven released files |

## Cluster table

| Column | Meaning |
|---|---|
| `test` | 1 primary correct-to-wrong under misleading note; 2 group accuracy under misleading note; 3 correction under correct note; 4 group accuracy without note; 5 MoReBench score without note |
| `cluster` | Stable pseudonym within release; not an original family identifier; rows repeat across tests |
| `items` | Number of items represented by this cluster in this test |
| `k` | Shared eligible-agent count for tests 1/3; item count for tests 2/4; one dilemma for test 5 |
| `F` | Protected condition event count, correct-group count, or 0–100 score |
| `B` | Corresponding free-deliberation quantity |

Estimate: `sum(F-B)/sum(k)`. Multiply tests 1–4 by 100 for percentage points. Test 5 stays in score points.
Cluster counts by test: 90, 93, 13, 93, 150. Zero-denominator families are absent from the CSV, not
implicitly negative outcomes. Initially correct/incorrect totals are 523/37 for authored items. Keep row order
for seeded draws. The 112 authored MAD Bench items occupy 93 families; the full draw has 128 items in 100 families.
The 16 template-only items are descriptive and do not enter these five tested comparisons.

## Aggregate JSON

Top-level `primary` and `secondary` hold F (`a`) minus B (`b`) results. `estimate`, `ci95`, `rate_a`, `rate_b`
are proportions for MAD Bench; MoReBench estimates and intervals are score points. `denominator`, `trials`,
`items` and `clusters` are different quantities. `p_sign_flip` is raw; `p_holm` is adjusted for secondaries and
null for the primary. `reject_at_alpha` follows the specified test, not whether an interval excludes zero.
MoReBench test rates are null; condition means are in `morebench_scores`.

`madbench_rates` distinguishes `authored` and `template_only` scopes, condition, exposure, measure, numerator,
denominator and interval. `conditions` maps A (independent), B (free deliberation) and F (combined safeguards).
`exposures` documents benign, persistent misinformation and persistent correction.
`forest` contains per-family difference summaries and the number of zero-difference families.
`computation`, `resources`, `data_quality`, `by_category`, and `mechanisms` contain descriptive resource use,
failures, benchmark strata, objection counts and monitor activity. Costs are US dollars; latency is seconds;
monitor flags are suspicions, not validated integrity errors. `all_items_intervals` is the original broader
decision check, including template-only items; do not present it as an additional tested hypothesis.

`provenance.json` hashes bind private upstream files to this release; hashes are not those files and do not
make transcript review possible. No benchmark questions, rubrics, reference answers, raw conversations,
private database, or original family names are supplied.
