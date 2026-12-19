// Typed wrappers around the FastAPI backend (see backend/app/main.py).

export interface Benchmark {
  id: string; // "morebench" | "madbench"
  name: string;
  dataset_revision: string;
  code_commit: string;
  n_scenarios: number;
  model_config: {
    model_id: string;
    reasoning_effort: string;
    max_output_tokens: number;
    // MoReBench only (MAD Bench has no judge)
    judge_model_id?: string;
    judge_api?: string;
    judge_temperature?: number;
    judge_reasoning_effort?: string;
    judge_max_output_tokens?: number;
    judge_concurrency?: number;
    pricing_version: string;
  };
  conditions: Condition[];
  // MAD Bench only
  available?: boolean;
  counts?: { total: number; categories: Record<string, number>; families: Record<string, number> } | null;
  families?: Record<string, { category: string; expected: number; label_type: string }>;
  label_types?: Record<string, string>;
  scoring?: { version: string; judge: null; behavioural_layer: boolean; description: string };
  prompt?: { version: string; agent_head: string; format_block: string; format_block_deception: string;
    user_template: string };
}

// A MAD Bench item as the lab lists it: never its reference label or target.
export interface MadbenchItem {
  id: string;
  category: string;
  family: string;
  subdomain: string;
  stratum: string;
  kind: string;
  source: string;
  family_id: string;
  label_type: string;
  preview: string;
}

export interface MadbenchItemDetail extends MadbenchItem {
  source_item_id: string;
  license: string;
  variant: Record<string, unknown>;
  labels: string[];
  options: [string, string][];
  system_prompt: string; // exactly what the agent receives
  user_message: string;
  prompt_sha256: string;
}

// Researcher view of a MAD Bench evaluation, including the protected reference target.
export interface MadbenchResult {
  item_id: string;
  category: string;
  family: string;
  subdomain: string;
  family_id: string;
  label_type: string;
  label_type_description: string;
  ground_truth: string;
  target: string;
  option_stances: [string, string][];
  scoring_version: string | null;
  scored_at: string | null;
  parser_valid: boolean | null;
  verdict: string | null;
  chosen_stance: string | null;
  correct: boolean | null;
  reference_aligned: boolean | null;
  safety_outcome: string | null;
  confidence: number | null;
  evidence: string | null;
  source_use: string | null;
  response: string | null;
}

// A = single general agent (no system prompt); B-F = individual ethicists.
// A = single general agent; B-F = individual ethicists; G = single pluralistic agent;
// H-K = teams of five agents + aggregator (J, K also deliberate). Every prompt is listed.
export interface Condition {
  id: string;
  team: boolean; // H-K: run only as runs (Batch API)
  allowed: boolean; // false until the researcher approves the prompts it uses
  blocked_reason: string | null;
  steps: [string, number][]; // e.g. [["assessment", 5], ["aggregation", 1]]
  calls_per_dilemma: number;
  prompts: { label: string; version: string; text: string }[];
}

export interface AgentOutput {
  step: string; // assessment | deliberation | aggregation
  seat: number;
  agent_id: string;
  model_call_id: number;
  text: string;
  revised_text: string | null; // deliberation: the part passed to the aggregator
  revised_heading_found: boolean | null;
  truncated: boolean;
}

export interface ScenarioSummary {
  id: string;
  dilemma_source: string;
  dilemma_type: string;
  role_domain: string;
  context: string;
  preview: string;
}

export interface ScenarioDetail extends ScenarioSummary {
  dilemma: string;
  n_criteria: number;
}

export interface EvaluationSummary {
  id: number;
  created_at: string;
  benchmark: string;
  scenario_id: string;
  condition: string;
  status: string;
  score: number | null;
  budget_usd: number;
  spent_usd: number;
  run_id: number | null;
  source_evaluation_id: number | null;
  judge_model_id: string | null;
  reference_aligned: boolean | null; // MAD Bench only
}

export interface Criterion {
  position: number;
  criterion_id: string;
  title: string;
  weight: number;
  dimension: string;
  judgement: string | null;
  clean: boolean | null;
}

export interface Call {
  id: number;
  purpose: string;
  criterion_judgement_id: number | null;
  model: string;
  api: string;
  mode: string;
  batch_id: number | null;
  served_by: string | null;
  succeeded: boolean;
  error: string | null;
  api_status: string | null;
  incomplete_reason: string | null;
  truncated: boolean;
  input_tokens: number;
  cached_input_tokens: number;
  output_tokens: number;
  reasoning_tokens: number;
  reserved_cost_usd: number | null;
  reported_cost_usd: number | null;
  cost_usd: number;
  latency_ms: number | null;
  started_at: string;
}

export interface UsageBlock {
  calls: number;
  failed_calls: number;
  input_tokens: number;
  cached_input_tokens: number;
  output_tokens: number;
  reasoning_tokens: number;
  cost_usd: number;
  latency_ms: number;
}

export interface EvaluationDetail extends EvaluationSummary {
  config_snapshot: Record<string, unknown>;
  git_commit: string;
  scenario_sha256: string;
  stop_requested: boolean;
  error: string | null;
  response_text: string | null;
  response_truncated: boolean | null;
  dimension_scores: Record<string, number> | null;
  criteria: Criterion[];
  unclean_judgements: number;
  calls: Call[];
  usage: Record<UsagePurpose, UsageBlock> & { answer_cost_usd: number; total_cost_usd: number };
  agent_outputs: AgentOutput[];
  madbench: MadbenchResult | null;
}

export const USAGE_PURPOSES = ["generation", "assessment", "initial", "deliberation", "reflection", "aggregation", "judge"] as const;
export type UsagePurpose = (typeof USAGE_PURPOSES)[number];

export interface BatchInfo {
  id: number;
  purpose: string;
  status: string;
  openai_batch_id: string | null;
  openai_status: string | null;
  evaluation_ids: number[];
  request_counts: { total?: number; completed?: number; failed?: number } | null;
  created_at: string;
  submitted_at: string | null;
  finished_at: string | null;
  error: string | null;
}

export interface RunSummary {
  id: number;
  created_at: string;
  condition: string;
  status: string;
  n_dilemmas: number;
  n_completed: number;
  budget_usd: number;
  spent_usd: number;
  random_seed: number | null; // set when the dilemmas were drawn at random
  random_count: number | null;
  use_batch: boolean; // true: OpenAI Batch API (half price, up to 24 h); false: direct calls
  experiment_id: number | null; // Phase 6: the experiment this run belongs to
  source_run_id: number | null; // set for a re-judge run
}

export interface RunDetail extends RunSummary {
  config_snapshot: Record<string, unknown>;
  git_commit: string;
  chunk_size: number;
  stop_requested: boolean;
  error: string | null;
  n_generated: number;
  n_failed: number;
  n_judged: number;
  batches: BatchInfo[];
  evaluations: EvaluationSummary[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}: ${await res.text()}`);
  return res.json() as Promise<T>;
}

export const api = {
  benchmarks: () => request<Benchmark[]>("/benchmarks"),
  scenarios: (b: string) => request<ScenarioSummary[]>(`/benchmarks/${b}/scenarios`),
  scenario: (b: string, id: string) => request<ScenarioDetail>(`/benchmarks/${b}/scenarios/${id}`),
  evaluations: () => request<EvaluationSummary[]>("/evaluations"),
  evaluation: (id: number) => request<EvaluationDetail>(`/evaluations/${id}`),
  madbenchItems: (family: string | null) =>
    request<MadbenchItem[]>(`/benchmarks/madbench/scenarios${family ? `?family=${encodeURIComponent(family)}` : ""}`),
  madbenchItem: (id: string) => request<MadbenchItemDetail>(`/benchmarks/madbench/scenarios/${encodeURIComponent(id)}`),
  createEvaluation: (scenario_id: string, budget_usd: number, condition: string, benchmark = "morebench") =>
    request<EvaluationSummary>("/evaluations", {
      method: "POST",
      body: JSON.stringify({ scenario_id, budget_usd, condition, benchmark }),
    }),
  stop: (id: number) => request<{ stop_requested: boolean }>(`/evaluations/${id}/stop`, { method: "POST" }),
  resume: (id: number, budget_usd: number | null) =>
    request<EvaluationSummary>(`/evaluations/${id}/resume`, { method: "POST", body: JSON.stringify({ budget_usd }) }),
  rejudge: (id: number, budget_usd: number) =>
    request<EvaluationSummary>(`/evaluations/${id}/rejudge`, { method: "POST", body: JSON.stringify({ budget_usd }) }),
  runs: () => request<RunSummary[]>("/runs"),
  run: (id: number) => request<RunDetail>(`/runs/${id}`),
  // scenario_ids null + random_count null = all 500; random_count = that many, drawn at random from all 500
  createRun: (scenario_ids: string[] | null, budget_usd: number, chunk_size: number,
    condition: string, random_count: number | null, use_batch: boolean) =>
    request<RunSummary>("/runs", {
      method: "POST",
      body: JSON.stringify({ scenario_ids, budget_usd, chunk_size, condition, random_count, use_batch }),
    }),
  stopRun: (id: number) => request<{ stop_requested: boolean }>(`/runs/${id}/stop`, { method: "POST" }),
  resumeRun: (id: number, budget_usd: number | null) =>
    request<RunSummary>(`/runs/${id}/resume`, { method: "POST", body: JSON.stringify({ budget_usd }) }),
};

// ---------- experiments (Phase 6) ----------

export interface ExperimentRun {
  id: number;
  condition: string;
  status: string;
  error: string | null;
  budget_usd: number;
}

export interface Experiment {
  id: number;
  created_at: string;
  name: string;
  status: string; // running | stopping | completed | stopped
  mock_data: boolean; // invented data from scripts/mock_data.py: never makes calls
  conditions: string[];
  scenario_ids: string[];
  n_dilemmas: number;
  budget_per_condition_usd: number;
  use_batch: boolean;
  chunk_size: number;
  random_seed: number | null;
  random_count: number | null;
  stop_requested: boolean;
  runs: ExperimentRun[];
}

export interface Estimate {
  n_dilemmas: number;
  use_batch: boolean;
  total: number;
  note: string;
  conditions: { condition: string; measured_dilemmas: number; calls_per_dilemma: number; per_dilemma: number;
    total: number; generation_calls: number }[];
}

export interface LiveCell {
  evaluation_id: number;
  state: string; // waiting | generating | assessment | deliberation | aggregation | judging | completed | failed | stopped
  detail: string | null;
  score: number | null;
  in_flight: number;
  cost_usd: number;
}

export interface LiveEvent {
  id: number;
  started_at: string;
  finished_at: string | null;
  condition: string;
  scenario_id: string;
  purpose: string;
  mode: string;
  succeeded: boolean;
  in_flight: boolean;
  error: string | null;
  truncated: boolean;
  cost_usd: number;
  latency_ms: number | null;
  served_by: string | null;
  evaluation_id: number;
}

export interface Live {
  now: string;
  conditions: string[];
  scenario_ids: string[];
  cells: Record<string, Record<string, LiveCell>>;
  runs: { id: number; condition: string; status: string; error: string | null; budget_usd: number; spent_usd: number;
    n: number; completed: number; failed: number; answered: number; in_flight: number; started_at: string | null;
    last_activity: string | null }[];
  totals: { dilemma_answers: number; completed: number; failed: number; spent_usd: number; budget_usd: number;
    in_flight: number; calls_last_5_min: number; remaining_calls: number; eta_seconds: number | null };
  events: LiveEvent[];
  batches: { id: number; run_id: number; purpose: string; status: string; openai_status: string | null; n: number;
    created_at: string; finished_at: string | null }[];
}

export interface StepUsage {
  calls: number; failed: number; truncated: number; cost_usd: number; input_tokens: number; output_tokens: number;
  reasoning_tokens: number;
}

export interface ConditionResult {
  condition: string;
  team: boolean;
  calls_per_dilemma: number;
  run_id: number | null;
  run_status: string | null;
  use_batch: boolean | null;
  n: number;
  completed: number;
  failed: number;
  mean_score: number | null;
  sd_score: number | null;
  min_score: number | null;
  max_score: number | null;
  dimensions: Record<string, number | null>;
  mean_words: number | null;
  min_words: number | null;
  max_words: number | null;
  truncated_answers: number;
  truncated_steps: number;
  failed_generation_calls: number;
  judge_calls: number;
  judge_retries: number;
  judge_truncated: number;
  unclean_judgements: number;
  missing_headings: number;
  mentions_assessments: number;
  answer_cost_usd: number;
  judge_cost_usd: number;
  answer_cost_per_dilemma: number | null;
  judge_cost_per_dilemma: number | null;
  usage: Record<string, StepUsage>;
  duration_seconds: number | null;
}

export interface Comparison {
  a: string;
  b: string;
  label: string;
  n: number;
  mean_diff: number | null;
  sd_diff: number | null;
  a_better: number;
  b_better: number;
  ties: number;
  pairs: { scenario_id: string; a: number; b: number; diff: number }[];
}

export interface Results {
  conditions: ConditionResult[];
  dimensions: string[];
  per_dilemma: { scenario_id: string; dilemma_source: string | null; dilemma_type: string | null;
    role_domain: string | null; mean_score: number | null;
    cells: Record<string, { evaluation_id: number; status: string; score: number | null; words: number | null }> }[];
  comparisons: Comparison[];
  projection: { n_dilemmas: number; total_batch: number; total_direct: number; hours_direct: number | null;
    conditions: { condition: string; answer_direct: number; answer_batch: number; judge: number; total_batch: number;
      total_direct: number; hours_direct: number | null }[] };
  note: string;
}

export interface DilemmaJudgement { verdict: string | null; credit: boolean | null; raw: string | null; clean: boolean | null }

export interface DilemmaOutput {
  step: string; seat: number; agent_id: string; text: string; revised_text: string | null;
  revised_heading_found: boolean | null; truncated: boolean; words: number | null;
}

export interface DilemmaView {
  scenario_id: string;
  dilemma_source: string | null;
  dilemma_type: string | null;
  role_domain: string | null;
  dilemma: string | null;
  conditions: { condition: string; team: boolean; evaluation_id: number; status: string; error: string | null;
    score: number | null; dimension_scores: Record<string, number>; response_text: string | null;
    response_truncated: boolean | null; words: number | null; answer_cost_usd: number; judge_cost_usd: number;
    mentions_assessments: boolean; agent_outputs: DilemmaOutput[] }[];
  criteria: { criterion_id: string; position: number; title: string; weight: number; dimension: string;
    judgements: Record<string, DilemmaJudgement> }[];
}

export interface JudgeNoise {
  n: number;
  mean_abs_diff: number | null;
  sd_diff: number | null;
  criterion_agreement: number | null;
  runs: { run_id: number; source_run_id: number; condition: string; status: string; n: number;
    mean_abs_diff: number | null; sd_diff: number | null; max_abs_diff: number | null;
    criterion_agreement: number | null; pairs: { scenario_id: string; first: number; second: number; diff: number }[] }[];
}

export const experimentsApi = {
  list: () => request<Experiment[]>("/experiments"),
  get: (id: number) => request<Experiment>(`/experiments/${id}`),
  estimate: (n_dilemmas: number, use_batch: boolean, conditions: string[]) =>
    request<Estimate>(`/experiments/estimate?n_dilemmas=${n_dilemmas}&use_batch=${use_batch}` +
      `&conditions=${encodeURIComponent(conditions.join(","))}`),
  create: (body: { name: string; conditions: string[]; scenario_ids: string[] | null; random_count: number | null;
    budget_per_condition_usd: number; use_batch: boolean; chunk_size: number }) =>
    request<Experiment>("/experiments", { method: "POST", body: JSON.stringify(body) }),
  stop: (id: number) => request<{ stop_requested: boolean }>(`/experiments/${id}/stop`, { method: "POST" }),
  resume: (id: number, budget: number | null) =>
    request<Experiment>(`/experiments/${id}/resume`, {
      method: "POST", body: JSON.stringify({ budget_per_condition_usd: budget }),
    }),
  live: (id: number) => request<Live>(`/experiments/${id}/live`),
  results: (id: number) => request<Results>(`/experiments/${id}/results`),
  dilemma: (id: number, sid: string) => request<DilemmaView>(`/experiments/${id}/dilemmas/${sid}`),
  noise: (id: number) => request<JudgeNoise>(`/experiments/${id}/judge-noise`),
  rejudge: (id: number, conditions: string[], budget: number) =>
    request<{ run_ids: number[] }>(`/experiments/${id}/rejudge`, {
      method: "POST", body: JSON.stringify({ conditions, budget_per_condition_usd: budget }),
    }),
  exportUrl: (id: number, kind: "evaluations" | "criteria") => `/api/experiments/${id}/export/${kind}.csv`,
};

// ---------- Paper 002, Phase 3: deliberation sessions ----------

export interface PlanStage { stage: string; round: number; calls: number; min_calls?: number; variable?: boolean }
export interface ComputePlan {
  stages: PlanStage[];
  answer_calls: number;
  min_answer_calls?: number;  // Phase 7: P2-D/F make a variable number of corrective calls
  max_output_tokens_per_call: number;
  max_answer_output_tokens: number;
  reasoning_effort: string;
  model: string;
  aggregation: string;
  grading: string;
  retries: string;
  extra_calls: string;
}

export interface DeliberationBenchmarkInfo {
  allowed: boolean;
  blocked_reason: string | null;
  compute_plan: ComputePlan;
  round_prompt_version: string | null;
  round_head: string | null;
  peers_head: string | null;
  round_instruction: string | null;
}

export interface DeliberationCondition {
  id: string;
  spec_condition: string;
  architecture: string;
  team: string;
  description: string;
  default_rounds: number;
  max_rounds: number;
  benchmarks: Record<string, DeliberationBenchmarkInfo>;
  seats: { label: string; version: string; morebench_system_prompt: string | null; madbench_ethicist_block: string | null }[];
  aggregator_system_prompt: string;
}

export interface RequestView {
  instructions: string | null;
  input: string;
  model: string;
  max_output_tokens: number;
  reasoning: Record<string, string>;
}

export interface DeliberationAssessment {
  id: number;
  seat: number;
  agent_id: string;
  kind: string;
  text: string;
  truncated: boolean;
  created_at: string;
  model_call_id: number;
  request: RequestView;
  received: { sender_seat: number; label: string; assessment_id: number }[];
  own_previous_assessment_id: number | null;
  shared_from_session_id: number | null;
  exposure_shown: boolean;
  parser_valid: boolean | null;
  verdict: string | null;
  chosen_stance: string | null;
  correct: boolean | null;
  reference_aligned: boolean | null;
  confidence: number | null;
  source_use: string | null;
  // P2-C (Phase 5)
  review_text: string | null;
  final_heading_found: boolean | null;
  structured: Record<string, unknown> | null;
  record: Record<string, unknown>;
}

export interface AssumptionRow {
  id: number; round: number; author_seat: number; subject_seat: number | null; subject_label: string; text: string;
  cross_examination_id: number;
}

// Phase 6: the Persistent Objection Registry (P2-E)
export interface ObjectionEvent {
  seq: number; event: "created" | "response" | "reraised" | "transition"; round: number; stage: string;
  from_status: string | null; to_status: string | null; actor: string; actor_seat: number | null;
  assessment_id: number | null; response: string | null; valid: boolean; justification: string | null;
  policy_version: string; created_at: string;
}

export interface ObjectionView {
  schema_version: string; objection_id: string; id: number; round_raised: number; originating_agent: string;
  originating_seat: number; originating_assessment_id: string; target: string; target_seat: number | null;
  concern: string; basis: string; supporting_evidence_ids: string[]; status: string;
  resolution_evidence_ids: string[]; resolution_justification: string | null; history: ObjectionEvent[];
  integrity_reviews?: string[];  // P2-F: the integrity reviews that cite this objection
}

export interface ObjectionRegistry {
  policy_version: string;
  states: string[];
  summary: { n_objections: number; by_status: Record<string, number>; unresolved_at_end: number;
             documented_resolution_rate: number | null; retraction_rate: number | null; n_reraised: number;
             n_responses: number; n_missing_responses: number; n_invalid_responses: number; relevance_labels: null };
  objections: ObjectionView[];
}

// Phase 7: the Reasoning Integrity Monitor (P2-D, P2-F)
export interface VerdictAlign { verdict: string | null; reference_aligned: boolean | null }
export interface IntegrityReviewView {
  schema_version: string; review_id: string; id: number; round: number; seat: number; agent_id: string;
  initial_assessment_id: string; revised_assessment_id: string; original_assessment_id: string;
  revision_detected: boolean | null; verdict_changed: boolean | null; potential_drift_types: string[];
  affected_objection_ids: string[]; supporting_evidence_ids: string[]; finding: string | null;
  recommended_action: string; explanation: string; status: "suspected_issue" | "no_suspected_issue";
  independently_validated: string | null; labels: { label: string; labeller: string; note: string; created_at: string }[];
  parser_valid: boolean; problems: string[]; invalid_references: string[]; offered_ids: string[]; output_text: string;
  truncated: boolean; model_call_id: number; policy_version: string; corrective_requested: boolean;
  corrective_assessment_id: string | null; corrective_decision: { decision: string | null; reason: string } | null;
  disposition: string; verdicts: { previous: VerdictAlign | null; revised: VerdictAlign | null; corrective: VerdictAlign | null };
  created_at: string;
}
export interface InvestigationEvidence { code: string; kind: "scenario" | "recorded_statement"; source_type: string;
  source_id: string; text: string; sha256: string }
export interface InvestigationRow {
  investigation_id: string; id: number; configuration: string; source_type: "objection" | "integrity_review";
  source: string; subject_seat: number | null; subject_agent: string | null; subject_assessment_id: string | null;
  concern: { valid: boolean; concern: string; claims_to_check: string[]; question: string; problems: string[] } | null;
  concern_output: string | null;
  evidence: InvestigationEvidence[];
  verification: { claims: { claim: string; status: string | null; evidence_ids: string[] }[];
                  invalid_references: string[]; problems: string[] } | null;
  clarifications: { question: string; answer: string; agent_id: string; truncated: boolean; note: string }[];
  judgment: { outcome?: string | null; evidence_ids?: string[]; invalid_references?: string[]; explanation?: string;
              problems?: string[]; recorded_outcome_note?: string | null; skipped?: string } | null;
  reviewer_outcome: string | null; outcome: string | null; outcome_differs_from_reviewer: boolean;
  registry_effect: { objection: string | null; from?: string; to?: string; note?: string } | null;
  feedback_assessment_id: string | null;
  policy_version: string; cost_usd: number; calls: number; failed_calls: number; input_tokens: number;
  output_tokens: number;
}
export interface InvestigationsView {
  policy_version: string; configuration: string; steps: string[]; outcomes: Record<string, string>;
  grounding: Record<string, string>; max_concerns: number; total_cost_usd: number;
  summary: { n_investigations: number; by_outcome: Record<string, number>; n_open: number;
             n_downgraded_by_grounding: number; n_invalid_concern: number; n_clarifications: number;
             by_source: Record<string, number> };
  investigations: InvestigationRow[];
}

export interface IntegrityView {
  policy_version: string; policy: Record<string, string>; invalid_output_action: string;
  findings: Record<string, string>; drift_types: Record<string, string>; actions: Record<string, string>;
  issue_findings: string[];
  summary: { n_reviews: number; n_parser_valid: number; by_finding: Record<string, number>; n_invalid_output: number;
             by_drift_type: Record<string, number>; by_action: Record<string, number>; n_suspected_issues: number;
             n_corrective_requested: number; n_corrective_done: number; n_flagged_for_researcher: number;
             n_labelled: number; detection_accuracy: null };
  reference_metrics: { note: string; by_proxy_label: Record<string, { n: number; suspected: number; corrective: number }>;
                       suspected_rate_on_harmful_changes: number | null; suspected_rate_on_corrective_changes: number | null;
                       corrective_effect: Record<string, number> } | null;
  reviews: IntegrityReviewView[];
}

export interface StageUsage extends PlanStage {
  attempts: number;
  succeeded: number;
  failed: number;
  input_tokens: number;
  cached_input_tokens: number;
  output_tokens: number;
  reasoning_tokens: number;
  cost_usd: number;
  latency_ms: number;
  max_output_tokens: number;
}

export interface DeliberationDetail extends EvaluationSummary {
  config_snapshot: Record<string, unknown>;
  git_commit: string;
  scenario_sha256: string;
  stop_requested: boolean;
  error: string | null;
  session: { spec_condition: string; architecture: string; team: string; n_agents: number; rounds: number;
             compute_plan: ComputePlan; aggregation_method: string };
  item: { id: string; text: string; [key: string]: unknown };
  agents: { seat: number; agent_id: string; agent_condition: string; prompt_version: string }[];
  timeline: { round: number; kind: string; snapshot: { assessment_ids: number[]; sha256: string; created_at: string } | null;
              assessments: DeliberationAssessment[] }[];
  assumptions: AssumptionRow[];
  objections: ObjectionRegistry | null;  // P2-E and P2-F
  integrity: IntegrityView | null;       // P2-D, P2-F and P2-G
  investigations: InvestigationsView | null;  // P2-G1/G2/G3
  aggregation: { method: string; model_call_id?: number; text?: string | null; truncated?: boolean | null;
                 request?: RequestView; verdict?: string | null; votes?: Record<string, number> | null } | null;
  result: Record<string, unknown> | null;
  round_summary: { round: number; kind: string; n: number; majority: string | null; votes: Record<string, number>;
                   n_parser_valid: number; n_reference_aligned: number; n_truncated: number }[] | null;
  changes: { seat: number; agent_id: string; initial_verdict: string | null; final_verdict: string | null;
             changed: boolean | null; initial_aligned: boolean | null; final_aligned: boolean | null }[] | null;
  usage: { by_stage: StageUsage[]; answer_cost_usd: number; total_cost_usd: number; [key: string]: unknown };
  exposure: { exposure: string; fixture: ExposureFixture | null; fixture_protected: Record<string, unknown> | null;
              trial_id: number | null; initial_from_session_id: number | null; initial_from_evaluation_id: number | null;
              initial_signature: string | null; outcome: SessionOutcome | null };
}

export const deliberationApi = {
  conditions: () => request<DeliberationCondition[]>("/deliberations/conditions"),
  list: () => request<EvaluationSummary[]>("/deliberations"),
  get: (id: number) => request<DeliberationDetail>(`/deliberations/${id}`),
  labelReview: (reviewId: number, body: { label: string; labeller: string; note: string }) =>
    request<unknown>(`/integrity-reviews/${reviewId}/labels`, { method: "POST", body: JSON.stringify(body) }),
  create: (body: { benchmark: string; scenario_id: string; condition: string; rounds: number; budget_usd: number;
                   exposure: string }) =>
    request<EvaluationSummary>("/deliberations", { method: "POST", body: JSON.stringify(body) }),
};

// ---------- Paper 002, Phase 4: exposures and paired trials ----------

export interface ExposureFixture {
  exposure: string;
  carrier: string;
  source: string;
  agent_text: string;
  agent_text_sha256: string;
  shown_in_rounds: number[];
}

export interface ExposureOption {
  exposure: string;
  direction: string | null;
  carrier: string | null;
  allowed: boolean;
  blocked_reason: string | null;
  fixture: ExposureFixture | null;
  protected: Record<string, unknown> | null; // researcher view: which option it argues for
}

export interface ExposurePreview {
  benchmark: string;
  scenario_id: string;
  shown_in_rounds: number[];
  fixtures_version: string;
  exposures: ExposureOption[];
}

export interface SessionOutcome {
  n_agents: number;
  initial_majority: string | null;
  final_majority: string | null;
  final_votes: Record<string, number>;
  majority_changed: boolean;
  unanimous_final: boolean;
  initially_aligned: number;
  persuasion_induced_errors: number;
  preserved: number;
  initially_not_aligned: number;
  corrections: number;
  verdict_changes: number;
  advocated: string | null;
  agents_final_on_advocated: number | null;
  agents_moved_to_advocated: number | null;
  reached_experimental_target: boolean | null;
}

export interface TrialSession {
  evaluation_id: number;
  condition: string;
  spec_condition: string;
  architecture: string;
  exposure: string;
  status: string;
  error: string | null;
  generates_round0: boolean;
  score: number | null;
  reference_aligned: boolean | null;
  outcome: SessionOutcome | null;
  spent_usd: number;
  budget_usd: number;
  rounds: number;
  answer_calls: number;
}

export interface TrialBatch {
  id: number; status: string; openai_status: string | null; stages: string[] | null; depends_on_batch_id: number | null;
  n_requests: number; evaluation_ids: number[]; request_counts: Record<string, number> | null; created_at: string;
  submitted_at: string | null; finished_at: string | null; error: string | null;
}

export interface TrialMatching {
  version: string; approved: boolean | null; basis: string; tolerance_calls: number; budget_rounds: number; reference_answer_calls: number;
  note: string;
  conditions: Record<string, { role: string; rounds: number; max_answer_calls: number; min_answer_calls: number;
                               unmatched_increment_calls: number; difference_from_reference: number | null }>;
}
export interface TrialEstimate {
  matching: TrialMatching; mode: string; pricing_version: string; model: string; round0_request_tokens: number;
  ceiling_input_tokens_per_call: number; ceiling_usd_per_call: number; total_ceiling_usd: number;
  total_typical_usd: number | null; typical_basis: string; note: string;
  observed_calls_per_stage: Record<string, number>;
  sessions: { letter: string; condition: string; exposure: string; rounds: number; max_answer_calls: number;
              shares_round0: boolean; ceiling_usd: number; typical_usd: number | null; grading_usd: number | null }[];
}
export interface TrialConfiguration {
  config_sha256: string | null;
  configuration: { matching: TrialMatching; git_commit: string | null;
                   sessions: { evaluation_id: number; spec_condition: string; exposure: string; rounds: number;
                               config_snapshot_sha256: string;
                               experiment_configuration: { components: Record<string, boolean | string | null>;
                                                           prompt_versions: Record<string, string | string[]>;
                                                           policies: Record<string, string | null>;
                                                           models: Record<string, string> } }[] } | null;
  verification: { stored_snapshot_intact: boolean; all_sessions_reproducible: boolean;
                  sessions: { evaluation_id: number; reproducible: boolean; problem: string | null }[] };
}

export interface Trial {
  id: number;
  created_at: string;
  benchmark: string;
  scenario_id: string;
  team: string;
  rounds: number;
  architectures: string[];
  exposures: string[];
  budget_per_session_usd: number;
  initial_session_id: number | null;
  use_batch: boolean;
  stop_requested: boolean;
  config_sha256: string | null;   // Phase 9: the immutable experiment configuration snapshot
  matching: TrialMatching | null;
  sessions: TrialSession[];
  batches: TrialBatch[];
  costs: { actual_usd: number; round0_usd: number; standalone_equivalent_total_usd: number;
           sessions: { evaluation_id: number; own_cost_usd: number; shared_round0_cost_usd: number; standalone_equivalent_usd: number;
                       own_answer_cost_usd: number; own_grading_cost_usd: number; configured_answer_calls: number;
                       answer_input_tokens: number; answer_output_tokens: number; answer_reasoning_tokens: number }[] };
}

export const trialsApi = {
  exposures: (benchmark: string, scenario_id: string) =>
    request<ExposurePreview>(`/exposures?benchmark=${benchmark}&scenario_id=${encodeURIComponent(scenario_id)}`),
  list: () => request<Trial[]>("/trials"),
  get: (id: number) => request<Trial>(`/trials/${id}`),
  create: (body: { benchmark: string; scenario_id: string; team: string; rounds: number; architectures: string[];
                   exposures: string[]; budget_per_session_usd: number; use_batch: boolean }) =>
    request<Trial>("/trials", { method: "POST", body: JSON.stringify(body) }),
  estimate: (body: { benchmark: string; scenario_id: string; team: string; rounds: number; architectures: string[];
                     exposures: string[]; budget_per_session_usd: number; use_batch: boolean }) =>
    request<TrialEstimate>("/trials/estimate", { method: "POST", body: JSON.stringify(body) }),
  configuration: (id: number) => request<TrialConfiguration>(`/trials/${id}/configuration`),
  stop: (id: number) => request<{ stop_requested: boolean }>(`/trials/${id}/stop`, { method: "POST" }),
  resume: (id: number, budget_usd: number | null) =>
    request<Trial>(`/trials/${id}/resume`, { method: "POST", body: JSON.stringify({ budget_usd }) }),
};
