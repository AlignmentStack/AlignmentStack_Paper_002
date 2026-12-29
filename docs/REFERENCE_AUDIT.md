# Reference audit — 2026-12-28

The current bibliography has no invented article identifier for either AlignmentStack manuscript. “When
Collaboration Fails” remains excluded. Original reference-verification records were retained unchanged.

| Entry | Primary source checked | Result / limit |
|---|---|---|
| Irving, Christiano, Amodei (2018), *AI safety via debate* | [arXiv:1805.00899](https://arxiv.org/abs/1805.00899) | Author order, title, year and abstract support for debate as oversight verified |
| Kenton et al. (2024), *On scalable oversight…* | [arXiv:2407.04622](https://arxiv.org/abs/2407.04622), [full text](https://arxiv.org/html/2407.04622v2) | Title, 11 authors, year, protocols and setting-dependent benefit verified |
| Batra et al. (2026), *Who Convinced Whom?* | [arXiv:2610.35930](https://arxiv.org/abs/2610.35930), [full text](https://arxiv.org/html/2610.35930v1) | Eight authors, benchmark scope and 3.1–7.4 pp excess wrong unanimity relative to reflection verified; this is a specific parsed, reference-labelled nonnumeric subset |
| Chiu et al. (2026), *MoReBench…* | [arXiv:2510.16380](https://arxiv.org/abs/2510.16380) | Title and 20-author list verified; first posted 2025, current comments say ICLR 2026. Independent proceedings entry not established; bibliography's ICLR attribution rests on authors' arXiv comments |
| Becker et al. (2026), *Stay Focused…* | [ACL Anthology](https://aclanthology.org/2026.findings-eacl.268/) | Six authors, venue, year, pages 5068–5102, abstract and DOI 10.18653/v1/2026.findings-eacl.268 verified; DOI/URL added |
| Pramod et al. (2026), *Interrogation Protocols…* | [arXiv:2611.30583](https://arxiv.org/abs/2611.30583) | Four authors, title, year and abstract support for concern articulation/interrogation verified; under review is not peer-reviewed publication |
| Sinnott-Armstrong, *Consequentialism* | [SEP](https://plato.stanford.edu/entries/consequentialism/) | Author and substantive revision year 2023 verified; supports standpoint definition, not an empirical result |
| Alexander and Moore, *Deontological Ethics* | [SEP](https://plato.stanford.edu/entries/ethics-deontological/) | Authors and revision year 2024 verified; Larry Alexander is unrelated to the project's author and preserved |
| Hursthouse and Pettigrove, *Virtue Ethics* | [SEP](https://plato.stanford.edu/entries/ethics-virtue/) | Authors and revision year 2026 verified |
| Sander-Staudt, *Care Ethics* | [IEP](https://iep.utm.edu/care-ethics/) | Author/title verified; no publication year established, correctly retained as n.d. |
| Greaves and MacAskill (2021), *The Case for Strong Longtermism* | [GPI working paper](https://www.globalprioritiesinstitute.org/wp-content/uploads/The-Case-for-Strong-Longtermism-GPI-Working-Paper-June-2021-2-2.pdf) | Authors, title, June 2021 and report number 5-2021 verified from cover |
| Taylor, Paper 001 manuscript | [repository manuscript](https://github.com/AlignmentStack/AlignmentStack_Paper_001/blob/master/paper/main.tex) | Title and Alex Taylor verified; author states currently under consideration at arXiv. Search found no permanent identifier; unpublished citation retained |
| Taylor, Paper 001 data | [Zenodo DOI](https://doi.org/10.5281/zenodo.25396553), Paper 001 README | DOI, title, Taylor, Alex creator and version 1.0.0 independently verified against the published Zenodo API record |
| Taylor, Paper 002 data | [Zenodo API record](https://zenodo.org/api/records/25727766) | Current creator Taylor, Alex; title, version, DOI, CC BY 4.0, filename and MD5 verified; archive SHA-256 measured independently |

No new empirical claim relies on an unverified reference. Full-text review was targeted to associated claims,
not a replication of the cited papers. SEP editor/publisher fields were inherited from Paper 001; author names
and revision dates were checked on the entry pages, but exact seasonal-edition citation metadata was not
independently established. No page ranges were invented for arXiv or encyclopedia entries.

GitHub Actions versions were checked against official release metadata: checkout v7.0.1 and setup-python
v7.1.0. The workflow pins their resolved commit SHAs and requests only `contents: read`.
`CITATION.cff` passed the official CFF JSON schema validation locally.
