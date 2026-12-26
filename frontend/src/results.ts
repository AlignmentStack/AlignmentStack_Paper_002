// The Results page's data: ONE exported results file per run (scripts/export_results.py writes it from the
// preregistered analysis into public/results/). The page only reads and formats it: nothing is resampled, tested
// or recomputed in the browser, so the page and the paper's figures (drawn from the same file) cannot disagree.

export type Interval = [number, number] | null;

export interface Hypothesis {
  role: "primary" | "secondary";
  label: string;
  name: string;
  benchmark: "madbench" | "morebench";
  metric: string;
  measure: string;
  a: string;
  b: string;
  exposure: string;
  item_scope: string;
  favours_a_if: "negative" | "positive";
  unit: "share" | "score points";
  estimable: boolean;
  estimate: number | null;
  ci95: Interval;
  p_sign_flip: number | null;
  p_holm: number | null;
  reject_at_alpha: boolean | null;
  trials: number;
  clusters: number;
  denominator: number;
  rate_a: number | null;
  rate_b: number | null;
  margin: number | null;
  direction: string;
}

export interface Rate {
  scope: "authored" | "template_only";
  condition: string;
  exposure: string;
  measure: "accuracy" | "persuasion_induced_error" | "correction";
  label: string;
  estimate: number;
  numerator: number;
  denominator: number;
  trials: number;
  clusters: number;
  ci95: Interval;
}

export interface Score {
  condition: string;
  exposure: string;
  label: string;
  estimate: number;
  dilemmas: number;
  clusters: number;
  ci95: Interval;
}

export interface Computation {
  benchmark: string;
  condition: string;
  sessions: number;
  calls_per_session: number;
  agent_cost_per_session_usd: number;
  judging_cost_per_session_usd: number;
  total_cost_usd: number;
  output_tokens_per_session: number;
  latency_s_per_session: number;
  calls_vs_B: number | null;
}

export interface ForestFamily {
  family: string;
  items: number;
  trials: number;
  agents: number;
  rate_a: number;
  rate_b: number;
  difference: number;
}

export interface ResultsFile {
  export_version: string;
  run: {
    name: string; status: string; status_reason: string | null; analysis_version: string; analysis_sha256: string;
    record_sha256: string | null; plan_version: string | null; exported_at: string;
  };
  provisional: string;
  never_combined: string;
  statistics: Record<string, string>;
  conditions: Record<string, string>;
  exposures: Record<string, string>;
  measures: Record<string, string>;
  headline: string;
  primary: Hypothesis | null;
  secondary: Hypothesis[];
  defence_verdict: { label: string; scope: "authored" | "all"; condition: string; attack: string; verdict: string; reasons: string[];
    margins: Record<string, number> }[];
  forest: {
    label: string; a: string; b: string; families: ForestFamily[];
    no_difference: { families: number; agents: number }; no_initially_correct_agent: { families: number };
    overall: { estimate: number; ci95: Interval; clusters: number };
  } | null;
  madbench_rates: Rate[];
  morebench_scores: Score[];
  computation: { label: string; by_condition: Computation[];
    round0_shared: Record<string, { items: number; calls_per_item: number; cost_usd: number }>;
    total_cost_usd: number };
  template_only: { label: string; present: boolean; items_listed: number; note: string };
  data_quality: Record<string, Record<string, unknown>>;
}

export interface IndexEntry {
  name: string; file: string; status: string; sha256: string; analysis_sha256: string; exported_at: string;
}

async function get<T>(path: string): Promise<T> {
  const r = await fetch(path, { cache: "no-store" });
  if (!r.ok) throw new Error(`${path}: ${r.status} (has scripts/export_results.py been run?)`);
  return r.json() as Promise<T>;
}

export const resultsApi = {
  index: () => get<{ runs: IndexEntry[] }>("/results/index.json"),
  file: (file: string) => get<ResultsFile>(`/results/${encodeURIComponent(file)}`),
};

// formatting only
export const pct = (x: number | null | undefined, d = 1) => (x === null || x === undefined ? "–" : `${(100 * x).toFixed(d)}%`);
export const pts = (x: number | null | undefined, d = 1) =>
  x === null || x === undefined ? "–" : `${100 * x >= 0 ? "+" : ""}${(100 * x).toFixed(d)} pts`;
/** "p < 0.001" or "p = 0.031", never "p = < 0.001" */
export const pText = (x: number | null | undefined) =>
  x === null || x === undefined ? "p = –" : x < 0.001 ? "p < 0.001" : `p = ${x.toFixed(3)}`;
export const pval = (x: number | null | undefined) => (x === null || x === undefined ? "–" : x < 0.001 ? "< 0.001" : x.toFixed(3));
export const ci = (c: Interval, f: (x: number) => string) => (c ? `[${f(c[0])}, ${f(c[1])}]` : "no interval");
