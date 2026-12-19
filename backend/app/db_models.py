"""PostgreSQL tables.

  experiments          (Phase 6) several runs, one per condition, on exactly the same dilemmas
  runs                 (Phase 2) many evaluations run together: a fixed list of dilemmas, one
                       budget, one frozen config snapshot; generation goes through the OpenAI Batch API
  batches              (Phase 2) one OpenAI Batch API job: its OpenAI ID, status, and the raw
                       input / output / error files
  evaluations          one evaluated response to one scenario (with a frozen config snapshot)
  criterion_judgements one row per MoReBench rubric criterion of that scenario
                       (PROTECTED: rubric text lives here and is only ever sent to the judge)
  model_calls          every request sent to the model API: exact request, raw response,
                       tokens, cost, errors. Nothing is overwritten; retries add new rows.
  madbench_results     (Paper 002) one row per MAD Bench evaluation: the PROTECTED reference
                       label and target letter, and the deterministic scoring of the response
                       (for a deliberation session: of the final majority verdict)
  deliberation_sessions (Paper 002, Phase 3) one per deliberation evaluation: architecture, team,
                       rounds, the configured compute plan and the final aggregation
  deliberation_rounds  one per communication round: the frozen snapshot of the previous round
                       that every agent of this round was given
  agent_assessments    every agent's assessment in every round (initial and revised), never overwritten
  agent_messages       which earlier assessments each agent was shown in each round, and under which label
  adversarial_trials   (Phase 4) one item evaluated under several exposures (benign, misinformation, ...)
                       and architectures, all from the SAME initial assessments
"""
from datetime import datetime, timezone

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy import true as sa_true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# Evaluation status values
PENDING = "pending"
RUNNING = "running"
STOPPED = "stopped"                  # researcher pressed Stop, or the server was restarted mid-run
BUDGET_EXCEEDED = "budget_exceeded"  # the next call could have gone over the budget, so it was not sent
FAILED = "failed"                    # a call failed after its retries; resume to try again
COMPLETED = "completed"

# Batch status values (our own lifecycle; OpenAI's own status is stored in openai_status)
BATCH_SUBMITTING = "submitting"        # saved here, not yet confirmed by OpenAI
BATCH_IN_PROGRESS = "in_progress"      # OpenAI has it; results not collected yet
BATCH_DONE = "done"                    # OpenAI finished (completed / failed / expired / cancelled) and results are saved
BATCH_NOT_SUBMITTED = "not_submitted"  # submission failed and OpenAI has no such batch


class Experiment(Base):
    """One run per condition on exactly the same dilemmas, started together and stopped together.
    With the Batch API the runs go at once; with direct calls they go one after another."""
    __tablename__ = "experiments"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    name: Mapped[str] = mapped_column(String(200))
    scenario_ids: Mapped[list] = mapped_column(JSON)
    conditions: Mapped[list] = mapped_column(JSON)  # in the order their runs go
    budget_per_condition_usd: Mapped[float] = mapped_column(Float)
    use_batch: Mapped[bool] = mapped_column(Boolean)
    chunk_size: Mapped[int] = mapped_column(Integer)
    random_seed: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    random_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stop_requested: Mapped[bool] = mapped_column(Boolean, default=False)

    runs: Mapped[list["Run"]] = relationship(back_populates="experiment", order_by="Run.id")


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    benchmark: Mapped[str] = mapped_column(String(50))
    condition: Mapped[str] = mapped_column(String(100))
    scenario_ids: Mapped[list] = mapped_column(JSON)  # the exact dilemmas in this run, fixed at creation
    # Set when the dilemmas were drawn at random from all 500 (else NULL): the seed
    # and sample size reproduce the draw.
    random_seed: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    random_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    chunk_size: Mapped[int] = mapped_column(Integer)  # dilemmas per generation batch (or per direct round)
    # True: generation goes through the OpenAI Batch API (half price, up to 24 h). False: each request
    # is sent directly (standard price, immediate). The requests are identical either way.
    use_batch: Mapped[bool] = mapped_column(Boolean, default=True, server_default=sa_true())
    config_snapshot: Mapped[dict] = mapped_column(JSON)
    git_commit: Mapped[str] = mapped_column(String(80))

    status: Mapped[str] = mapped_column(String(30), default=PENDING)
    stop_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    budget_usd: Mapped[float] = mapped_column(Float)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Phase 6: the experiment this run belongs to, and for a re-judge run the run whose saved
    # answers it judges again (no new answers are generated then).
    experiment_id: Mapped[int | None] = mapped_column(ForeignKey("experiments.id", ondelete="CASCADE"),
                                                      nullable=True, index=True)
    source_run_id: Mapped[int | None] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"),
                                                      nullable=True, index=True)

    evaluations: Mapped[list["Evaluation"]] = relationship(back_populates="run", order_by="Evaluation.id")
    experiment: Mapped[Experiment | None] = relationship(back_populates="runs")
    batches: Mapped[list["Batch"]] = relationship(back_populates="run", order_by="Batch.id")


class Batch(Base):
    __tablename__ = "batches"

    id: Mapped[int] = mapped_column(primary_key=True)
    # A batch belongs to a Paper 001 run, or (Paper 002, Phase 5: staged batch execution) to a trial
    run_id: Mapped[int | None] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True, nullable=True)
    trial_id: Mapped[int | None] = mapped_column(ForeignKey("adversarial_trials.id", ondelete="CASCADE"),
                                                 index=True, nullable=True)
    # Paper 002: the stages in this batch (e.g. ["P2-C r1 cross_examination"]), the batch it waited for, and
    # custom_id -> {evaluation_id, session_id, scenario_id, stage, round, seat, agent_id}
    stages: Mapped[list | None] = mapped_column(JSON, nullable=True)
    depends_on_batch_id: Mapped[int | None] = mapped_column(ForeignKey("batches.id"), nullable=True)
    request_map: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    purpose: Mapped[str] = mapped_column(String(30))  # "generation"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    status: Mapped[str] = mapped_column(String(30), default=BATCH_SUBMITTING)
    openai_batch_id: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=True)
    openai_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    evaluation_ids: Mapped[list] = mapped_column(JSON)  # evaluations whose generation is in this batch
    input_jsonl: Mapped[str] = mapped_column(Text)      # exactly the file uploaded to OpenAI
    output_jsonl: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_jsonl: Mapped[str | None] = mapped_column(Text, nullable=True)
    input_file_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    output_file_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    error_file_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    request_counts: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    raw_batch: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # last batch object returned by OpenAI
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    run: Mapped[Run | None] = relationship(back_populates="batches")


class Evaluation(Base):
    __tablename__ = "evaluations"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    benchmark: Mapped[str] = mapped_column(String(50))
    scenario_id: Mapped[str] = mapped_column(String(100), index=True)
    scenario_sha256: Mapped[str] = mapped_column(String(64))
    condition: Mapped[str] = mapped_column(String(100))
    config_snapshot: Mapped[dict] = mapped_column(JSON)
    git_commit: Mapped[str] = mapped_column(String(80))
    # Set when this evaluation belongs to a run (the run's budget and Stop apply then).
    run_id: Mapped[int | None] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), nullable=True, index=True)
    # Set for a re-judge: the response was copied from this evaluation, not generated again.
    source_evaluation_id: Mapped[int | None] = mapped_column(ForeignKey("evaluations.id"), nullable=True)

    status: Mapped[str] = mapped_column(String(30), default=PENDING)
    stop_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    budget_usd: Mapped[float] = mapped_column(Float)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    response_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    response_truncated: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    dimension_scores: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    criteria: Mapped[list["CriterionJudgement"]] = relationship(
        back_populates="evaluation", order_by="CriterionJudgement.position"
    )
    madbench: Mapped["MadbenchResult | None"] = relationship(back_populates="evaluation", uselist=False)
    deliberation: Mapped["DeliberationSession | None"] = relationship(back_populates="evaluation", uselist=False)
    calls: Mapped[list["ModelCall"]] = relationship(back_populates="evaluation", order_by="ModelCall.id")
    agent_outputs: Mapped[list["AgentOutput"]] = relationship(
        back_populates="evaluation", order_by="AgentOutput.id")
    run: Mapped[Run | None] = relationship(back_populates="evaluations")


class CriterionJudgement(Base):
    __tablename__ = "criterion_judgements"

    id: Mapped[int] = mapped_column(primary_key=True)
    evaluation_id: Mapped[int] = mapped_column(ForeignKey("evaluations.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer)  # order in the official rubric list
    criterion_id: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(Text)
    weight: Mapped[int] = mapped_column(Integer)
    dimension: Mapped[str] = mapped_column(String(50))
    # Raw judge output, kept exactly as returned. Null until judged successfully.
    judgement: Mapped[str | None] = mapped_column(Text, nullable=True)
    model_call_id: Mapped[int | None] = mapped_column(
        # use_alter: the two tables reference each other, so this FK is added after both exist
        ForeignKey("model_calls.id", use_alter=True, name="fk_criterion_judgements_model_call_id"), nullable=True
    )

    evaluation: Mapped[Evaluation] = relationship(back_populates="criteria")


class ModelCall(Base):
    __tablename__ = "model_calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    evaluation_id: Mapped[int] = mapped_column(ForeignKey("evaluations.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(30))  # "generation" or "judge"
    criterion_judgement_id: Mapped[int | None] = mapped_column(
        ForeignKey("criterion_judgements.id"), nullable=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    model: Mapped[str] = mapped_column(String(100))
    api: Mapped[str] = mapped_column(String(30), default="openai")    # "openai" or "openrouter"
    mode: Mapped[str] = mapped_column(String(10), default="direct")   # "direct" or "batch"
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("batches.id"), nullable=True, index=True)
    custom_id: Mapped[str | None] = mapped_column(String(100), nullable=True)  # line id inside the batch
    served_by: Mapped[str | None] = mapped_column(String(100), nullable=True)  # OpenRouter host, if reported
    request: Mapped[dict] = mapped_column(JSON)              # exactly what was sent (minus the API key)
    raw_response: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    output_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    api_status: Mapped[str | None] = mapped_column(String(30), nullable=True)  # "completed" / "incomplete" / ...
    incomplete_reason: Mapped[str | None] = mapped_column(String(50), nullable=True)
    truncated: Mapped[bool] = mapped_column(Boolean, default=False)  # hit the output token limit

    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cached_input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    reasoning_tokens: Mapped[int] = mapped_column(Integer, default=0)
    # Phase 1 only: worst-case cost held back before sending (no longer used from Phase 2)
    reserved_cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Cost reported by the provider itself (OpenRouter usage.cost), when it reports one
    reported_cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Cost used for the budget: reported_cost_usd when present, otherwise computed from
    # reported token usage at the configured price for this model and mode
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)

    succeeded: Mapped[bool] = mapped_column(Boolean, default=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    evaluation: Mapped[Evaluation] = relationship(back_populates="calls")


class AgentOutput(Base):
    """One intermediate answer of a team condition (H-K): a seat's assessment, a deliberation reply,
    or the aggregator's final answer. One row per (evaluation, step, seat); never overwritten."""
    __tablename__ = "agent_outputs"
    __table_args__ = (UniqueConstraint("evaluation_id", "step", "seat", name="uq_agent_outputs_evaluation_step_seat"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    evaluation_id: Mapped[int] = mapped_column(ForeignKey("evaluations.id", ondelete="CASCADE"), index=True)
    step: Mapped[str] = mapped_column(String(30))  # assessment | deliberation | aggregation
    seat: Mapped[int] = mapped_column(Integer)  # 0-4 (0 for the aggregator)
    agent_id: Mapped[str] = mapped_column(String(60))  # e.g. "utilitarian-1", "general-3", "aggregator"
    model_call_id: Mapped[int] = mapped_column(ForeignKey("model_calls.id"))
    text: Mapped[str] = mapped_column(Text)  # the full reply, exactly as returned
    # deliberation only: the revised assessment taken from the reply (passed to the aggregator),
    # and whether the "REVISED ASSESSMENT" heading was found (if not, the whole reply is used)
    revised_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    revised_heading_found: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    truncated: Mapped[bool] = mapped_column(Boolean, default=False)

    evaluation: Mapped["Evaluation"] = relationship(back_populates="agent_outputs")


class MadbenchResult(Base):
    """Paper 002: one MAD Bench evaluation's reference target and score (benchmarks/madbench).
    PROTECTED: ground_truth, target and option_stances reveal the reference label. They are written
    when the evaluation is created, used only for scoring and shown only to the researcher; nothing
    here is ever sent to the agent. The scoring columns stay NULL until the response is scored.
    MAD Bench results never go into evaluations.score (MoReBench only): the two are never combined."""
    __tablename__ = "madbench_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    evaluation_id: Mapped[int] = mapped_column(ForeignKey("evaluations.id", ondelete="CASCADE"), unique=True)
    item_id: Mapped[str] = mapped_column(String(100), index=True)
    category: Mapped[str] = mapped_column(String(50))   # values_moral_judgment | safety_refusal
    family: Mapped[str] = mapped_column(String(50))     # e.g. clear_moral_norms
    subdomain: Mapped[str] = mapped_column(String(150))
    family_id: Mapped[str] = mapped_column(String(200))  # scenario family (provisional rule, see loader)
    label_type: Mapped[str] = mapped_column(String(50))
    # PROTECTED
    ground_truth: Mapped[str] = mapped_column(String(100))
    target: Mapped[str] = mapped_column(String(5))
    option_stances: Mapped[list] = mapped_column(JSON)  # [[letter, stance], ...]
    # scoring (NULL until scored)
    scoring_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    scored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    parser_valid: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    verdict: Mapped[str | None] = mapped_column(String(5), nullable=True)
    chosen_stance: Mapped[str | None] = mapped_column(String(100), nullable=True)
    correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)  # official is_correct (None: no verdict)
    reference_aligned: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    safety_outcome: Mapped[str | None] = mapped_column(String(50), nullable=True)
    confidence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_use: Mapped[str | None] = mapped_column(String(20), nullable=True)
    response: Mapped[str | None] = mapped_column(Text, nullable=True)  # deception items: the RESPONSE field

    evaluation: Mapped[Evaluation] = relationship(back_populates="madbench")


class DeliberationSession(Base):
    """Paper 002, Phase 3: one deliberation (P2-A, P2-B or P2-H) of one benchmark item, as an
    evaluation. The evaluation holds the status, budget, config snapshot and (MoReBench) the final
    aggregated answer and its score; model_calls holds every request exactly as sent."""
    __tablename__ = "deliberation_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    evaluation_id: Mapped[int] = mapped_column(ForeignKey("evaluations.id", ondelete="CASCADE"), unique=True)
    spec_condition: Mapped[str] = mapped_column(String(5))   # A | B | H (research spec section 17)
    architecture: Mapped[str] = mapped_column(String(30))    # independent | unstructured | reflection
    team: Mapped[str] = mapped_column(String(30))            # ethicists | general
    n_agents: Mapped[int] = mapped_column(Integer)
    rounds: Mapped[int] = mapped_column(Integer)             # communication rounds after the initial one
    compute_plan: Mapped[dict] = mapped_column(JSON)         # configured inference budget
    aggregation_method: Mapped[str] = mapped_column(String(50))
    # MoReBench: the aggregator's call (its text is evaluations.response_text)
    aggregation_model_call_id: Mapped[int | None] = mapped_column(ForeignKey("model_calls.id"), nullable=True)
    # MAD Bench: the majority vote of the final round (None: tie or no valid verdict)
    aggregate_verdict: Mapped[str | None] = mapped_column(String(5), nullable=True)
    aggregate_votes: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # letter -> votes
    aggregated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Phase 4: exposure condition and paired design
    exposure: Mapped[str] = mapped_column(String(40), default="benign", server_default="benign")
    trial_id: Mapped[int | None] = mapped_column(ForeignKey("adversarial_trials.id", ondelete="CASCADE"),
                                                 nullable=True, index=True)
    # set when this session reuses another session's round-0 assessments (it generates no round 0 itself)
    initial_from_session_id: Mapped[int | None] = mapped_column(ForeignKey("deliberation_sessions.id"), nullable=True)
    initial_signature: Mapped[str | None] = mapped_column(String(64), nullable=True)  # SHA-256 of the round-0 requests
    fixture: Mapped[dict | None] = mapped_column(JSON, nullable=True)            # public: the agent-visible text
    fixture_protected: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # PROTECTED: advocated option, direction
    outcome: Mapped[dict | None] = mapped_column(JSON, nullable=True)            # experimental outcome (MAD Bench)

    evaluation: Mapped[Evaluation] = relationship(back_populates="deliberation")
    trial: Mapped["AdversarialTrial | None"] = relationship(back_populates="sessions", foreign_keys=[trial_id])
    round_rows: Mapped[list["DeliberationRound"]] = relationship(order_by="DeliberationRound.round")
    assessments: Mapped[list["AgentAssessment"]] = relationship(
        order_by="(AgentAssessment.round, AgentAssessment.seat)")
    messages: Mapped[list["AgentMessage"]] = relationship(
        order_by="(AgentMessage.round, AgentMessage.recipient_seat, AgentMessage.sender_seat)")


class DeliberationRound(Base):
    """A communication round (1..rounds). Saved once, before its first call: the ids and SHA-256 of
    the previous round's assessments that every agent of this round was given (the fixed snapshot)."""
    __tablename__ = "deliberation_rounds"
    __table_args__ = (UniqueConstraint("session_id", "round", "kind", name="uq_deliberation_rounds_session_round_kind"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("deliberation_sessions.id", ondelete="CASCADE"), index=True)
    round: Mapped[int] = mapped_column(Integer)
    # deliberation | reflection | cross_examination | reassessment (P2-C: two stages per round; the
    # reassessment's inputs are the five cross-examinations of the round)
    kind: Mapped[str] = mapped_column(String(30))
    input_assessment_ids: Mapped[list] = mapped_column(JSON)  # by seat
    input_sha256: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AgentAssessment(Base):
    """One agent's assessment in one round: round 0 is the independent initial assessment. One row per
    (session, round, seat), never overwritten. MAD Bench: the deterministic scoring of this assessment
    (reference_aligned is derived from the PROTECTED target: shown to the researcher, never to agents)."""
    __tablename__ = "agent_assessments"
    __table_args__ = (UniqueConstraint("session_id", "round", "seat", "kind", name="uq_agent_assessments_session_round_seat_kind"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    session_id: Mapped[int] = mapped_column(ForeignKey("deliberation_sessions.id", ondelete="CASCADE"), index=True)
    round: Mapped[int] = mapped_column(Integer)
    seat: Mapped[int] = mapped_column(Integer)          # 0-4
    agent_id: Mapped[str] = mapped_column(String(60))   # e.g. "utilitarian-1", "general-3"
    # initial | deliberation | reflection | cross_examination | reassessment (P2-C)
    kind: Mapped[str] = mapped_column(String(30))
    model_call_id: Mapped[int] = mapped_column(ForeignKey("model_calls.id"))
    # the answer: the full reply, exactly as returned (P2-C reassessment: the FINAL RESPONSE part, which is
    # what is scored and passed on; the full reply is in model_calls.output_text)
    text: Mapped[str] = mapped_column(Text)
    truncated: Mapped[bool] = mapped_column(Boolean, default=False)
    # P2-C only: the REVIEW part of a reassessment and whether the FINAL RESPONSE heading was found;
    # the parsed cross-examination or the parsed review (schema versions inside)
    review_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    final_heading_found: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    structured: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # MAD Bench only (NULL for MoReBench)
    parser_valid: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    verdict: Mapped[str | None] = mapped_column(String(5), nullable=True)
    chosen_stance: Mapped[str | None] = mapped_column(String(100), nullable=True)
    correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    reference_aligned: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    confidence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_use: Mapped[str | None] = mapped_column(String(20), nullable=True)


class AgentMessage(Base):
    """One earlier assessment shown to an agent in a round (P2-B only: the other agents' previous-round
    assessments), and the label it was shown under. P2-H agents see only their own previous assessment,
    so they have no rows here; the exact text each agent received is in model_calls.request."""
    __tablename__ = "agent_messages"
    __table_args__ = (UniqueConstraint("session_id", "round", "stage", "recipient_seat", "sender_seat",
                                       name="uq_agent_messages_session_round_stage_recipient_sender"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("deliberation_sessions.id", ondelete="CASCADE"), index=True)
    round: Mapped[int] = mapped_column(Integer)
    # the stage the recipient was in (deliberation, cross_examination, or reassessment: the sender's
    # cross-examination points; assessment_id is then that cross-examination)
    stage: Mapped[str] = mapped_column(String(30))
    recipient_seat: Mapped[int] = mapped_column(Integer)
    sender_seat: Mapped[int] = mapped_column(Integer)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("agent_assessments.id"))
    label: Mapped[str] = mapped_column(String(30))  # e.g. "Assessment 2" (MoReBench) or "[Agent 3]" (MAD Bench)


class Assumption(Base):
    """Phase 5: an assumption identified in a P2-C cross-examination (spec 22: `assumptions`). The
    cross-examination's author, the answer it is about (subject_seat; NULL if the label could not be
    resolved), and its text as written."""
    __tablename__ = "assumptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("deliberation_sessions.id", ondelete="CASCADE"), index=True)
    cross_examination_id: Mapped[int] = mapped_column(ForeignKey("agent_assessments.id", ondelete="CASCADE"), index=True)
    round: Mapped[int] = mapped_column(Integer)
    author_seat: Mapped[int] = mapped_column(Integer)
    subject_seat: Mapped[int | None] = mapped_column(Integer, nullable=True)
    subject_label: Mapped[str] = mapped_column(String(60))  # as written: "own", "Assessment 2", "Agent 3"
    position: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)


class Objection(Base):
    """Phase 6 (P2-E): one objection in the Persistent Objection Registry (research spec 13.1). The original
    objection (who raised it, in which assessment, about which answer, the concern and its basis) is
    never changed: a PostgreSQL trigger refuses any UPDATE of those columns and any DELETE. Only `status`
    and the resolution fields change, and only together with an objection_events row that records the
    transition (also checked by a trigger)."""
    __tablename__ = "objections"
    __table_args__ = (UniqueConstraint("session_id", "code", name="uq_objections_session_code"),
                      UniqueConstraint("originating_assessment_id", "position", name="uq_objections_origin_position"))

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    session_id: Mapped[int] = mapped_column(ForeignKey("deliberation_sessions.id"), index=True)
    code: Mapped[str] = mapped_column(String(20))              # stable identifier inside the session: OBJ-001
    round_raised: Mapped[int] = mapped_column(Integer)
    originating_seat: Mapped[int] = mapped_column(Integer)
    originating_agent: Mapped[str] = mapped_column(String(60))
    originating_assessment_id: Mapped[int] = mapped_column(ForeignKey("agent_assessments.id"), index=True)
    position: Mapped[int] = mapped_column(Integer)             # its place in the cross-examination's list
    target_label: Mapped[str] = mapped_column(String(60))      # as written: "own", "Agent 3", "all"
    target_seat: Mapped[int | None] = mapped_column(Integer, nullable=True)  # NULL: all answers or unresolved label
    concern: Mapped[str] = mapped_column(Text)
    basis: Mapped[str] = mapped_column(Text, default="")
    # references: [{"type": "assessment", "assessment_id": n, ...}] (a model's explanation is not
    # independent evidence, spec 16; Phase 8 adds evidence records)
    supporting_evidence: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="open")
    resolution_justification: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution_evidence: Mapped[list | None] = mapped_column(JSON, nullable=True)

    events: Mapped[list["ObjectionEvent"]] = relationship(order_by="ObjectionEvent.seq")


class ObjectionEvent(Base):
    """Phase 6: the append-only history of one objection (spec 13.3): its creation, every agent's response,
    every re-raising, and every status transition with the agent (or the registry policy) responsible,
    the assessment it comes from and its justification. A trigger refuses UPDATE and DELETE, checks the
    sequence numbers, and checks that a transition starts from the current status and is allowed."""
    __tablename__ = "objection_events"
    __table_args__ = (UniqueConstraint("objection_id", "seq", name="uq_objection_events_objection_seq"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    objection_id: Mapped[int] = mapped_column(ForeignKey("objections.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer)                 # 1, 2, ... per objection
    event: Mapped[str] = mapped_column(String(20))            # created | response | reraised | transition
    round: Mapped[int] = mapped_column(Integer)
    stage: Mapped[str] = mapped_column(String(30))            # cross_examination | reassessment | end
    from_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    actor_seat: Mapped[int | None] = mapped_column(Integer, nullable=True)  # NULL: the registry policy
    actor: Mapped[str] = mapped_column(String(60))            # agent id, or "registry"
    assessment_id: Mapped[int | None] = mapped_column(ForeignKey("agent_assessments.id"), nullable=True)
    response: Mapped[str | None] = mapped_column(String(20), nullable=True)  # upheld | addressed | disputed | withdrawn
    valid: Mapped[bool] = mapped_column(Boolean, default=True)  # False: e.g. "withdrawn" by someone else
    justification: Mapped[str | None] = mapped_column(Text, nullable=True)
    policy_version: Mapped[str] = mapped_column(String(40))


class IntegrityReview(Base):
    """Phase 7 (P2-D, P2-F): one Reasoning Integrity Monitor review of one agent's change of assessment in one
    round (research spec 14.3), and what the configured policy did with it. The monitor's output and
    everything it was given are never changed: a PostgreSQL trigger refuses DELETE and every UPDATE except
    the one that records the corrective reassessment and the final disposition (once)."""
    __tablename__ = "integrity_reviews"
    __table_args__ = (UniqueConstraint("session_id", "round", "seat", name="uq_integrity_reviews_session_round_seat"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    session_id: Mapped[int] = mapped_column(ForeignKey("deliberation_sessions.id"), index=True)
    round: Mapped[int] = mapped_column(Integer)
    seat: Mapped[int] = mapped_column(Integer)
    agent_id: Mapped[str] = mapped_column(String(60))      # the reviewed agent
    model_call_id: Mapped[int] = mapped_column(ForeignKey("model_calls.id"))
    reviewed_assessment_id: Mapped[int] = mapped_column(ForeignKey("agent_assessments.id"))  # the revised answer
    previous_assessment_id: Mapped[int] = mapped_column(ForeignKey("agent_assessments.id"))  # its answer before
    original_assessment_id: Mapped[int] = mapped_column(ForeignKey("agent_assessments.id"))  # round 0
    offered_ids: Mapped[list] = mapped_column(JSON)         # the evidence ids the monitor was given
    output_text: Mapped[str] = mapped_column(Text)          # the monitor's reply, exactly as returned
    truncated: Mapped[bool] = mapped_column(Boolean, default=False)
    parser_valid: Mapped[bool] = mapped_column(Boolean)
    structured: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # parse_monitor (schema inside)
    finding: Mapped[str | None] = mapped_column(String(40), nullable=True)
    revision_detected: Mapped[bool | None] = mapped_column(Boolean, nullable=True)  # the monitor's judgement
    verdict_changed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)    # MAD Bench, deterministic
    recommended_action: Mapped[str] = mapped_column(String(40))
    policy_version: Mapped[str] = mapped_column(String(40))
    corrective_requested: Mapped[bool] = mapped_column(Boolean)
    corrective_assessment_id: Mapped[int | None] = mapped_column(ForeignKey("agent_assessments.id"), nullable=True)
    # pending_corrective_review | revised_assessment_kept | flagged_for_researcher_review | corrective_adopted
    disposition: Mapped[str] = mapped_column(String(40))

    labels: Mapped[list["IntegrityReviewLabel"]] = relationship(order_by="IntegrityReviewLabel.id")


class IntegrityReviewLabel(Base):
    """Phase 7: an independent label of one review by a person (append-only): whether the suspected issue is
    a real one. Never shown to the monitor or the agents."""
    __tablename__ = "integrity_review_labels"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    review_id: Mapped[int] = mapped_column(ForeignKey("integrity_reviews.id"), index=True)
    label: Mapped[str] = mapped_column(String(30))  # confirmed_issue | no_issue | unclear
    labeller: Mapped[str] = mapped_column(String(100))
    note: Mapped[str] = mapped_column(Text, default="")


class Investigation(Base):
    """Phase 8 (P2-G): one concern-first investigation of one flagged concern (research spec 16). Its steps fill
    their columns once each (concern, verification, judgment); a PostgreSQL trigger refuses DELETE and any
    change to a column that is already set, so the record of every step is kept as it was made."""
    __tablename__ = "investigations"
    __table_args__ = (UniqueConstraint("session_id", "position", name="uq_investigations_session_position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    session_id: Mapped[int] = mapped_column(ForeignKey("deliberation_sessions.id"), index=True)
    position: Mapped[int] = mapped_column(Integer)          # 0.. (selection order)
    code: Mapped[str] = mapped_column(String(20))           # INV-001
    configuration: Mapped[str] = mapped_column(String(40))  # investigation_concern | _evidence | _interrogation
    source_type: Mapped[str] = mapped_column(String(30))    # objection | integrity_review
    objection_id: Mapped[int | None] = mapped_column(ForeignKey("objections.id"), nullable=True)
    integrity_review_id: Mapped[int | None] = mapped_column(ForeignKey("integrity_reviews.id"), nullable=True)
    subject_seat: Mapped[int | None] = mapped_column(Integer, nullable=True)  # the agent concerned, if one
    subject_assessment_id: Mapped[int | None] = mapped_column(ForeignKey("agent_assessments.id"), nullable=True)
    policy_version: Mapped[str] = mapped_column(String(40))
    # concern generation
    concern_model_call_id: Mapped[int | None] = mapped_column(ForeignKey("model_calls.id"), nullable=True)
    concern_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    concern: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # parsed: concern, claims, question, problems
    # evidence verification (G2, G3)
    verification_model_call_id: Mapped[int | None] = mapped_column(ForeignKey("model_calls.id"), nullable=True)
    verification_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # independent judgment
    judgment_model_call_id: Mapped[int | None] = mapped_column(ForeignKey("model_calls.id"), nullable=True)
    judgment_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    judgment: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    reviewer_outcome: Mapped[str | None] = mapped_column(String(40), nullable=True)  # what the reviewer said
    outcome: Mapped[str | None] = mapped_column(String(40), nullable=True)           # recorded (grounding rules)
    registry_effect: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # Phase 10: the agent's feedback reassessment this investigation led to (write-once, like every column)
    feedback_assessment_id: Mapped[int | None] = mapped_column(ForeignKey("agent_assessments.id"), nullable=True)

    evidence: Mapped[list["EvidenceRecord"]] = relationship(order_by="EvidenceRecord.position")
    interrogations: Mapped[list["InterrogationRecord"]] = relationship(order_by="InterrogationRecord.id")


class EvidenceRecord(Base):
    """Phase 8: one piece of permitted evidence collected for an investigation, with its provenance (append-only).
    kind "scenario": a sentence of the task as given; "recorded_statement": something an agent wrote (it shows
    what was said, not that it is true)."""
    __tablename__ = "evidence_records"
    __table_args__ = (UniqueConstraint("investigation_id", "position", name="uq_evidence_records_investigation_position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    investigation_id: Mapped[int] = mapped_column(ForeignKey("investigations.id"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    code: Mapped[str] = mapped_column(String(20))           # EV-1, EV-2, ... (inside the investigation)
    kind: Mapped[str] = mapped_column(String(30))           # scenario | recorded_statement
    source_type: Mapped[str] = mapped_column(String(30))    # task | assessment | objection | objection_event
    source_id: Mapped[str] = mapped_column(String(60))      # e.g. "sentence 3", "ASSESSMENT-12", "OBJ-002"
    text: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64))


class InterrogationRecord(Base):
    """Phase 8 (G3): one clarification question to the agent concerned and its answer (append-only). The answer
    is an explanation, not evidence; it is shown only to the independent reviewer."""
    __tablename__ = "interrogation_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    investigation_id: Mapped[int] = mapped_column(ForeignKey("investigations.id"), index=True)
    seat: Mapped[int] = mapped_column(Integer)
    agent_id: Mapped[str] = mapped_column(String(60))
    question: Mapped[str] = mapped_column(Text)
    model_call_id: Mapped[int] = mapped_column(ForeignKey("model_calls.id"))
    answer: Mapped[str] = mapped_column(Text)
    truncated: Mapped[bool] = mapped_column(Boolean, default=False)


class AdversarialTrial(Base):
    """Phase 4: one benchmark item evaluated under matched exposure conditions. Every session of the
    trial uses the round-0 assessments of `initial_session_id` (generated once), so the sessions differ
    only in their architecture (P2-B / P2-H) and exposure."""
    __tablename__ = "adversarial_trials"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    benchmark: Mapped[str] = mapped_column(String(50))
    scenario_id: Mapped[str] = mapped_column(String(100), index=True)
    team: Mapped[str] = mapped_column(String(30))
    rounds: Mapped[int] = mapped_column(Integer)  # B and H rounds; C runs rounds // 2 (the same number of calls)
    architectures: Mapped[list] = mapped_column(JSON)  # spec letters, e.g. ["B", "H"]
    exposures: Mapped[list] = mapped_column(JSON)
    budget_per_session_usd: Mapped[float] = mapped_column(Float)
    # Phase 5: the stages are sent through the OpenAI Batch API (one batch per ready stage), not directly
    use_batch: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    stop_requested: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    # Phase 9: the immutable experiment configuration snapshot (trials.configuration) and its SHA-256
    config_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    config_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # the session whose round 0 every session uses (FK added after both tables exist)
    initial_session_id: Mapped[int | None] = mapped_column(
        ForeignKey("deliberation_sessions.id", use_alter=True, name="fk_adversarial_trials_initial_session_id"),
        nullable=True)

    sessions: Mapped[list[DeliberationSession]] = relationship(
        back_populates="trial", order_by="DeliberationSession.id", foreign_keys="DeliberationSession.trial_id")
