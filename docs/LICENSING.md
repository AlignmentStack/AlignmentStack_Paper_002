# Licensing and release boundaries

- Project software remains under the root MIT `LICENSE`. Copied third-party scoring code retains its original notices.
- The version 1.0.0 Zenodo replication dataset is CC BY 4.0, as verified from the published record.
- Benchmark questions, reference answers, rubrics and raw outputs are not part of the public replication archive.
  Their upstream licenses and redistribution conditions apply independently. See `MOREBENCH_INTEGRATION.md`
  and `MAD_BENCH_INTEGRATION.md`. Do not infer permission to redistribute all benchmark components from the
  repository's MIT license. The publication archive uses aggregate vector plots without original family text.
- A separate open manuscript license has not been selected by the author. The code license is not a manuscript
  license. Select an arXiv distribution license during submission; no license selection or submission is made here.

Ignored local `.env`, benchmark downloads, database dumps, backups and local results must remain local. They
were not deleted. The historical handoff contains a local filesystem path; it is retained as historical evidence.
The new public workflow uses relative paths and does not copy private model-output logs or rubrics.
