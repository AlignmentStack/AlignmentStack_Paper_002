# AlignmentStack Paper 002 v1.0.0 — release draft

**Status: prepared locally; do not publish before the publication checklist is resolved and approved.**

Can structured safeguards reduce persuasion-induced errors while retaining valid correction? Five ethicist
agents shared independent initial answers, then either retained them (A), deliberated freely (B), or used
structured cross-examination, persistent objections and integrity monitoring (F). B/F received equal rounds
and fixed exposures. The study completed 278 trials and 1,346 sessions: 112 tested MAD Bench items plus
16 template-only descriptive items, and 150 benign MoReBench dilemmas.

F reduced correct-to-wrong transitions under misleading arguments from 30.2% to 6.7%, difference −23.5 pp
[−31.2, −16.4], p < 0.001. It also reduced correction under correct arguments by 35.1 pp and benign MoReBench
score by 4.2 points. The primary hypothesis was supported; the combined defence failed the prespecified
effectiveness rule. Neither individual safeguards nor a general safety improvement are established.

Dataset: [10.5281/zenodo.25727766](https://doi.org/10.5281/zenodo.25727766), version 1.0.0, CC BY 4.0.
It contains cluster summaries and aggregate figure inputs, not underlying conversations or benchmark rubrics.

```bash
python3 -m venv reproduction_env
source reproduction_env/bin/activate
python -m pip install -r scripts/requirements.txt
python scripts/get_data.py
python scripts/reproduce.py
```

This requires no database, API keys or paid inference. See `docs/REPRODUCIBILITY.md` and the actual run report.
Manuscript: `paper_002/main.pdf`; source package: `paper_002/arxiv_submission.zip`.

Limitations include one model/team, fixed AI-authored arguments, unequal compute (F about three times B's
calls), 37 initially incorrect responses in only 13 families, unvalidated integrity labels, benchmark
reference agreement rather than moral truth, and one rubric judge. Prospective specification and local
freezing are supported; independent pre-collection public timestamping remains unestablished.

Paper 002 builds on the ethical roles and infrastructure of [Paper 001](https://github.com/AlignmentStack/AlignmentStack_Paper_001),
whose data DOI is 10.5281/zenodo.25396553. No permanent arXiv identifier for either article is invented here.
Code is MIT; replication data are CC BY 4.0; third-party benchmark terms remain separate. No separate open
manuscript license has been selected. Alex Taylor self-funded the work and declares no competing interests.

## Commands after review and approval

Review and stage only the files listed in `docs/FINAL_PUBLICATION_AUDIT.md`; keep local backups, benchmark
downloads, secrets and raw results untracked. Then, from the reviewed branch:

```bash
git commit -m "Prepare Paper 002 v1.0.0 publication and reproducibility package"
git push -u origin publication-preparation-v1.0.0
gh pr create --base master --head publication-preparation-v1.0.0 --title "Prepare Paper 002 v1.0.0 publication" --body-file RELEASE_NOTES.md
```

After the reviewed PR is merged, substitute the actual reviewed merge SHA in the variable below (do not
tag an unreviewed branch or a dirty tree):

```bash
git fetch origin
git switch master
git pull --ff-only origin master
git status --short
REVIEWED_COMMIT=$(git rev-parse HEAD)
git tag -a v1.0.0 "$REVIEWED_COMMIT" -m "AlignmentStack Paper 002 v1.0.0"
git push origin v1.0.0
gh release create v1.0.0 paper_002/main.pdf paper_002/arxiv_submission.zip --verify-tag --title "AlignmentStack Paper 002 v1.0.0" --notes-file RELEASE_NOTES.md
```

These commands are instructions only. No commit, push, PR, merge, tag, GitHub release or arXiv submission
was performed during preparation. The base branch is locally `master`; confirm the remote default before
executing the PR commands if repository settings change. Replace release-draft wording and add the actual
release date only when publication is authorized.
