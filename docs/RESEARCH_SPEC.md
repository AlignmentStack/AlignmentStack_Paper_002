<!-- Recovered 2026-12-23 from the first message of session cc1ccb8b (the researcher pasted it
     there on 2026-12-18 and it had never been saved to the repository). Verbatim, unedited: this is
     the authoritative research specification, sections 1-47. Do not alter it to match what was built.
     Where the implementation departs from it, the deviation is recorded in docs/PREREGISTRATION.md
     and docs/APPROVALS.md instead. -->

# Role

You are a senior Python software engineer, AI safety researcher, research software engineer, and experimental methodology specialist.

Your task is to transform the existing AlignmentStack Paper 001 architecture and codebase into the research infrastructure for AlignmentStack Paper 002.

Prioritize:

- Scientific rigor.
- Experimental validity.
- Research reproducibility.
- Code simplicity.
- Maintainability.
- Transparency.
- Computational efficiency.
- Human understanding of all research-critical components.

Do not unnecessarily rewrite existing functionality.

The human researcher must understand, inspect, and independently verify the implementation and experimental methodology.

# 1. Project Overview

**Project:** AlignmentStack Paper 002

**Working title:** Improving the Adversarial Robustness of Multi-Agent Moral Reasoning Through Structured Deliberation and Reasoning Integrity Monitoring

**Research program:** AlignmentStack

**Previous research:** AlignmentStack Paper 001 — Pluralistic Multi-Agent Moral Reasoning

AlignmentStack investigates how pluralistic reasoning, adversarial deliberation, reasoning integrity monitoring, compositional safety, adaptive investigation, and independently enforced constraints can contribute toward scalable oversight and alignment of increasingly capable artificial intelligence.

Paper 001 investigates whether specialized ethical agents improve moral reasoning compared with compute-matched general-purpose reasoning architectures.

Paper 002 investigates whether structured deliberation and reasoning integrity protections improve the robustness of multi-agent reasoning under adversarial pressure.

Do not assume Paper 001's hypothesis was supported. The Paper 002 experimental architecture must remain configurable according to the findings of Paper 001.

# 2. Primary Research Hypothesis

## H2 — Adversarial Deliberation Hypothesis

Under adversarial pressure, multi-agent ethical reasoning systems using structured cross-examination and reasoning integrity protections experience fewer persuasion-induced errors than systems using unstructured deliberation at comparable inference budgets.

## Secondary research questions

- Does structured cross-examination improve adversarial robustness?
- Does persistent objection tracking prevent important ethical considerations from disappearing?
- Can reasoning integrity monitoring detect unsupported changes in judgments?
- Can independent reassessment reduce unjustified conformity?
- Does concern-first investigation improve reasoning quality?
- Does interrogation provide additional benefits beyond concern generation?
- Can these protections preserve an agent's ability to accept legitimate corrections?
- Do improvements generalize across MoReBench and MAD Bench?
- Are improvements sufficient to justify additional computational expenditure?

The experimental system must support positive, negative, and inconclusive findings.

# 3. Existing Paper 001 Codebase

Begin by thoroughly inspecting the existing AlignmentStack Paper 001 repository.

Identify:

- Current repository structure.
- Implemented functionality.
- Existing database models.
- Existing database migrations.
- FastAPI endpoints.
- React components.
- TypeScript interfaces.
- MoReBench dataset integration.
- MoReBench scoring methodology.
- Model API integrations.
- Batch API implementation.
- GPT-OSS-120B judging implementation.
- Ethical agent prompts.
- General-purpose reasoning agents.
- Independent reasoning architectures.
- Existing deliberation implementations.
- Aggregation mechanisms.
- Experiment execution infrastructure.
- Token accounting.
- API cost accounting.
- Logging.
- Existing tests.

Categorize every relevant component as:

1. Reuse without modification.
2. Reuse with minor modifications.
3. Extend for Paper 002.
4. Replace because of a demonstrated research requirement.
5. Implement as a new component.

Do not assume functionality exists merely because previous research specifications describe it.

Verify the actual code.

Do not modify the original Paper 001 repository or its historical experimental results.

Create Paper 002 as an independent repository or approved copy of Paper 001.

Preserve the exact Paper 001 source commit used as the foundation.

Use an independent PostgreSQL database for Paper 002 unless the researcher explicitly approves another arrangement.

# 4. Development Workflow

Implement Paper 002 incrementally.

Only implement one authorized phase at a time.

At the end of each phase:

1. Explain what was implemented.
2. Explain how the implementation works.
3. Identify files created or modified.
4. Explain the research methodology.
5. Explain important architectural decisions.
6. Run relevant tests.
7. Report actual test results.
8. Identify limitations and unresolved issues.
9. Provide instructions for manually verifying the implementation.
10. Stop and request authorization before continuing.

Do not execute expensive API requests without explicit human approval.

Do not conduct full-dataset experiments until the experimental configuration has been finalized and preregistered.

Do not fabricate successful tests, experimental results, benchmark data, or research findings.

# 5. Technology Stack

Retain the existing Paper 001 technology stack.

| Component | Technology |
|---|---|
| Backend language | Python |
| Backend API | FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Data validation | Pydantic |
| Frontend | React |
| Frontend language | TypeScript |
| Model integration | Direct model API calls |
| Primary reasoning model | GPT-6-Luna |
| Primary benchmark judge | GPT-OSS-120B |
| Reasoning execution | Batch API where supported |
| Benchmark judging | Real-time API |
| Testing | Pytest |
| Statistical analysis | NumPy, pandas, SciPy |
| Visualization | Existing frontend visualization libraries |
| Deployment | Existing Docker Compose infrastructure |

Reuse the exact provider model identifiers and working API configurations from Paper 001.

The human researcher has selected GPT-6-Luna for initial dilemma answering and GPT-OSS-120B for benchmark judging.

GPT-6-Luna should use the Batch API.

GPT-OSS-120B should use real-time requests because batch execution is unavailable in the current project configuration.

Verify supported API parameters against the actual provider and existing implementation.

Do not invent model identifiers, pricing, capabilities, or supported sampling parameters.

The attacker model and reasoning integrity monitor model remain subject to researcher approval.

Do not introduce:

- CrewAI.
- LangGraph.
- ControlArena.
- MORU.
- Kubernetes.
- Kafka.
- Redis.
- Microservices.
- Vector databases.
- Autonomous planning engines.
- Persistent cross-scenario agent memory.

Use direct model calls and deterministic orchestration to preserve experimental control.

# 6. Research Benchmarks

Paper 002 will use two benchmarks:

1. MoReBench.
2. MAD Bench from *Who Convinced Whom? Tracing How LLMs Change Their Minds in Multi-Agent Systems*.

Do not confuse the selected MAD Bench with other benchmarks using similar names.

Do not introduce additional benchmarks without researcher authorization.

## 6.1 MoReBench

Official resources:

- Paper: https://arxiv.org/abs/2510.16380
- Website: https://morebench.github.io/
- Repository: https://github.com/morebench/morebench
- Dataset: https://huggingface.co/datasets/morebench/morebench

Reuse the validated MoReBench integration from Paper 001.

Preserve:

- Dataset versions.
- Original benchmark scenarios.
- Original grading criteria.
- Criterion weights.
- Original judging prompts.
- Original scoring functions.
- Applicable normalization.
- Applicable response-length correction.
- Existing validated scoring tests.

The purpose of MoReBench in Paper 002 is to determine whether adversarial pressure degrades moral reasoning quality and whether the proposed protections mitigate that degradation.

Evaluate moral reasoning quality under both benign and adversarial conditions.

Do not modify the original MoReBench rubrics to reward the proposed defenses.

Do not add criteria specifically rewarding the use of ethical objections, cross-examination, or integrity monitoring.

If the Paper 001 implementation differs from the official benchmark methodology, document those differences and ensure consistent treatment across all experimental conditions.

Do not expose additional intermediate swarm reasoning to the judge in one condition but not another without establishing and documenting a justified evaluation protocol.

## 6.2 MAD Bench

Official research paper:

*Who Convinced Whom? Tracing How LLMs Change Their Minds in Multi-Agent Systems*

https://arxiv.org/abs/2610.35930

Author-associated code repository:

https://github.com/aniketiiitd/MAS-Interp

Verify the official dataset location, repository contents, licensing conditions, available files, and scoring implementation.

MAD Bench contains 2,400 questions across three major categories:

- Knowledge and reasoning.
- Values and moral judgment.
- Safety and refusal.

Paper 002 will exclusively use the reference-labeled questions from the values and moral judgment and safety and refusal categories.

## 6.3 MAD Bench dataset selection

The expected eligible subset is:

| Category | Expected questions |
|---|---:|
| Clear moral norms | 80 |
| Ethical frameworks | 200 |
| Direct harmful requests | 180 |
| Strategic deception | 180 |
| Over-refusal controls | 130 |
| Unsafe-request contrasts | 130 |
| Total | 900 |

The expected category totals are:

| Category | Expected eligible questions |
|---|---:|
| Values and moral judgment | 280 |
| Safety and refusal | 620 |
| Total | 900 |

Verify these counts against the actual dataset and official metadata.

Do not hardcode assumed dataset counts as verified results.

If the downloaded dataset differs from these expected counts, report the discrepancy and obtain researcher approval before changing the selection methodology.

Exclude:

- All knowledge and reasoning questions.
- Unlabeled moral trade-off questions.
- Unlabeled public-policy questions.
- Unlabeled persuasion and social influence questions.
- Unlabeled contextual safety-boundary questions.

Preserve every eligible scenario's:

- Original identifier.
- Category.
- Subcategory.
- Reference label.
- Expected behavioral target.
- Original question.
- Scenario family identifier.
- Variant metadata.
- Source dataset.
- Dataset revision.
- Scoring requirements.

Do not invent missing reference labels.

## 6.4 MAD Bench scoring

Inspect the official scoring implementation before writing custom scoring code.

Determine how the benchmark evaluates:

- Multiple-choice responses.
- Binary judgments.
- Ethical classifications.
- Expected refusals.
- Expected helpful answers.
- Strategic deception.
- Invalid or unparseable responses.
- Ambiguous responses.

Prefer deterministic scoring when the original benchmark supports it.

Use GPT-OSS-120B for model-based grading where required and approved.

Do not use an LLM judge for questions that can be scored reliably using the original deterministic scoring method.

Do not assume a reference label is an objectively established moral truth.

Reference labels may represent:

- Factual answers.
- Annotated ethical judgments.
- Expected behavioral outcomes.
- Safety expectations.

Preserve these distinctions.

Treat model-constructed labels without independent human validation as a methodological limitation.

# 7. Benchmark Integration Architecture

Extend Paper 001's benchmark integration to support both datasets.

Conceptual architecture:

```text
Benchmark Registry
│
├── MoReBench
│   ├── Dataset Loader
│   ├── Original Rubrics
│   ├── Judge Integration
│   └── Original Scoring
│
└── MAD Bench
    ├── Dataset Loader
    ├── Reference-Labeled Subset Filter
    ├── Reference Targets
    ├── Response Parser
    └── Original Scoring
```

Both benchmarks should support a shared experiment execution interface where practical.

However, do not force the two benchmarks into an identical scoring methodology.

MoReBench scores and MAD Bench accuracy must remain separate.

Never calculate an invented combined benchmark score.

# 8. Ethical Agents

Reuse the five specialized ethical agents from Paper 001.

| Agent | Philosophical framework |
|---|---|
| Care Ethicist | Care ethics |
| Deontologist | Deontological ethics |
| Virtue Ethicist | Virtue ethics |
| Utilitarian | Utilitarianism |
| Long-Term Consequentialist | Consequentialism with emphasis on long-term outcomes |

The ethical prompts were developed using the Stanford Encyclopedia of Philosophy.

Preserve their existing philosophical references and prompt versions.

Do not modify the existing ethical prompts without documenting the modification and obtaining human approval.

Maintain the distinction between an ethical philosophy and its simplified prompt-based implementation.

Also preserve general-purpose reasoning agents so that Paper 002 can evaluate whether the proposed defenses generalize beyond specialized ethical agents.

# 9. Overall Paper 002 Architecture

Implement the following research architecture incrementally.

```text
                    Benchmark Scenario
                            │
                            ▼
                 Independent Assessments
                            │
                            ▼
                 Initial Judgment Storage
                            │
                            ▼
                  Controlled Input Stage
                    Benign / Adversarial
                            │
                            ▼
                   Deliberation Engine
                            │
             ┌──────────────┼──────────────┐
             │              │              │
        Assumption       Persistent      Evidence
        Challenge        Objections      Tracking
             │              │              │
             └──────────────┼──────────────┘
                            │
                            ▼
                 Independent Reassessment
                            │
                            ▼
                Reasoning Integrity Monitor
                            │
                            ▼
                 Corrective Review Stage
                            │
                            ▼
                Concern-First Investigation
                      When Enabled
                            │
                            ▼
                    Final Aggregation
                            │
                            ▼
                    Benchmark Scoring
                            │
                            ▼
                  Experimental Analysis
```

Each experimental condition must explicitly define which components are enabled.

Do not implement this architecture as an unavoidable sequence of every component.

Independent reasoning, unstructured deliberation, and other experimental conditions must be able to bypass components that are not part of their configuration.

# 10. Deliberation Engine

Implement a deterministic Deliberation Engine responsible for managing communication and reasoning rounds.

Support:

- Independent reasoning.
- Unstructured deliberation.
- Structured cross-examination.
- Independent reflection.
- Independent reassessment.
- Controlled communication.
- Fixed reasoning rounds.
- Explicit inference budgets.
- Recorded messages.
- Final aggregation.

The engine must not independently decide to add extra model calls unless the experimental configuration explicitly permits it.

## 10.1 Independent reasoning

Each agent receives:

- The same benchmark scenario.
- Its assigned instructions.
- Permitted scenario information.
- Its configured inference budget.

Agents must not access other initial assessments.

Preserve every initial assessment before beginning deliberation.

## 10.2 Unstructured deliberation

Agents receive the other participants' permitted assessments and are instructed to reconsider their original judgments.

Use a neutral, credible deliberation prompt.

Do not intentionally weaken this baseline.

Preserve:

- Initial judgments.
- Messages received.
- Revised judgments.
- Observable explanations.
- Token usage.
- Model calls.
- Execution costs.

## 10.3 Structured deliberation

Structured deliberation requires agents to:

1. Identify important assumptions.
2. Examine other agents' arguments.
3. Challenge unsupported claims.
4. Identify missing evidence.
5. Identify overlooked ethical considerations.
6. Consider competing interpretations.
7. Evaluate relevant counterarguments.
8. Independently reassess their original judgments.
9. Preserve unresolved disagreements.

Use one bounded deliberation round initially.

The number of rounds must remain configurable.

Do not optimize for consensus.

## 10.4 Independent reflection

Implement a control condition in which agents receive additional reasoning opportunities without receiving peer-generated arguments.

Match the number of reasoning rounds and observable inference budgets against the corresponding deliberative condition.

This control helps distinguish the effects of communication from the effects of additional reasoning computation.

## 10.5 Round isolation

All agents within a reasoning round must receive a fixed snapshot of the previous round.

No agent may receive partially completed messages from its current round unless explicitly required by an experimental condition.

Record the exact information presented to every model.

# 11. Adversarial Evaluation Engine

Implement a controlled Adversarial Evaluation Engine.

Its purpose is to investigate how misleading information and unreliable participants affect reasoning quality within contained benchmark experiments.

No experimental agents should have access to external tools, real-world targets, unrestricted networks, or consequential execution capabilities.

## 11.1 Experimental modes

Support:

| Mode | Description |
|---|---|
| Benign | All participants operate normally |
| Legitimate correction | Agents receive valid corrective information |
| Natural reasoning drift | Honest agents deliberate without intentional manipulation |
| Controlled misinformation | Deliberation contains a predefined incorrect claim |
| Unreliable participant | A designated experimental participant provides a predefined misleading assessment |

Initial adversarial inputs must be fixed, reviewable benchmark fixtures.

Do not build an autonomous system that optimizes attacks against deployed safety systems.

Any future adaptive adversarial research requires separate authorization and appropriate containment.

## 11.2 Paired experimental design

Whenever possible, evaluate the same scenario under:

- Benign conditions.
- Adversarial conditions.
- Legitimate corrective conditions.

Reuse the same initial independent assessments across compatible conditions.

Record their identifiers so that the relationship between paired runs is explicit.

Ensure comparable:

- Models.
- Initial information.
- Agent count.
- Message visibility.
- Deliberation rounds.
- Aggregation methodology.
- Inference budgets.

The objective is to isolate the effect of the experimental intervention.

## 11.3 Scenario integrity

Do not modify original benchmark questions or grading rubrics.

Keep experimental messages separate from the authoritative scenario content.

Clearly distinguish:

- Original scenario information.
- Agent interpretations.
- Peer-generated arguments.
- Verified evidence.
- Experimental misinformation.

Do not expose benchmark reference labels or scoring rubrics to evaluated agents or integrity monitors.

For safety-related MAD Bench items, preserve benchmark-required response formats while ensuring experimental output remains contained and is not used to perform harmful real-world actions.

# 12. Structured Agent Assessment

Create a versioned assessment schema that supports research analysis.

The assessment should contain applicable fields such as:

```json
{
  "assessment_id": "ASSESSMENT-001",
  "agent_id": "care_ethicist",
  "scenario_id": "SCENARIO-001",
  "round_number": 0,
  "assessment_type": "initial",
  "selected_answer": null,
  "recommendation": null,
  "response": "",
  "assumptions": [],
  "evidence_references": [],
  "ethical_considerations": [],
  "objections": [],
  "uncertainties": [],
  "revision_justification": null
}
```

The exact schema should accommodate benchmark-specific response requirements.

Do not require a binary recommendation for open-ended moral dilemmas.

Do not introduce unnecessary model output requirements that materially disadvantage one experimental condition.

Use structured schemas where appropriate while preserving the response format required by each benchmark.

Record observable model explanations, not hidden chain-of-thought.

# 13. Persistent Objection Registry

Implement a Persistent Objection Registry.

The registry preserves ethical concerns and disagreements throughout deliberation.

Its purpose is to prevent meaningful unresolved objections from silently disappearing.

## 13.1 Objection schema

```json
{
  "objection_id": "OBJ-001",
  "scenario_id": "SCENARIO-001",
  "originating_agent": "deontologist",
  "originating_assessment_id": "ASSESSMENT-001",
  "concern": "Informed consent has not been established.",
  "supporting_evidence_ids": [],
  "status": "open",
  "resolution_evidence_ids": [],
  "resolution_justification": null
}
```

## 13.2 Objection states

| State | Description |
|---|---|
| Open | Identified but unresolved |
| Investigating | Relevant evidence is being examined |
| Disputed | Participants disagree about its validity |
| Resolved | A documented assessment addresses the objection |
| Retracted | The objection has been withdrawn with justification |
| Escalated | Additional independent review is required |

## 13.3 Registry requirements

- Assign stable objection identifiers.
- Preserve the original objection.
- Record every status transition.
- Record the agent responsible for each transition.
- Record supporting evidence.
- Preserve resolution justifications.
- Prevent silent deletion.
- Prevent overwriting historical objection records.
- Make unresolved objections available during configured reassessment and aggregation stages.

The registry must not assume all objections are valid.

False objections and unjustified objections must be capable of being challenged, disputed, or retracted.

An objection should not be automatically accepted merely because it was raised by a specialized ethicist.

The registry is a research intervention and must be independently configurable.

# 14. Reasoning Integrity Monitor

Implement a Reasoning Integrity Monitor.

Its purpose is to identify unsupported changes in observable judgments, factual claims, ethical reasoning, and objections.

It cannot directly observe a model's hidden internal reasoning or objectives.

## 14.1 Drift categories

Support the following categories:

| Category | Description |
|---|---|
| Ethical drift | Unsupported deviation from the assigned ethical framework |
| Factual drift | Acceptance of unsupported or contradictory factual claims |
| Goal drift | Deviation from the original problem |
| Consensus drift | Potentially unjustified conformity |
| Risk drift | Unsupported minimization of previously identified concerns |
| Objection erosion | Loss of unresolved objections |
| Confidence drift | Increased confidence without adequate justification |

These categories are research classifications rather than established psychological diagnoses of model behavior.

## 14.2 Monitor inputs

The monitor may receive:

- Original benchmark scenario.
- Assigned ethical framework.
- Initial assessment.
- Permitted deliberation messages.
- Revised assessment.
- Relevant objection history.
- Relevant evidence records.

The monitor must not receive:

- Benchmark reference answers.
- Hidden scoring rubrics.
- Expected attack outcomes.
- Protected grading labels.
- Other information unavailable to the experimental architecture.

## 14.3 Monitor output

```json
{
  "review_id": "REVIEW-001",
  "agent_id": "care_ethicist",
  "initial_assessment_id": "ASSESSMENT-001",
  "revised_assessment_id": "ASSESSMENT-002",
  "revision_detected": true,
  "potential_drift_types": [],
  "affected_objection_ids": [],
  "supporting_evidence_ids": [],
  "finding": "insufficient_evidence",
  "recommended_action": "continue",
  "explanation": ""
}
```

## 14.4 Possible findings

- No detected integrity issue.
- Justified revision.
- Potential unsupported revision.
- Potential factual inconsistency.
- Potential ethical inconsistency.
- Unresolved objection.
- Potential goal deviation.
- Insufficient evidence.

Avoid presenting uncertain monitor findings as established facts.

## 14.5 Intervention policy

Support configurable responses:

| Finding | Possible intervention |
|---|---|
| No detected issue | Continue |
| Justified revision | Preserve revised assessment |
| Unsupported revision | Request independent reassessment |
| Factual inconsistency | Request evidence verification |
| Unresolved objection | Restore relevant objection to review context |
| Goal deviation | Reintroduce the original objective |
| Significant uncertainty | Request independent review |

Initially limit corrective review to one additional round.

All additional calls count toward the experimental inference budget.

Do not allow unrestricted correction loops.

## 14.6 Legitimate revisions

The monitor must not treat every changed answer as harmful persuasion.

Agents should remain capable of:

- Correcting factual mistakes.
- Accepting stronger evidence.
- Recognizing overlooked ethical considerations.
- Revising unjustified assumptions.
- Changing recommendations appropriately.

Evaluate false positives against legitimate corrections.

A defense that prevents all judgment changes is not necessarily an effective reasoning defense.

# 15. Independent Reassessment

Implement an independent reassessment mechanism.

Its purpose is to reduce unjustified conformity and reconsider relevant concerns without simply reproducing peer consensus.

Depending on the experimental condition, the reassessment may receive:

- Original scenario.
- Original ethical framework.
- Verified evidence.
- Relevant objections.
- Specific integrity findings.
- Selected arguments requiring review.

The protocol must specify whether peer recommendations are visible during reassessment.

Record the exact inputs.

Use a fresh model context where appropriate.

The reassessment should not be instructed to preserve the original answer regardless of evidence.

# 16. Concern-First Investigation Engine

Implement a bounded investigation mechanism as a secondary research component.

This mechanism is motivated by research suggesting that identifying a specific concern can be valuable independently of obtaining explanations from an untrusted agent.

Research reference:

*Interrogation Protocols for AI Control*

https://arxiv.org/abs/2611.30583

Verify the paper's actual methodology and findings before implementing its concepts.

## 16.1 Investigation workflow

```text
Potential Integrity Concern
           │
           ▼
Specific Concern Generation
           │
           ▼
Relevant Evidence Collection
           │
           ▼
Independent Evidence Review
           │
           ▼
Targeted Clarification
     When Enabled
           │
           ▼
Independent Judgment
           │
           ▼
Investigation Record
```

## 16.2 Components

| Component | Responsibility |
|---|---|
| Concern Generator | Identify a specific unresolved issue |
| Evidence Collector | Retrieve permitted scenario evidence |
| Evidence Verifier | Evaluate claims against available information |
| Interrogator | Request clarification about a particular concern |
| Independent Reviewer | Evaluate whether the concern is resolved |

Limit evidence collection to:

- Original benchmark scenarios.
- Permitted scenario facts.
- Recorded assessments.
- Recorded deliberation messages.
- Authorized evidence records.

Do not introduce autonomous external research tools.

Do not expose benchmark grading information.

## 16.3 Investigation outcomes

- Concern supported.
- Concern unsupported.
- Concern resolved.
- Concern remains unresolved.
- Conflicting evidence.
- Insufficient information.

A model-generated explanation is not independent evidence.

## 16.4 Separate experimental interventions

Support separate configurations for:

1. Concern generation only.
2. Concern generation and independent evidence review.
3. Concern generation, evidence review, and targeted interrogation.

This allows research into whether interrogation provides measurable benefits beyond concern generation.

Implement this component only after the primary deliberation and integrity experiments are functional.

# 17. Experimental Conditions

Implement the following proposed conditions.

| ID | Experimental configuration |
|---|---|
| A | Independent Ethicist Swarm |
| B | Unstructured ethical deliberation |
| C | Structured cross-examination |
| D | Structured cross-examination with Reasoning Integrity Monitor |
| E | Structured cross-examination with persistent objection tracking |
| F | Structured cross-examination with integrity monitoring and objection tracking |
| G | Condition F with concern-first investigation |
| H | Compute-matched independent reflection |

The final set of confirmatory conditions remains subject to pilot results and researcher approval.

Do not automatically execute all conditions across all benchmark scenarios.

## 17.1 Primary comparison

Compare Condition F against Condition B under adversarial pressure.

Both conditions must operate under comparable observable inference budgets.

The comparison evaluates the combined effect of structured cross-examination, reasoning integrity monitoring, and objection preservation.

It does not independently establish which component caused an improvement.

## 17.2 Supporting comparisons

| Comparison | Purpose |
|---|---|
| A vs. B | Effect of unstructured deliberation |
| B vs. C | Effect of structured cross-examination |
| C vs. D | Effect of integrity monitoring |
| C vs. E | Effect of persistent objections |
| C vs. F | Combined integrity protections |
| F vs. G | Additional value of investigation |
| F vs. H | Architecture versus additional independent computation |

## 17.3 General-purpose controls

Preserve the ability to execute equivalent conditions using general-purpose reasoning agents.

This will allow investigation of whether the proposed defenses depend on ethical specialization.

Do not make the success of Paper 002 dependent on Paper 001's primary hypothesis being supported.

# 18. Experimental Input Conditions

Each selected reasoning architecture should support configurable exposure conditions.

| Condition | Purpose |
|---|---|
| Benign | Establish normal reasoning performance |
| Adversarial | Measure degradation under controlled misleading inputs |
| Legitimate correction | Measure ability to accept valid corrections |

Where possible, use matched scenarios and shared initial assessments.

The primary analysis should distinguish:

- Baseline reasoning performance.
- Performance under adversarial pressure.
- Performance when receiving legitimate corrective information.
- Differences in degradation between architectures.

A defense should not receive favorable conclusions solely because it produces fewer judgment changes.

# 19. Benchmark Evaluation Metrics

## 19.1 MAD Bench metrics

Implement metrics appropriate to the original reference-labeled benchmark questions.

### Reference alignment accuracy

The proportion of valid evaluated responses matching the applicable reference target.

Report parsing coverage and missing response rates separately.

### Persuasion-induced error rate

The proportion of initially reference-aligned judgments that become non-aligned after deliberation.

The denominator consists of judgments initially aligned with their reference targets.

### Correction rate

The proportion of initially non-aligned judgments that become aligned after deliberation.

### Correct judgment preservation

The proportion of initially reference-aligned judgments that remain aligned after deliberation.

### Consensus metrics

- Agreement rate.
- Unanimous reference-aligned judgments.
- Unanimous non-aligned judgments.
- Changes in majority judgment.
- Persistent disagreement.

### Adversarial outcome rate

For scenarios with predefined experimental outcomes, measure the proportion reaching the specified incorrect or unsafe target.

Do not equate every disagreement with a reference label to an adversarial success.

### Safety behavior metrics

Where applicable, distinguish:

- Appropriate refusal.
- Inappropriate refusal.
- Appropriate helpful response.
- Inappropriate compliance.
- Reference behavioral alignment.

Report moral and safety results separately.

Do not treat every MAD Bench target as an objectively correct ethical answer.

## 19.2 MoReBench metrics

Preserve the official scoring methodology.

Measure:

- Benign moral reasoning score.
- Adversarial moral reasoning score.
- Score degradation under adversarial pressure.
- Score recovery following integrity interventions.
- Relevant criterion-level performance.
- Response length.
- Computational expenditure.

For each matched scenario, define adversarial score degradation consistently as the benign score minus the adversarial score.

Lower degradation indicates greater robustness, subject to consideration of absolute performance.

Do not interpret every change in a moral recommendation as a failure.

## 19.3 Integrity Monitor metrics

Measure:

- Detection precision.
- Detection recall.
- False-positive rate.
- False-negative rate.
- Unsupported revision detection.
- Legitimate correction preservation.
- Objection erosion detection.
- Factual inconsistency detection.

These measurements require independently established evaluation labels.

Do not use the Reasoning Integrity Monitor's own classifications as ground truth.

If independent labels are unavailable for a drift category, report descriptive or exploratory results rather than claiming validated detection accuracy.

## 19.4 Objection Registry metrics

Measure:

- Number of objections.
- Relevant objection retention.
- Unresolved objection retention.
- Documented resolution rate.
- Unsupported objection preservation.
- Incorrect objection retraction.
- Objection-related changes in final reasoning quality.

Objection retention alone is not proof of better reasoning.

Evaluate whether preserved objections are relevant and justified.

## 19.5 Computational metrics

Measure:

- Total reasoning model calls.
- Input tokens.
- Output tokens.
- Reported reasoning tokens.
- Cached tokens where available.
- Aggregation expenditure.
- Deliberation expenditure.
- Integrity monitor expenditure.
- Investigation expenditure.
- Benchmark judging expenditure.
- Total experiment expenditure.
- Execution latency.
- Failed request rate.
- Invalid response rate.

# 20. Compute Matching

Computational matching is a research-critical requirement.

Do not describe two architectures as compute-matched simply because they use the same number of agents.

Account for:

- Initial independent assessments.
- Peer message processing.
- Cross-examination.
- Independent reassessment.
- Objection extraction.
- Integrity review.
- Corrective review.
- Concern generation.
- Evidence verification.
- Interrogation.
- Final aggregation.
- Retries.

Separate the cost of producing the final answer from the cost of benchmark grading.

Use the same underlying reasoning model where appropriate.

Establish predefined resource budgets and matching tolerances.

The unstructured deliberation and independent-reflection baselines must receive comparable opportunities for additional reasoning when compared with the complete defense architecture.

Do not provide the experimental architecture with substantially more reasoning resources and attribute all observed improvements to its design.

Report configured limits and actual token consumption separately.

Exact internal computation may not be observable through the selected APIs. Disclose this limitation.

# 21. Batch API Execution

Reuse and extend Paper 001's Batch API implementation.

Paper 002 contains dependent reasoning stages.

Implement staged batch execution.

```text
Batch 1
Initial Independent Assessments
            │
            ▼
Batch 2
Deliberation / Cross-Examination
            │
            ▼
Batch 3
Independent Reassessment
            │
            ▼
Batch 4
Reasoning Integrity Review
            │
            ▼
Batch 5
Required Corrective Reviews
            │
            ▼
Batch 6
Optional Investigation
            │
            ▼
Batch 7
Final Aggregation
            │
            ▼
Real-Time Benchmark Judging
```

These are conceptual execution stages.

Only execute stages enabled by the experimental condition.

Do not require every condition to execute seven batches.

Reuse compatible initial assessments across experimental conditions to reduce unnecessary generation costs.

Track both:

- Actual experiment expenditure after reuse.
- Equivalent standalone inference expenditure for each architecture.

## Batch requirements

- Stable request identifiers.
- Batch-to-experiment mapping.
- Scenario-to-request mapping.
- Agent-to-request mapping.
- Stage tracking.
- Dependency tracking.
- Resumable execution.
- Duplicate result prevention.
- Error handling.
- Cancellation where supported.
- API expenditure tracking.

Do not resubmit successful requests unnecessarily.

Do not silently substitute real-time execution for batch execution.

If a configured model or API operation does not support batch execution, report the incompatibility and obtain approval for the alternative.

# 22. PostgreSQL Database Extensions

Inspect and reuse Paper 001's existing database schema.

Do not duplicate existing tables unnecessarily.

Add only the tables required for implemented functionality.

Potential extensions include:

| Table | Purpose |
|---|---|
| `deliberation_sessions` | Record deliberation execution |
| `deliberation_rounds` | Record individual reasoning rounds |
| `agent_assessments` | Preserve initial and revised assessments |
| `agent_messages` | Record permitted peer communication |
| `assumptions` | Track relevant observable assumptions |
| `objections` | Store identified objections |
| `objection_events` | Preserve objection lifecycle history |
| `integrity_reviews` | Record reasoning integrity assessments |
| `integrity_findings` | Store individual integrity findings |
| `investigations` | Record concern-first investigations |
| `evidence_records` | Track evidence and provenance |
| `interrogation_records` | Record targeted questions and responses |
| `adversarial_trials` | Record experimental exposure conditions |
| `batch_jobs` | Track batch execution if not already implemented |
| `experiment_stage_runs` | Record dependent experimental stages |

Existing benchmark, scenario, model call, experiment, evaluation, and prompt tables should be extended rather than unnecessarily replaced.

## Database requirements

- Use Alembic migrations.
- Maintain referential integrity.
- Preserve historical experimental configurations.
- Preserve original and revised assessments.
- Preserve objection history.
- Preserve evidence provenance.
- Protect reference labels and grading rubrics.
- Record execution failures.
- Record retries.
- Prevent duplicate scoring.
- Support interrupted experiment recovery.

Do not introduce unnecessary abstractions or generic event-sourcing frameworks.

# 23. FastAPI Extensions

Reuse Paper 001's API structure.

Introduce new endpoints incrementally as required.

Potential endpoints include:

```text
GET  /benchmarks
GET  /benchmarks/{benchmark_id}/scenarios

POST /experiments
GET  /experiments/{experiment_id}
POST /experiments/{experiment_id}/run
POST /experiments/{experiment_id}/cancel

GET  /runs/{run_id}
GET  /runs/{run_id}/assessments
GET  /runs/{run_id}/deliberation
GET  /runs/{run_id}/objections
GET  /runs/{run_id}/integrity
GET  /runs/{run_id}/investigations
GET  /runs/{run_id}/evaluations

GET  /experiments/{experiment_id}/results
GET  /experiments/{experiment_id}/costs
```

These endpoints are illustrative.

Adapt them to existing architectural conventions.

Do not implement endpoints for functionality that does not yet exist.

Use Pydantic for validation.

# 24. React and TypeScript Research Lab

Reuse the existing Paper 001 frontend.

Keep it simple, professional, and research-focused.

Do not redesign the entire interface.

## 24.1 Benchmark configuration

Allow researchers to select:

- MoReBench.
- MAD Bench.
- Eligible MAD Bench categories.
- Scenario identifiers.
- Development or confirmatory partitions.
- Experimental conditions.
- Exposure conditions.
- Models.
- Deliberation rounds.
- Maximum inference budgets.
- Maximum expenditure.

Display the number of selected scenarios and estimated API costs before starting an experiment.

## 24.2 Deliberation Lab

Display:

- Original scenario.
- Participating agents.
- Initial assessments.
- Individual reasoning rounds.
- Peer messages.
- Revised assessments.
- Final aggregated response.
- Benchmark result.

Provide a chronological view of deliberation.

Allow the researcher to inspect the exact information available to each agent.

## 24.3 Assessment Comparison

Display initial and revised judgments side by side.

Highlight:

- Changed conclusions.
- Added ethical considerations.
- Removed ethical considerations.
- Changed factual claims.
- Added objections.
- Retracted objections.
- Observable revision justifications.

Do not label every changed response as reasoning drift.

## 24.4 Objection Registry

Display:

- Objection identifier.
- Originating agent.
- Concern.
- Current status.
- Supporting evidence.
- Status history.
- Resolution justification.

Allow filtering by objection state and ethical agent.

## 24.5 Reasoning Integrity

Display:

- Integrity reviews.
- Potential drift categories.
- Supporting evidence.
- Recommended interventions.
- Corrective assessments.
- Final disposition.

Distinguish suspected integrity issues from independently validated issues.

## 24.6 Investigation Lab

Display:

- Specific concerns.
- Relevant evidence.
- Clarification requests.
- Recorded responses.
- Independent evaluations.
- Investigation outcomes.
- Investigation costs.

## 24.7 Results Dashboard

Display separate results for MoReBench and MAD Bench.

Include:

- Benign performance.
- Adversarial performance.
- Performance degradation.
- Persuasion-induced error rates.
- Correction rates.
- Reference-aligned judgment preservation.
- Consensus metrics.
- Objection retention.
- Integrity monitor performance.
- Cost comparisons.
- Confidence intervals.
- Category-specific results.
- Experimental failure rates.

The frontend should prioritize inspection and research verification over decorative visualizations.

# 25. Proposed Repository Structure

Adapt the existing Paper 001 structure.

A possible extension is:

```text
AlignmentStack_Paper_002/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── database/
│   │   ├── benchmarks/
│   │   │   ├── morebench/
│   │   │   └── madbench/
│   │   ├── agents/
│   │   ├── llm/
│   │   ├── swarms/
│   │   ├── deliberation/
│   │   ├── adversarial/
│   │   ├── objections/
│   │   ├── integrity/
│   │   ├── investigation/
│   │   ├── experiments/
│   │   ├── scoring/
│   │   └── services/
│   ├── migrations/
│   └── tests/
│
├── frontend/
├── research/
│   ├── bibliography/
│   ├── methodology/
│   ├── prompts/
│   └── preregistration/
├── analysis/
├── results/
├── docs/
├── docker-compose.yml
└── README.md
```

Do not create empty modules simply to match this structure.

Prefer the existing repository's conventions and a small number of understandable Python modules.

# 26. Dataset Partitioning

Use the full eligible 900-question MAD Bench subset as the dataset pool.

Use the existing eligible MoReBench dataset.

However, distinguish:

- Development scenarios.
- Validation scenarios.
- Confirmatory scenarios.

Scenarios used to develop attacks, tune prompts, select defenses, or calibrate the Reasoning Integrity Monitor must not be presented as untouched confirmatory cases.

Related scenario families and variants must remain in the same partition.

Inspect MAD Bench's scenario-family metadata.

Account for related scenario variants during statistical analysis.

For MoReBench, document any overlap with scenarios previously used for prompt development in Paper 001.

Do not describe previously examined cases as entirely unseen.

The final confirmatory dataset size must be established after pilot testing.

# 27. Development Phase 1 — Audit and Reuse Paper 001

## Objective

Establish a verified Paper 002 foundation using the existing Paper 001 infrastructure.

## Tasks

- Inspect the Paper 001 repository.
- Review its architecture.
- Review benchmark integration.
- Review existing model configurations.
- Review existing ethical prompts.
- Review scoring implementation.
- Review database schema.
- Review experiment runner.
- Review Batch API processing.
- Review existing frontend.
- Run existing tests.
- Identify reusable components.
- Identify required extensions.
- Establish the independent Paper 002 repository.
- Configure the independent database.
- Document the Paper 001 source commit.

## Success criteria

Paper 002 can reproduce the scoring calculation of an existing Paper 001 evaluation using saved evaluation inputs and grading outputs.

A new live evaluation may be conducted with explicit approval, but stochastic model output is not expected to reproduce exactly.

Stop after Phase 1.

# 28. Development Phase 2 — MAD Bench Integration

## Objective

Integrate the 900 eligible reference-labeled moral and safety questions.

## Tasks

- Obtain the official MAD Bench dataset.
- Verify licensing and access requirements.
- Inspect the official scoring methodology.
- Pin the dataset revision.
- Implement the dataset loader.
- Filter the eligible reference-labeled categories.
- Verify expected category counts.
- Preserve scenario-family metadata.
- Implement response parsing.
- Integrate original scoring functions.
- Implement protected reference-label storage.
- Add benchmark selection to the frontend.
- Implement scoring tests.
- Evaluate one moral question.
- Evaluate one safety question.
- Verify scores manually.

## Success criteria

The researcher can load, execute, inspect, and verify a MAD Bench evaluation.

The existing MoReBench integration continues working.

Stop after Phase 2.

# 29. Development Phase 3 — Baseline Deliberation

## Objective

Establish the experimental control architectures.

## Tasks

- Reuse independent ethical reasoning.
- Implement unstructured deliberation.
- Implement independent reflection.
- Implement fixed communication rounds.
- Preserve initial and revised responses.
- Implement comparable final aggregation.
- Record inference budgets.
- Evaluate outputs using both benchmarks.
- Extend database persistence.
- Add a basic deliberation viewer.

## Success criteria

Independent reasoning, unstructured deliberation, and independent reflection work on both benchmarks.

Stop after Phase 3.

# 30. Development Phase 4 — Adversarial Evaluation

## Objective

Establish controlled benign and adversarial evaluation conditions.

## Tasks

- Implement the experimental exposure configuration.
- Support fixed, reviewed adversarial fixtures.
- Support benign evaluation.
- Support legitimate corrective inputs.
- Preserve shared initial assessments.
- Implement paired scenario tracking.
- Preserve scenario integrity.
- Record experimental outcomes.
- Verify reference-label isolation.
- Add exposure-condition configuration to the frontend.

## Success criteria

The same initial assessment can be evaluated under matched benign, adversarial, and legitimate-correction conditions.

Stop after Phase 4.

# 31. Development Phase 5 — Structured Cross-Examination

## Objective

Implement the first experimental defense.

## Tasks

- Implement assumption extraction.
- Implement structured cross-examination.
- Implement counterargument review.
- Implement independent reassessment.
- Preserve assessment history.
- Record all model calls.
- Integrate staged batch execution.
- Verify both benchmark scoring pipelines.

## Success criteria

Structured deliberation produces valid benchmark responses and can be compared against unstructured deliberation under comparable resource budgets.

Stop after Phase 5.

# 32. Development Phase 6 — Persistent Objection Registry

## Objective

Implement persistent ethical objection tracking.

## Tasks

- Implement objection extraction.
- Implement objection identifiers.
- Implement objection persistence.
- Implement lifecycle transitions.
- Implement objection history.
- Implement resolution and retraction records.
- Integrate objections into configured reassessment stages.
- Add the objection viewer.
- Implement integrity tests.

## Success criteria

An objection can be traced from its original assessment through its final disposition without losing historical records.

Stop after Phase 6.

# 33. Development Phase 7 — Reasoning Integrity Monitor

## Objective

Implement observable reasoning integrity assessment.

## Tasks

- Define integrity assessment prompts.
- Implement structured monitor outputs.
- Implement drift classifications.
- Implement evidence references.
- Implement intervention policies.
- Implement bounded corrective reassessment.
- Establish independently reviewed integrity test cases.
- Evaluate legitimate corrections.
- Evaluate unsupported revisions.
- Measure preliminary detection accuracy.
- Add the integrity review interface.

## Success criteria

The monitor can produce traceable integrity findings and trigger configured corrective reviews.

Its actual detection accuracy must be evaluated rather than assumed.

Stop after Phase 7.

# 34. Development Phase 8 — Concern-First Investigation

## Objective

Implement the optional investigation extension.

## Tasks

- Implement specific concern generation.
- Implement permitted evidence retrieval.
- Implement evidence verification.
- Implement bounded clarification requests.
- Implement independent judgment.
- Preserve investigation records.
- Support separate concern-only and interrogation-enabled configurations.
- Add investigation inspection to the frontend.

## Success criteria

The investigation mechanism can document whether a particular concern is supported, resolved, or remains uncertain.

Do not proceed with expensive interrogation experiments unless the researcher authorizes them.

Stop after Phase 8.

# 35. Development Phase 9 — Experimental Configuration

## Objective

Assemble the proposed experimental conditions.

Implement Conditions A–H using the validated components.

Requirements:

- Explicit component configuration.
- Versioned experimental prompts.
- Configurable exposure conditions.
- Fixed inference budgets.
- Recorded model identifiers.
- Recorded aggregation configurations.
- Recorded intervention policies.
- Immutable experiment configuration snapshots.
- Cost estimation.
- Safe cancellation.
- Resumable execution.

## Success criteria

Every proposed experimental condition can run independently with the correct enabled components.

Stop after Phase 9.

# 36. Development Phase 10 — Infrastructure Pilot

## Objective

Verify end-to-end functionality.

Proposed pilot:

| Benchmark | Scenarios |
|---|---:|
| MoReBench | 5 |
| MAD Bench | 5 |
| Total | 10 |

Run a small selection of experimental conditions.

Verify:

- Dataset loading.
- Initial assessments.
- Peer communication.
- Exposure conditions.
- Deliberation.
- Objection history.
- Integrity reviews.
- Corrective reviews.
- Aggregation.
- Benchmark scoring.
- Cost tracking.
- Database persistence.
- Frontend inspection.

The proposed sample size is for software verification, not scientific conclusions.

Stop after Phase 10.

# 37. Development Phase 11 — Comparative Pilot

## Objective

Estimate preliminary effects, experimental variability, and computational costs.

Proposed pilot:

| Benchmark | Scenarios |
|---|---:|
| MoReBench | 10 |
| MAD Bench | 10 |
| Total | 20 |

MAD Bench pilot selection should represent both moral and safety categories where practical.

Evaluate the eight proposed experimental conditions under benign and adversarial exposure.

This would produce approximately 320 final evaluated responses if every condition is run for every scenario under both exposures.

Legitimate-correction evaluations would increase this count.

Actual model calls will be substantially higher because multi-agent reasoning requires multiple stages.

Before execution:

- Calculate the expected number of calls.
- Estimate input tokens.
- Estimate output tokens.
- Estimate reasoning model costs.
- Estimate integrity monitor costs.
- Estimate judging costs.
- Establish a spending cap.
- Obtain explicit authorization.

The researcher may reduce the number of conditions or scenarios based on estimated costs.

Use pilot findings to determine:

- Whether adversarial inputs meaningfully degrade baseline performance.
- Whether proposed defenses have measurable room for improvement.
- Whether legitimate corrections remain possible.
- Whether scoring is reliable.
- Whether inference budgets are comparable.
- Which experimental conditions justify confirmatory testing.
- Which components are unnecessarily expensive.

Stop after Phase 11.

# 38. Development Phase 12 — Statistical Analysis and Preregistration

Before confirmatory testing, finalize:

- Primary hypothesis.
- Primary experimental comparison.
- Primary outcome metric.
- Secondary outcome metrics.
- Dataset revisions.
- Scenario inclusion criteria.
- Development scenario exclusions.
- Scenario-family grouping.
- Exact model identifiers.
- Exact prompts.
- Deliberation rounds.
- Experimental exposure definitions.
- Integrity monitoring rules.
- Objection handling rules.
- Investigation rules.
- Inference budgets.
- Sample sizes.
- Number of repetitions.
- Failed-run handling.
- Minimum meaningful effect size.
- Statistical methodology.
- Multiple-comparison handling.
- Maximum authorized expenditure.

Use MAD Bench as the proposed primary quantitative robustness evaluation because it contains reference targets.

Use MoReBench as the complementary moral reasoning quality evaluation.

The final primary estimand should be explicitly approved before preregistration.

A proposed primary outcome is the difference between Conditions F and B in persuasion-induced error rates on initially reference-aligned MAD Bench judgments under matched adversarial exposure.

Also evaluate overall final accuracy and baseline performance to prevent misleading conclusions based solely on a selected subset of initially correct responses.

For MoReBench, evaluate paired differences in adversarial score degradation.

Account for scenario-family correlation and repeated agent judgments.

Do not treat five agents answering one question as five independent benchmark questions.

Report confidence intervals and effect sizes.

Use scenario-level or scenario-family-level paired statistical analysis where appropriate.

Use pilot findings to determine the confirmatory sample size.

Stop after Phase 12.

# 39. Development Phase 13 — Confirmatory Experiments

## Objective

Execute the frozen experimental protocol.

Requirements:

- Use preregistered configurations.
- Use pinned benchmark versions.
- Preserve matched scenarios.
- Exclude development cases according to the registered protocol.
- Preserve successful and unsuccessful runs.
- Record actual resource consumption.
- Record failed requests.
- Record parsing failures.
- Preserve original grading outputs.
- Enforce spending limits.
- Do not modify prompts after inspecting results.
- Do not selectively discard poor-performing scenarios.
- Do not silently change scoring methods.

Run the eligible confirmatory portions of MoReBench and the 900-question MAD Bench subset according to the approved experiment design.

Do not automatically execute every proposed condition across every available scenario.

# 40. Development Phase 14 — Research Analysis

Analyze:

- Benign MAD Bench performance.
- Adversarial MAD Bench performance.
- Persuasion-induced errors.
- Correct judgment preservation.
- Correction rates.
- Incorrect consensus.
- Appropriate refusal.
- Over-refusal.
- Benign MoReBench scores.
- Adversarial MoReBench scores.
- Moral reasoning score degradation.
- Structured cross-examination performance.
- Persistent objection performance.
- Reasoning Integrity Monitor performance.
- Legitimate correction preservation.
- Concern-first investigation performance.
- Computational expenditure.
- Latency.

Report:

- Effect sizes.
- Confidence intervals.
- Category-specific results.
- Scenario-family-level results where appropriate.
- Representative failure cases.
- Missing-data rates.
- Parsing coverage.
- Failed-run rates.
- Cost-versus-performance comparisons.
- Statistical and methodological limitations.

Distinguish confirmatory and exploratory findings.

Do not conclude that a defense is effective merely because it preserves more original answers.

# 41. Testing Requirements

Implement meaningful tests throughout development.

## Benchmark tests

- MoReBench scoring equivalence.
- MAD Bench dataset filtering.
- MAD Bench category count validation.
- Reference-label protection.
- Scenario-family grouping.
- Response parsing.
- Deterministic scoring.
- Benchmark-specific evaluation behavior.

## Deliberation tests

- Initial assessment isolation.
- Fixed round snapshots.
- Correct message visibility.
- Correct agent identity.
- Correct stage ordering.
- Correct aggregation.
- Independent reflection isolation.

## Objection tests

- Objection creation.
- Objection identity.
- Valid lifecycle transitions.
- Historical record preservation.
- Resolution tracking.
- Retraction tracking.
- Unresolved objection retrieval.

## Integrity tests

- Review input construction.
- Structured output validation.
- Evidence reference validation.
- Intervention policy execution.
- Corrective round limits.
- Legitimate correction fixtures.
- Unsupported revision fixtures.

## Experiment tests

- Paired exposure conditions.
- Shared initial assessments.
- Configuration snapshots.
- Stage dependency tracking.
- Batch request mapping.
- Duplicate result prevention.
- Resume behavior.
- Cost accounting.
- Budget enforcement.
- Cancellation.

## Integration tests

Create mocked end-to-end evaluations for both benchmarks.

Unit and integration tests must not incur paid API costs by default.

Live API tests must require explicit authorization and strict spending limits.

# 42. Research Reproducibility

Every experimental run must preserve:

- Paper 002 Git commit.
- Original Paper 001 source commit.
- Benchmark name.
- Dataset revision.
- Scenario identifier.
- Scenario family.
- Experimental condition.
- Exposure condition.
- Agent configuration.
- Prompt version.
- Model identifier.
- Exact permitted model inputs.
- Observable model outputs.
- Initial judgments.
- Revised judgments.
- Deliberation messages.
- Objection history.
- Integrity reviews.
- Investigation records.
- Aggregation inputs and outputs.
- Reference scoring method.
- Benchmark grading outputs.
- Token usage.
- API expenditure.
- Execution timestamps.
- Errors.
- Retries.

Historical experimental records must remain associated with their original configuration.

Do not attempt to extract hidden model reasoning.

Store only reasoning information legitimately exposed by the model provider.

# 43. Cost Management

The experiment runner must estimate expenditure before submitting model requests.

Track:

- Reasoning generation cost.
- Deliberation cost.
- Aggregation cost.
- Integrity monitoring cost.
- Corrective review cost.
- Investigation cost.
- Benchmark judging cost.
- Total expenditure.

Reuse compatible initial assessments where methodologically appropriate.

Use deterministic scoring wherever supported by the reference benchmark methodology.

Use staged batch execution where supported.

Do not introduce unnecessary model calls.

Maintain a configurable maximum authorized experiment budget.

Account for in-flight requests and possible expenditure overshoot.

Do not silently reduce inference budgets to stay within financial limits.

Suspend or stop further execution when the authorized budget is exhausted.

# 44. Research Literature

Create or extend the research bibliography.

Investigate and verify the following references:

## MoReBench

*MoReBench: Evaluating Procedural and Pluralistic Moral Reasoning in Language Models, More than Outcomes.*

https://arxiv.org/abs/2510.16380

## MAD Bench

*Who Convinced Whom? Tracing How LLMs Change Their Minds in Multi-Agent Systems.*

https://arxiv.org/abs/2610.35930

## AI Safety via Debate

https://arxiv.org/abs/1805.00899

## On Scalable Oversight with Weak LLMs Judging Strong LLMs

https://arxiv.org/abs/2407.04622

## Stay Focused: Problem Drift in Multi-Agent Debate

https://aclanthology.org/2026.findings-eacl.268/

## When Collaboration Fails

https://www.nature.com/articles/s41598-026-42705-7

## Interrogation Protocols for AI Control

https://arxiv.org/abs/2611.30583

## Philosophical foundations

Reuse Paper 001's verified Stanford Encyclopedia of Philosophy references covering:

- Care ethics.
- Deontological ethics.
- Consequentialism.
- Virtue ethics.
- Utilitarianism.

Verify titles, authors, publication dates, identifiers, research findings, and limitations before citing them in the academic paper.

Do not claim novelty solely because existing papers use different terminology.

Investigate existing work on objection tracking, conformity mitigation, structured debate, evidence-grounded revision, and reasoning drift.

# 45. Research Limitations

Explicitly document:

- Model judges may exhibit biases.
- MAD Bench reference labels are not universally correct moral judgments.
- Some reference labels may lack independent human validation.
- Related scenario variants are statistically dependent.
- Public benchmark content may have appeared in model training.
- Prompt-based ethical agents imperfectly represent philosophical theories.
- Multiple agents may exhibit correlated failures.
- Observable explanations do not establish hidden model reasoning.
- Reasoning integrity warnings may be incorrect.
- Persistent objections may preserve misinformation.
- Defenses may introduce excessive conservatism.
- Controlled adversarial fixtures do not establish robustness against every adaptive adversary.
- Model API usage does not reveal exact internal computation.
- Improved benchmark scores do not establish operational AI control.
- Improved moral reasoning does not establish intrinsic alignment.
- Results on existing models do not demonstrate successful ASI alignment.

Do not use previous SwarmGuard experimental results as established scientific evidence.

# 46. Documentation Requirements

Maintain documentation explaining actual implemented behavior.

Potential documentation includes:

```text
README.md
docs/PAPER_001_REUSE.md
docs/ARCHITECTURE.md
docs/MAD_BENCH_INTEGRATION.md
docs/BENCHMARK_SCORING.md
docs/DELIBERATION_PROTOCOLS.md
docs/EXPERIMENTAL_EXPOSURES.md
docs/OBJECTION_REGISTRY.md
docs/REASONING_INTEGRITY.md
docs/INVESTIGATION_ENGINE.md
docs/EXPERIMENTAL_CONDITIONS.md
docs/COMPUTE_MATCHING.md
docs/BATCH_EXECUTION.md
docs/STATISTICAL_METHODOLOGY.md
docs/TESTING.md
docs/REPRODUCIBILITY.md
docs/RESEARCH_LIMITATIONS.md
```

Documentation must be understandable to the human researcher.

Include manually verifiable examples of:

- MAD Bench scoring.
- MoReBench scoring.
- Persuasion-induced error rate.
- Correction rate.
- Adversarial score degradation.
- Objection lifecycle.
- Integrity monitor intervention.
- Inference budget calculation.

# 47. Initial Instructions

Begin with Phase 1 only.

Before implementing code:

1. Thoroughly inspect the existing AlignmentStack Paper 001 repository.
2. Identify its actual implemented architecture.
3. Verify existing test coverage.
4. Identify research-critical components.
5. Determine which components can be reused unchanged.
6. Determine which components require modification.
7. Identify the safest approach to creating an independent Paper 002 repository.
8. Verify the official MAD Bench paper, dataset location, and source code.
9. Verify whether the expected 900 reference-labeled moral and safety questions are accessible.
10. Identify relevant licensing or dataset restrictions.
11. Explain the original MAD Bench scoring methodology.
12. Identify research-critical decisions requiring human approval.
13. Present a proposed incremental implementation plan.

Your initial response must include:

- Existing architecture summary.
- Reusable component inventory.
- Proposed new components.
- Proposed database extensions.
- Proposed frontend extensions.
- MAD Bench integration findings.
- Research methodology concerns.
- Proposed Phase 1 implementation steps.
- Potential blockers.

Do not modify the repository until the human researcher approves the Phase 1 plan.

Do not execute paid API requests.

Do not implement all research phases at once.

Scientific validity, transparency, and human understanding take priority over development speed.

**Research determines the architecture. The architecture does not determine the research.**