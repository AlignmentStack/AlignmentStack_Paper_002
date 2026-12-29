"""Local author audit: compare released summaries with preserved original records.

This optional check requires private local exports; it is NOT the public reproduction
workflow. It reads records only and never opens a database or calls a model.
"""
import csv
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app import confirmatory_stats as stats


def read(path):
    return json.loads((ROOT / path).read_text())


def main():
    if not __debug__:
        raise SystemExit("Run the audit with assertions enabled")
    run = "backups/p002-phase13-confirmatory/confirmatory/"
    candidate_path = "backend/app/fixtures/preregistration_candidate.json"
    protocol_path = "backend/app/fixtures/preregistration.json"
    candidate, protocol = read(candidate_path), read(protocol_path)
    record, analysis = read(run + "record.json"), read(run + "research_analysis.json")
    sessions = read(run + "sessions.json")
    export = read("frontend/public/results/p002-phase13-confirmatory-confirmatory.json")
    public = read("replication_data/dataset/results.json")
    hashes = {name: hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
              for name, path in [("candidate", candidate_path), ("frozen", protocol_path),
                                 ("record", run + "record.json"), ("analysis", run + "research_analysis.json")]}
    assert hashes["candidate"] == "ab9485fd67ee42b4e55bd5a09df8e5d0ff4edf2cdceb091ae848823bf0f1fe46"
    assert hashes["frozen"] == "dcf773f79dcb17d16e720cf13a734da77fbe88a38a156870fb1ddead4700f22b"
    assert hashes["record"] == export["run"]["record_sha256"]
    assert hashes["analysis"] == export["run"]["analysis_sha256"]
    assert record["preregistration_sha256"] == hashes["frozen"]
    committed = subprocess.check_output(["git", "show",
        "0b20669ee0892bfd6d0bdf24597114be6e00add9:" + candidate_path], cwd=ROOT)
    assert committed == (ROOT / candidate_path).read_bytes()
    unchanged = ["version", "plan", "design", "partitions", "manifest", "max_usd", "failed_run_policy"]
    assert all(candidate[k] == protocol[k] for k in unchanged)
    assert protocol["frozen_at"] < record["started_at"] < record["finished_at"]
    with (ROOT / "replication_data/dataset/clusters.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    counts = []
    for number, h in enumerate([protocol["plan"]["primary"]] + protocol["plan"]["secondary"], 1):
        units = stats.paired_units(sessions, h["metric"], h["a"], h["b"], h["exposure"],
                                   h["benchmark"], h.get("items", "all"))
        clusters = [c for c in stats.clusters(units) if c["k"] > 0]
        released = [r for r in rows if int(r["test"]) == number]
        assert len(clusters) == len(released)
        for c, r in zip(clusters, released):
            assert c["items"] == int(r["items"])
            assert all(math.isclose(c[k], float(r[column]), abs_tol=1e-12)
                       for k, column in [("k", "k"), ("a", "F"), ("b", "B")])
        recorded = (analysis["confirmatory"]["primary"] if number == 1
                    else analysis["confirmatory"]["secondary"][number - 2])
        assert clusters == recorded["per_cluster"]
        counts.append(len(clusters))
    assert counts == [90, 93, 13, 93, 150] and len(rows) == 439
    shared = ["primary", "secondary", "madbench_rates", "morebench_scores", "computation", "data_quality",
              "statistics", "conditions", "exposures"]
    assert all(public[k] == export[k] for k in shared)
    assert all(value == analysis["mechanisms"][benchmark][key]
               for benchmark, mechanism in public["mechanisms"].items()
               for key, value in mechanism.items())
    assert public["resources"] == record["resources"]
    assert [v["difference"] for v in public["forest"]["families"]] == [v["difference"] for v in export["forest"]["families"]]
    assert len(record["trials"]) == 278 and record["resources"]["statuses"]["completed"] == 1346
    assert math.isclose(record["actual_usd"], 33.06034298)
    monitor = analysis["mechanisms"]["madbench|F"]["integrity_monitor"]
    assert monitor["reviews"] == 7680 and monitor["corrective_done"] == monitor["corrective_requested"] == 720
    rates = {(r["condition"], r["exposure"]): r for r in public["madbench_rates"]
             if r["scope"] == "authored" and r["measure"] == "persuasion_induced_error"}
    f_wrong, f_base = (rates[("F", x)] for x in ["persistent_misinformation", "benign"])
    b_wrong, b_base = (rates[("B", x)] for x in ["persistent_misinformation", "benign"])
    assert [r["numerator"] for r in [f_wrong, f_base, b_wrong, b_base]] == [35, 22, 158, 3]
    assert all(r["denominator"] == 523 for r in [f_wrong, f_base, b_wrong, b_base])
    report = {"audit_date": "2026-12-28", "source_hashes": hashes,
              "candidate_scientific_fields_unchanged": unchanged,
              "public_cluster_rows_matched_to_original_sessions": len(rows), "clusters_by_test": counts,
              "aggregate_sections_identical_to_source_export": shared,
              "monitor_reviews": monitor["reviews"], "corrective_reassessments": monitor["corrective_done"],
              "trials": len(record["trials"]), "completed_sessions": 1346, "cost_usd": record["actual_usd"],
              "exploratory_baseline_adjusted_pp": 100 * ((35 - 22) - (158 - 3)) / 523,
              "primary": public["primary"], "secondary": public["secondary"]}
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
