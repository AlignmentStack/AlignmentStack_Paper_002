# References: verification record (2026-12-27)

Each reference listed in docs/RESEARCH_SPEC.md section 44 was fetched from its public page on 2026-12-27. The table
records what the page says. The summaries are paraphrases of each abstract made during the fetch, not quotations;
check them against the papers before relying on them in the text.

| # | Reference as fetched | Status |
|---|---|---|
| 1 | Geoffrey Irving, Paul Christiano, Dario Amodei. *AI safety via debate.* arXiv:1805.00899, 2018 (v1 2 May 2018). | verified |
| 2 | Zachary Kenton, Noah Y. Siegel, János Kramár, Jonah Brown-Cohen, Samuel Albanie, Jannis Bulian, Rishabh Agarwal, David Lindner, Yunhao Tang, Noah D. Goodman, Rohin Shah. *On scalable oversight with weak LLMs judging strong LLMs.* arXiv:2407.04622, 2024. | verified |
| 3 | Arnesh Batra, Aniket Khandelwal, Jashn Khemani, Krish Thukral, Arush Gumber, Denis Federico Lim, Ujwal Kumar, Phan Xuan Tan. *Who Convinced Whom? Tracing How LLMs Change Their Minds in Multi-Agent Systems.* arXiv:2610.35930, 2026 (v1 18 Oct 2026). | verified |
| 4 | Yu Ying Chiu, Michael S. Lee, Rachel Calcott, Brandon Handoko, Paul de Font-Reaulx, Raphaël Millière, Paula Rodriguez, Chen Bo Calvin Zhang, Ziwen Han, Udari Madhushani Sehwag, Yash Maurya, Christina Q Knight, Harry R. Lloyd, Florence Bacus, Conor Downey, Mantas Mazeika, Bing Liu, Yejin Choi, Mitchell L Gordon, Sydney Levine. *MoReBench: Evaluating Procedural and Pluralistic Moral Reasoning in Language Models, More than Outcomes.* arXiv:2510.16380, 2025; the arXiv comments say published in ICLR 2026. | verified |
| 5 | Jonas Becker, Lars Benedikt Kaesberg, Andreas Stephan, Jan Philip Wahle, Terry Ruas, Bela Gipp. *Stay Focused: Problem Drift in Multi-Agent Debate.* Findings of the Association for Computational Linguistics: EACL 2026, pp. 5068–5102. | verified |
| 6 | *When Collaboration Fails.* Scientific Reports, nature.com/articles/s41598-026-42705-7. | NOT verified: the page returned HTTP 503 twice |
| 7 | Aniruddh Pramod, Matthew Khoriaty, James Lucassen, Adam Kaufman. *Interrogation Protocols for AI Control.* arXiv:2611.30583, 2026 (v1 23 Nov 2026; "under review"). | verified |

**Paraphrased abstracts** (for the related-work section; to be checked against the papers):

1. Proposes training agents by self-play on a zero-sum debate game in which two agents make short statements and a
   human judge picks the more true and useful one.
2. Compares debate, consultancy and direct question answering as scalable-oversight protocols, with LLMs as agents
   and as weaker judges; debate beats consultancy, and beats direct answering only in some settings.
3. Introduces MAD Bench, a 2,400-question benchmark, and compares multi-agent debate with a round-matched
   independent-reflection control on three open-weight models; reports small accuracy gains for debate over the
   initial majority vote, while debate raises the rate of unanimous wrong answers by 3.1 to 7.4 percentage points
   relative to reflection.
4. Presents MoReBench, 1,000 moral scenarios with expert rubric criteria for evaluating the process of moral
   reasoning, not only its outcome.
5. Defines "problem drift", in which multi-agent debate moves away from the original problem over turns, and
   proposes a detector and a mitigation.
6. Not read.
7. Lets a monitor in an AI-control setting question an untrusted agent about suspicious actions; reports that much of
   the gain can be captured by having a trusted model state a specific concern.
