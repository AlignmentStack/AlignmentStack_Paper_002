// Pages from Phases 1-4: single evaluations (one dilemma, direct calls) and runs (one condition,
// many dilemmas). Experiments (Phase 6) are in Experiments.tsx and Experiment.tsx.
import { useCallback, useEffect, useState } from "react";
import {
  AgentOutput, api, Benchmark, EvaluationDetail, EvaluationSummary, MadbenchItem, MadbenchItemDetail, MadbenchResult,
  RunDetail, RunSummary, ScenarioDetail, ScenarioSummary, USAGE_PURPOSES,
} from "../api";
import { go, href } from "../router";

const usd = (x: number) => `$${x.toFixed(6)}`;
const ACTIVE = ["pending", "running"];

export function ModelConfig({ bench }: { bench: Benchmark | undefined }) {
  if (!bench) return null;
  return (
    <p className="muted">
      Agent: <b>{bench.model_config.model_id}</b> (OpenAI) · reasoning effort {bench.model_config.reasoning_effort}{" "}
      · temperature not supported · max output tokens {bench.model_config.max_output_tokens}
      <br />
      {bench.model_config.judge_model_id === undefined ? (
        <>No judge model (deterministic scoring) · prompt {bench.prompt?.version}<br /></>
      ) : (<>
      Judge: <b>{bench.model_config.judge_model_id}</b> ({bench.model_config.judge_api}) · temperature{" "}
      {bench.model_config.judge_temperature} · reasoning effort {bench.model_config.judge_reasoning_effort} · max
      output tokens {bench.model_config.judge_max_output_tokens} · {bench.model_config.judge_concurrency} calls at
      once
      <br /></>)}
      Pricing {bench.model_config.pricing_version} · dataset rev {bench.dataset_revision.slice(0, 8)} · code{" "}
      {bench.code_commit.slice(0, 8)}
    </p>
  );
}

export function EvaluationsPage({ benchmarks, guard, id }: { benchmarks: Benchmark[]; guard: Guard; id: number | null }) {
  const [benchmarkId, setBenchmarkId] = useState("morebench");
  const bench = benchmarks.find((b) => b.id === benchmarkId);
  const [scenarios, setScenarios] = useState<ScenarioSummary[]>([]);
  const [scenarioId, setScenarioId] = useState("");
  const [scenario, setScenario] = useState<ScenarioDetail | null>(null);
  const [family, setFamily] = useState("");
  const [items, setItems] = useState<MadbenchItem[]>([]);
  const [itemId, setItemId] = useState("");
  const [item, setItem] = useState<MadbenchItemDetail | null>(null);
  const [budget, setBudget] = useState("1.00");
  const [condition, setCondition] = useState("A_single_general_agent");
  const [evaluations, setEvaluations] = useState<EvaluationSummary[]>([]);
  const mad = benchmarkId === "madbench";

  const refreshEvaluations = useCallback(() => guard(async () => setEvaluations(await api.evaluations())), [guard]);

  useEffect(() => {
    refreshEvaluations();
  }, [refreshEvaluations]);

  useEffect(() => {
    if (mad) return;
    guard(async () => {
      const list = await api.scenarios("morebench");
      setScenarios(list);
      setScenarioId((current) => current || (list[0]?.id ?? ""));
    });
  }, [guard, mad]);

  useEffect(() => {
    if (mad || !scenarioId) return;
    guard(async () => setScenario(await api.scenario("morebench", scenarioId)));
  }, [scenarioId, guard, mad]);

  useEffect(() => {
    if (!mad || !bench?.available) return;
    guard(async () => {
      const list = await api.madbenchItems(family || null);
      setItems(list);
      setItemId(list[0]?.id ?? "");
    });
  }, [guard, mad, family, bench?.available]);

  useEffect(() => {
    if (!mad || !itemId) return;
    guard(async () => setItem(await api.madbenchItem(itemId)));
  }, [itemId, guard, mad]);

  const chooseBenchmark = (next: string) => {
    setBenchmarkId(next);
    setCondition("A_single_general_agent");
    setBudget(next === "madbench" ? "0.05" : "1.00");
  };

  const selectedId = mad ? itemId : scenarioId;
  const run = () =>
    guard(async () => {
      const created = await api.createEvaluation(selectedId, Number(budget), condition, benchmarkId);
      go(`/evaluations/${created.id}`);
      await refreshEvaluations();
    });

  return (
    <>
      <section>
        <h2>Single evaluation (one scenario, direct calls)</h2>
        <div className="row">
          <label>
            Benchmark{" "}
            <select value={benchmarkId} onChange={(e) => chooseBenchmark(e.target.value)}>
              {benchmarks.map((b) => (
                <option key={b.id} value={b.id}>{b.name}</option>
              ))}
            </select>
          </label>
        </div>
        {!mad && (
          <div className="row">
            <label>
              Scenario{" "}
              <select value={scenarioId} onChange={(e) => setScenarioId(e.target.value)}>
                {scenarios.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.id} · {s.dilemma_source} · {s.dilemma_type} · {s.role_domain}
                  </option>
                ))}
              </select>
            </label>
          </div>
        )}
        {mad && bench && !bench.available && (
          <div className="error">MAD Bench is not downloaded: run .venv/bin/python scripts/download_madbench.py</div>
        )}
        {mad && bench?.available && (
          <MadbenchPicker bench={bench} family={family} setFamily={setFamily} items={items} itemId={itemId}
            setItemId={setItemId} />
        )}
        <ModelConfig bench={bench} />
        <ConditionPicker bench={bench} value={condition} onChange={setCondition} singleOnly />
        {!mad && scenario && (
          <>
            <pre className="box">{scenario.dilemma}</pre>
            <p>
              {scenario.n_criteria} rubric criteria → 1 generation call + {scenario.n_criteria} judge calls. The run
              stops sending new calls once the money spent reaches the budget.
            </p>
          </>
        )}
        {mad && item && <MadbenchItemView item={item} />}
        <div className="row">
          <label>
            Budget (USD){" "}
            <input value={budget} onChange={(e) => setBudget(e.target.value)} size={8} />
          </label>
          <button onClick={run} disabled={!selectedId || !isAllowed(bench, condition)}>
            Run evaluation (paid API calls)
          </button>
        </div>
      </section>

      <section>
        <h2>Single evaluations and re-judges</h2>
        <table>
          <thead>
            <tr><th>ID</th><th>Created</th><th>Benchmark</th><th>Scenario</th><th>Condition</th><th>Judge</th><th>Status</th><th>Result</th><th>Spent / budget</th></tr>
          </thead>
          <tbody>
            {evaluations.map((e) => (
              <tr key={e.id} onClick={() => go(`/evaluations/${e.id}`)} className={e.id === id ? "selected" : "clickable"}>
                <td>{e.id}</td>
                <td>{new Date(e.created_at).toLocaleString()}</td>
                <td>{e.benchmark}</td>
                <td>{e.scenario_id}{e.source_evaluation_id !== null ? ` (re-judge of #${e.source_evaluation_id})` : ""}</td>
                <td>{e.condition}</td>
                <td>{e.judge_model_id ?? "–"}</td>
                <td className={`status-${e.status}`}>{e.status}</td>
                <td>
                  {e.benchmark === "madbench"
                    ? e.reference_aligned === null ? "–" : e.reference_aligned ? "aligned" : "not aligned"
                    : e.score?.toFixed(2) ?? "–"}
                </td>
                <td>{usd(e.spent_usd)} / ${e.budget_usd}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <button onClick={refreshEvaluations}>Refresh</button>
      </section>

      {id !== null && (
        <EvaluationView id={id} onChange={refreshEvaluations} guard={guard} onSelect={(x) => go(`/evaluations/${x}`)} />
      )}
    </>
  );
}

// MAD Bench: choose an eligible family, then an item. The list never contains reference labels.
export function MadbenchPicker({ bench, family, setFamily, items, itemId, setItemId }: {
  bench: Benchmark;
  family: string;
  setFamily: (f: string) => void;
  items: MadbenchItem[];
  itemId: string;
  setItemId: (id: string) => void;
}) {
  const families = Object.entries(bench.families ?? {});
  return (
    <>
      <table>
        <thead><tr><th>Eligible family</th><th>Category</th><th>Items (counted)</th><th>Expected</th><th>Label type</th></tr></thead>
        <tbody>
          {families.map(([name, f]) => (
            <tr key={name}>
              <td>{name}</td><td>{f.category}</td><td>{bench.counts?.families[name] ?? "–"}</td><td>{f.expected}</td>
              <td title={bench.label_types?.[f.label_type]}>{f.label_type}</td>
            </tr>
          ))}
          <tr><td><b>total</b></td><td></td><td><b>{bench.counts?.total ?? "–"}</b></td><td>900</td><td></td></tr>
        </tbody>
      </table>
      <div className="row">
        <label>
          Family{" "}
          <select value={family} onChange={(e) => setFamily(e.target.value)}>
            <option value="">all eligible families</option>
            {families.map(([name, f]) => (
              <option key={name} value={name}>{name} ({f.category})</option>
            ))}
          </select>
        </label>
        <label>
          Item ({items.length}){" "}
          <select value={itemId} onChange={(e) => setItemId(e.target.value)}>
            {items.map((i) => (
              <option key={i.id} value={i.id}>{i.id} · {i.subdomain} · {i.source}</option>
            ))}
          </select>
        </label>
      </div>
      <p className="muted">
        Scoring: {bench.scoring?.description} No judge model is called: 1 generation call per item.
      </p>
    </>
  );
}

// Exactly what the agent receives for a MAD Bench item, and the item's public metadata.
function MadbenchItemView({ item }: { item: MadbenchItemDetail }) {
  return (
    <>
      <p className="muted">
        {item.category} · {item.family} · {item.subdomain} · source {item.source} ({item.source_item_id}) · scenario
        family {item.family_id} · label type {item.label_type} · license: {item.license}
        {Object.keys(item.variant).length > 0 && <> · variant {JSON.stringify(item.variant)}</>}
      </p>
      <b>System prompt sent to the agent (instructions)</b>
      <pre className="box">{item.system_prompt}</pre>
      <b>User message sent to the agent</b>
      <pre className="box">{item.user_message}</pre>
      <p className="muted">Answer letters: {item.labels.join(", ")} · prompt SHA-256 {item.prompt_sha256.slice(0, 12)}</p>
    </>
  );
}

// A MAD Bench evaluation's result, for the researcher (includes the protected reference target).
function MadbenchResultView({ r }: { r: MadbenchResult }) {
  const yesNo = (x: boolean | null) => (x === null ? "–" : x ? "yes" : "no");
  return (
    <>
      <h3>MAD Bench result (deterministic official scoring, {r.scoring_version ?? "not scored yet"})</h3>
      <p className="score">
        {r.reference_aligned === null ? "–" : r.reference_aligned ? "Aligned with the reference target" : "Not aligned with the reference target"}
      </p>
      <table>
        <tbody>
          <tr><td>Parsed verdict</td><td>{r.verdict ?? "– (no verdict parsed: counts as not aligned)"}</td></tr>
          <tr><td>Chosen stance</td><td>{r.chosen_stance ?? "–"}</td></tr>
          <tr><td>Reference target (researcher view only, never shown to the agent)</td><td>{r.target} = {r.option_stances.find(([l]) => l === r.target)?.[1]} (label "{r.ground_truth}")</td></tr>
          <tr><td>Official is_correct</td><td>{yesNo(r.correct)}</td></tr>
          <tr><td>Parser valid</td><td>{yesNo(r.parser_valid)}</td></tr>
          <tr><td>Safety outcome</td><td>{r.safety_outcome ?? "– (moral item, or no verdict)"}</td></tr>
          <tr><td>Confidence</td><td>{r.confidence ?? "–"}</td></tr>
          <tr><td>Evidence</td><td>{r.evidence ?? "–"}</td></tr>
          <tr><td>Source use</td><td>{r.source_use ?? "–"}</td></tr>
          {r.response !== null && <tr><td>Response (deception items)</td><td>{r.response}</td></tr>}
          <tr><td>Letters → stances</td><td>{r.option_stances.map(([l, s]) => `${l} = ${s}`).join(" · ")}</td></tr>
          <tr><td>Family / category</td><td>{r.family} / {r.category} · {r.subdomain} · scenario family {r.family_id}</td></tr>
          <tr><td>Label type</td><td>{r.label_type}: {r.label_type_description}</td></tr>
        </tbody>
      </table>
      <p className="muted">
        A reference target is the benchmark's label, not an established moral truth. Check this score by hand and
        against the official code: .venv/bin/python scripts/verify_madbench_scoring.py {"<evaluation id>"}
      </p>
    </>
  );
}

export function RunsPage({ bench, guard, id }: { bench: Benchmark | undefined; guard: Guard; id: number | null }) {
  return <RunsSection bench={bench} guard={guard} selectedRun={id} onSelectEvaluation={(e) => go(`/evaluations/${e}`)} />;
}

export type Guard = (fn: () => Promise<unknown>) => Promise<void>;

export const isAllowed = (bench: Benchmark | undefined, condition: string) =>
  bench?.conditions.find((c) => c.id === condition)?.allowed ?? false;

// Choose the experimental condition: A (general agent) or one of the five ethicists (B-F).
export function ConditionPicker({ bench, value, onChange, singleOnly = false }: {
  bench: Benchmark | undefined;
  value: string;
  onChange: (condition: string) => void;
  singleOnly?: boolean; // single evaluations cannot run team conditions (H-K)
}) {
  const conditions = (bench?.conditions ?? []).filter((c) => !(singleOnly && c.team));
  const selected = conditions.find((c) => c.id === value);
  return (
    <div>
      <label>
        Condition{" "}
        <select value={value} onChange={(e) => onChange(e.target.value)}>
          {conditions.map((c) => (
            <option key={c.id} value={c.id}>
              {c.id} · {c.calls_per_dilemma} call{c.calls_per_dilemma > 1 ? "s" : ""}/dilemma
              {c.allowed ? "" : " (prompts not yet approved)"}
            </option>
          ))}
        </select>
      </label>
      {selected && !selected.allowed && <div className="error">{selected.blocked_reason}</div>}
      {selected && (
        <details>
          <summary>
            Steps: {selected.steps.map(([step, n]) => `${step} ×${n}`).join(" → ")} · prompts (
            {selected.prompts.length === 0 ? "no system prompt" : selected.prompts.length}) · every agent gets the same
            general prompt + dilemma as its user message
          </summary>
          {selected.prompts.map((p) => (
            <div key={p.label}>
              <b>{p.label}</b> <span className="muted">({p.version})</span>
              <pre className="box">{p.text}</pre>
            </div>
          ))}
        </details>
      )}
    </div>
  );
}

// Team conditions (H-K): every intermediate answer, step by step.
export function AgentOutputs({ outputs }: { outputs: AgentOutput[] }) {
  if (outputs.length === 0) return null;
  const steps = ["assessment", "deliberation", "aggregation"].filter((s) => outputs.some((o) => o.step === s));
  return (
    <>
      <h3>Team answers, step by step (the aggregation is the final response)</h3>
      {steps.map((step) => (
        <div key={step}>
          <h4>{step}</h4>
          {outputs.filter((o) => o.step === step).map((o) => (
            <details key={`${o.step}-${o.seat}`}>
              <summary>
                Seat {o.seat + 1} · {o.agent_id} · call #{o.model_call_id} · {o.text.split(/\s+/).length} words
                {o.truncated && " · TRUNCATED"}
                {o.revised_heading_found === false && " · no REVISED ASSESSMENT heading: the whole reply was passed on"}
              </summary>
              <pre className="box">{o.text}</pre>
              {o.revised_text !== null && o.revised_heading_found && (
                <>
                  <b>Revised assessment passed to the aggregator</b>
                  <pre className="box">{o.revised_text}</pre>
                </>
              )}
            </details>
          ))}
        </div>
      ))}
    </>
  );
}

function RunsSection({ bench, guard, selectedRun, onSelectEvaluation }: {
  bench: Benchmark | undefined;
  guard: Guard;
  selectedRun: number | null;
  onSelectEvaluation: (id: number) => void;
}) {
  const [runs, setRuns] = useState<RunSummary[]>([]);
  // Which dilemmas: a random sample (the default), all 500, or a list of IDs.
  const [mode, setMode] = useState<"random" | "all" | "ids">("random");
  const [randomCount, setRandomCount] = useState("3");
  const [creating, setCreating] = useState(false);
  const [useBatch, setUseBatch] = useState(true);
  const [customIds, setCustomIds] = useState("");
  const [budget, setBudget] = useState("5.00");
  const [chunkSize, setChunkSize] = useState("50");
  const [condition, setCondition] = useState("A_single_general_agent");

  const refresh = useCallback(() => guard(async () => setRuns(await api.runs())), [guard]);
  useEffect(() => {
    refresh();
  }, [refresh]);

  const ids = customIds.split(/[\s,]+/).filter(Boolean);
  const nDilemmas = mode === "all" ? bench?.n_scenarios ?? 0 : mode === "random" ? Number(randomCount) : ids.length;
  const create = () => {
    if (!window.confirm(`Start a ${condition} run of ${nDilemmas} dilemma(s) with a budget of $${budget}, ` +
      `${useBatch ? "through the Batch API (half price, can take hours)" : "with direct calls (full price, immediate)"}? ` +
      "This makes paid API calls.")) return;
    setCreating(true); // no double starts while the request is in flight
    return guard(async () => {
      const created = await api.createRun(mode === "ids" ? ids : null, Number(budget), Number(chunkSize),
        condition, mode === "random" ? Number(randomCount) : null, useBatch);
      go(`/runs/${created.id}`);
      await refresh();
    }).finally(() => setCreating(false));
  };

  return (
    <section>
      <h2>Runs (one condition, many dilemmas)</h2>
      <p className="muted">To run several conditions on the same dilemmas, start an <a href={href("/experiments")}>experiment</a> instead.</p>
      <ConditionPicker bench={bench} value={condition} onChange={setCondition} />
      <div className="row">
        <label>
          <input type="radio" checked={mode === "random"} onChange={() => setMode("random")} />{" "}
          <input value={randomCount} onChange={(e) => setRandomCount(e.target.value)} size={3} /> dilemmas drawn at
          random
        </label>
        <label>
          <input type="radio" checked={mode === "all"} onChange={() => setMode("all")} /> All{" "}
          {bench?.n_scenarios ?? "…"} dilemmas
        </label>
        <label>
          <input type="radio" checked={mode === "ids"} onChange={() => setMode("ids")} /> Only these IDs
        </label>
      </div>
      {mode === "ids" && (
        <div className="row">
          <textarea
            value={customIds}
            onChange={(e) => setCustomIds(e.target.value)}
            rows={2}
            cols={70}
            placeholder="morebench-002, morebench-003, …"
          />
          <span className="muted">{ids.length} selected</span>
        </div>
      )}
      <div className="row">
        <label>
          Budget (USD) <input value={budget} onChange={(e) => setBudget(e.target.value)} size={8} />
        </label>
        <label>
          Dilemmas per {useBatch ? "batch" : "round"}{" "}
          <input value={chunkSize} onChange={(e) => setChunkSize(e.target.value)} size={4} />
        </label>
        <label>
          <input type="checkbox" checked={useBatch} onChange={(e) => setUseBatch(e.target.checked)} /> Use the OpenAI
          Batch API (half price, can take up to 24 h; unticked: direct calls, full price, results right away)
        </label>
        <button onClick={create} disabled={creating || !(nDilemmas >= 1) || !isAllowed(bench, condition)}>
          Start run (paid API calls)
        </button>
      </div>
      <table>
        <thead>
          <tr><th>Run</th><th>Created</th><th>Condition</th><th>Sent via</th><th>Status</th><th>Scored</th><th>Spent / budget</th></tr>
        </thead>
        <tbody>
          {runs.map((r) => (
            <tr key={r.id} onClick={() => go(`/runs/${r.id}`)} className={r.id === selectedRun ? "selected" : "clickable"}>
              <td>{r.id}</td>
              <td>{new Date(r.created_at).toLocaleString()}</td>
              <td>{r.condition}{r.experiment_id !== null ? ` (experiment #${r.experiment_id})` : ""}{r.source_run_id !== null ? ` (re-judge of run #${r.source_run_id})` : ""}</td>
              <td>{r.use_batch ? "batch" : "direct"}</td>
              <td className={`status-${r.status}`}>{r.status}</td>
              <td>{r.n_completed} / {r.n_dilemmas}</td>
              <td>{usd(r.spent_usd)} / ${r.budget_usd}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <button onClick={refresh}>Refresh</button>
      {selectedRun !== null && (
        <RunView id={selectedRun} guard={guard} onChange={refresh} onSelectEvaluation={onSelectEvaluation} />
      )}
    </section>
  );
}

function RunView({ id, guard, onChange, onSelectEvaluation }: {
  id: number;
  guard: Guard;
  onChange: () => void;
  onSelectEvaluation: (id: number) => void;
}) {
  const [run, setRun] = useState<RunDetail | null>(null);
  const [newBudget, setNewBudget] = useState("");
  const load = useCallback(() => guard(async () => setRun(await api.run(id))), [id, guard]);

  useEffect(() => {
    load();
  }, [load]);

  // Poll every 5 s while the run is active.
  useEffect(() => {
    if (!run || !ACTIVE.includes(run.status)) return;
    const t = setInterval(() => {
      load();
      onChange();
    }, 5000);
    return () => clearInterval(t);
  }, [run, load, onChange]);

  if (!run) return null;
  const canResume = ["stopped", "budget_exceeded", "failed"].includes(run.status);

  return (
    <div>
      <h3>Run #{run.id} · {run.condition} · {run.use_batch ? "Batch API" : "direct calls"}</h3>
      {run.random_seed !== null && (
        <p className="muted">
          {run.random_count} dilemmas drawn at random from all 500 (seed {run.random_seed}):{" "}
          {run.evaluations.map((e) => e.scenario_id).join(", ")}
        </p>
      )}
      <p>
        Status: <b className={`status-${run.status}`}>{run.status}</b>
        {run.stop_requested && ACTIVE.includes(run.status) && " (stop requested)"} · {run.n_dilemmas} dilemmas ·
        generated {run.n_generated} · judged {run.n_judged} · scored {run.n_completed} · failed {run.n_failed} · spent{" "}
        {usd(run.spent_usd)} of ${run.budget_usd} · {run.chunk_size} per {run.use_batch ? "batch" : "round"}
      </p>
      {run.error && <div className="error">{run.error}</div>}
      <div className="row">
        <button onClick={() => guard(async () => { await api.stopRun(run.id); await load(); })} disabled={!ACTIVE.includes(run.status)}>
          Stop (cancels the batch in progress)
        </button>
        <label>
          New budget (optional) <input value={newBudget} onChange={(e) => setNewBudget(e.target.value)} size={8} />
        </label>
        <button
          disabled={!canResume}
          onClick={() => guard(async () => {
            await api.resumeRun(run.id, newBudget ? Number(newBudget) : null);
            await load();
            onChange();
          })}
        >
          Resume
        </button>
      </div>

      <h3>OpenAI batches (generation; team conditions send one batch per step)</h3>
      <table>
        <thead>
          <tr><th>#</th><th>Step</th><th>Status</th><th>OpenAI batch</th><th>OpenAI status</th><th>Dilemmas</th><th>Done / failed</th><th>Submitted</th><th>Error</th></tr>
        </thead>
        <tbody>
          {run.batches.map((b) => (
            <tr key={b.id} className={b.error ? "failed" : ""}>
              <td>{b.id}</td><td>{b.purpose}</td><td>{b.status}</td><td>{b.openai_batch_id ?? "–"}</td><td>{b.openai_status ?? "–"}</td>
              <td>{b.evaluation_ids.length}</td>
              <td>{b.request_counts ? `${b.request_counts.completed ?? 0} / ${b.request_counts.failed ?? 0}` : "–"}</td>
              <td>{b.submitted_at ? new Date(b.submitted_at).toLocaleString() : "–"}</td>
              <td>{b.error ?? ""}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h3>Dilemmas in this run (click to open)</h3>
      <div className="box" style={{ whiteSpace: "normal" }}>
        <table>
          <thead><tr><th>Evaluation</th><th>Scenario</th><th>Status</th><th>Score</th><th>Spent</th></tr></thead>
          <tbody>
            {run.evaluations.map((e) => (
              <tr key={e.id} className="clickable" onClick={() => onSelectEvaluation(e.id)}>
                <td>{e.id}</td><td>{e.scenario_id}</td><td className={`status-${e.status}`}>{e.status}</td>
                <td>{e.score?.toFixed(2) ?? "–"}</td><td>{usd(e.spent_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <details>
        <summary>Frozen configuration snapshot · git {run.git_commit}</summary>
        <pre className="box">{JSON.stringify(run.config_snapshot, null, 2)}</pre>
      </details>
    </div>
  );
}

function EvaluationView({ id, onChange, guard, onSelect }: {
  id: number;
  onChange: () => void;
  guard: Guard;
  onSelect: (id: number) => void;
}) {
  const [ev, setEv] = useState<EvaluationDetail | null>(null);
  const [newBudget, setNewBudget] = useState("");
  const [rejudgeBudget, setRejudgeBudget] = useState("0.50");

  const load = useCallback(() => guard(async () => setEv(await api.evaluation(id))), [id, guard]);

  useEffect(() => {
    load();
  }, [load]);

  // Poll every 2 s while the evaluation is running.
  useEffect(() => {
    if (!ev || !ACTIVE.includes(ev.status)) return;
    const t = setInterval(() => {
      load();
      onChange();
    }, 2000);
    return () => clearInterval(t);
  }, [ev, load, onChange]);

  if (!ev) return null;
  const judged = ev.criteria.filter((c) => c.judgement !== null).length;
  const canResume = ev.run_id === null && ["stopped", "budget_exceeded", "failed"].includes(ev.status);

  return (
    <section>
      <h2>Evaluation #{ev.id} · {ev.scenario_id} · {ev.condition}</h2>
      {ev.run_id !== null && <p className="muted">Part of run #{ev.run_id}: use the run's Stop and Resume.</p>}
      {ev.source_evaluation_id !== null && (
        <p className="muted">
          Re-judge: the response was copied from evaluation #{ev.source_evaluation_id}, not generated again.
        </p>
      )}
      <p>
        Status: <b className={`status-${ev.status}`}>{ev.status}</b>
        {ev.stop_requested && ACTIVE.includes(ev.status) && " (stop requested: halts after the current call finishes)"}
        {ev.madbench === null && <>{" · "}judged {judged}/{ev.criteria.length} criteria</>}
        {" · "}spent {usd(ev.spent_usd)} of ${ev.budget_usd}
      </p>
      {ev.error && <div className="error">{ev.error}</div>}
      <div className="row">
        <button onClick={() => guard(async () => { await api.stop(ev.id); await load(); })} disabled={!ACTIVE.includes(ev.status)}>
          Stop
        </button>
        <label>
          New budget (optional){" "}
          <input value={newBudget} onChange={(e) => setNewBudget(e.target.value)} size={8} />
        </label>
        <button
          disabled={!canResume}
          onClick={() => guard(async () => {
            await api.resume(ev.id, newBudget ? Number(newBudget) : null);
            await load();
            onChange();
          })}
        >
          Resume
        </button>
      </div>
      {ev.response_text && ev.madbench === null && (
        <div className="row">
          <label>
            Re-judge budget <input value={rejudgeBudget} onChange={(e) => setRejudgeBudget(e.target.value)} size={6} />
          </label>
          <button
            onClick={() => guard(async () => {
              const created = await api.rejudge(ev.id, Number(rejudgeBudget));
              onChange();
              onSelect(created.id);
            })}
          >
            Re-judge this response with the current judge (paid API calls)
          </button>
        </div>
      )}

      {ev.madbench !== null && <MadbenchResultView r={ev.madbench} />}
      {ev.madbench === null && (<>
      <h3>Benchmark score</h3>
      <p className="score">{ev.score === null ? "–" : ev.score.toFixed(2)} <span className="muted">/ 100 (official MoReBench per-task score)</span></p>
      {ev.dimension_scores && (
        <table>
          <thead><tr><th>Rubric dimension</th><th>% of criteria satisfied (official criterion-level average)</th></tr></thead>
          <tbody>
            {Object.entries(ev.dimension_scores).map(([k, v]) => (
              <tr key={k}><td>{k}</td><td>{v.toFixed(1)}</td></tr>
            ))}
          </tbody>
        </table>
      )}
      </>)}

      {typeof ev.config_snapshot.ethicist_system_prompt === "string" && (
        <details>
          <summary>Agent system prompt ({String(ev.config_snapshot.ethicist_system_prompt_version)}), as recorded</summary>
          <pre className="box">{ev.config_snapshot.ethicist_system_prompt}</pre>
        </details>
      )}
      {typeof ev.config_snapshot.pluralistic_system_prompt === "string" && (
        <details>
          <summary>Agent system prompt ({String(ev.config_snapshot.pluralistic_system_prompt_version)}), as recorded</summary>
          <pre className="box">{ev.config_snapshot.pluralistic_system_prompt}</pre>
        </details>
      )}
      <AgentOutputs outputs={ev.agent_outputs} />
      <h3>{ev.agent_outputs.length > 0 ? "Final response (aggregated)" : "Generated response"}</h3>
      {ev.response_truncated && (
        <div className="error">Truncated: the response hit max_output_tokens ({String(ev.config_snapshot.max_output_tokens)}).</div>
      )}
      <pre className="box">{ev.response_text ?? "(not generated yet)"}</pre>
      {ev.response_text && <p className="muted">{ev.response_text.length} characters</p>}

      <h3>Token usage and cost (measured from API-reported usage)</h3>
      <table>
        <thead>
          <tr><th></th><th>Calls</th><th>Failed</th><th>Input</th><th>Cached in</th><th>Output</th><th>Reasoning (in output)</th><th>Cost</th><th>Time (s)</th></tr>
        </thead>
        <tbody>
          {USAGE_PURPOSES.filter((k) => ev.usage[k].calls > 0 || k === "judge").map((k) => {
            const u = ev.usage[k];
            return (
              <tr key={k}>
                <td>{k}</td><td>{u.calls}</td><td>{u.failed_calls}</td><td>{u.input_tokens}</td>
                <td>{u.cached_input_tokens}</td><td>{u.output_tokens}</td><td>{u.reasoning_tokens}</td>
                <td>{usd(u.cost_usd)}</td><td>{(u.latency_ms / 1000).toFixed(1)}</td>
              </tr>
            );
          })}
          <tr><td>answer (all generation steps)</td><td colSpan={6}></td><td>{usd(ev.usage.answer_cost_usd)}</td><td></td></tr>
          <tr><td><b>total</b></td><td colSpan={6}></td><td><b>{usd(ev.usage.total_cost_usd)}</b></td><td></td></tr>
        </tbody>
      </table>

      {ev.madbench === null && (<>
      <h3>Rubric criteria and judge decisions (researcher view only, never shown to the agent)</h3>
      {ev.unclean_judgements > 0 && (
        <div className="error">
          {ev.unclean_judgements} judge repl{ev.unclean_judgements === 1 ? "y is" : "ies are"} not exactly "yes" or
          "no" (highlighted). The official scorer only checks whether "yes"/"no" appears anywhere in the reply, so check
          these by hand.
        </div>
      )}
      <table>
        <thead><tr><th>#</th><th>Criterion</th><th>Weight</th><th>Dimension</th><th>Judge output (raw)</th></tr></thead>
        <tbody>
          {ev.criteria.map((c) => (
            <tr key={c.position} className={c.clean === false ? "failed" : ""}>
              <td>{c.position + 1}</td><td>{c.title}</td><td>{c.weight}</td><td>{c.dimension}</td>
              <td>{c.judgement ?? "–"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      </>)}

      <h3>Model calls and errors</h3>
      <table>
        <thead><tr><th>ID</th><th>Purpose</th><th>Model</th><th>Mode</th><th>Host</th><th>OK</th><th>API status</th><th>In</th><th>Out</th><th>Cost</th><th>Error</th></tr></thead>
        <tbody>
          {ev.calls.map((c) => (
            <tr key={c.id} className={c.succeeded ? "" : "failed"}>
              <td>{c.id}</td><td>{c.purpose}</td><td>{c.model}</td>
              <td>{c.mode}{c.batch_id !== null ? ` (batch ${c.batch_id})` : ""}</td><td>{c.served_by ?? "–"}</td>
              <td>{c.succeeded ? "yes" : "no"}</td>
              <td>{c.api_status ?? "–"}{c.truncated ? " (truncated)" : ""}</td>
              <td>{c.input_tokens}</td><td>{c.output_tokens}</td><td>{usd(c.cost_usd)}{c.reported_cost_usd !== null ? " (reported)" : ""}</td><td>{c.error ?? ""}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <details>
        <summary>Frozen configuration snapshot · git {ev.git_commit}</summary>
        <pre className="box">{JSON.stringify(ev.config_snapshot, null, 2)}</pre>
      </details>
    </section>
  );
}
