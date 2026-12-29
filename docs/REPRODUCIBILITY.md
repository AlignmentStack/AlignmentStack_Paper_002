# Reproducing Paper 002

The minimal workflow reproduces statistics from public cluster totals and eight vector figures from public
summaries. It does not regenerate model answers, rejudge answers, audit transcripts, or rescore benchmark items.
No database, Docker, benchmark files, model API key or paid inference is needed.

## Environment and retrieval

Supported: Linux, Python 3.12–3.14. Tested clean environment: Python 3.14.4. The downloader and released verifier
use only Python's standard library; figures require NumPy 2.5.5 and Matplotlib 3.11.2. Other operating systems
were not tested. Setup and downloads need internet access; subsequent commands can be fully offline.

```bash
python3 -m venv reproduction_env
source reproduction_env/bin/activate
python -m pip install -r scripts/requirements.txt
python scripts/get_data.py
python scripts/reproduce.py
```

`get_data.py` retrieves the version-specific record, not a moving “latest” DOI:
[10.5281/zenodo.25727766](https://zenodo.org/records/25727766), version 1.0.0.
Filename: `AlignmentStack_Paper_002_Data_v1.0.zip`; size 17,783 bytes.
SHA-256: `ee9e1bde016c236d9fa9aa185f12e3157b0ef5048ba26ea1671bc3a58ae58530`.
MD5 published by Zenodo: `f1f101ce346a77f39590bc7e00711c74`.

The ZIP is verified before extraction or script execution. Extraction validates an exact eight-file allowlist,
rejects traversal, duplicate members, symlinks, Windows-style paths and excessive expansion, and stages files
before exposing the dataset directory. Existing release files are reused only if byte-identical; unrelated
existing files are not overwritten. A modified cached ZIP causes failure rather than automatic replacement.

For offline use, transfer the ZIP and install plotting dependencies beforehand:

```bash
python scripts/get_data.py --archive /path/to/AlignmentStack_Paper_002_Data_v1.0.zip
python scripts/reproduce.py --archive /path/to/AlignmentStack_Paper_002_Data_v1.0.zip --output reproduced-offline
```

Use `--data-dir /path/to/cache` for a different cache. `replication_data/` and `reproduced/` are ignored by Git.
Reproduction refuses an existing output directory. `reproduced-offline/` is an example custom path and is not
covered by the default ignore rule; keep custom output outside the repository or add a local exclusion.

## Verification and outputs

The wrapper verifies the archive and its internal SHA256SUMS, copies the release into a fresh output directory,
runs the released `verify.py` with assertions enabled, and runs the released `figures.py` without modification.
Expected final message: `PASS: released statistical checks; eight vector figures` followed by the output path.

Expected outputs under `reproduced/`:

| File | Meaning |
|---|---|
| `verify.log` | Five estimates, intervals, raw tests, Holm results and PASS message |
| `figures.log` | Figure generator output; empty is normal |
| `figures/figure_01.pdf` … `figure_08.pdf` | Design, primary, secondaries, rates, families, benign performance, resources, template items |
| `reproduction.json` | Python version, numerical results, exploratory arithmetic and generated PDF hashes |
| Eight released files | Verified inputs copied for a self-contained output record |

Primary: F 35/523, B 158/523, difference −23.5181644 pp, interval [−31.1740891, −16.3873371] pp,
raw p = 1/10,001. Secondaries, F − B: +23.2142857 pp (Holm 0.0003999600), −35.1351351 pp
(Holm 0.03125), −5.3571429 pp (Holm 0.0719928007), and −4.2275038 score points
(Holm 0.0003999600). The combined effectiveness rule is not met.

Trials are paired through shared round zero. Inference resamples scenario families, not individual agents.
The five tests have 90, 93, 13, 93 and 150 informative clusters. Exclude zero-denominator clusters before inference.
Bootstrap: percentile order statistics at indices 250 and 9750 of 10,000 sorted draws; seed 20261221.
Sign-flip: two-sided, all sign patterns up to 16 clusters; otherwise 10,000 random patterns, seed 20261221,
with the (hits + 1)/(10,000 + 1) correction. Holm adjusts one family of four secondary hypotheses.
Preserve CSV row order to reproduce the seeded computations. Descriptive intervals in the stored summaries
used 2,000 bootstrap draws; the released verifier does not independently recompute every descriptive interval.

The explicitly exploratory baseline adjustment is `100*((35-22)-(158-3))/523 = -27.1510516` pp.
It is arithmetic on stored descriptive counts, without a new hypothesis test or confidence interval.

PDF bytes may differ by creation timestamp or plotting-library platform; compare numbers and visual content,
not cross-run PDF hashes. The manifest records hashes of the actual generated artifacts.

## Manuscript compilation

Install TeX Live with the standard LaTeX base/recommended/extra packages, Latin Modern fonts and BibTeX.
The manuscript uses standard packages and local PDF figures, without shell escape:

```bash
cd paper_002
pdflatex -no-shell-escape -interaction=nonstopmode -halt-on-error main.tex
bibtex main
pdflatex -no-shell-escape -interaction=nonstopmode -halt-on-error main.tex
pdflatex -no-shell-escape -interaction=nonstopmode -halt-on-error main.tex
```

Output: `main.pdf`, `main.bbl` and ignored intermediate files. The submission ZIP contains source, bibliography,
the generated BBL and eight vector figures. Extract it into a fresh directory and repeat these commands.
Publication figures use the released generator. Original PNG figures and their original manifest are retained
as historical artifacts and excluded from the new source archive.

## Troubleshooting and scope

Checksum failure: keep the suspect file for inspection and choose a fresh cache; do not bypass verification.
Network/proxy errors: use a separately downloaded verified ZIP with `--archive`.
Missing plotting module: activate the environment and install `scripts/requirements.txt`.
Existing output: choose another `--output`; the tool deliberately preserves it.
Assertion failure: do not use `python -O` on the released verifier; the wrapper clears `PYTHONOPTIMIZE` for it.
TeX errors: check the build log and install missing standard packages or fonts.

The original experimental infrastructure is documented separately in [EXPERIMENTAL_DESIGN](EXPERIMENTAL_DESIGN.md).
Running agent generation, monitor calls, corrective reassessment, aggregation and rubric judging requires model
API access and can incur costs. Those operations are outside reproduction and were not run for publication preparation.
