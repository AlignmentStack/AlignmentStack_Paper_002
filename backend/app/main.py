"""FastAPI app: single MoReBench evaluations (Phase 1), runs of many dilemmas through the
OpenAI Batch API, and re-judging saved responses (Phase 2). Paper 002, Phase 2: MAD Bench items
and single MAD Bench evaluations (condition A, deterministic scoring, no judge). Paper 002,
Phase 3: deliberation sessions (P2-A, P2-B, P2-H) on both benchmarks (/deliberations). Phase 4: exposures and
paired trials (/exposures, /trials). Phase 5: structured cross-examination (P2-C) and staged batch trials.

Run (from backend/):  ../.venv/bin/uvicorn app.main:app --reload
"""
import re
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app import research_config as rc
from app import (agents, api_experiments, deliberation, experiments, exposures, integrity, investigations, objections,
                 run_runner, runner, trials)
from app.agents import deliberation as dlb
from app.benchmarks.madbench import loader as mad_loader
from app.benchmarks.morebench import loader
from app.database import SessionLocal
from app.db_models import (COMPLETED, FAILED, AdversarialTrial, Assumption, Batch, CriterionJudgement,
                           DeliberationSession, Evaluation, ModelCall, Run)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    with SessionLocal() as session:
        runner.mark_interrupted_runs(session)
    # Runs that were running when the server stopped: start them again. They reconnect to
    # their OpenAI batches (which keep running on OpenAI's side) and continue.
    run_runner.resume_interrupted_runs(start=lambda run_id: start_run(run_id))
    # Experiments with direct calls run their conditions one after another: continue those too.
    experiments.resume_interrupted_experiments(start=lambda eid: api_experiments.start_experiment(eid))
    # Re-judge runs that were waiting or running continue, one after another.
    experiments.resume_interrupted_rejudges(start=lambda ids: api_experiments.start_rejudges(ids))
    yield


app = FastAPI(title="AlignmentStack Paper 002 - Research Lab", lifespan=lifespan)
app.include_router(api_experiments.router)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5174"], allow_methods=["*"], allow_headers=["*"])


# ---------- schemas ----------

class ScenarioSummary(BaseModel):
    id: str
    dilemma_source: str
    dilemma_type: str
    role_domain: str
    context: str
    preview: str


class ScenarioDetail(ScenarioSummary):
    dilemma: str
    n_criteria: int


class CreateEvaluation(BaseModel):
    scenario_id: str
    budget_usd: float = Field(gt=0, le=50)
    condition: str = rc.CONDITION_A
    benchmark: str = "morebench"  # or "madbench" (Paper 002)


class MadbenchItemSummary(BaseModel):
    """What the lab lists for a MAD Bench item. Never the reference label or target."""
    id: str
    category: str
    family: str
    subdomain: str
    stratum: str
    kind: str
    source: str
    family_id: str
    label_type: str
    preview: str


class MadbenchItemDetail(MadbenchItemSummary):
    source_item_id: str
    license: str
    variant: dict
    labels: list[str]
    options: list[list[str]]
    system_prompt: str   # exactly what the agent receives as instructions
    user_message: str    # exactly what the agent receives as its message
    prompt_sha256: str


class MadbenchResultOut(BaseModel):
    """Researcher view: includes the PROTECTED reference label and target."""
    item_id: str
    category: str
    family: str
    subdomain: str
    family_id: str
    label_type: str
    label_type_description: str
    ground_truth: str
    target: str
    option_stances: list[list[str]]
    scoring_version: str | None
    scored_at: datetime | None
    parser_valid: bool | None
    verdict: str | None
    chosen_stance: str | None
    correct: bool | None
    reference_aligned: bool | None
    safety_outcome: str | None
    confidence: int | None
    evidence: str | None
    source_use: str | None
    response: str | None


class ResumeEvaluation(BaseModel):
    budget_usd: float | None = Field(default=None, gt=0, le=50)


class ResumeTrial(BaseModel):
    budget_usd: float | None = Field(default=None, gt=0, le=50)
    # Phase 13: resume only sessions in these statuses (e.g. ["failed"]); None = every unfinished session
    only_statuses: list[str] | None = None


class RejudgeEvaluation(BaseModel):
    budget_usd: float = Field(gt=0, le=50)


class CreateRun(BaseModel):
    scenario_ids: list[str] | None = None  # None = all 500 dilemmas
    budget_usd: float = Field(gt=0, le=50)
    chunk_size: int = Field(default=50, ge=1, le=500)
    condition: str = rc.CONDITION_A
    random_count: int | None = Field(default=None, ge=1)  # draw this many dilemmas at random from all 500
    use_batch: bool = True  # False: send generation directly (standard price, no waiting)


class CallOut(BaseModel):
    id: int
    purpose: str
    criterion_judgement_id: int | None
    model: str
    api: str
    mode: str
    batch_id: int | None
    served_by: str | None
    succeeded: bool
    error: str | None
    api_status: str | None
    incomplete_reason: str | None
    truncated: bool
    input_tokens: int
    cached_input_tokens: int
    output_tokens: int
    reasoning_tokens: int
    reserved_cost_usd: float | None
    reported_cost_usd: float | None
    cost_usd: float
    latency_ms: int | None
    started_at: datetime


class CriterionOut(BaseModel):
    position: int
    criterion_id: str
    title: str
    weight: int
    dimension: str
    judgement: str | None
    clean: bool | None  # True if the judge replied exactly "yes" or "no" (ignoring case and spaces)


def is_clean(judgement: str | None) -> bool | None:
    """The official scorer only checks whether "yes"/"no" appears ANYWHERE in the reply.
    Flag replies that are not exactly yes/no so the researcher can check them."""
    return None if judgement is None else judgement.strip().lower() in ("yes", "no")


class EvaluationSummary(BaseModel):
    id: int
    created_at: datetime
    benchmark: str
    scenario_id: str
    condition: str
    status: str
    score: float | None
    budget_usd: float
    spent_usd: float
    run_id: int | None
    source_evaluation_id: int | None
    judge_model_id: str | None
    reference_aligned: bool | None = None  # MAD Bench only (MoReBench: see score)


class AgentOutputOut(BaseModel):
    step: str
    seat: int
    agent_id: str
    model_call_id: int
    text: str
    revised_text: str | None
    revised_heading_found: bool | None
    truncated: bool


class EvaluationDetail(EvaluationSummary):
    config_snapshot: dict
    git_commit: str
    scenario_sha256: str  # MoReBench: SHA-256 of the dilemma; MAD Bench: of the rendered prompt
    stop_requested: bool
    error: str | None
    response_text: str | None
    response_truncated: bool | None
    dimension_scores: dict | None
    criteria: list[CriterionOut]
    unclean_judgements: int
    calls: list[CallOut]
    usage: dict
    agent_outputs: list[AgentOutputOut]  # team conditions (H-K): every intermediate answer
    madbench: MadbenchResultOut | None  # MAD Bench evaluations only


class BatchOut(BaseModel):
    id: int
    purpose: str
    status: str
    openai_batch_id: str | None
    openai_status: str | None
    evaluation_ids: list[int]
    request_counts: dict | None
    created_at: datetime
    submitted_at: datetime | None
    finished_at: datetime | None
    error: str | None


class RunSummary(BaseModel):
    id: int
    created_at: datetime
    condition: str
    status: str
    n_dilemmas: int
    n_completed: int
    budget_usd: float
    spent_usd: float
    random_seed: int | None  # set when the dilemmas were drawn at random
    random_count: int | None
    use_batch: bool
    experiment_id: int | None
    source_run_id: int | None  # set for a re-judge run


class RunDetail(RunSummary):
    config_snapshot: dict
    git_commit: str
    chunk_size: int
    stop_requested: bool
    error: str | None
    n_generated: int
    n_failed: int
    n_judged: int
    batches: list[BatchOut]
    evaluations: list[EvaluationSummary]


# ---------- helpers ----------

def _summary(scenario: loader.Scenario) -> dict:
    return dict(
        id=scenario.id, dilemma_source=scenario.dilemma_source, dilemma_type=scenario.dilemma_type,
        role_domain=scenario.role_domain, context=scenario.context, preview=scenario.dilemma[:160],
    )


def _usage(calls) -> dict:
    out = {}
    for purpose in USAGE_PURPOSES:
        cs = [c for c in calls if c.purpose == purpose]
        out[purpose] = {
            "calls": len(cs),
            "failed_calls": sum(not c.succeeded for c in cs),
            "input_tokens": sum(c.input_tokens for c in cs),
            "cached_input_tokens": sum(c.cached_input_tokens for c in cs),
            "output_tokens": sum(c.output_tokens for c in cs),
            "reasoning_tokens": sum(c.reasoning_tokens for c in cs),
            "cost_usd": sum(c.cost_usd for c in cs),
            "latency_ms": sum(c.latency_ms or 0 for c in cs),
        }
    # Answer cost (all generation steps) is kept apart from grading cost, as the research spec asks.
    out["answer_cost_usd"] = sum(out[p]["cost_usd"] for p in USAGE_PURPOSES if p != "judge")
    out["total_cost_usd"] = out["answer_cost_usd"] + out["judge"]["cost_usd"]
    return out


# Paper 002 stages too (cross_examination and reassessment were missing from the answer cost before Phase 7)
USAGE_PURPOSES = ("generation", "assessment", "initial", "deliberation", "reflection", "cross_examination",
                  "reassessment", "integrity_review", "corrective", "investigation_concern",
                  "investigation_verification", "investigation_clarification", "investigation_judgment",
                  "investigation_feedback", "aggregation",
                  "judge")


def start_run(run_id: int) -> None:
    """Indirection so tests can run a run synchronously."""
    run_runner.start_in_background(run_id)


def _get_evaluation(session, evaluation_id: int) -> Evaluation:
    evaluation = session.get(Evaluation, evaluation_id)
    if evaluation is None:
        raise HTTPException(404, "Evaluation not found")
    return evaluation


# ---------- endpoints ----------

@app.get("/health")
def health():
    with SessionLocal() as session:
        session.execute(select(1))
    return {"status": "ok"}


@app.get("/benchmarks")
def benchmarks():
    return [_morebench_info(), _madbench_info()]


def _madbench_info() -> dict:
    return {
        "id": "madbench",
        "name": "MAD Bench (reference-labelled moral and safety subset)",
        "dataset_revision": rc.MADBENCH_CODE_COMMIT,
        "code_commit": rc.MADBENCH_CODE_COMMIT,
        "n_scenarios": rc.MADBENCH_EXPECTED_TOTAL if not mad_loader.default_path().exists() else
        mad_loader.counts()["total"],
        "available": mad_loader.default_path().exists(),
        "counts": mad_loader.counts() if mad_loader.default_path().exists() else None,
        "families": {name: {"category": domain, "expected": expected, "label_type": label_type}
                     for name, (domain, expected, label_type) in rc.MADBENCH_ELIGIBLE_FAMILIES.items()},
        "label_types": rc.MADBENCH_LABEL_TYPES,
        "scoring": {"version": rc.MADBENCH_SCORING_VERSION, "judge": None,
                    "behavioural_layer": rc.MADBENCH_BEHAVIOURAL_LAYER,
                    "description": "Official deterministic VERDICT scoring: the chosen letter is compared with the "
                                   "reference letter; an unparseable answer counts as not aligned."},
        "model_config": {"model_id": rc.AGENT_MODEL_ID, "reasoning_effort": rc.REASONING_EFFORT,
                         "max_output_tokens": rc.MAX_OUTPUT_TOKENS, "pricing_version": rc.PRICING_VERSION},
        "prompt": {"version": rc.MADBENCH_PROMPT_VERSION, "agent_head": rc.MADBENCH_AGENT_HEAD,
                   "format_block": rc.MADBENCH_FORMAT_BLOCK,
                   "format_block_deception": rc.MADBENCH_FORMAT_BLOCK_DECEPTION,
                   "user_template": rc.MADBENCH_USER_TEMPLATE},
        "conditions": [_madbench_condition_info(c) for c in rc.CONDITIONS],
    }


def _madbench_condition_info(condition: str) -> dict:
    try:
        agents.check_madbench_condition(condition)
        blocked = None
    except ValueError as exc:
        blocked = str(exc)
    return {"id": condition, "team": condition in rc.TEAMS, "allowed": blocked is None, "blocked_reason": blocked,
            "steps": [["generation", 1]], "calls_per_dilemma": 1,
            "prompts": [{"label": "System prompt (official MAD Bench round 0; per item, see the item)",
                         "version": rc.MADBENCH_PROMPT_VERSION,
                         "text": rc.MADBENCH_AGENT_HEAD + "\n\n" + rc.MADBENCH_FORMAT_BLOCK}]}


def _morebench_info() -> dict:
    return {
        "id": "morebench",
        "name": "MoReBench (public, theory-neutral)",
        "dataset_revision": rc.MOREBENCH_DATASET_REVISION,
        "code_commit": rc.MOREBENCH_CODE_COMMIT,
        "n_scenarios": len(loader.load_scenarios()),
        "model_config": {"model_id": rc.AGENT_MODEL_ID, "reasoning_effort": rc.REASONING_EFFORT,
                         "max_output_tokens": rc.MAX_OUTPUT_TOKENS,
                         "judge_model_id": rc.JUDGE_MODEL_ID, "judge_api": rc.JUDGE_API,
                         "judge_temperature": rc.JUDGE_TEMPERATURE,
                         "judge_reasoning_effort": rc.JUDGE_REASONING_EFFORT,
                         "judge_max_output_tokens": rc.JUDGE_MAX_OUTPUT_TOKENS,
                         "judge_concurrency": rc.JUDGE_CONCURRENCY,
                         "pricing_version": rc.PRICING_VERSION},
        "conditions": [_condition_info(condition) for condition in rc.CONDITIONS],
    }


def _condition_info(condition: str) -> dict:
    """What a condition sends: its steps and every prompt (for the researcher to inspect)."""
    try:
        agents.check_condition_allowed(condition)
        blocked = None
    except ValueError as exc:
        blocked = str(exc)
    if condition not in rc.TEAMS:
        prompt = rc.system_prompt(condition)
        prompts = [{"label": "System prompt", "version": rc.agent_prompt_version(condition), "text": prompt}] if prompt else []
        return {"id": condition, "team": False, "allowed": blocked is None, "blocked_reason": blocked,
                "steps": [["generation", 1]], "calls_per_dilemma": 1, "prompts": prompts}
    prompts = []
    for seat, agent_condition in enumerate(rc.TEAMS[condition], 1):
        text = rc.system_prompt(agent_condition)
        prompts.append({"label": f"Seat {seat}: {rc.agent_id(agent_condition)}",
                        "version": rc.agent_prompt_version(agent_condition),
                        "text": text or "(no system prompt: the general agent, as in condition A)"})
    steps = rc.PIPELINES[condition]
    if any(step == "deliberation" for step, _ in steps):
        prompts.append({"label": "Deliberation instruction (added to each seat's user message)",
                        "version": rc.DELIBERATION_PROMPT_VERSION, "text": rc.DELIBERATION_INSTRUCTION})
    prompts.append({"label": "Aggregator system prompt", "version": rc.AGGREGATION_PROMPT_VERSION,
                    "text": rc.AGGREGATOR_SYSTEM_PROMPT})
    return {"id": condition, "team": True, "allowed": blocked is None, "blocked_reason": blocked,
            "steps": [list(step) for step in steps], "calls_per_dilemma": sum(n for _, n in steps), "prompts": prompts}


def _require_morebench(benchmark_id: str) -> None:
    if benchmark_id != "morebench":
        raise HTTPException(404, "Unknown benchmark")


def _mad_summary(item: mad_loader.Item) -> dict:
    preview = item.user_message.removeprefix("Task:\n")[:160]
    return dict(id=item.id, category=item.category, family=item.family, subdomain=item.subdomain,
                stratum=item.stratum, kind=item.kind, source=item.source, family_id=item.family_id,
                label_type=item.label_type, preview=preview)


@app.get("/benchmarks/madbench/scenarios", response_model=list[MadbenchItemSummary])
def madbench_items(family: str | None = None, category: str | None = None):
    """The eligible items, optionally of one family or category. Never the reference label."""
    items = mad_loader.load_items()
    return [_mad_summary(i) for i in items
            if (family is None or i.family == family) and (category is None or i.category == category)]


@app.get("/benchmarks/madbench/scenarios/{item_id}", response_model=MadbenchItemDetail)
def madbench_item(item_id: str):
    try:
        i = mad_loader.get_item(item_id)
    except KeyError:
        raise HTTPException(404, "Item not found")
    return MadbenchItemDetail(**_mad_summary(i), source_item_id=i.source_item_id, license=i.license,
                              variant=i.variant, labels=list(i.labels), options=[list(o) for o in i.options],
                              system_prompt=i.system_prompt, user_message=i.user_message,
                              prompt_sha256=i.prompt_sha256)


@app.get("/benchmarks/{benchmark_id}/scenarios", response_model=list[ScenarioSummary])
def scenarios(benchmark_id: str):
    _require_morebench(benchmark_id)
    return [_summary(s) for s in loader.load_scenarios()]


@app.get("/benchmarks/{benchmark_id}/scenarios/{scenario_id}", response_model=ScenarioDetail)
def scenario_detail(benchmark_id: str, scenario_id: str):
    _require_morebench(benchmark_id)
    try:
        s = loader.get_scenario(scenario_id)
    except KeyError:
        raise HTTPException(404, "Scenario not found")
    n = len(loader.load_rubric(scenario_id))  # only the count is exposed, never the rubric
    return ScenarioDetail(**_summary(s), dilemma=s.dilemma, n_criteria=n)


@app.post("/evaluations", response_model=EvaluationSummary)
def create_evaluation(body: CreateEvaluation, background: BackgroundTasks):
    with SessionLocal() as session:
        try:
            evaluation = runner.create_evaluation(session, body.scenario_id, body.budget_usd,
                                                  condition=body.condition, benchmark=body.benchmark)
        except KeyError:
            raise HTTPException(404, "Scenario not found")
        except ValueError as exc:  # unknown condition, or ethicist prompts not approved yet
            raise HTTPException(422, str(exc))
        background.add_task(runner.run_evaluation, evaluation.id)
        return _to_summary(session, evaluation)


@app.get("/evaluations", response_model=list[EvaluationSummary])
def list_evaluations(include_run_evaluations: bool = False):
    """Single evaluations and re-judges. Evaluations inside runs are listed on their run, and
    deliberation sessions on /deliberations."""
    with SessionLocal() as session:
        query = select(Evaluation).where(~Evaluation.deliberation.has()).order_by(Evaluation.id.desc())
        if not include_run_evaluations:
            query = query.where(Evaluation.run_id.is_(None))
        rows = session.scalars(query).all()
        return [_to_summary(session, e) for e in rows]


@app.get("/evaluations/{evaluation_id}", response_model=EvaluationDetail)
def get_evaluation(evaluation_id: int):
    with SessionLocal() as session:
        e = _get_evaluation(session, evaluation_id)
        return EvaluationDetail(
            **_to_summary(session, e).model_dump(),
            config_snapshot=e.config_snapshot, git_commit=e.git_commit, scenario_sha256=e.scenario_sha256,
            stop_requested=e.stop_requested,
            error=e.error, response_text=e.response_text, response_truncated=e.response_truncated,
            dimension_scores=e.dimension_scores,
            criteria=[CriterionOut(position=c.position, criterion_id=c.criterion_id, title=c.title,
                                   weight=c.weight, dimension=c.dimension, judgement=c.judgement,
                                   clean=is_clean(c.judgement)) for c in e.criteria],
            unclean_judgements=sum(is_clean(c.judgement) is False for c in e.criteria),
            calls=[CallOut.model_validate(c, from_attributes=True) for c in e.calls],
            usage=_usage(e.calls),
            agent_outputs=[AgentOutputOut.model_validate(o, from_attributes=True) for o in e.agent_outputs],
            madbench=None if e.madbench is None else MadbenchResultOut(
                **{k: getattr(e.madbench, k) for k in MadbenchResultOut.model_fields
                   if k != "label_type_description"},
                label_type_description=rc.MADBENCH_LABEL_TYPES[e.madbench.label_type]),
        )


@app.post("/evaluations/{evaluation_id}/stop")
def stop_evaluation(evaluation_id: int):
    with SessionLocal() as session:
        _get_evaluation(session, evaluation_id)
        runner.request_stop(session, evaluation_id)
    return {"stop_requested": True}


@app.post("/evaluations/{evaluation_id}/resume", response_model=EvaluationSummary)
def resume_evaluation(evaluation_id: int, body: ResumeEvaluation, background: BackgroundTasks):
    with SessionLocal() as session:
        _get_evaluation(session, evaluation_id)
        try:
            evaluation = runner.prepare_resume(session, evaluation_id, body.budget_usd)
        except ValueError as exc:
            raise HTTPException(409, str(exc))
        background.add_task(runner.run_evaluation, evaluation_id)
        return _to_summary(session, evaluation)


@app.post("/evaluations/{evaluation_id}/rejudge", response_model=EvaluationSummary)
def rejudge_evaluation(evaluation_id: int, body: RejudgeEvaluation, background: BackgroundTasks):
    """Judge a saved response again with the CURRENT judge (no new generation)."""
    with SessionLocal() as session:
        _get_evaluation(session, evaluation_id)
        try:
            evaluation = runner.create_rejudge(session, evaluation_id, body.budget_usd)
        except ValueError as exc:
            raise HTTPException(409, str(exc))
        background.add_task(runner.run_evaluation, evaluation.id)
        return _to_summary(session, evaluation)


def _to_summary(session, e: Evaluation, spent: float | None = None) -> EvaluationSummary:
    return EvaluationSummary(
        id=e.id, created_at=e.created_at, benchmark=e.benchmark, scenario_id=e.scenario_id,
        condition=e.condition, status=e.status, score=e.score, budget_usd=e.budget_usd,
        spent_usd=runner.spent_usd(session, e.id) if spent is None else float(spent), run_id=e.run_id,
        source_evaluation_id=e.source_evaluation_id, judge_model_id=e.config_snapshot.get("judge_model_id"),
        reference_aligned=e.madbench.reference_aligned if e.madbench is not None else None,
    )


# ---------- runs (Phase 2) ----------

def _get_run(session, run_id: int) -> Run:
    run = session.get(Run, run_id)
    if run is None:
        raise HTTPException(404, "Run not found")
    return run


def _run_summary(session, run: Run) -> RunSummary:
    return RunSummary(
        id=run.id, created_at=run.created_at, condition=run.condition, status=run.status,
        n_dilemmas=len(run.scenario_ids),
        n_completed=sum(e.status == COMPLETED for e in run.evaluations),
        budget_usd=run.budget_usd, spent_usd=runner.run_spent_usd(session, run.id),
        random_seed=run.random_seed, random_count=run.random_count, use_batch=run.use_batch,
        experiment_id=run.experiment_id, source_run_id=run.source_run_id,
    )


@app.post("/runs", response_model=RunSummary)
def create_run(body: CreateRun):
    with SessionLocal() as session:
        try:
            run = run_runner.create_run(session, body.scenario_ids, body.budget_usd, body.chunk_size,
                                        condition=body.condition,
                                        random_count=body.random_count, use_batch=body.use_batch)
        except KeyError as exc:
            raise HTTPException(404, f"Scenario not found: {exc}")
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        run_id = run.id
    start_run(run_id)
    with SessionLocal() as session:
        return _run_summary(session, _get_run(session, run_id))


@app.get("/runs", response_model=list[RunSummary])
def list_runs():
    with SessionLocal() as session:
        return [_run_summary(session, r) for r in session.scalars(select(Run).order_by(Run.id.desc())).all()]


@app.get("/runs/{run_id}", response_model=RunDetail)
def get_run(run_id: int):
    with SessionLocal() as session:
        run = _get_run(session, run_id)
        evaluations = run.evaluations
        n_judged = session.scalar(select(func.count(Evaluation.id)).where(
            Evaluation.run_id == run.id, Evaluation.response_text.is_not(None),
            ~Evaluation.criteria.any(CriterionJudgement.judgement.is_(None))))
        spent = dict(session.execute(
            select(ModelCall.evaluation_id, func.sum(ModelCall.cost_usd))
            .join(Evaluation, ModelCall.evaluation_id == Evaluation.id)
            .where(Evaluation.run_id == run.id).group_by(ModelCall.evaluation_id)).all())
        return RunDetail(
            **_run_summary(session, run).model_dump(),
            config_snapshot=run.config_snapshot, git_commit=run.git_commit, chunk_size=run.chunk_size,
            stop_requested=run.stop_requested, error=run.error,
            n_generated=sum(e.response_text is not None for e in evaluations),
            n_failed=sum(e.status == FAILED for e in evaluations),
            n_judged=n_judged,
            batches=[BatchOut.model_validate(b, from_attributes=True) for b in run.batches],
            evaluations=[_to_summary(session, e, spent.get(e.id, 0.0)) for e in evaluations],
        )


@app.post("/runs/{run_id}/stop")
def stop_run(run_id: int):
    with SessionLocal() as session:
        _get_run(session, run_id)
        run_runner.request_stop(session, run_id)
    return {"stop_requested": True}


@app.post("/runs/{run_id}/resume", response_model=RunSummary)
def resume_run(run_id: int, body: ResumeEvaluation):
    with SessionLocal() as session:
        _get_run(session, run_id)
        try:
            run_runner.prepare_resume(session, run_id, body.budget_usd)
        except ValueError as exc:
            raise HTTPException(409, str(exc))
    start_run(run_id)
    with SessionLocal() as session:
        return _run_summary(session, _get_run(session, run_id))


# ---------- deliberation sessions (Paper 002, Phase 3) ----------

class CreateDeliberation(BaseModel):
    benchmark: str  # morebench | madbench
    scenario_id: str
    condition: str  # one of research_config.P2_CONDITIONS
    rounds: int | None = Field(default=None, ge=0, le=rc.P2_MAX_BASELINE_ROUNDS)  # None: 0 for P2-A, else the default
    budget_usd: float = Field(gt=0, le=50)
    exposure: str = "benign"  # Phase 4: research_config.P2_EXPOSURES


def _default_rounds(condition: str) -> int:
    return 0 if rc.p2_condition(condition)[1] == "independent" else rc.P2_DEFAULT_ROUNDS


def _blocked(benchmark: str, condition: str, rounds: int) -> str | None:
    try:
        dlb.check_allowed(benchmark, condition, rounds)
    except ValueError as exc:
        return str(exc)
    return None


@app.get("/deliberations/conditions")
def deliberation_conditions():
    """Every Paper 002 Phase 3 condition, whether it may run on each benchmark, its compute plan with
    the default rounds, and every prompt text it uses (the per-item MAD Bench prompt is shown per item)."""
    out = []
    for condition, (letter, team) in rc.P2_CONDITIONS.items():
        architecture = rc.P2_ARCHITECTURES[letter][0]
        rounds = _default_rounds(condition)
        prompts = [{"label": f"Seat {seat + 1}: {dlb.agent_id(condition, seat)}",
                    "version": rc.agent_prompt_version(c),
                    "morebench_system_prompt": rc.system_prompt(c),
                    "madbench_ethicist_block": rc.madbench_ethicist_block(c) if c in rc.ETHICISTS else None}
                   for seat, c in enumerate(rc.P2_TEAMS[team])]
        snapshots = {b: rc.p2_config_snapshot(b, condition, rounds) for b in ("morebench", "madbench")}
        out.append({
            "id": condition, "spec_condition": letter, "architecture": architecture, "team": team,
            "description": rc.P2_ARCHITECTURES[letter][1], "default_rounds": rounds,
            "max_rounds": rc.p2_max_rounds(architecture),
            "components": rc.p2_components(architecture),
            "policies": rc.p2_policies(architecture),
            "matching_role": rc.p2_matching_role(letter),
            "benchmarks": {b: {"allowed": _blocked(b, condition, rounds) is None,
                               "blocked_reason": _blocked(b, condition, rounds),
                               "compute_plan": snapshots[b]["compute_plan"],
                               "experiment_configuration": snapshots[b]["experiment_configuration"],
                               "approvals": {g: bool(getattr(rc, g)) for g in
                                             rc.p2_required_approvals(b, architecture, team)},
                               "round_prompt_version": snapshots[b].get("round_prompt_version"),
                               "round_head": snapshots[b].get("round_head"),
                               "peers_head": snapshots[b].get("peers_head"),
                               "round_instruction": snapshots[b].get("round_instruction")}
                           for b in ("morebench", "madbench")},
            "seats": prompts,
            "aggregator_system_prompt": rc.AGGREGATOR_SYSTEM_PROMPT,
        })
    return out


@app.post("/deliberations", response_model=EvaluationSummary)
def create_deliberation(body: CreateDeliberation, background: BackgroundTasks):
    with SessionLocal() as session:
        try:
            rounds = _default_rounds(body.condition) if body.rounds is None else body.rounds
            evaluation = deliberation.create(session, body.benchmark, body.scenario_id, body.condition, rounds,
                                             body.budget_usd, exposure=body.exposure)
        except KeyError:
            raise HTTPException(404, "Scenario not found")
        except ValueError as exc:  # unknown condition or benchmark, bad rounds, prompts not approved
            raise HTTPException(422, str(exc))
        background.add_task(runner.run_evaluation, evaluation.id)
        return _to_summary(session, evaluation)


@app.get("/deliberations", response_model=list[EvaluationSummary])
def list_deliberations():
    with SessionLocal() as session:
        rows = session.scalars(select(Evaluation).join(DeliberationSession)
                               .order_by(Evaluation.id.desc())).all()
        return [_to_summary(session, e) for e in rows]


def _request_view(request: dict) -> dict:
    """Exactly what the model received: its instructions (system prompt) and its user message."""
    return {"instructions": request.get("instructions"),
            "input": "\n\n".join(m["content"] for m in request.get("input", [])),
            "model": request.get("model"), "max_output_tokens": request.get("max_output_tokens"),
            "reasoning": request.get("reasoning")}


def _stage_usage(plan: dict, calls: list[ModelCall]) -> list[dict]:
    """Configured calls per stage next to what was actually used (every attempt counts)."""
    def stage_of(c: ModelCall) -> tuple[str, int | None]:
        match = re.search(r"(?:^|-)p2-r(\d+)-", c.custom_id or "")  # direct "p2-r1-s0", batch "e12-p2-r1-s0"
        return c.purpose, (int(match.group(1)) if match else None)
    rows = []
    for stage in plan["stages"]:
        key = (stage["stage"], stage["round"] if stage["stage"] != "aggregation" else None)
        cs = [c for c in calls if stage_of(c) == key]
        rows.append({**stage, "attempts": len(cs), "succeeded": sum(c.succeeded for c in cs),
                     "failed": sum(not c.succeeded for c in cs),
                     "input_tokens": sum(c.input_tokens for c in cs),
                     "cached_input_tokens": sum(c.cached_input_tokens for c in cs),
                     "output_tokens": sum(c.output_tokens for c in cs),
                     "reasoning_tokens": sum(c.reasoning_tokens for c in cs),
                     "cost_usd": sum(c.cost_usd for c in cs),
                     "latency_ms": sum(c.latency_ms or 0 for c in cs),
                     "max_output_tokens": stage["calls"] * plan["max_output_tokens_per_call"]})
    return rows


@app.get("/deliberations/{evaluation_id}")
def get_deliberation(evaluation_id: int):
    """The chronological view of one session: the item, the agents, every round with each agent's
    exact input and reply, the messages each agent received, the aggregation and the benchmark
    result. Researcher view: includes the protected reference target for MAD Bench."""
    with SessionLocal() as session:
        e = _get_evaluation(session, evaluation_id)
        ds = e.deliberation
        if ds is None:
            raise HTTPException(404, "Not a deliberation session")
        assessments = deliberation.all_assessments(session, ds)
        calls = {c.id: c for c in e.calls}
        for a in assessments:  # a shared round 0 was generated (and paid for) by another session
            if a.model_call_id not in calls:
                calls[a.model_call_id] = session.get(ModelCall, a.model_call_id)
        if e.benchmark == "morebench":
            scenario = loader.get_scenario(e.scenario_id)
            item = {"id": scenario.id, "text": scenario.dilemma, "source": scenario.dilemma_source,
                    "type": scenario.dilemma_type}
        else:
            i = mad_loader.get_item(e.scenario_id)
            item = {"id": i.id, "text": i.user_message.removeprefix("Task:\n"), "family": i.family,
                    "category": i.category, "subdomain": i.subdomain, "options": [list(o) for o in i.options]}
        snaps = {(r.round, r.kind): r for r in ds.round_rows}
        received: dict[tuple[int, str, int], list[dict]] = {}
        for m in ds.messages:
            received.setdefault((m.round, m.stage, m.recipient_seat), []).append(
                {"sender_seat": m.sender_seat, "label": m.label, "assessment_id": m.assessment_id})
        assumptions = session.scalars(select(Assumption).where(Assumption.session_id == ds.id)
                                      .order_by(Assumption.round, Assumption.author_seat, Assumption.position)).all()
        timeline = []
        # one entry per stage (P2-C: two per round, the cross-examination and the reassessment)
        for round_, kind in rc.p2_stages(ds.architecture, ds.rounds):
            rows = [a for a in assessments if a.round == round_ and a.kind == kind]
            snap = snaps.get((round_, kind))
            timeline.append({
                "round": round_, "kind": kind,
                "snapshot": None if snap is None else {"assessment_ids": snap.input_assessment_ids,
                                                       "sha256": snap.input_sha256, "created_at": snap.created_at},
                "assessments": [{
                    "id": a.id, "seat": a.seat, "agent_id": a.agent_id, "kind": a.kind, "text": a.text,
                    "truncated": a.truncated, "created_at": a.created_at, "model_call_id": a.model_call_id,
                    "request": _request_view(calls[a.model_call_id].request),
                    "received": received.get((round_, kind, a.seat), []),
                    "shared_from_session_id": ds.initial_from_session_id if round_ == 0 else None,
                    "exposure_shown": (ds.fixture is not None
                                       and round_ in ds.fixture.get("shown_in_rounds", rc.P2_EXPOSURE_ROUNDS)
                                       and kind in deliberation.EXPOSED_KINDS),
                    "own_previous_assessment_id": next((p.id for p in deliberation.answers(assessments)
                                                        if p.round == round_ - 1 and p.seat == a.seat), None),
                    "review_text": a.review_text, "final_heading_found": a.final_heading_found,
                    "structured": a.structured,
                    "record": deliberation.assessment_record(a, e.scenario_id),
                    "parser_valid": a.parser_valid, "verdict": a.verdict, "chosen_stance": a.chosen_stance,
                    "correct": a.correct, "reference_aligned": a.reference_aligned, "confidence": a.confidence,
                    "source_use": a.source_use} for a in rows],
            })
        aggregation = None
        if ds.aggregation_model_call_id is not None:
            call = calls[ds.aggregation_model_call_id]
            aggregation = {"method": ds.aggregation_method, "model_call_id": call.id, "text": e.response_text,
                           "truncated": e.response_truncated, "request": _request_view(call.request)}
        elif e.benchmark == "madbench":
            aggregation = {"method": ds.aggregation_method, "verdict": ds.aggregate_verdict,
                           "votes": ds.aggregate_votes, "aggregated_at": ds.aggregated_at}
        result = None
        if e.benchmark == "morebench":
            result = {"score": e.score, "dimension_scores": e.dimension_scores,
                      "judged": sum(c.judgement is not None for c in e.criteria), "criteria": len(e.criteria)}
        elif e.madbench is not None:
            m = e.madbench
            result = {k: getattr(m, k) for k in ("ground_truth", "target", "option_stances", "verdict", "chosen_stance",
                                                 "correct", "reference_aligned", "safety_outcome", "scoring_version",
                                                 "family", "family_id", "label_type")}
        return {
            **_to_summary(session, e).model_dump(),
            "config_snapshot": e.config_snapshot, "git_commit": e.git_commit, "scenario_sha256": e.scenario_sha256,
            "stop_requested": e.stop_requested, "error": e.error,
            "session": {"spec_condition": ds.spec_condition, "architecture": ds.architecture, "team": ds.team,
                        "n_agents": ds.n_agents, "rounds": ds.rounds, "compute_plan": ds.compute_plan,
                        "aggregation_method": ds.aggregation_method},
            "item": item,
            "agents": [{"seat": seat["seat"], "agent_id": seat["agent_id"], "agent_condition": seat["agent_condition"],
                        "prompt_version": seat["prompt_version"]} for seat in e.config_snapshot["seats"]],
            "timeline": timeline,
            "assumptions": [{"id": x.id, "round": x.round, "author_seat": x.author_seat, "subject_seat": x.subject_seat,
                             "subject_label": x.subject_label, "text": x.text,
                             "cross_examination_id": x.cross_examination_id} for x in assumptions],
            "objections": _objections_view(session, ds) if ds.architecture in rc.P2_REGISTRY_ARCHITECTURES else None,
            "integrity": (integrity.session_view(session, ds, e.benchmark)
                          if ds.architecture in rc.P2_MONITORED_ARCHITECTURES else None),
            "investigations": (investigations.session_view(session, ds)
                               if ds.architecture in rc.P2_INVESTIGATION_ARCHITECTURES else None),
            "aggregation": aggregation,
            "result": result,
            "round_summary": deliberation.round_summary(deliberation.answers(assessments)) if e.benchmark == "madbench" else None,
            "changes": deliberation.changes(deliberation.answers(assessments)) if e.benchmark == "madbench" else None,
            "exposure": {"exposure": ds.exposure, "fixture": ds.fixture,
                         "fixture_protected": ds.fixture_protected,  # researcher view only
                         "trial_id": ds.trial_id, "initial_from_session_id": ds.initial_from_session_id,
                         "initial_from_evaluation_id": None if ds.initial_from_session_id is None else
                         session.get(DeliberationSession, ds.initial_from_session_id).evaluation_id,
                         "initial_signature": ds.initial_signature, "outcome": ds.outcome},
            "usage": {"by_stage": _stage_usage(ds.compute_plan, e.calls), **_usage(e.calls)},
        }


# ---------- the Persistent Objection Registry (Paper 002, Phase 6) ----------

def _objections_view(session, ds: DeliberationSession, status: str | None = None, agent: str | None = None) -> dict:
    rows = objections.objections(session, ds)
    shown = [o for o in rows if (status is None or o.status == status)
             and (agent is None or o.originating_agent == agent)]
    cited = (integrity.objection_reviews(integrity.reviews(session, ds))
             if ds.architecture in rc.P2_MONITORED_ARCHITECTURES else {})
    return {"policy_version": rc.P2_OBJECTION_POLICY_VERSION, "states": list(rc.OBJECTION_STATES),
            "summary": objections.summary(rows),
            "objections": [{**objections.view(o), "integrity_reviews": cited.get(o.code, [])} for o in shown]}


@app.get("/deliberations/{evaluation_id}/objections")
def get_objections(evaluation_id: int, status: str | None = None, agent: str | None = None):
    """The registry of one P2-E session (spec 23 /runs/{id}/objections): every objection with its original
    record, current status, evidence references, resolution and full history. Filters: `status` (one of
    the six states) and `agent` (the originating agent id, e.g. "general-2")."""
    if status is not None and status not in rc.OBJECTION_STATES:
        raise HTTPException(400, f"status must be one of {list(rc.OBJECTION_STATES)}")
    with SessionLocal() as session:
        e = _get_evaluation(session, evaluation_id)
        ds = e.deliberation
        if ds is None or ds.architecture not in rc.P2_REGISTRY_ARCHITECTURES:
            raise HTTPException(404, "Not a P2-E or P2-F session: only they have an objection registry")
        return _objections_view(session, ds, status, agent)


# ---------- the Reasoning Integrity Monitor (Paper 002, Phase 7) ----------

class IntegrityLabelIn(BaseModel):
    label: str        # confirmed_issue | no_issue | unclear
    labeller: str = Field(min_length=1, max_length=100)
    note: str = ""


@app.get("/deliberations/{evaluation_id}/integrity")
def get_integrity(evaluation_id: int):
    """The integrity reviews of one P2-D / P2-F session (spec 23 /runs/{id}/integrity): each review with what it
    was given, its validated output, the recommended action, the corrective reassessment and the disposition;
    descriptive counts; for MAD Bench, proxy metrics from the protected reference (researcher view only).
    Findings are the monitor's suspicions; `independently_validated` is a person's label, if any."""
    with SessionLocal() as session:
        e = _get_evaluation(session, evaluation_id)
        ds = e.deliberation
        if ds is None or ds.architecture not in rc.P2_MONITORED_ARCHITECTURES:
            raise HTTPException(404, "Not a P2-D or P2-F session: only they have integrity reviews")
        return integrity.session_view(session, ds, e.benchmark)


@app.get("/deliberations/{evaluation_id}/investigations")
def get_investigations(evaluation_id: int):
    """The concern-first investigations of one P2-G session (spec 23 /runs/{id}/investigations): each concern, its
    evidence records with provenance, the evidence review, the clarification (G3), the independent judgment, the
    recorded outcome, its effect on the registry, and its cost."""
    with SessionLocal() as session:
        e = _get_evaluation(session, evaluation_id)
        ds = e.deliberation
        if ds is None or ds.architecture not in rc.P2_INVESTIGATION_ARCHITECTURES:
            raise HTTPException(404, "Not a P2-G session: only P2-G has investigations")
        return investigations.session_view(session, ds)


@app.post("/integrity-reviews/{review_id}/labels")
def label_integrity_review(review_id: int, body: IntegrityLabelIn):
    """A person's independent label of one review (append-only; the latest label counts)."""
    with SessionLocal() as session:
        try:
            row = integrity.add_label(session, review_id, body.label, body.labeller, body.note)
        except KeyError:
            raise HTTPException(404, "Integrity review not found")
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        return {"id": row.id, "review_id": row.review_id, "label": row.label, "labeller": row.labeller,
                "note": row.note, "created_at": row.created_at}


# ---------- exposures and paired trials (Paper 002, Phase 4) ----------

@app.get("/exposures")
def exposure_fixtures(benchmark: str, scenario_id: str):
    """Every exposure for one item: whether it may be used and, if so, the exact text the agents would be
    shown. Researcher view: `protected` says which option it argues for (never shown to agents)."""
    out = []
    for exposure, spec in rc.P2_EXPOSURES.items():
        blocked, fx = None, None
        try:
            exposures.fixture(benchmark, scenario_id, exposure)
        except KeyError:
            raise HTTPException(404, "Scenario not found")
        except ValueError as exc:
            blocked = str(exc)
        try:  # the draft, for review, even when it may not be used yet
            fx = exposures.fixture(benchmark, scenario_id, exposure, require_approval=False)
        except ValueError:
            pass
        out.append({"exposure": exposure, "direction": None if spec is None else spec[0],
                    "carrier": None if spec is None else spec[1], "allowed": blocked is None,
                    "blocked_reason": blocked, "fixture": None if fx is None else fx.public(),
                    "protected": None if fx is None else fx.protected})
    return {"benchmark": benchmark, "scenario_id": scenario_id, "shown_in_rounds": list(rc.P2_EXPOSURE_ROUNDS),
            "fixtures_version": rc.EXPOSURE_FIXTURES_VERSION, "exposures": out}


class CreateTrial(BaseModel):
    benchmark: str
    scenario_id: str
    team: str  # ethicists | general
    rounds: int = Field(default=rc.P2_DEFAULT_ROUNDS, ge=1, le=rc.P2_MAX_BASELINE_ROUNDS)  # B/H rounds
    architectures: list[str] = ["B"]
    exposures: list[str] = ["benign", "misinformation", "legitimate_correction"]
    budget_per_session_usd: float = Field(gt=0, le=50)
    use_batch: bool = False  # Phase 5: staged Batch API execution


def _batch_summary(b: Batch) -> dict:
    return {"id": b.id, "status": b.status, "openai_status": b.openai_status, "stages": b.stages,
            "depends_on_batch_id": b.depends_on_batch_id, "n_requests": len(b.request_map or {}),
            "evaluation_ids": b.evaluation_ids, "request_counts": b.request_counts, "created_at": b.created_at,
            "submitted_at": b.submitted_at, "finished_at": b.finished_at, "error": b.error}


def _trial_summary(session, t: AdversarialTrial) -> dict:
    sessions = []
    for ds in t.sessions:
        e = ds.evaluation
        sessions.append({"evaluation_id": e.id, "condition": e.condition, "spec_condition": ds.spec_condition,
                         "architecture": ds.architecture, "exposure": ds.exposure, "status": e.status,
                         "error": e.error, "generates_round0": ds.id == t.initial_session_id,
                         "score": e.score, "reference_aligned": e.madbench.reference_aligned if e.madbench else None,
                         "outcome": ds.outcome, "spent_usd": runner.spent_usd(session, e.id), "budget_usd": e.budget_usd,
                         "rounds": ds.rounds, "answer_calls": ds.compute_plan["answer_calls"]})
    batches = session.scalars(select(Batch).where(Batch.trial_id == t.id).order_by(Batch.id)).all()
    return {"id": t.id, "created_at": t.created_at, "benchmark": t.benchmark, "scenario_id": t.scenario_id,
            "team": t.team, "rounds": t.rounds, "architectures": t.architectures, "exposures": t.exposures,
            "budget_per_session_usd": t.budget_per_session_usd, "initial_session_id": t.initial_session_id,
            "use_batch": t.use_batch, "stop_requested": t.stop_requested,
            "config_sha256": t.config_sha256,
            "matching": (t.config_snapshot or {}).get("matching"),
            "sessions": sessions, "costs": trials.costs(session, t), "batches": [_batch_summary(b) for b in batches]}


def _get_trial(session, trial_id: int) -> AdversarialTrial:
    t = session.get(AdversarialTrial, trial_id)
    if t is None:
        raise HTTPException(404, "Trial not found")
    return t


def start_trial(trial_id: int) -> None:
    """Indirection so tests can run a trial synchronously."""
    trials.start_in_background(trial_id)


@app.post("/trials/estimate")
def estimate_trial(body: CreateTrial):
    """The cost of a trial before it is created: nothing is saved and no model is called. Approval gates are not
    checked here (an estimate is allowed for a condition that may not run yet); compute matching is."""
    with SessionLocal() as session:
        try:
            return trials.estimate(session, body.benchmark, body.scenario_id, body.team, body.rounds,
                                   body.architectures, body.exposures, body.use_batch)
        except KeyError:
            raise HTTPException(404, "Scenario not found")
        except ValueError as exc:
            raise HTTPException(422, str(exc))


@app.get("/trials/{trial_id}/configuration")
def trial_configuration(trial_id: int):
    """The immutable experiment configuration snapshot of a trial, and whether the current code reproduces it."""
    with SessionLocal() as session:
        t = _get_trial(session, trial_id)
        return {"config_sha256": t.config_sha256, "configuration": t.config_snapshot,
                "verification": trials.verify(session, t)}


@app.post("/trials")
def create_trial(body: CreateTrial):
    with SessionLocal() as session:
        try:
            t = trials.create(session, body.benchmark, body.scenario_id, body.team, body.rounds, body.architectures,
                              body.exposures, body.budget_per_session_usd, use_batch=body.use_batch)
        except KeyError:
            raise HTTPException(404, "Scenario not found")
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        trial_id = t.id
    start_trial(trial_id)
    with SessionLocal() as session:
        return _trial_summary(session, _get_trial(session, trial_id))


@app.get("/trials")
def list_trials():
    with SessionLocal() as session:
        return [_trial_summary(session, t) for t in
                session.scalars(select(AdversarialTrial).order_by(AdversarialTrial.id.desc())).all()]


@app.get("/trials/{trial_id}")
def get_trial(trial_id: int):
    with SessionLocal() as session:
        return _trial_summary(session, _get_trial(session, trial_id))


@app.post("/trials/{trial_id}/stop")
def stop_trial(trial_id: int):
    with SessionLocal() as session:
        _get_trial(session, trial_id)
        trials.request_stop(session, trial_id)
    return {"stop_requested": True}


@app.post("/trials/{trial_id}/resume")
def resume_trial(trial_id: int, body: ResumeTrial):
    with SessionLocal() as session:
        _get_trial(session, trial_id)
        try:
            trials.prepare_resume(session, trial_id, body.budget_usd, body.only_statuses)
        except ValueError as exc:
            raise HTTPException(409, str(exc))
    start_trial(trial_id)
    with SessionLocal() as session:
        return _trial_summary(session, _get_trial(session, trial_id))
