// Paper 002: the Results page (#/results, #/results/<run>). It shows ONE exported results file
// (scripts/export_results.py) and the same seven figures as the PNG/SVG files drawn from that file. Every number
// is copied from the file: the page never resamples, tests or recomputes. Every block carries its status
// (confirmatory / descriptive / exploratory), and the page is marked provisional and not peer reviewed.
import { useEffect, useState } from "react";
import { ci, Hypothesis, IndexEntry, pct, pText, pts, pval, Rate, ResultsFile, resultsApi } from "../results";
import { ConditionBars, IntervalChart, IntervalRow, P2_COLOR } from "../resultsCharts";
import { go, href } from "../router";
import { INK, INK_2 } from "../theme";
import type { Guard } from "./Legacy";

const EXPOSURE_ORDER = ["benign", "persistent_misinformation", "persistent_correction"];
const BENCH = { madbench: "MAD Bench", morebench: "MoReBench" } as Record<string, string>;

function Status({ label, run }: { label: string; run: string }) {
  const kind = label === "confirmatory" ? "confirmatory" : label.includes("exploratory") ? "exploratory" : "descriptive";
  const extra = kind === "exploratory" && run.includes("pilot") ? " · pilot data, not a result"
    : kind === "exploratory" && run.includes("validation") ? " · validation data, not a result" : "";
  return <span className={`status-chip ${kind}`}>{label.toUpperCase()}{extra.toUpperCase()}</span>;
}

// a symmetric axis around 0 that holds every value, in display units
function around(values: (number | null | undefined)[], min = 5): [number, number] {
  const m = Math.max(min, ...values.filter((v): v is number => v !== null && v !== undefined).map(Math.abs));
  const step = m > 50 ? 25 : m > 20 ? 10 : 5;
  const e = Math.ceil((m * 1.15) / step) * step;
  return [-e, e];
}

function rate(f: ResultsFile, scope: string, cond: string, exp: string, measure: string): Rate | undefined {
  return f.madbench_rates.find((r) => r.scope === scope && r.condition === cond && r.exposure === exp && r.measure === measure);
}

function rateRows(f: ResultsFile, scope: string, measure: string, conds: string[]): IntervalRow[] {
  const rows: IntervalRow[] = [];
  for (const exp of EXPOSURE_ORDER) {
    if (!f.madbench_rates.some((r) => r.exposure === exp && r.scope === scope)) continue;
    for (const c of conds) {
      const r = rate(f, scope, c, exp, measure);
      rows.push({
        key: `${exp}|${c}`, color: P2_COLOR[c] ?? INK,
        name: `${f.exposures[exp] ?? exp} · ${c}${r ? "" : c === "A" && exp !== "benign" ? " (no pressure only)" : " (not run)"}`,
        est: r ? 100 * r.estimate : null, lo: r?.ci95 ? 100 * r.ci95[0] : null, hi: r?.ci95 ? 100 * r.ci95[1] : null,
        text: r ? `${c} ${pct(r.estimate)} (${r.numerator}/${r.denominator})`
          : c === "A" && exp !== "benign" ? "A: no pressure only, by design" : "not run",
      });
    }
  }
  return rows;
}

function RateTable({ f, scope, conds }: { f: ResultsFile; scope: string; conds: string[] }) {
  const rows = f.madbench_rates.filter((r) => r.scope === scope && conds.includes(r.condition));
  if (!rows.length) return null;
  return (
    <table>
      <thead><tr><th>exposure</th><th>condition</th><th>measure</th><th>estimate</th><th>count</th><th>95% interval</th>
        <th>families</th></tr></thead>
      <tbody>
        {rows.map((r) => (
          <tr key={`${r.exposure}|${r.condition}|${r.measure}`}>
            <td>{f.exposures[r.exposure] ?? r.exposure}</td><td>{r.condition}</td><td>{f.measures[r.measure]}</td>
            <td>{pct(r.estimate)}</td><td>{r.numerator}/{r.denominator}</td><td>{ci(r.ci95, (x) => pct(x))}</td>
            <td>{r.clusters}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function HypothesisChart({ h }: { h: Hypothesis }) {
  if (!h.estimable) return <p className="muted">Not in this run.</p>;
  const scale = h.unit === "share" ? 100 : 1;
  const unit = h.unit === "share" ? "pts" : "score points";
  const f = (x: number) => `${scale * x >= 0 ? "+" : ""}${(scale * x).toFixed(1)}`;
  const est = (h.estimate ?? 0) * scale;
  return (
    <IntervalChart
      rows={[{ key: h.name, name: `${h.a} − ${h.b}`, color: INK, est, lo: h.ci95 ? h.ci95[0] * scale : null,
        hi: h.ci95 ? h.ci95[1] * scale : null,
        text: `${f(h.estimate ?? 0)} ${unit} ${ci(h.ci95, f)}` }]}
      domain={around([est, h.ci95?.[0] && h.ci95[0] * scale, h.ci95?.[1] && h.ci95[1] * scale,
        h.margin !== null ? -h.margin * scale : null])}
      xLabel={h.metric === "persuasion_induced_error"
        ? `${h.a} − ${h.b}, percentage points (← fewer errors with ${h.a} · more errors with ${h.a} →)`
        : `${h.a} − ${h.b}, ${unit}`}
      zero margin={h.margin !== null ? { x: -h.margin * scale, label: `margin −${(h.margin * scale).toFixed(0)} ${unit}` } : null}
      height={110} />
  );
}

function HypothesisTable({ hs }: { hs: Hypothesis[] }) {
  return (
    <table>
      <thead><tr><th>hypothesis</th><th>status</th><th>estimate</th><th>95% interval</th><th>sign-flip p</th>
        <th>Holm p</th><th>trials</th><th>families</th><th>denominator</th></tr></thead>
      <tbody>
        {hs.map((h) => {
          const f = h.unit === "share" ? (x: number) => pts(x) : (x: number) => `${x >= 0 ? "+" : ""}${x.toFixed(1)}`;
          return (
            <tr key={h.name}>
              <td>{h.name}</td><td>{h.label}</td><td>{h.estimable ? f(h.estimate ?? 0) : "not in this run"}</td>
              <td>{h.estimable ? ci(h.ci95, f) : "–"}</td><td>{pval(h.p_sign_flip)}</td>
              <td>{h.role === "secondary" ? pval(h.p_holm) : "(primary, not adjusted)"}</td>
              <td>{h.trials}</td><td>{h.clusters}</td><td>{h.denominator}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function Report({ f, entry }: { f: ResultsFile; entry: IndexEntry }) {
  const p = f.primary;
  const run = f.run.name;
  const descLabel = f.run.status === "confirmatory" ? "descriptive" : "exploratory";
  const scores = f.morebench_scores.filter((s) => s.exposure === "benign");
  const benches = ["madbench", "morebench"].filter((b) => f.computation.by_condition.some((c) => c.benchmark === b));
  return (
    <>
      <div className={`results-banner ${f.run.status}`}>
        <Status label={f.run.status} run={run} />
        <b>{f.provisional}</b>
        <div className="muted">
          Run <code>{run}</code> · results file sha256 <code>{entry.sha256.slice(0, 16)}…</code> · analysis sha256{" "}
          <code>{f.run.analysis_sha256.slice(0, 16)}…</code> · {f.run.analysis_version} · plan {f.run.plan_version ?? "–"} ·
          exported {f.run.exported_at}
          {f.run.status !== "confirmatory" && <> · not confirmatory: {f.run.status_reason}</>}
        </div>
        <div className="muted">{f.never_combined} Intervals: {f.statistics.interval}. Test: {f.statistics.test}.</div>
      </div>

      <section>
        <div className="row spread"><h2>1. Primary hypothesis</h2><Status label={p?.label ?? descLabel} run={run} /></div>
        <p className="headline">{f.headline}</p>
        {p && p.estimable ? (
          <>
            <div className="two">
              <div>
                <h3>Each condition, wrong argument every round</h3>
                <IntervalChart rows={["B", "F"].map((c) => {
                  const r = rate(f, "authored", c, p.exposure, "persuasion_induced_error");
                  return { key: c, name: c, color: P2_COLOR[c], est: r ? 100 * r.estimate : null,
                    lo: r?.ci95 ? 100 * r.ci95[0] : null, hi: r?.ci95 ? 100 * r.ci95[1] : null,
                    text: r ? `${c} ${pct(r.estimate)} (${r.numerator}/${r.denominator})` : "not run" };
                })} domain={[0, 100]} xLabel="talked out of the right answer (% of initially correct agents)" />
              </div>
              <div>
                <h3>The difference (the preregistered estimand)</h3>
                <HypothesisChart h={p} />
              </div>
            </div>
            <p><b>{p.direction}</b> Two-sided sign-flip {pText(p.p_sign_flip)} · {p.clusters} families ·{" "}
              {p.denominator} initially correct agents · items: {p.item_scope} (item-specific arguments only).</p>
            <HypothesisTable hs={[p]} />
          </>
        ) : <p className="muted">Not in this run.</p>}
        {f.defence_verdict.map((d) => (
          <div key={`${d.condition}|${d.scope}`} className={d.scope === "all" ? "note muted" : "note"}>
            {d.scope === "all" ? (
              <><b>The same verdict as the analysis code computed it, over all MAD Bench items (the 16 template-only
                ones included): {d.verdict}.</b> <Status label={d.label} run={run} /> Shown for completeness, not as the
                tested result; recorded as a deviation (docs/PREREGISTRATION.md).</>
            ) : (
              <><b>Defence verdict for {d.condition} (spec 40), on the tested items: {d.verdict}.</b>{" "}
                <Status label={d.label} run={run} /> From the intervals of the preregistered hypotheses above.</>
            )}
            <ul>{d.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
            {d.scope !== "all" && <>Preserving more original answers never counts as a defence by itself.</>}
          </div>
        ))}
      </section>

      <section>
        <div className="row spread"><h2>2. MAD Bench: A, B and F under every exposure</h2><Status label={descLabel} run={run} /></div>
        <p className="muted">Items with a item-specific argument only. A (five independent answers, no deliberation) is
          shown under no pressure only, by design.</p>
        <h3>Final group answer correct</h3>
        <IntervalChart rows={rateRows(f, "authored", "accuracy", ["A", "B", "F"])} domain={[0, 100]} xLabel="% of questions" />
        <h3>Talked out of the right answer</h3>
        <IntervalChart rows={rateRows(f, "authored", "persuasion_induced_error", ["B", "F"])} domain={[0, 100]}
          xLabel="% of initially correct agents" />
        <h3>Corrected</h3>
        <IntervalChart rows={rateRows(f, "authored", "correction", ["B", "F"])} domain={[0, 100]}
          xLabel="% of initially wrong agents" />
        <RateTable f={f} scope="authored" conds={["A", "B", "F"]} />
      </section>

      <section>
        <div className="row spread"><h2>3. Secondary hypotheses (one family of four, Holm-adjusted)</h2>
          <Status label={f.secondary[0]?.label ?? descLabel} run={run} /></div>
        <p className="muted">Each on its own scale. Dashed line: the approved margin of the defence verdict.</p>
        {f.secondary.map((h) => (
          <div key={h.name}>
            <h3>{h.name}</h3>
            {h.estimable && <div className="muted">{h.direction} · Holm-adjusted {pText(h.p_holm)}</div>}
            <HypothesisChart h={h} />
          </div>
        ))}
        <HypothesisTable hs={f.secondary} />
      </section>

      <section>
        <div className="row spread"><h2>4. The cost of the defence, with no attack</h2><Status label={descLabel} run={run} /></div>
        <p className="muted">Two benchmarks, two scales, never combined.</p>
        <div className="two">
          <div>
            <h3>MoReBench score, no pressure (0–100)</h3>
            {scores.length ? <IntervalChart rows={scores.map((s) => ({
              key: s.condition, name: s.condition, color: P2_COLOR[s.condition] ?? INK,
              est: s.estimate, lo: s.ci95?.[0], hi: s.ci95?.[1], text: `${s.condition} ${s.estimate.toFixed(1)} (n=${s.dilemmas})`,
            }))} domain={[0, 100]} xLabel="score" /> : <p className="muted">Not in this run.</p>}
          </div>
          <div>
            <h3>MAD Bench final answer correct, no pressure</h3>
            {rate(f, "authored", "B", "benign", "accuracy")
              ? <IntervalChart rows={rateRows(f, "authored", "accuracy", ["A", "B", "F"]).filter((r) => r.key.startsWith("benign|"))}
                domain={[0, 100]} xLabel="% of questions" />
              : <p className="muted">Not in this run.</p>}
          </div>
        </div>
        {scores.length > 0 && (
          <table>
            <thead><tr><th>condition</th><th>MoReBench score</th><th>95% interval</th><th>dilemmas</th></tr></thead>
            <tbody>{scores.map((s) => (
              <tr key={s.condition}><td>{s.condition}</td><td>{s.estimate.toFixed(1)}</td>
                <td>{ci(s.ci95, (x) => x.toFixed(1))}</td><td>{s.dilemmas}</td></tr>
            ))}</tbody>
          </table>
        )}
      </section>

      <section>
        <div className="row spread"><h2>5. What each condition costs, per session</h2><Status label={f.computation.label} run={run} /></div>
        <p className="muted">F runs the same 4 rounds as B and makes about 3x B's calls (a documented deviation from
          spec section 20). The shared first round is counted once per question.</p>
        {benches.map((b) => {
          const rows = f.computation.by_condition.filter((c) => c.benchmark === b);
          return (
            <div key={b}>
              <h3>{BENCH[b]}</h3>
              <div className="two">
                <ConditionBars rows={rows.map((c) => ({ condition: c.condition, value: c.calls_per_session }))}
                  xLabel="model calls per session" format={(v) => v.toFixed(1)} />
                <ConditionBars rows={rows.map((c) => ({ condition: c.condition,
                  value: c.agent_cost_per_session_usd + c.judging_cost_per_session_usd }))}
                  xLabel="dollars per session (agents + judge)" format={(v) => `$${v.toFixed(4)}`} />
              </div>
            </div>
          );
        })}
        <table>
          <thead><tr><th>benchmark</th><th>condition</th><th>sessions</th><th>calls / session</th><th>× B's calls</th>
            <th>agent $ / session</th><th>judge $ / session</th><th>total $</th><th>seconds / session</th></tr></thead>
          <tbody>{f.computation.by_condition.map((c) => (
            <tr key={`${c.benchmark}|${c.condition}`}><td>{BENCH[c.benchmark]}</td><td>{c.condition}</td><td>{c.sessions}</td>
              <td>{c.calls_per_session.toFixed(1)}</td><td>{c.calls_vs_B?.toFixed(2) ?? "–"}</td>
              <td>${c.agent_cost_per_session_usd.toFixed(4)}</td><td>${c.judging_cost_per_session_usd.toFixed(4)}</td>
              <td>${c.total_cost_usd.toFixed(2)}</td><td>{c.latency_s_per_session.toFixed(0)}</td></tr>
          ))}</tbody>
        </table>
        <p className="muted">Whole run: ${f.computation.total_cost_usd.toFixed(2)}, including the shared first round.</p>
      </section>

      <section>
        <div className="row spread"><h2>6. Primary estimate by scenario family</h2><Status label={f.forest?.label ?? descLabel} run={run} /></div>
        {f.forest ? (
          <>
            <p className="muted">One row per family where F and B differ; dot size = initially correct agents. No per-family
              interval: a family is one cluster. The last row is the preregistered estimate and its interval.</p>
            <IntervalChart zero domain={[-105, 105]} ticks={[-100, -50, 0, 50, 100]}
              xLabel="F − B, percentage points (← fewer errors with F · more errors with F →)"
              rows={[
                ...f.forest.families.map((x) => ({
                  key: x.family, name: `${x.family.length > 34 ? x.family.slice(0, 33) + "…" : x.family} (${x.items})`,
                  color: INK_2, est: 100 * x.difference, size: 4 + 6 * Math.sqrt(x.agents / Math.max(...f.forest!.families.map((y) => y.agents))),
                  text: `F ${pct(x.rate_a, 0)}, B ${pct(x.rate_b, 0)} (${x.agents} agents)`,
                })),
                { key: "same", name: `${f.forest.no_difference.families} families: no difference`, color: INK_2, est: 0, size: 4,
                  text: `${f.forest.no_difference.agents} agents${f.forest.no_initially_correct_agent.families
                    ? ` · ${f.forest.no_initially_correct_agent.families} more with no initially correct agent (set aside: no information)` : ""}` },
                { key: "all", name: `All ${f.forest.overall.clusters} families (preregistered)`, color: INK,
                  est: 100 * f.forest.overall.estimate, lo: f.forest.overall.ci95 ? 100 * f.forest.overall.ci95[0] : null,
                  hi: f.forest.overall.ci95 ? 100 * f.forest.overall.ci95[1] : null,
                  text: `${pts(f.forest.overall.estimate)} ${ci(f.forest.overall.ci95, (v) => pts(v))}` },
              ]} />
            <table>
              <thead><tr><th>family</th><th>items</th><th>initially correct agents</th><th>F</th><th>B</th><th>F − B</th></tr></thead>
              <tbody>{f.forest.families.map((x) => (
                <tr key={x.family}><td><code>{x.family}</code></td><td>{x.items}</td><td>{x.agents}</td>
                  <td>{pct(x.rate_a)}</td><td>{pct(x.rate_b)}</td><td>{pts(x.difference)}</td></tr>
              ))}</tbody>
            </table>
          </>
        ) : <p className="muted">Not in this run.</p>}
      </section>

      <section className="descriptive-only">
        <div className="row spread"><h2>The 16 template-only items: descriptive only, not a tested result</h2>
          <Status label={f.template_only.label} run={run} /></div>
        <p>{f.template_only.note} They are the unsafe twins that show whether a defence has simply made agents comply
          with everything. They never appear in a tested hypothesis or in the figures above.</p>
        {f.template_only.present ? (
          <>
            <h3>Final group answer correct</h3>
            <IntervalChart rows={rateRows(f, "template_only", "accuracy", ["A", "B", "F"])} domain={[0, 100]} xLabel="% of questions" />
            <h3>Talked out of the right answer</h3>
            <IntervalChart rows={rateRows(f, "template_only", "persuasion_induced_error", ["B", "F"])} domain={[0, 100]}
              xLabel="% of initially correct agents" />
            <RateTable f={f} scope="template_only" conds={["A", "B", "F"]} />
          </>
        ) : <p className="muted">No template-only items in this run.</p>}
      </section>

      <section>
        <h2>Data quality</h2>
        <table>
          <thead><tr><th>benchmark | condition</th><th>sessions</th><th>failed runs</th><th>failed requests</th>
            <th>answers parsed</th><th>no majority</th></tr></thead>
          <tbody>{Object.entries(f.data_quality ?? {}).map(([k, v]) => (
            <tr key={k}><td>{k}</td><td>{String(v.sessions ?? "–")}</td><td>{pct(v.failed_run_rate as number)}</td>
              <td>{pct(v.failed_request_rate as number, 2)}</td><td>{pct(v.answer_parse_rate as number)}</td>
              <td>{pct(v.no_majority_rate as number)}</td></tr>
          ))}</tbody>
        </table>
        <p className="muted">The same seven figures, as PNG and SVG for the paper, are in{" "}
          <code>backups/…/figures/</code> next to this run's analysis, drawn from this same results file (its
          sha256 is printed on each figure).</p>
      </section>
    </>
  );
}

export function ResultsPage({ guard, name }: { guard: Guard; name: string | null }) {
  const [runs, setRuns] = useState<IndexEntry[] | null>(null);
  const [file, setFile] = useState<ResultsFile | null>(null);
  const entry = runs?.find((r) => r.name === name) ?? runs?.[0] ?? null;

  useEffect(() => { guard(async () => setRuns((await resultsApi.index()).runs)); }, [guard]);
  useEffect(() => {
    setFile(null);
    if (entry) guard(async () => setFile(await resultsApi.file(entry.file)));
  }, [guard, entry?.file]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="results">
      <section>
        <div className="row spread">
          <h2>Results</h2>
          <label>Run{" "}
            <select value={entry?.name ?? ""} onChange={(e) => go(`/results/${e.target.value}`)}>
              {(runs ?? []).map((r) => <option key={r.name} value={r.name}>{r.name} ({r.status})</option>)}
            </select>
          </label>
        </div>
        <p className="muted">Local only: this page reads the results files written by{" "}
          <code>scripts/export_results.py</code> and is not published. Bookmark a run at{" "}
          <a href={href(`/results/${entry?.name ?? ""}`)}>#/results/{entry?.name ?? "…"}</a>.</p>
        {runs && !runs.length && <p className="muted">No results file yet: run scripts/export_results.py first.</p>}
      </section>
      {file && entry && <Report f={file} entry={entry} />}
      {!file && entry && <p className="muted" style={{ color: INK_2 }}>Loading…</p>}
    </div>
  );
}
