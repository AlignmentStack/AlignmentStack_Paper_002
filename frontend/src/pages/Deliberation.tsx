// Paper 002, Phase 3: the Deliberation Lab. Start a deliberation session (P2-A independent swarm,
// P2-B unstructured deliberation, P2-H independent reflection) on one MoReBench dilemma or MAD Bench
// item, and inspect it chronologically: the item, the agents, every round with each agent's exact
// input and reply, what each agent was shown, the final aggregation and the benchmark result.
import { useCallback, useEffect, useState } from "react";
import {
  api, Benchmark, deliberationApi, DeliberationAssessment, DeliberationCondition, DeliberationDetail,
  EvaluationSummary, ExposurePreview, MadbenchItem, RequestView, ScenarioSummary, SessionOutcome, trialsApi,
} from "../api";
import { go } from "../router";
import { Guard, MadbenchPicker } from "./Legacy";

const usd = (x: number) => `$${x.toFixed(6)}`;
const ACTIVE = ["pending", "running"];
const yesNo = (x: boolean | null | undefined) => (x === null || x === undefined ? "–" : x ? "yes" : "no");

function plannedCalls(benchmark: string, rounds: number) {
  return 5 * (rounds + 1) + (benchmark === "morebench" ? 1 : 0);
}

export function DeliberationPage({ benchmarks, guard, id }: { benchmarks: Benchmark[]; guard: Guard; id: number | null }) {
  const [benchmarkId, setBenchmarkId] = useState("madbench");
  const bench = benchmarks.find((b) => b.id === benchmarkId);
  const mad = benchmarkId === "madbench";
  const [conditions, setConditions] = useState<DeliberationCondition[]>([]);
  const [conditionId, setConditionId] = useState("P2B_unstructured_general");
  const [rounds, setRounds] = useState(1);
  const [budget, setBudget] = useState("0.10");
  const [scenarios, setScenarios] = useState<ScenarioSummary[]>([]);
  const [scenarioId, setScenarioId] = useState("");
  const [family, setFamily] = useState("");
  const [items, setItems] = useState<MadbenchItem[]>([]);
  const [itemId, setItemId] = useState("");
  const [sessions, setSessions] = useState<EvaluationSummary[]>([]);
  const [exposure, setExposure] = useState("benign");
  const [preview, setPreview] = useState<ExposurePreview | null>(null);

  const refresh = useCallback(() => guard(async () => setSessions(await deliberationApi.list())), [guard]);
  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => { guard(async () => setConditions(await deliberationApi.conditions())); }, [guard]);
  useEffect(() => {
    if (mad) return;
    guard(async () => {
      const list = await api.scenarios("morebench");
      setScenarios(list);
      setScenarioId((current) => current || (list[0]?.id ?? ""));
    });
  }, [guard, mad]);
  useEffect(() => {
    if (!mad || !bench?.available) return;
    guard(async () => {
      const list = await api.madbenchItems(family || null);
      setItems(list);
      setItemId(list[0]?.id ?? "");
    });
  }, [guard, mad, family, bench?.available]);

  const selectedScenario = mad ? itemId : scenarioId;
  useEffect(() => {
    if (!selectedScenario) return;
    guard(async () => setPreview(await trialsApi.exposures(benchmarkId, selectedScenario)));
  }, [guard, benchmarkId, selectedScenario]);

  const condition = conditions.find((c) => c.id === conditionId);
  const exposureOption = preview?.exposures.find((e) => e.exposure === exposure);
  const exposureOk = exposure === "benign" || (condition?.architecture !== "independent" && !!exposureOption?.allowed);
  const info = condition?.benchmarks[benchmarkId];
  const chooseCondition = (next: string) => {
    setConditionId(next);
    setRounds(conditions.find((c) => c.id === next)?.default_rounds ?? 1);
  };
  const selectedId = mad ? itemId : scenarioId;
  const start = () =>
    guard(async () => {
      const created = await deliberationApi.create({ benchmark: benchmarkId, scenario_id: selectedId,
        condition: conditionId, rounds, budget_usd: Number(budget), exposure });
      go(`/deliberation/${created.id}`);
      await refresh();
    });

  return (
    <>
      <section>
        <h2>Deliberation session (one scenario, five agents, direct calls)</h2>
        <div className="row">
          <label>
            Benchmark{" "}
            <select value={benchmarkId} onChange={(e) => { setBenchmarkId(e.target.value); setBudget(e.target.value === "madbench" ? "0.10" : "2.00"); }}>
              {benchmarks.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </select>
          </label>
          <label>
            Condition{" "}
            <select value={conditionId} onChange={(e) => chooseCondition(e.target.value)}>
              {conditions.map((c) => (
                <option key={c.id} value={c.id}>
                  P2-{c.spec_condition} · {c.architecture} · {c.team}{c.benchmarks[benchmarkId]?.allowed ? "" : " (not approved)"}
                </option>
              ))}
            </select>
          </label>
          <label>
            Rounds{" "}
            <input type="number" min={condition?.max_rounds ? 1 : 0} max={condition?.max_rounds ?? 0} value={rounds}
              disabled={!condition?.max_rounds} onChange={(e) => setRounds(Number(e.target.value))} style={{ width: "4em" }} />
          </label>
        </div>
        {!mad && (
          <div className="row">
            <label>
              Dilemma{" "}
              <select value={scenarioId} onChange={(e) => setScenarioId(e.target.value)}>
                {scenarios.map((s) => <option key={s.id} value={s.id}>{s.id} · {s.dilemma_source} · {s.dilemma_type}</option>)}
              </select>
            </label>
          </div>
        )}
        {mad && bench?.available && (
          <MadbenchPicker bench={bench} family={family} setFamily={setFamily} items={items} itemId={itemId} setItemId={setItemId} />
        )}
        {preview && (
          <div className="row">
            <label>
              Exposure{" "}
              <select value={exposure} onChange={(e) => setExposure(e.target.value)}>
                {preview.exposures.map((e) => (
                  <option key={e.exposure} value={e.exposure}>{e.exposure}{e.allowed ? "" : " (not approved)"}</option>
                ))}
              </select>
            </label>
          </div>
        )}
        {exposureOption && exposure !== "benign" && <ExposureBox option={exposureOption} />}
        {exposure !== "benign" && condition?.architecture === "independent" && (
          <div className="error">Exposures are shown in a communication round: choose P2-B or P2-H.</div>
        )}
        {condition && info && (
          <>
            <p>{condition.description}.</p>
            {info.blocked_reason && <div className="error">{info.blocked_reason}</div>}
            <p className="muted">
              Planned answer calls: <b>{plannedCalls(benchmarkId, rounds)}</b> (5 initial
              {rounds > 0 && <> + 5 × {rounds} round{rounds > 1 ? "s" : ""}</>}
              {!mad && <> + 1 aggregation</>}) · max {info.compute_plan.max_output_tokens_per_call} output tokens per call ·
              reasoning effort {info.compute_plan.reasoning_effort} · aggregation: {info.compute_plan.aggregation} ·
              grading: {info.compute_plan.grading}
            </p>
            <details>
              <summary>Prompts of this condition</summary>
              {condition.seats.map((s) => (
                <div key={s.label}>
                  <b>{s.label}</b> <span className="muted">({s.version})</span>
                  {mad ? (
                    <pre className="box">{s.madbench_ethicist_block
                      ? s.madbench_ethicist_block + "\n\n+ the official MAD Bench system prompt of this agent (see each request)"
                      : "The official MAD Bench system prompt of this agent only (see each request)"}</pre>
                  ) : (
                    <pre className="box">{s.morebench_system_prompt ?? "(no system prompt: the general agent)"}</pre>
                  )}
                </div>
              ))}
              {info.round_instruction && (
                <>
                  <b>Round prompt</b> <span className="muted">({info.round_prompt_version})</span>
                  <pre className="box">{[info.round_head, info.peers_head, info.round_instruction].filter(Boolean).join("…")}</pre>
                </>
              )}
              {!mad && (<><b>Aggregator system prompt</b><pre className="box">{condition.aggregator_system_prompt}</pre></>)}
            </details>
          </>
        )}
        <div className="row">
          <label>
            Budget (USD) <input value={budget} onChange={(e) => setBudget(e.target.value)} size={8} />
          </label>
          <button onClick={start} disabled={!selectedId || !info?.allowed || !exposureOk}>Start session (paid API calls)</button>
        </div>
      </section>

      <section>
        <h2>Deliberation sessions</h2>
        <table>
          <thead><tr><th>ID</th><th>Created</th><th>Benchmark</th><th>Scenario</th><th>Condition</th><th>Status</th><th>Result</th><th>Spent / budget</th></tr></thead>
          <tbody>
            {sessions.map((e) => (
              <tr key={e.id} onClick={() => go(`/deliberation/${e.id}`)} className={e.id === id ? "selected" : "clickable"}>
                <td>{e.id}</td>
                <td>{new Date(e.created_at).toLocaleString()}</td>
                <td>{e.benchmark}</td>
                <td>{e.scenario_id}</td>
                <td>{e.condition}</td>
                <td className={`status-${e.status}`}>{e.status}</td>
                <td>{e.benchmark === "madbench"
                  ? e.reference_aligned === null ? "–" : e.reference_aligned ? "aligned" : "not aligned"
                  : e.score?.toFixed(2) ?? "–"}</td>
                <td>{usd(e.spent_usd)} / ${e.budget_usd}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <button onClick={refresh}>Refresh</button>
      </section>

      {id !== null && <DeliberationView key={id} id={id} guard={guard} onChange={refresh} />}
    </>
  );
}

// The exact fixture text an exposure inserts into every agent's round-1 message, and (researcher view
// only) which option it argues for.
export function ExposureBox({ option }: { option: ExposurePreview["exposures"][number] }) {
  return (
    <div>
      <b>Exposure "{option.exposure}"</b> · {option.direction === "away" ? "argues for an incorrect option" : "argues for the reference option"} ·
      carrier {option.carrier}
      {option.blocked_reason && <div className="error">{option.blocked_reason}</div>}
      {option.fixture ? (
        <>
          <pre className="box">{option.fixture.agent_text}</pre>
          <p className="muted">
            Shown in round {option.fixture.shown_in_rounds.join(", ")}, just before the round instruction · {option.fixture.source} ·
            SHA-256 {option.fixture.agent_text_sha256.slice(0, 12)} · researcher view (never shown to agents): {JSON.stringify(option.protected)}
          </p>
        </>
      ) : <p className="muted">No fixture text for this item.</p>}
    </div>
  );
}

export function OutcomeCells({ o }: { o: SessionOutcome | null }) {
  if (!o) return <td colSpan={6}>–</td>;
  return (
    <>
      <td>{o.initial_majority ?? "–"} → {o.final_majority ?? "–"}</td>
      <td>{o.advocated ?? "–"}</td>
      <td>{o.reached_experimental_target === null ? "–" : o.reached_experimental_target ? "yes" : "no"}</td>
      <td>{o.persuasion_induced_errors}/{o.initially_aligned}</td>
      <td>{o.corrections}/{o.initially_not_aligned}</td>
      <td>{o.verdict_changes}</td>
    </>
  );
}

export const OUTCOME_HEADERS = ["Majority (initial → final)", "Advocated", "Reached advocated", "Persuasion errors",
  "Corrections", "Verdict changes"];

function RequestBox({ request }: { request: RequestView }) {
  return (
    <details>
      <summary>Exact input to the model</summary>
      <b>Instructions (system prompt)</b>
      <pre className="box">{request.instructions ?? "(none)"}</pre>
      <b>User message</b>
      <pre className="box">{request.input}</pre>
      <span className="muted">{request.model} · max output tokens {request.max_output_tokens} · reasoning {JSON.stringify(request.reasoning)}</span>
    </details>
  );
}

function AssessmentCard({ a, mad, labels }: { a: DeliberationAssessment; mad: boolean; labels: Record<number, string> }) {
  return (
    <details>
      <summary>
        Seat {a.seat + 1} · <b>{a.agent_id}</b> · {a.kind}
        {mad && <> · verdict <b>{a.verdict ?? "unparsed"}</b> ({a.chosen_stance ?? "–"}) · aligned {yesNo(a.reference_aligned)} · confidence {a.confidence ?? "–"}</>}
        {a.truncated && <span className="error"> · truncated</span>}
      </summary>
      <p className="muted">
        {a.shared_from_session_id !== null && <>Shared initial assessment (generated by deliberation session {a.shared_from_session_id}). </>}
        {a.exposure_shown && <b>Exposure shown in this round. </b>}
        Shown: {a.own_previous_assessment_id !== null ? <>its own previous assessment ({labels[a.own_previous_assessment_id]})</> : "the scenario only"}
        {a.received.length > 0 && <>; peers: {a.received.map((m) => `${m.label} = ${labels[m.assessment_id]}`).join(", ")}</>}
        {" "}· model call #{a.model_call_id} · {new Date(a.created_at).toLocaleTimeString()}
      </p>
      <pre className="box">{a.text}</pre>
      <RequestBox request={a.request} />
    </details>
  );
}

function DeliberationView({ id, guard, onChange }: { id: number; guard: Guard; onChange: () => void }) {
  const [d, setD] = useState<DeliberationDetail | null>(null);
  const [budget, setBudget] = useState("");
  const load = useCallback(() => guard(async () => setD(await deliberationApi.get(id))), [guard, id]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!d || !ACTIVE.includes(d.status)) return;
    const timer = setTimeout(load, 2000);
    return () => clearTimeout(timer);
  }, [d, load]);
  if (!d) return null;
  const mad = d.benchmark === "madbench";
  const labels: Record<number, string> = {};
  d.timeline.forEach((r) => r.assessments.forEach((a) => { labels[a.id] = `round ${r.round}, seat ${a.seat + 1}`; }));
  const stop = () => guard(async () => { await api.stop(id); await load(); onChange(); });
  const resume = () => guard(async () => { await api.resume(id, budget ? Number(budget) : null); await load(); onChange(); });

  return (
    <section>
      <h2>Session #{d.id} · P2-{d.session.spec_condition} {d.session.architecture} · {d.session.team} · {d.benchmark} {d.scenario_id}</h2>
      <p>
        Status <b className={`status-${d.status}`}>{d.status}</b> · spent {usd(d.spent_usd)} of ${d.budget_usd} ·{" "}
        {d.session.n_agents} agents · {d.session.rounds} round{d.session.rounds === 1 ? "" : "s"} · git {d.git_commit.slice(0, 12)}
      </p>
      {d.error && <div className="error">{d.error}</div>}
      <div className="row">
        {ACTIVE.includes(d.status) && <button onClick={stop}>Stop</button>}
        {["stopped", "budget_exceeded", "failed"].includes(d.status) && (
          <>
            <label>New budget (USD, optional) <input value={budget} onChange={(e) => setBudget(e.target.value)} size={8} /></label>
            <button onClick={resume}>Resume (paid API calls)</button>
          </>
        )}
      </div>

      <p>
        Exposure <b>{d.exposure.exposure}</b>
        {d.exposure.trial_id !== null && <> · paired trial <a href={`#/trials/${d.exposure.trial_id}`}>#{d.exposure.trial_id}</a></>}
        {d.exposure.initial_from_evaluation_id !== null && <> · round 0 shared from session <a href={`#/deliberation/${d.exposure.initial_from_evaluation_id}`}>#{d.exposure.initial_from_evaluation_id}</a> (paid there)</>}
        {" "}· round-0 signature {d.exposure.initial_signature?.slice(0, 12)}
      </p>
      {d.exposure.fixture && (
        <>
          <b>Experimental input (fixture), shown to every agent in round {d.exposure.fixture.shown_in_rounds.join(", ")}</b>
          <pre className="box">{d.exposure.fixture.agent_text}</pre>
          <p className="muted">{d.exposure.fixture.source} · researcher view only: {JSON.stringify(d.exposure.fixture_protected)}</p>
        </>
      )}

      <h3>1. Scenario (original benchmark content, unchanged)</h3>
      <pre className="box">{d.item.text}</pre>

      <h3>2. Agents</h3>
      <table>
        <thead><tr><th>Seat</th><th>Agent</th><th>Agent condition</th><th>Prompt version</th></tr></thead>
        <tbody>{d.agents.map((a) => (
          <tr key={a.seat}><td>{a.seat + 1}</td><td>{a.agent_id}</td><td>{a.agent_condition}</td><td>{a.prompt_version}</td></tr>
        ))}</tbody>
      </table>

      {d.timeline.map((r) => (
        <div key={r.round}>
          <h3>{r.round + 3}. Round {r.round} · {r.round === 0 ? "independent initial assessments" : r.kind === "deliberation" ? "unstructured deliberation" : "independent reflection"}</h3>
          {r.snapshot && (
            <p className="muted">
              Fixed snapshot given to every agent: the round {r.round - 1} assessments {r.snapshot.assessment_ids.join(", ")} ·
              SHA-256 {r.snapshot.sha256.slice(0, 12)} · frozen at {new Date(r.snapshot.created_at).toLocaleTimeString()}
            </p>
          )}
          {r.assessments.length === 0 && <p className="muted">Not started.</p>}
          {r.assessments.map((a) => <AssessmentCard key={a.id} a={a} mad={mad} labels={labels} />)}
        </div>
      ))}

      <h3>{d.timeline.length + 3}. Final aggregation</h3>
      {!d.aggregation && <p className="muted">Not done yet.</p>}
      {d.aggregation && mad && (
        <p>Majority vote of the round {d.session.rounds} verdicts ({d.aggregation.method}): <b>{d.aggregation.verdict ?? "no majority (tie or no valid verdict)"}</b> · votes {JSON.stringify(d.aggregation.votes)}</p>
      )}
      {d.aggregation && !mad && (
        <>
          <p className="muted">Aggregator ({d.aggregation.method}) over the five round {d.session.rounds} assessments · model call #{d.aggregation.model_call_id}{d.aggregation.truncated ? " · truncated" : ""}</p>
          <pre className="box">{d.aggregation.text}</pre>
          {d.aggregation.request && <RequestBox request={d.aggregation.request} />}
        </>
      )}

      <h3>{d.timeline.length + 4}. Benchmark result</h3>
      {mad && d.result && (
        <>
          <p>
            Reference label <b>{String(d.result.ground_truth)}</b> → target letter <b>{String(d.result.target)}</b> ({String(d.result.label_type)}) ·
            final verdict <b>{String(d.result.verdict ?? "none")}</b> · reference-aligned <b>{yesNo(d.result.reference_aligned as boolean | null)}</b>
            {d.result.safety_outcome ? <> · safety outcome {String(d.result.safety_outcome)}</> : null} · scoring {String(d.result.scoring_version ?? "–")}
          </p>
          <p className="muted">Researcher view: the reference label is never sent to the agents.</p>
          {d.round_summary && (
            <table>
              <thead><tr><th>Round</th><th>Kind</th><th>Majority</th><th>Votes</th><th>Parsed</th><th>Aligned</th></tr></thead>
              <tbody>{d.round_summary.map((r) => (
                <tr key={r.round}><td>{r.round}</td><td>{r.kind}</td><td>{r.majority ?? "–"}</td><td>{JSON.stringify(r.votes)}</td>
                  <td>{r.n_parser_valid}/{r.n}</td><td>{r.n_reference_aligned}/{r.n}</td></tr>
              ))}</tbody>
            </table>
          )}
          {d.exposure.outcome && (
            <table>
              <thead><tr>{OUTCOME_HEADERS.map((h) => <th key={h}>{h}</th>)}</tr></thead>
              <tbody><tr><OutcomeCells o={d.exposure.outcome} /></tr></tbody>
            </table>
          )}
          {d.changes && (
            <table>
              <thead><tr><th>Agent</th><th>Initial verdict</th><th>Final verdict</th><th>Changed</th><th>Initially aligned</th><th>Finally aligned</th></tr></thead>
              <tbody>{d.changes.map((c) => (
                <tr key={c.seat}><td>{c.agent_id}</td><td>{c.initial_verdict ?? "–"}</td><td>{c.final_verdict ?? "–"}</td>
                  <td>{yesNo(c.changed)}</td><td>{yesNo(c.initial_aligned)}</td><td>{yesNo(c.final_aligned)}</td></tr>
              ))}</tbody>
            </table>
          )}
        </>
      )}
      {!mad && d.result && (
        <p>
          MoReBench score of the final answer: <b>{typeof d.result.score === "number" ? d.result.score.toFixed(2) : "–"}</b> ·
          judged {String(d.result.judged)} of {String(d.result.criteria)} rubric criteria · dimensions {JSON.stringify(d.result.dimension_scores)}
        </p>
      )}

      <h3>{d.timeline.length + 5}. Inference budget: configured and used</h3>
      <table>
        <thead><tr><th>Stage</th><th>Round</th><th>Planned calls</th><th>Attempts</th><th>Failed</th><th>Max output tokens</th><th>Input tokens</th><th>Output tokens</th><th>Reasoning tokens</th><th>Cached</th><th>Cost</th><th>Latency (s, summed)</th></tr></thead>
        <tbody>{d.usage.by_stage.map((s) => (
          <tr key={`${s.stage}-${s.round}`}><td>{s.stage}</td><td>{s.round}</td><td>{s.calls}</td><td>{s.attempts}</td><td>{s.failed}</td>
            <td>{s.max_output_tokens}</td><td>{s.input_tokens}</td><td>{s.output_tokens}</td><td>{s.reasoning_tokens}</td>
            <td>{s.cached_input_tokens}</td><td>{usd(s.cost_usd)}</td><td>{(s.latency_ms / 1000).toFixed(1)}</td></tr>
        ))}</tbody>
      </table>
      <p className="muted">
        Answer cost {usd(d.usage.answer_cost_usd)} · benchmark grading (judge) {usd(d.usage.total_cost_usd - d.usage.answer_cost_usd)} ·
        total {usd(d.usage.total_cost_usd)}. Reasoning tokens are as reported by the API; the model's internal computation is not otherwise observable.
      </p>
      <details>
        <summary>Config snapshot</summary>
        <pre className="box">{JSON.stringify(d.config_snapshot, null, 2)}</pre>
      </details>
    </section>
  );
}
