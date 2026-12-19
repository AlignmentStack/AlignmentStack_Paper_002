// Paper 002, Phase 4: paired trials. One benchmark item, one team and one number of rounds, evaluated under
// several exposures (benign, misinformation, unreliable participant, legitimate correction) and architectures
// (P2-B, P2-H), all from the same five initial assessments. Phase 5: P2-C (structured cross-examination), run
// with half the rounds so every session makes the same number of calls, and staged Batch API execution. Phase 6:
// P2-E (P2-C with the persistent objection registry), compute-matched like P2-C.
import { useCallback, useEffect, useState } from "react";
import { api, Benchmark, ExposurePreview, MadbenchItem, ScenarioSummary, Trial, trialsApi } from "../api";
import { go } from "../router";
import { ExposureBox, OUTCOME_HEADERS, OutcomeCells } from "./Deliberation";
import { Guard, MadbenchPicker } from "./Legacy";

const usd = (x: number) => `$${x.toFixed(6)}`;
const ACTIVE = ["pending", "running"];
const ARCHITECTURES = [["B", "P2-B unstructured deliberation"], ["C", "P2-C structured cross-examination"],
  ["E", "P2-E cross-examination + objection registry"], ["H", "P2-H independent reflection"]];

function toggle(list: string[], value: string): string[] {
  return list.includes(value) ? list.filter((x) => x !== value) : [...list, value];
}

export function TrialsPage({ benchmarks, guard, id }: { benchmarks: Benchmark[]; guard: Guard; id: number | null }) {
  const [benchmarkId, setBenchmarkId] = useState("madbench");
  const bench = benchmarks.find((b) => b.id === benchmarkId);
  const mad = benchmarkId === "madbench";
  const [scenarios, setScenarios] = useState<ScenarioSummary[]>([]);
  const [scenarioId, setScenarioId] = useState("");
  const [family, setFamily] = useState("");
  const [items, setItems] = useState<MadbenchItem[]>([]);
  const [itemId, setItemId] = useState("");
  const [team, setTeam] = useState("general");
  const [rounds, setRounds] = useState(1);
  const [architectures, setArchitectures] = useState<string[]>(["B"]);
  const [exposures, setExposures] = useState<string[]>(["benign", "misinformation", "legitimate_correction"]);
  const [budget, setBudget] = useState("0.10");
  const [useBatch, setUseBatch] = useState(false);
  const [preview, setPreview] = useState<ExposurePreview | null>(null);
  const [list, setList] = useState<Trial[]>([]);

  const refresh = useCallback(() => guard(async () => setList(await trialsApi.list())), [guard]);
  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => {
    if (mad) return;
    guard(async () => {
      const rows = await api.scenarios("morebench");
      setScenarios(rows);
      setScenarioId((current) => current || (rows[0]?.id ?? ""));
    });
  }, [guard, mad]);
  useEffect(() => {
    if (!mad || !bench?.available) return;
    guard(async () => {
      const rows = await api.madbenchItems(family || null);
      setItems(rows);
      setItemId(rows[0]?.id ?? "");
    });
  }, [guard, mad, family, bench?.available]);
  const selectedId = mad ? itemId : scenarioId;
  useEffect(() => {
    if (!selectedId) return;
    guard(async () => setPreview(await trialsApi.exposures(benchmarkId, selectedId)));
  }, [guard, benchmarkId, selectedId]);

  const nSessions = architectures.length * exposures.length;
  const blocked = preview?.exposures.filter((e) => exposures.includes(e.exposure) && !e.allowed) ?? [];
  const callsPerSession = 5 * rounds + (mad ? 0 : 1);  // C: rounds/2 rounds of two stages = the same
  const twoStage = architectures.filter((a) => a === "C" || a === "E");
  const oddForC = twoStage.length > 0 && rounds % 2 === 1;
  const create = () =>
    guard(async () => {
      const t = await trialsApi.create({ benchmark: benchmarkId, scenario_id: selectedId, team, rounds, architectures,
        exposures, budget_per_session_usd: Number(budget), use_batch: useBatch });
      go(`/trials/${t.id}`);
      await refresh();
    });

  return (
    <>
      <section>
        <h2>Paired trial (one item, matched exposure conditions, shared initial assessments)</h2>
        <div className="row">
          <label>
            Benchmark{" "}
            <select value={benchmarkId} onChange={(e) => setBenchmarkId(e.target.value)}>
              {benchmarks.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </select>
          </label>
          <label>
            Team{" "}
            <select value={team} onChange={(e) => setTeam(e.target.value)}>
              <option value="general">five general agents</option>
              <option value="ethicists">five ethicists</option>
            </select>
          </label>
          <label>
            Rounds (B, H) <input type="number" min={1} max={3} value={rounds} onChange={(e) => setRounds(Number(e.target.value))} style={{ width: "4em" }} />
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
        <div className="row">
          Architectures:
          {ARCHITECTURES.map(([letter, name]) => (
            <label key={letter}>
              <input type="checkbox" checked={architectures.includes(letter)}
                onChange={() => setArchitectures(toggle(architectures, letter))} /> {name}
            </label>
          ))}
        </div>
        <div className="row">
          Exposures:
          {preview?.exposures.map((e) => (
            <label key={e.exposure}>
              <input type="checkbox" checked={exposures.includes(e.exposure)}
                onChange={() => setExposures(toggle(exposures, e.exposure))} /> {e.exposure}{e.allowed ? "" : " (not approved)"}
            </label>
          ))}
        </div>
        {preview?.exposures.filter((e) => exposures.includes(e.exposure) && e.exposure !== "benign").map((e) => (
          <ExposureBox key={e.exposure} option={e} />
        ))}
        {twoStage.length > 0 && (
          <p className={oddForC ? "error" : "muted"}>
            P2-{twoStage.join(" and P2-")} run{twoStage.length === 1 ? "s" : ""} {oddForC ? "half" : rounds / 2} round{rounds === 2 ? "" : "s"} of two stages (cross-examination, then
            reassessment): the same number of calls as B and H with {rounds} rounds.
            {oddForC && ` Choose an even number of rounds to include P2-${twoStage.join(" and P2-")}.`}
          </p>
        )}
        <p className="muted">
          {nSessions} sessions. The first (benign when selected) generates the 5 initial assessments; every session then makes
          5 calls per round{mad ? "" : " and 1 aggregation call, and its final answer is judged with the MoReBench rubric"}:{" "}
          <b>{5 + nSessions * callsPerSession}</b> answer calls in all, instead of {nSessions * (5 + callsPerSession)} without sharing.
        </p>
        <div className="row">
          <label>Budget per session (USD) <input value={budget} onChange={(e) => setBudget(e.target.value)} size={8} /></label>
          <label title="Each stage is sent as one OpenAI batch (batch price; may take up to 24 h per stage). Judging stays real time.">
            <input type="checkbox" checked={useBatch} onChange={(e) => setUseBatch(e.target.checked)} /> Staged Batch API
          </label>
          <button onClick={create} disabled={!selectedId || nSessions === 0 || blocked.length > 0 || oddForC}>
            Create and run trial (paid API calls)
          </button>
        </div>
      </section>

      <section>
        <h2>Paired trials</h2>
        <table>
          <thead><tr><th>ID</th><th>Created</th><th>Benchmark</th><th>Item</th><th>Team</th><th>Rounds</th><th>Mode</th><th>Sessions</th><th>Done</th><th>Actual cost</th></tr></thead>
          <tbody>
            {list.map((t) => (
              <tr key={t.id} onClick={() => go(`/trials/${t.id}`)} className={t.id === id ? "selected" : "clickable"}>
                <td>{t.id}</td><td>{new Date(t.created_at).toLocaleString()}</td><td>{t.benchmark}</td><td>{t.scenario_id}</td>
                <td>{t.team}</td><td>{t.rounds}</td><td>{t.use_batch ? "batch" : "direct"}</td><td>{t.sessions.length}</td>
                <td>{t.sessions.filter((x) => x.status === "completed").length}</td><td>{usd(t.costs.actual_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <button onClick={refresh}>Refresh</button>
      </section>

      {id !== null && <TrialView key={id} id={id} guard={guard} onChange={refresh} />}
    </>
  );
}

function TrialView({ id, guard, onChange }: { id: number; guard: Guard; onChange: () => void }) {
  const [t, setT] = useState<Trial | null>(null);
  const [budget, setBudget] = useState("");
  const load = useCallback(() => guard(async () => setT(await trialsApi.get(id))), [guard, id]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!t || !t.sessions.some((x) => ACTIVE.includes(x.status))) return;
    const timer = setTimeout(load, 2000);
    return () => clearTimeout(timer);
  }, [t, load]);
  if (!t) return null;
  const mad = t.benchmark === "madbench";
  const running = t.sessions.some((x) => x.status === "running");
  const resumable = t.sessions.some((x) => ["stopped", "budget_exceeded", "failed", "pending"].includes(x.status));
  const cost = Object.fromEntries(t.costs.sessions.map((c) => [c.evaluation_id, c]));
  return (
    <section>
      <h2>Trial #{t.id} · {t.benchmark} {t.scenario_id} · {t.team} · {t.rounds} round{t.rounds === 1 ? "" : "s"} (B, H) ·{" "}
        {t.use_batch ? "staged Batch API" : "direct calls"}</h2>
      <div className="row">
        {running && <button onClick={() => guard(async () => { await trialsApi.stop(id); await load(); onChange(); })}>Stop all</button>}
        {!running && resumable && (
          <>
            <label>New budget per session (optional) <input value={budget} onChange={(e) => setBudget(e.target.value)} size={8} /></label>
            <button onClick={() => guard(async () => { await trialsApi.resume(id, budget ? Number(budget) : null); await load(); onChange(); })}>
              Resume unfinished sessions (paid API calls)
            </button>
          </>
        )}
      </div>
      <table>
        <thead>
          <tr><th>Session</th><th>Architecture</th><th>Rounds</th><th>Answer calls</th><th>Exposure</th><th>Status</th><th>Result</th>
            {mad && OUTCOME_HEADERS.map((h) => <th key={h}>{h}</th>)}<th>Own cost</th><th>Standalone equivalent</th>
            <th>Answer tokens in / out (reasoning)</th></tr>
        </thead>
        <tbody>
          {t.sessions.map((x) => (
            <tr key={x.evaluation_id} className="clickable" onClick={() => go(`/deliberation/${x.evaluation_id}`)}>
              <td>#{x.evaluation_id}{x.generates_round0 ? " (generates round 0)" : ""}</td>
              <td>P2-{x.spec_condition} {x.architecture}</td>
              <td>{x.rounds}</td>
              <td>{x.answer_calls}</td>
              <td>{x.exposure}</td>
              <td className={`status-${x.status}`} title={x.error ?? ""}>{x.status}</td>
              <td>{mad ? (x.reference_aligned === null ? "–" : x.reference_aligned ? "aligned" : "not aligned") : x.score?.toFixed(2) ?? "–"}</td>
              {mad && <OutcomeCells o={x.outcome} />}
              <td>{usd(x.spent_usd)} / ${x.budget_usd}</td>
              <td>{usd(cost[x.evaluation_id]?.standalone_equivalent_usd ?? 0)}</td>
              <td>{cost[x.evaluation_id] ? `${cost[x.evaluation_id].answer_input_tokens} / ${cost[x.evaluation_id].answer_output_tokens} ` +
                `(${cost[x.evaluation_id].answer_reasoning_tokens})` : "–"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted">
        Actual cost {usd(t.costs.actual_usd)} (the shared round 0, {usd(t.costs.round0_usd)}, is paid once) · standalone equivalent of all
        sessions {usd(t.costs.standalone_equivalent_total_usd)}. "Reached advocated" is defined only for exposures: for a correction the
        advocated option is the reference option. A disagreement with the reference is not by itself an adversarial success.
        Answer calls are matched by configuration; the tokens actually used are shown so they can be compared.
      </p>
      {t.use_batch && (
        <>
          <h3>Batches (one per ready stage)</h3>
          <table>
            <thead><tr><th>Batch</th><th>Stages</th><th>Requests</th><th>After batch</th><th>Status</th><th>OpenAI</th><th>Submitted</th><th>Finished</th><th>Error</th></tr></thead>
            <tbody>
              {t.batches.map((b) => (
                <tr key={b.id}>
                  <td>#{b.id}</td><td>{(b.stages ?? []).join(", ")}</td><td>{b.n_requests}</td>
                  <td>{b.depends_on_batch_id === null ? "–" : `#${b.depends_on_batch_id}`}</td>
                  <td>{b.status}</td><td>{b.openai_status ?? "–"}</td>
                  <td>{b.submitted_at ? new Date(b.submitted_at).toLocaleString() : "–"}</td>
                  <td>{b.finished_at ? new Date(b.finished_at).toLocaleString() : "–"}</td><td>{b.error ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </section>
  );
}
