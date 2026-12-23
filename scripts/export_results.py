"""Paper 002: export ONE results file from a finished analysis, then draw the figures from that file
(docs/RESULTS_FIGURES.md). Read-only for the database and the run record: no model call.

Usage (from the repository root), after scripts/analyze_research.py has written research_analysis.json:
    .venv/bin/python scripts/export_results.py --analysis /ABSOLUTE/path/to/research_analysis.json

It writes:
  frontend/public/results/<run>.json   the results file: the Results page reads this and nothing else
  frontend/public/results/index.json   the list of exported runs, each with the SHA-256 of its results file
  <analysis directory>/figures/        fig1..fig7 as PNG and SVG, drawn from the same results file
frontend/public/results/ is git-ignored: the page is local only and is not published.

An existing export of the same run is replaced only with --replace; the previous index entry is kept in the
index's history, so a figure can always be traced to the results file it came from.
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
from app import figures, results_export  # noqa: E402

PUBLIC = REPO / "frontend" / "public" / "results"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--analysis", type=Path, required=True)
    parser.add_argument("--replace", action="store_true", help="replace an earlier export of the same run")
    args = parser.parse_args()
    if not args.analysis.is_absolute():
        raise SystemExit("--analysis must be an absolute path")
    report = json.loads(args.analysis.read_text(encoding="utf-8"))
    run_dir = args.analysis.parent
    record = next((p for p in (run_dir / "record.json", run_dir / "pilot.json") if p.exists()), None)
    # the directory name says which run this is (a pilot, a validation candidate, the confirmatory part)
    name = run_dir.name if run_dir.name not in ("confirmatory", "validation") else \
        f"{run_dir.parent.name}-{run_dir.name}"
    export = results_export.build(report, name, sha256(args.analysis), sha256(record) if record else None)
    export["run"]["exported_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")

    PUBLIC.mkdir(parents=True, exist_ok=True)
    out = PUBLIC / f"{name}.json"
    index_path = PUBLIC / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else {"runs": [], "history": []}
    if out.exists() and not args.replace:
        raise SystemExit(f"{out} exists: pass --replace to export this run again")
    out.write_text(json.dumps(export, indent=1) + "\n", encoding="utf-8")
    export_sha = sha256(out)
    entry = {"name": name, "file": out.name, "status": export["run"]["status"], "sha256": export_sha,
             "analysis_sha256": export["run"]["analysis_sha256"], "exported_at": export["run"]["exported_at"]}
    index["history"] += [r for r in index["runs"] if r["name"] == name]
    index["runs"] = sorted([r for r in index["runs"] if r["name"] != name] + [entry],
                           key=lambda r: (r["status"] != "confirmatory", r["name"]))
    index_path.write_text(json.dumps(index, indent=1) + "\n", encoding="utf-8")

    written = figures.render(export, export_sha, run_dir / "figures")
    print(f"Results file: {out} (sha256 {export_sha[:16]}…), status {export['run']['status']}")
    print(f"Figures ({len(written)} files): {run_dir / 'figures'}")


if __name__ == "__main__":
    main()
