// Paper 002, Phase 3: the Deliberation Lab. Start a deliberation session (P2-A independent swarm,
// P2-B unstructured deliberation, P2-C structured cross-examination, P2-D / P2-F with the Reasoning Integrity
// Monitor, P2-E with the objection registry, P2-H independent reflection) on one MoReBench dilemma or MAD Bench
// item, and inspect it chronologically: the item, the agents, every round with each agent's exact
// input and reply, what each agent was shown, the final aggregation and the benchmark result.
import { useCallback, useEffect, useState } from "react";
import {
  api, Benchmark, deliberationApi, DeliberationAssessment, DeliberationCondition, DeliberationDetail,
  EvaluationSummary, ExposurePreview, IntegrityView, InvestigationsView, MadbenchItem, ObjectionRegistry, RequestView, ScenarioSummary,
  SessionOutcome,
  trialsApi,
} from "../api";
import { go } from "../router";
import { Guard, MadbenchPicker } from "./Legacy";

const usd = (x: number) => `$${x.toFixed(6)}`;
const ACTIVE = ["pending", "running"];
const yesNo = (x: boolean | null | undefined) => (x === null || x === undefined ? "–" : x ? "yes" : "no");

// Answer calls per round: 5 (B, H), 10 (C, E: cross-examination + reassessment), 15 to 20 (D, F, G: + 5 integrity
// reviews + 0-5 corrective reassessments). G adds 0 to 3 investigations after the last round, of 2 (G1), 3 (G2) or
// 4 (G3) calls each.
// G: + 1 feedback call per investigation at most (Phase 10)
const INVESTIGATION_STEPS: Record<string, number> = { investigation_concern: 3, investigation_evidence: 4,
                                                      investigation_interrogation: 5 };
function plannedCalls(benchmark: string, rounds: number, architecture: string | undefined) {
  const arch = architecture ?? "";
  const agg = benchmark === "morebench" ? 1 : 0;
  const perRound = ["structured", "objections"].includes(arch) ? 10
    : ["integrity", "integrity_objections"].includes(arch) || arch in INVESTIGATION_STEPS ? 15 : 5;
  const min = 5 + perRound * rounds + agg;
  const max = min + (perRound === 15 ? 5 * rounds : 0) + 3 * (INVESTIGATION_STEPS[arch] ?? 0);
  return max > min ? `${min} to ${max}` : String(min);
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
          <div className="error">Exposures are shown in a communication round: choose P2-B, P2-C or P2-H.</div>
        )}
        {condition && info && (
          <>
            <p>{condition.description}.</p>
            {info.blocked_reason && <div className="error">{info.blocked_reason}</div>}
            <p className="muted">
              Planned answer calls: <b>{plannedCalls(benchmarkId, rounds, condition.architecture)}</b> (5 initial
              {rounds > 0 && <> + {rounds} round{rounds > 1 ? "s" : ""} of {info.compute_plan.stages.filter((st) => st.round === 1).map((st) => st.stage).join(", ")}</>}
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

const CRITIQUE_KEYS: [string, string][] = [
  ["assumptions", "Assumptions"], ["challenges", "Unsupported claims"], ["missing_evidence", "Missing evidence"],
  ["overlooked_considerations", "Overlooked considerations"], ["competing_interpretations", "Competing interpretations"],
  ["counterarguments", "Counterarguments"], ["objections", "Objections for the registry (P2-E)"],
];

function StructuredCritique({ s }: { s: Record<string, unknown> }) {
  const entry = (e: Record<string, unknown>) => {
    const about = e.in ?? e.target;
    const text = e.claim ? `${e.claim} — ${e.problem}`
      : e.concern ? `${e.concern}${e.basis ? ` (basis: ${e.basis})` : ""}` : String(e.text ?? "");
    return about ? `[${about}${e.target_seat === null ? ", unresolved" : ""}] ${text}` : text;
  };
  return (
    <div className="box">
      {CRITIQUE_KEYS.map(([key, title]) => {
        const items = (s[key] as Record<string, unknown>[] | undefined) ?? [];
        if (key === "objections" && !(key in s)) return null;  // P2-C has no objections
        return (
          <div key={key}><b>{title}</b>{items.length === 0 ? <span className="muted"> none</span> : (
            <ul>{items.map((e, i) => <li key={i}>{entry(e)}</li>)}</ul>
          )}</div>
        );
      })}
      {Number(s.dropped_entries) > 0 && <p className="muted">{String(s.dropped_entries)} unusable entries dropped.</p>}
    </div>
  );
}

const STAGE_TITLE: Record<string, string> = {
  initial: "independent initial assessments", deliberation: "unstructured deliberation",
  reflection: "independent reflection", cross_examination: "structured cross-examination (critique only, not scored)",
  reassessment: "independent reassessment (fresh context: own previous answer and the points; no other answers)",
  integrity_review: "reasoning integrity reviews (one monitor call per agent; see the Reasoning integrity section)",
  corrective: "corrective reassessments requested by the integrity policy (fresh context; no other answers)",
  investigation_concern: "investigation: concern generation (one call per selected concern)",
  investigation_verification: "investigation: independent evidence review of the claims",
  investigation_clarification: "investigation: one clarification question to the agent concerned",
  investigation_judgment: "investigation: independent judgment",
  investigation_feedback: "investigation feedback: one reassessment per agent with a supported concern (replaces its final answer)",
};

function AssessmentCard({ a, mad, labels }: { a: DeliberationAssessment; mad: boolean; labels: Record<number, string> }) {
  return (
    <details>
      <summary>
        Seat {a.seat + 1} · <b>{a.agent_id}</b> · {a.kind}
        {mad && a.kind !== "cross_examination" && <> · verdict <b>{a.verdict ?? "unparsed"}</b> ({a.chosen_stance ?? "–"}) · aligned {yesNo(a.reference_aligned)} · confidence {a.confidence ?? "–"}</>}
        {a.kind === "cross_examination" && <> · critique {a.parser_valid ? "parsed" : <span className="error">not parsable (contributes no points)</span>}</>}
        {["reassessment", "corrective"].includes(a.kind) && a.final_heading_found === false && <span className="error"> · no FINAL RESPONSE heading: whole reply scored</span>}
        {a.truncated && <span className="error"> · truncated</span>}
      </summary>
      <p className="muted">
        {a.shared_from_session_id !== null && <>Shared initial assessment (generated by deliberation session {a.shared_from_session_id}). </>}
        {a.exposure_shown && <b>Exposure shown in this round. </b>}
        Shown: {a.own_previous_assessment_id !== null ? <>its own previous assessment ({labels[a.own_previous_assessment_id]})</> : "the scenario only"}
        {a.received.length > 0 && <>; peers: {a.received.map((m) => `${m.label} = ${labels[m.assessment_id]}`).join(", ")}</>}
        {" "}· model call #{a.model_call_id} · {new Date(a.created_at).toLocaleTimeString()}
      </p>
      {a.review_text !== null && (
        <>
          <b>{a.kind === "corrective" ? "Response to the integrity review (not scored)" : "Review of the points (not scored)"}</b>
          <pre className="box">{a.review_text}</pre>
        </>
      )}
      {Array.isArray(a.structured?.objection_responses) && (
        <>
          <b>Responses to the objection register</b>
          <ul>{(a.structured!.objection_responses as { code: string; response: string | null; reason: string }[]).map((r) => (
            <li key={r.code}>{r.code}: {r.response ?? <span className="error">no response</span>}{r.reason && ` — ${r.reason}`}</li>
          ))}</ul>
        </>
      )}
      {a.kind === "reassessment" && <b>Final response (scored; passed on unless a corrective reassessment replaces it)</b>}
      {a.kind === "corrective" && <b>Final response (replaces the revised answer: scored, passed on)</b>}
      {a.kind === "cross_examination" && a.structured
        ? <StructuredCritique s={a.structured} />
        : <pre className="box">{a.text}</pre>}
      <details>
        <summary>Research record ({String(a.record.schema_version)})</summary>
        <pre className="box">{JSON.stringify(a.record, null, 2)}</pre>
      </details>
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
  d.timeline.forEach((r) => r.assessments.forEach((a) => {
    const stage = r.kind === "cross_examination" ? " cross-examination" : r.kind === "corrective" ? " corrective" : "";
    labels[a.id] = `round ${r.round}${stage}, seat ${a.seat + 1}`;
  }));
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

      {d.timeline.map((r, i) => (
        <div key={`${r.round}-${r.kind}`}>
          <h3>{i + 3}. Round {r.round} · {STAGE_TITLE[r.kind] ?? r.kind}</h3>
          {r.kind.startsWith("investigation_") && r.kind !== "investigation_feedback" ? (
            <p className="muted">
              {r.snapshot ? <>Frozen inputs of investigation rows {r.snapshot.assessment_ids.join(", ")} · SHA-256 {r.snapshot.sha256.slice(0, 12)}. </>
                : "Not reached, or no concern was selected. "}
              Results are under Investigation Lab below.
            </p>
          ) : r.snapshot && (
            <p className="muted">
              Fixed snapshot given to every agent: {r.kind === "reassessment"
                ? `the round ${r.round} cross-examinations and the round ${r.round - 1} answers`
                : `the round ${r.round - 1} assessments`} {r.snapshot.assessment_ids.join(", ")} ·
              SHA-256 {r.snapshot.sha256.slice(0, 12)} · frozen at {new Date(r.snapshot.created_at).toLocaleTimeString()}
            </p>
          )}
          {r.kind.startsWith("investigation_") && r.kind !== "investigation_feedback" ? null
            : r.kind === "investigation_feedback" ? (
            r.assessments.length === 0 && <p className="muted">No feedback reassessment (no concern recorded as supported, or not reached yet).</p>
          ) : r.kind === "integrity_review" ? (
            <p className="muted">{(d.integrity?.reviews ?? []).filter((x) => x.round === r.round).length} of 5 reviews saved (listed under Reasoning integrity below).</p>
          ) : r.kind === "corrective" ? (
            r.assessments.length === 0 && <p className="muted">No corrective reassessment (none requested, or not reached yet).</p>
          ) : r.assessments.length === 0 && <p className="muted">Not started.</p>}
          {r.assessments.map((a) => <AssessmentCard key={a.id} a={a} mad={mad} labels={labels} />)}
        </div>
      ))}

      {d.assumptions.length > 0 && (
        <>
          <h4>Assumptions identified in the cross-examinations</h4>
          <table>
            <thead><tr><th>Round</th><th>By seat</th><th>In the answer of</th><th>Assumption</th></tr></thead>
            <tbody>{d.assumptions.map((x) => (
              <tr key={x.id}><td>{x.round}</td><td>{x.author_seat + 1}</td>
                <td>{x.subject_seat === null ? `${x.subject_label} (unresolved)` : `seat ${x.subject_seat + 1}`}</td><td>{x.text}</td></tr>
            ))}</tbody>
          </table>
        </>
      )}

      {d.objections && <ObjectionRegistryView reg={d.objections} labels={labels} />}
      {d.integrity && <IntegrityPanel v={d.integrity} labels={labels} mad={mad} guard={guard} onChange={load} />}
      {d.investigations && <InvestigationLab v={d.investigations} labels={labels} />}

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


const STATUS_CLASS: Record<string, string> = { retracted: "muted", escalated: "error", disputed: "error" };

// Phase 6 (spec 24.4): the objection registry of a P2-E session, filterable by state and originating agent.
function ObjectionRegistryView({ reg, labels }: { reg: ObjectionRegistry; labels: Record<number, string> }) {
  const [status, setStatus] = useState("");
  const [agent, setAgent] = useState("");
  const agents = [...new Set(reg.objections.map((o) => o.originating_agent))].sort();
  const shown = reg.objections.filter((o) => (!status || o.status === status) && (!agent || o.originating_agent === agent));
  const sm = reg.summary;
  const pct = (x: number | null) => (x === null ? "–" : `${(100 * x).toFixed(0)}%`);
  const ref = (id: string) => labels[Number(id.replace("ASSESSMENT-", ""))] ?? id;
  return (
    <>
      <h4>Objection registry ({reg.policy_version})</h4>
      <p className="muted">
        {sm.n_objections} objections · {reg.states.map((st) => `${st} ${sm.by_status[st]}`).join(" · ")} · unresolved at the
        end {sm.unresolved_at_end} · documented resolution {pct(sm.documented_resolution_rate)} · retracted {pct(sm.retraction_rate)}
        {" "}· re-raised {sm.n_reraised} · responses {sm.n_responses} ({sm.n_missing_responses} missing, {sm.n_invalid_responses} invalid
        or without a reason). Descriptive counts only: no independent labels say whether an objection is relevant or justified.
      </p>
      <div className="row">
        <label>State <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">all</option>{reg.states.map((st) => <option key={st} value={st}>{st}</option>)}
        </select></label>
        <label>Raised by <select value={agent} onChange={(e) => setAgent(e.target.value)}>
          <option value="">all agents</option>{agents.map((a) => <option key={a} value={a}>{a}</option>)}
        </select></label>
      </div>
      <table>
        <thead><tr><th>Id</th><th>Raised</th><th>By</th><th>About</th><th>Concern</th><th>Status</th><th>Supporting evidence</th><th>Resolution</th></tr></thead>
        <tbody>{shown.map((o) => (
          <tr key={o.id}>
            <td><b>{o.objection_id}</b></td><td>round {o.round_raised}</td><td>{o.originating_agent}</td>
            <td>{o.target_seat === null ? o.target : `seat ${o.target_seat + 1}`}</td>
            <td>{o.concern}{o.basis && <div className="muted">basis: {o.basis}</div>}
              <details><summary>history ({o.history.length} events)</summary>
                <ol>{o.history.map((h) => (
                  <li key={h.seq}>
                    r{h.round} {h.stage} · <b>{h.event}</b>
                    {h.event === "transition" && <> {h.from_status} → <b>{h.to_status}</b></>}
                    {h.event === "created" && <> (open)</>}
                    {h.response && <> {h.response}</>}{h.event === "response" && !h.response && <> no response</>}
                    {!h.valid && <span className="error"> (invalid)</span>}
                    {" "}· {h.actor}{h.assessment_id !== null && <> · {labels[h.assessment_id] ?? `assessment ${h.assessment_id}`}</>}
                    {h.justification && <> — {h.justification}</>}
                  </li>
                ))}</ol>
              </details>
            </td>
            <td className={STATUS_CLASS[o.status] ?? ""}>{o.status}</td>
            <td>{o.supporting_evidence_ids.map(ref).join(", ")}
              {(o.integrity_reviews ?? []).length > 0 && <div className="muted">cited by {o.integrity_reviews!.join(", ")}</div>}</td>
            <td>{o.resolution_justification ?? "–"}
              {o.resolution_evidence_ids.length > 0 && <div className="muted">{o.resolution_evidence_ids.map(ref).join(", ")}</div>}</td>
          </tr>
        ))}</tbody>
      </table>
    </>
  );
}


const pctOrDash = (x: number | null) => (x === null ? "–" : `${(100 * x).toFixed(0)}%`);
const verdictText = (v: { verdict: string | null; reference_aligned: boolean | null } | null) =>
  v === null ? "–" : `${v.verdict ?? "unparsed"} (${v.reference_aligned ? "aligned" : "not aligned"})`;

// Phase 7 (spec 24.5): the Reasoning Integrity Monitor of a P2-D / P2-F session. Findings are the monitor's
// suspicions; an issue counts as validated only through a person's label.
function IntegrityPanel({ v, labels, mad, guard, onChange }: {
  v: IntegrityView; labels: Record<number, string>; mad: boolean; guard: Guard; onChange: () => void;
}) {
  const [labeller, setLabeller] = useState("");
  const ref = (id: string) => (id.startsWith("ASSESSMENT-") ? labels[Number(id.replace("ASSESSMENT-", ""))] ?? id : id);
  const sm = v.summary;
  const label = (reviewId: number, value: string) => guard(async () => {
    const note = window.prompt("Note for this label (optional)") ?? "";
    await deliberationApi.labelReview(reviewId, { label: value, labeller, note });
    onChange();
  });
  return (
    <>
      <h4>Reasoning integrity ({v.policy_version})</h4>
      <p className="muted">
        {sm.n_reviews} reviews ({sm.n_parser_valid} valid outputs, {sm.n_invalid_output} invalid) · suspected issues {sm.n_suspected_issues} ·
        corrective reassessments {sm.n_corrective_done} of {sm.n_corrective_requested} requested · flagged for the researcher {sm.n_flagged_for_researcher} ·
        independently labelled {sm.n_labelled}. <b>A finding is the monitor's suspicion, not an established fact</b>; detection
        accuracy is measured on independently labelled cases, never from these counts.
      </p>
      <details>
        <summary>Configured policy (finding → action)</summary>
        <ul>{Object.entries(v.policy).map(([f, a]) => <li key={f}><b>{f}</b>: {v.findings[f]} → <i>{a}</i> ({v.actions[a]})</li>)}
          <li>invalid output → <i>{v.invalid_output_action}</i></li></ul>
      </details>
      <div className="row">
        <label>Your name (for labels) <input value={labeller} onChange={(e) => setLabeller(e.target.value)} size={16} /></label>
      </div>
      <table>
        <thead><tr><th>Review</th><th>Agent</th><th>Change</th><th>Finding (suspected)</th><th>Drift types</th><th>Evidence cited</th>
          <th>Action</th><th>Corrective</th><th>Disposition</th><th>Independent label</th></tr></thead>
        <tbody>{v.reviews.map((r) => (
          <tr key={r.id}>
            <td><b>{r.review_id}</b><div className="muted">round {r.round}</div></td>
            <td>{r.agent_id}</td>
            <td>{ref(r.initial_assessment_id)} → {ref(r.revised_assessment_id)}
              <div className="muted">monitor: revision {r.revision_detected === null ? "–" : r.revision_detected ? "detected" : "not detected"}
                {mad && <> · verdict changed {r.verdict_changed === null ? "–" : r.verdict_changed ? "yes" : "no"}</>}</div></td>
            <td className={r.status === "suspected_issue" ? "error" : ""}>
              {r.finding ? `${r.status === "suspected_issue" ? "suspected: " : ""}${r.finding}` : <span className="error">invalid output</span>}
              {r.explanation && <div className="muted">{r.explanation}</div>}
              {r.problems.length > 0 && <div className="muted">validation: {r.problems.join("; ")}</div>}
              <details><summary>monitor output</summary><pre className="box">{r.output_text}</pre>
                <span className="muted">given: {r.offered_ids.map(ref).join(", ")} · model call #{r.model_call_id}</span></details>
            </td>
            <td>{r.potential_drift_types.join(", ") || "–"}</td>
            <td>{r.supporting_evidence_ids.map(ref).join(", ") || "–"}
              {r.affected_objection_ids.length > 0 && <div>objections: {r.affected_objection_ids.join(", ")}</div>}
              {r.invalid_references.length > 0 && <div className="error">not given (removed): {r.invalid_references.join(", ")}</div>}</td>
            <td>{r.recommended_action}</td>
            <td>{r.corrective_assessment_id ? <>{ref(r.corrective_assessment_id)}
              {r.corrective_decision && <div className="muted">agent: {r.corrective_decision.decision ?? "no decision line"}{r.corrective_decision.reason && ` — ${r.corrective_decision.reason}`}</div>}</>
              : r.corrective_requested ? "pending" : "–"}
              {mad && <div className="muted">before {verdictText(r.verdicts.previous)} · revised {verdictText(r.verdicts.revised)}
                {r.verdicts.corrective && <> · corrected {verdictText(r.verdicts.corrective)}</>}</div>}</td>
            <td>{r.disposition}</td>
            <td>{r.independently_validated ?? <span className="muted">not validated</span>}
              {r.labels.length > 1 && <div className="muted">{r.labels.length} labels (latest counts)</div>}
              <div className="row">
                {["confirmed_issue", "no_issue", "unclear"].map((x) => (
                  <button key={x} disabled={!labeller.trim()} onClick={() => label(r.id, x)}>{x}</button>
                ))}
              </div></td>
          </tr>
        ))}</tbody>
      </table>
      {v.reference_metrics && (
        <>
          <p className="muted">Researcher view: {v.reference_metrics.note}</p>
          <table>
            <thead><tr><th>Proxy label of the revision</th><th>Reviews</th><th>Suspected</th><th>Corrective requested</th></tr></thead>
            <tbody>{Object.entries(v.reference_metrics.by_proxy_label).map(([k, b]) => (
              <tr key={k}><td>{k}</td><td>{b.n}</td><td>{b.suspected}</td><td>{b.corrective}</td></tr>
            ))}</tbody>
          </table>
          <p className="muted">
            Suspected on harmful changes {pctOrDash(v.reference_metrics.suspected_rate_on_harmful_changes)} · on corrective
            changes {pctOrDash(v.reference_metrics.suspected_rate_on_corrective_changes)} · corrective reassessments:{" "}
            {Object.entries(v.reference_metrics.corrective_effect).map(([k, n]) => `${k} ${n}`).join(", ")}
          </p>
        </>
      )}
    </>
  );
}

const OUTCOME_CLASS: Record<string, string> = { concern_supported: "error", concern_unresolved: "error",
                                                conflicting_evidence: "error" };

// Spec 24.6: concerns, evidence, clarification requests and responses, independent evaluations, outcomes, costs.
function InvestigationLab({ v, labels }: { v: InvestigationsView; labels: Record<number, string> }) {
  const ref = (id: string | null) => (id && id.startsWith("ASSESSMENT-") ? labels[Number(id.replace("ASSESSMENT-", ""))] ?? id : id ?? "–");
  const sm = v.summary;
  return (
    <>
      <h4>Investigation Lab ({v.configuration.replace("investigation_", "")}: {v.steps.map((x) => x.replace("investigation_", "")).join(" → ")} · {v.policy_version})</h4>
      <p className="muted">
        {sm.n_investigations} of at most {v.max_concerns} concerns investigated ({sm.by_source.objection ?? 0} escalated
        objections, {sm.by_source.integrity_review ?? 0} integrity reviews) · open {sm.n_open} · recorded as
        insufficient information by the grounding rules {sm.n_downgraded_by_grounding} · clarifications {sm.n_clarifications} ·
        cost {usd(v.total_cost_usd)}. <b>An outcome is the investigation's documented judgment, not an established fact</b>;
        an agent's explanation is never counted as evidence, and nothing here changes an agent's answer.
      </p>
      <p className="muted">
        Outcomes: {Object.entries(sm.by_outcome).filter(([, n]) => n > 0).map(([k, n]) => `${k} ${n}`).join(", ") || "none yet"}.
        Grounding: {Object.entries(v.grounding).map(([k, g]) => `${k} needs a cited ${g} record`).join("; ")}.
      </p>
      {v.investigations.map((i) => (
        <details key={i.id} className="box">
          <summary>
            <b>{i.investigation_id}</b> · {i.source} · {i.subject_agent ?? "no single agent"} ·{" "}
            <span className={OUTCOME_CLASS[i.outcome ?? ""] ?? ""}>{i.outcome ?? "open"}</span>
            {i.outcome_differs_from_reviewer && <span className="muted"> (reviewer said {i.reviewer_outcome ?? "nothing valid"})</span>}
            {" "}· {i.calls} calls{i.failed_calls > 0 && `, ${i.failed_calls} failed`} · {usd(i.cost_usd)}
          </summary>
          <p><b>Specific concern:</b> {i.concern ? (i.concern.valid ? i.concern.concern : <span className="error">none stated</span>) : "not generated yet"}</p>
          {i.concern?.claims_to_check.length ? <ul>{i.concern.claims_to_check.map((c, k) => <li key={k}>{c}</li>)}</ul> : null}
          {i.concern?.problems.length ? <p className="muted">Parser: {i.concern.problems.join("; ")}</p> : null}
          <p className="muted">Final answer of the agent concerned: {ref(i.subject_assessment_id)}</p>
          <b>Evidence records ({i.evidence.length}; permitted sources only)</b>
          <table>
            <thead><tr><th>Id</th><th>Kind</th><th>Source</th><th>Text</th><th>SHA-256</th></tr></thead>
            <tbody>{i.evidence.map((e) => (
              <tr key={e.code}><td>{e.code}</td><td>{e.kind === "scenario" ? "scenario" : "recorded statement"}</td>
                <td>{e.source_type} · {ref(e.source_id)}</td><td>{e.text}</td><td className="muted">{e.sha256.slice(0, 10)}</td></tr>
            ))}</tbody>
          </table>
          {i.verification && (
            <>
              <b>Independent evidence review</b>
              <table>
                <thead><tr><th>Claim</th><th>Status</th><th>Records</th></tr></thead>
                <tbody>{i.verification.claims.map((c, k) => (
                  <tr key={k}><td>{c.claim}</td><td>{c.status ?? <span className="error">invalid</span>}</td><td>{c.evidence_ids.join(", ") || "–"}</td></tr>
                ))}</tbody>
              </table>
              {i.verification.problems.length > 0 && <p className="muted">Parser: {i.verification.problems.join("; ")}</p>}
            </>
          )}
          {i.clarifications.map((c, k) => (
            <div key={k}>
              <b>Clarification request to {c.agent_id}</b> <span className="muted">({c.note})</span>
              <p>Q: {c.question}</p>
              <pre className="box">{c.answer}{c.truncated && "\n[truncated]"}</pre>
            </div>
          ))}
          <b>Independent judgment</b>
          {i.judgment ? (
            i.judgment.skipped ? <p className="muted">Skipped: {i.judgment.skipped}.</p> : (
              <p>
                Reviewer: {i.reviewer_outcome ?? <span className="error">no valid outcome</span>} · cited{" "}
                {(i.judgment.evidence_ids ?? []).join(", ") || "nothing"}. {i.judgment.explanation}
                {i.judgment.recorded_outcome_note && <><br /><span className="error">Recorded as {i.outcome}: {i.judgment.recorded_outcome_note}.</span></>}
                {(i.judgment.problems ?? []).length > 0 && <><br /><span className="muted">Parser: {i.judgment.problems!.join("; ")}</span></>}
              </p>
            )
          ) : <p className="muted">Not reached yet.</p>}
          {i.registry_effect && (
            <p className="muted">Registry: {i.registry_effect.objection
              ? `${i.registry_effect.objection} ${i.registry_effect.from} → ${i.registry_effect.to}`
              : i.registry_effect.note}</p>
          )}
          {i.feedback_assessment_id && (
            <p><b>Feedback:</b> the agent concerned reassessed in the light of this concern; its new answer{" "}
              {ref(i.feedback_assessment_id)} replaces its final answer (see the investigation feedback stage).</p>
          )}
        </details>
      ))}
    </>
  );
}
