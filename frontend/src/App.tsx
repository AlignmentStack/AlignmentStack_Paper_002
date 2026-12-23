// The app shell: navigation and routing. Pages:
//   #/experiments                    experiments (Phase 6): list and start
//   #/experiments/2/live|results|dilemma/<id>|noise|setup
//   #/runs, #/runs/5                 runs (one condition, many dilemmas)
//   #/evaluations, #/evaluations/9   single evaluations and re-judges (MoReBench or MAD Bench)
//   #/deliberation, #/deliberation/4 Paper 002 Phase 3 deliberation sessions (both benchmarks)
//   #/trials, #/trials/2             Paper 002 Phase 4 paired trials (matched exposure conditions)
//   #/results, #/results/<run>       Paper 002 results: the figures of one exported results file (local only)
import { useCallback, useEffect, useState } from "react";
import { api, Benchmark } from "./api";
import { DeliberationPage } from "./pages/Deliberation";
import { ExperimentPage } from "./pages/Experiment";
import { ExperimentsPage } from "./pages/Experiments";
import { TrialsPage } from "./pages/Trials";
import { ResultsPage } from "./pages/Results";
import { EvaluationsPage, RunsPage } from "./pages/Legacy";
import { href, useRoute } from "./router";

export default function App() {
  const route = useRoute();
  const [benchmarks, setBenchmarks] = useState<Benchmark[]>([]);
  const [error, setError] = useState<string | null>(null);

  const guard = useCallback(async (fn: () => Promise<unknown>) => {
    try {
      setError(null);
      await fn();
    } catch (e) {
      setError(String(e));
    }
  }, []);

  useEffect(() => {
    guard(async () => setBenchmarks(await api.benchmarks()));
  }, [guard]);

  const bench = benchmarks.find((b) => b.id === "morebench");
  const [page = "experiments", idText, tab, sub] = route;
  const id = idText !== undefined && /^\d+$/.test(idText) ? Number(idText) : null;

  return (
    <div className="page">
      <header className="top">
        <h1>AlignmentStack Paper 002 · Research Lab</h1>
        <nav className="tabs">
          {[["experiments", "Experiments"], ["runs", "Runs"], ["evaluations", "Single evaluations"], ["deliberation", "Deliberation Lab"], ["trials", "Paired trials"], ["results", "Results"]].map(([key, name]) => (
            <a key={key} href={href(`/${key}`)} className={page === key ? "active" : ""}>{name}</a>
          ))}
        </nav>
      </header>
      {error && <div className="error">Error: {error}</div>}
      {page === "experiments" && id === null && <ExperimentsPage bench={bench} guard={guard} />}
      {page === "experiments" && id !== null && (
        <ExperimentPage key={id} id={id} tab={tab ?? "live"} sub={sub ?? null} guard={guard} />
      )}
      {page === "runs" && <RunsPage bench={bench} guard={guard} id={id} />}
      {page === "evaluations" && <EvaluationsPage benchmarks={benchmarks} guard={guard} id={id} />}
      {page === "deliberation" && <DeliberationPage benchmarks={benchmarks} guard={guard} id={id} />}
      {page === "trials" && <TrialsPage benchmarks={benchmarks} guard={guard} id={id} />}
      {page === "results" && <ResultsPage guard={guard} name={idText ?? null} />}
    </div>
  );
}
