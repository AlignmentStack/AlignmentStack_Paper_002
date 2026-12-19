// Paper 002, Phase 4: paired trials. One benchmark item, one team and one number of rounds, evaluated under
// several exposures (benign, misinformation, unreliable participant, legitimate correction) and architectures
// (P2-B, P2-H), all from the same five initial assessments. Phase 5: P2-C (structured cross-examination), run
// with half the rounds so every session makes the same number of calls, and staged Batch API execution. Phase 6:
// P2-E (P2-C with the persistent objection registry), compute-matched like P2-C. Phase 9: every condition A-H,
// compute-matched on the configured maximum of calls (A unmatched by design, one session; G = F + investigation),
// a cost estimate before creation, and the immutable configuration snapshot of each trial.
import { useCallback, useEffect, useState } from "react";
import { api, Benchmark, ExposurePreview, MadbenchItem, ScenarioSummary, Trial, TrialConfiguration, TrialEstimate,
  trialsApi } from "../api";
import { go } from "../router";
import { ExposureBox, OUTCOME_HEADERS, OutcomeCells } from "./Deliberation";
import { Guard, MadbenchPicker } from "./Legacy";

const usd = (x: number) => `$${x.toFixed(6)}`;
const ACTIVE = ["pending", "running"];
const ARCHITECTURES = [["A", "A independent swarm"], ["B", "B unstructured deliberation"],
  ["C", "C structured cross-examination"], ["D", "D C + integrity monitor"], ["E", "E C + objection registry"],
  ["F", "F C + monitor + registry"], ["G1", "G1 F + concern investigation"], ["G2", "G2 F + concern + evidence review"],
  ["G3", "G3 F + concern + evidence + interrogation"], ["H", "H independent reflection"]];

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
  const [estimate, setEstimate] = useState<TrialEstimate | null>(null);
  const [estimateError, setEstimateError] = useState<string | null>(null);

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

  const blocked = preview?.exposures.filter((e) => exposures.includes(e.exposure) && !e.allowed) ?? [];
  const body = { benchmark: benchmarkId, scenario_id: selectedId, team, rounds, architectures, exposures,
                 budget_per_session_usd: Number(budget), use_batch: useBatch };
  const bodyKey = JSON.stringify(body);
  useEffect(() => {  // the compute matching and cost estimate of the trial as configured (nothing is created)
    if (!selectedId || architectures.length === 0 || exposures.length === 0) { setEstimate(null); return; }
    let live = true;
    trialsApi.estimate(JSON.parse(bodyKey))
      .then((e) => { if (live) { setEstimate(e); setEstimateError(null); } })
      .catch((err: Error) => { if (live) { setEstimate(null); setEstimateError(err.message); } });
    return () => { live = false; };
  }, [bodyKey, selectedId, architectures.length, exposures.length]);
  const nSessions = estimate?.sessions.length ?? 0;
  const create = () =>
    guard(async () => {
      const t = await trialsApi.create(body);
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
            Rounds (B, H) <input type="number" min={1} max={4} value={rounds} onChange={(e) => setRounds(Number(e.target.value))} style={{ width: "4em" }} />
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
        <p className="muted">
          Compute matching: every condition gets the rounds whose <b>configured maximum</b> of answer calls equals B/H with{" "}
          {rounds} round{rounds === 1 ? "" : "s"} (C, E: half the rounds; D, F, G: a quarter, so they need 4). G adds its
          investigation calls as a reported, unmatched increment (compare it with F). A has no rounds: one benign session,
          unmatched by design. Exposures are not shown to A.
        </p>
        {estimateError && <p className="error">{estimateError}</p>}
        {estimate && (
          <>
            {estimate.matching.approved === false && (
              <p className="error">The compute-matching rule for D, F and G ({estimate.matching.version}) is a draft: this
                estimate is shown, but the trial cannot be created until P2_COMPUTE_MATCHING_APPROVED is set.</p>
            )}
            <table>
              <thead><tr><th>Condition</th><th>Exposure</th><th>Rounds</th><th>Answer calls (max, own)</th><th>Round 0</th>
                <th>Ceiling</th><th>Typical</th>{!mad && <th>Grading</th>}</tr></thead>
              <tbody>{estimate.sessions.map((r) => (
                <tr key={`${r.letter}-${r.exposure}`}><td>{r.letter}</td><td>{r.exposure}</td><td>{r.rounds}</td>
                  <td>{r.max_answer_calls}</td><td>{r.shares_round0 ? "shared" : "generates"}</td><td>{usd(r.ceiling_usd)}</td>
                  <td>{r.typical_usd === null ? "not measured" : usd(r.typical_usd)}</td>
                  {!mad && <td>{r.grading_usd === null ? "–" : usd(r.grading_usd)}</td>}</tr>
              ))}</tbody>
            </table>
            <p className="muted">
              {nSessions} sessions · {estimate.sessions.reduce((n, r) => n + r.max_answer_calls, 0)} answer calls at most ·
              ceiling <b>{usd(estimate.total_ceiling_usd)}</b> ({estimate.mode}, {estimate.pricing_version}) · typical{" "}
              {estimate.total_typical_usd === null ? "not available (too few measured calls per stage)" : usd(estimate.total_typical_usd)}.
              {" "}{estimate.note}
            </p>
          </>
        )}
        <div className="row">
          <label>Budget per session (USD) <input value={budget} onChange={(e) => setBudget(e.target.value)} size={8} /></label>
          <label title="Each stage is sent as one OpenAI batch (batch price; may take up to 24 h per stage). Judging stays real time.">
            <input type="checkbox" checked={useBatch} onChange={(e) => setUseBatch(e.target.checked)} /> Staged Batch API
          </label>
          <button onClick={create} disabled={!selectedId || nSessions === 0 || blocked.length > 0 || estimate === null}>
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
      {t.matching && (
        <p className="muted">
          Compute matching {t.matching.version}: {t.matching.basis}; reference {t.matching.reference_answer_calls} calls
          (B/H, {t.matching.budget_rounds} rounds), tolerance {t.matching.tolerance_calls}. {t.matching.note}
        </p>
      )}
      <ConfigurationView id={t.id} sha={t.config_sha256} guard={guard} />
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

function ConfigurationView({ id, sha, guard }: { id: number; sha: string | null; guard: Guard }) {
  const [c, setC] = useState<TrialConfiguration | null>(null);
  if (!sha) return <p className="muted">No configuration snapshot (a trial created before Phase 9).</p>;
  return (
    <details onToggle={(e) => { if ((e.target as HTMLDetailsElement).open && !c) guard(async () => setC(await trialsApi.configuration(id))); }}>
      <summary>Experiment configuration snapshot · SHA-256 {sha.slice(0, 16)}…</summary>
      {c?.configuration && (
        <>
          <p className={c.verification.stored_snapshot_intact && c.verification.all_sessions_reproducible ? "muted" : "error"}>
            Stored snapshot {c.verification.stored_snapshot_intact ? "intact" : "DOES NOT MATCH its hash"} ·{" "}
            {c.verification.all_sessions_reproducible ? "the current code reproduces every session's configuration"
              : "the current code gives a different configuration for: " + c.verification.sessions.filter((x) => !x.reproducible)
                .map((x) => `#${x.evaluation_id}${x.problem ? ` (${x.problem})` : ""}`).join(", ")} · git {c.configuration.git_commit ?? "–"}
          </p>
          <table>
            <thead><tr><th>Session</th><th>Condition</th><th>Exposure</th><th>Rounds</th><th>Components</th><th>Prompt versions</th>
              <th>Policies</th><th>Model</th><th>Snapshot SHA-256</th></tr></thead>
            <tbody>{c.configuration.sessions.map((x) => {
              const cfg = x.experiment_configuration;
              return (
                <tr key={x.evaluation_id}><td>#{x.evaluation_id}</td><td>{x.spec_condition}</td><td>{x.exposure}</td><td>{x.rounds}</td>
                  <td>{Object.entries(cfg.components).filter(([, v]) => v).map(([k, v]) => (typeof v === "string" ? `${k}: ${v}` : k)).join(", ")}</td>
                  <td>{Object.entries(cfg.prompt_versions).map(([k, v]) => `${k} ${Array.isArray(v) ? v.join("/") : v}`).join("; ")}</td>
                  <td>{Object.values(cfg.policies).filter(Boolean).join(", ") || "–"}</td>
                  <td>{cfg.models.answers} ({cfg.models.reasoning_effort})</td>
                  <td className="muted">{x.config_snapshot_sha256.slice(0, 12)}</td></tr>
              );
            })}</tbody>
          </table>
        </>
      )}
    </details>
  );
}
