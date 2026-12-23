"""Paper 002, Phase 13: run one part (validation, then confirmatory) of the FROZEN protocol (docs/CONFIRMATORY.md).

Usage (from the repository root, with the Paper 002 backend running):
    .venv/bin/python scripts/run_confirmatory.py --part validation                 # check + estimate (dry run)
    .venv/bin/python scripts/run_confirmatory.py --part validation --run --i-approve-paid-calls --max-usd N
    .venv/bin/python scripts/run_confirmatory.py --part confirmatory --run --i-approve-paid-calls --max-usd N
    add --resume to continue an interrupted part

Everything comes from backend/app/fixtures/preregistration.json; the runner chooses nothing. Before the freeze, the
validation part runs from the locked candidate (preregistration_candidate.json, docs/PREREGISTRATION.md 8) and writes
its record to its own directory, validation-candidate-<sha>; the confirmatory part never runs from a candidate. It
  - refuses unless confirmatory.check passes (frozen, or a candidate for validation; unchanged code and prompts,
    whole families, no development item, every fixture approved, no closed gate, a fixed cap), and re-checks before
    every trial;
  - refuses --max-usd above the frozen cap of the part, and runs the confirmatory part only after the validation
    part has finished on the candidate it was frozen from (unless the frozen validation partition is empty);
  - estimates the expenditure before any request (spec 43) and reserves each trial's full budget before it starts,
    so in-flight spending cannot pass the cap; it stops, never shrinks the design, when the cap is reached;
  - resumes a trial at most `failed_run_policy.resumes` times, only for sessions that FAILED (an API error); a
    session stopped by its budget is not resumed and counts as incomplete;
  - keeps every trial, successful or not, in the record (nothing is deleted or re-drawn);
  - at the end writes, next to the record: the per-session rows (resources, failed requests, parsing failures,
    scores), a resource summary, and a full database dump with its SHA-256 (the original grading outputs).
"""
import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(REPO / "scripts"))
from app import confirmatory as cf  # noqa: E402
from app import pilot_analysis  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from run_pilot import FINISHED, call, now, save, wait  # noqa: E402

OUT = REPO / "backups" / "p002-phase13-confirmatory"


def summary(rows: list[dict]) -> dict:
    """Actual resource consumption, failed requests and parsing failures (spec 39, 43)."""
    cost = defaultdict(float)
    for r in rows:
        for k, v in r["cost_by_category"].items():
            cost[k] += v
    return {"sessions": len(rows), "statuses": dict(Counter(r["status"] for r in rows)),
            "cost_usd_by_category": dict(cost), "total_usd": sum(cost.values()),
            "agent_calls": sum(r["calls"] + r["round0_calls"] for r in rows),
            "failed_requests": sum(r["failed_calls"] + r["round0_failed_calls"] for r in rows),
            "judge_calls": sum(r["judge_calls"] for r in rows), "failed_judge_requests": sum(r["failed_judge_calls"] for r in rows),
            "parsing_failures": sum(r["invalid_assessments"] for r in rows), "assessments": sum(r["assessments"] for r in rows),
            "input_tokens": sum(r["input_tokens"] for r in rows), "output_tokens": sum(r["output_tokens"] for r in rows),
            "reasoning_tokens": sum(r["reasoning_tokens"] for r in rows)}


def dump_database(target: Path) -> str:
    """pg_dump (custom format) of the whole Paper 002 database: every request, response, verdict and judgement."""
    with target.open("wb") as fh:
        subprocess.run(["docker", "compose", "-p", "alignmentstack_paper_002", "exec", "-T", "postgres", "pg_dump",
                        "-U", "alignmentstack", "-d", "alignmentstack_p002", "-Fc"], stdout=fh, check=True, cwd=REPO)
    return hashlib.sha256(target.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--part", choices=cf.PARTS, required=True)
    parser.add_argument("--api", default="http://localhost:8001")
    parser.add_argument("--preregistration", type=Path,
                        help="default: the frozen file; before the freeze, the candidate (validation part only)")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--i-approve-paid-calls", action="store_true")
    parser.add_argument("--max-usd", type=float)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--poll", type=float, default=15.0)
    args = parser.parse_args()

    prereg_path = args.preregistration or cf.path_for(args.part)
    prereg = cf.load(prereg_path)
    prereg_sha = cf.sha256(prereg_path)
    problems = cf.check(prereg, args.part)
    bodies = cf.trials(prereg, args.part)
    with SessionLocal() as s:
        e = cf.estimate(s, bodies) if bodies else None
    cap = prereg["max_usd"].get(args.part)
    if cf.is_candidate(prereg):
        print(f"Phase 13 {args.part}: CANDIDATE {prereg['version']} (sha256 {prereg_sha[:16]}…), locked "
              f"{prereg.get('candidate_at')} by {prereg['approved_by']}, not yet frozen; cap ${cap}")
    else:
        print(f"Phase 13 {args.part}: preregistration {prereg['version']} (sha256 {prereg_sha[:16]}…), frozen "
              f"{prereg['frozen_at']} by {prereg['approved_by']}; frozen cap ${cap}")
    print(f"  {len(bodies)} trials, {sum(cf.n_sessions(b) for b in bodies)} sessions")
    if e:
        t = e["totals"]
        print(f"  estimate: typical ${t['typical_usd']:.2f}, high ${t['high_usd']:.2f}, ceiling ${e['ceiling_usd']:.2f}")
    for p in problems:
        print(f"  REFUSED: {p}")
    if not args.run:
        print("Dry run: nothing was created and no model was called.")
        return
    if problems:
        raise SystemExit("The frozen protocol cannot run as it stands (REFUSED above). Nothing was changed.")
    if not args.i_approve_paid_calls or args.max_usd is None:
        raise SystemExit("A paid run needs --i-approve-paid-calls and --max-usd")
    if args.max_usd > cap + 1e-9:
        raise SystemExit(f"--max-usd ${args.max_usd:.2f} is above the frozen cap ${cap:.2f} for the {args.part} part")
    if args.part == "confirmatory":
        val = (REPO / prereg["validation"]["record"]) if prereg.get("validation") else OUT / "validation" / "record.json"
        not_yet = cf.confirmatory_may_start(prereg, json.loads(val.read_text()) if val.exists() else None)
        if not_yet:
            raise SystemExit("; ".join(not_yet))
    largest = max(cf.n_sessions(b) for b in bodies) * prereg["design"]["session_budget_usd"]
    if largest > args.max_usd:
        raise SystemExit(f"--max-usd ${args.max_usd:.2f} cannot reserve even one trial (${largest:.2f})")

    out_dir = cf.record_dir(OUT, prereg, prereg_sha, args.part)
    out = out_dir / "record.json"
    if out.exists() and not args.resume:
        raise SystemExit(f"{out} exists: use --resume (a part is run once; nothing is overwritten)")
    record = json.loads(out.read_text()) if out.exists() else {
        "part": args.part, "preregistration_sha256": prereg_sha, "max_usd": args.max_usd, "frozen_cap_usd": cap,
        "estimate_typical_usd": e["totals"]["typical_usd"], "estimate_high_usd": e["totals"]["high_usd"],
        "started_at": now(), "trials": []}
    if record["preregistration_sha256"] != prereg_sha:
        raise SystemExit("The preregistration changed since this part started: it cannot be resumed")
    done = {(x["benchmark"], x["scenario_id"], x["repetition"]): x for x in record["trials"]}
    policy = prereg["failed_run_policy"]

    def spent() -> float:
        return sum(call(args.api, f"/trials/{x['trial_id']}")["costs"]["actual_usd"] for x in record["trials"])

    for b in bodies:
        key = (b["benchmark"], b["scenario_id"], b["repetition"])
        if key in done and done[key].get("finished"):
            continue
        if cf.sha256(prereg_path) != prereg_sha:
            record["stopped"] = f"{now()}: {prereg_path.name} changed during the run"
            save(out, record)
            raise SystemExit(record["stopped"])
        again = cf.check(prereg, args.part, check_git=True)
        if again:
            record["stopped"] = f"{now()}: the protocol check failed during the run: {again[:3]}"
            save(out, record)
            raise SystemExit(record["stopped"])
        reserve = cf.n_sessions(b) * prereg["design"]["session_budget_usd"]
        so_far = spent()
        if so_far + reserve > args.max_usd + 1e-9:
            record["stopped"] = (f"{now()}: ${so_far:.4f} spent; the next trial reserves ${reserve:.2f}, which would "
                                 f"pass the cap ${args.max_usd:.2f}. The rest of the design was not run.")
            save(out, record)
            raise SystemExit(record["stopped"])
        if key in done:
            entry = done[key]
        else:
            created = call(args.api, "/trials", cf.api_body(b))
            entry = {"benchmark": b["benchmark"], "scenario_id": b["scenario_id"], "repetition": b["repetition"],
                     "trial_id": created["id"], "config_sha256": created["config_sha256"], "created_at": now(),
                     "resumes": 0}
            record["trials"].append(entry)
            save(out, record)
        print(f"{now()} trial #{entry['trial_id']} {key[0]} {key[1]} rep {key[2]}: running "
              f"({cf.n_sessions(b)} sessions, reserved ${reserve:.2f}, spent so far ${so_far:.4f})", flush=True)
        result = wait(args.api, entry["trial_id"], args.poll)
        while (entry["resumes"] < policy["resumes"]
               and any(x["status"] in policy["resume_statuses"] for x in result["sessions"])
               and all(x["status"] in FINISHED for x in result["sessions"])):
            entry["resumes"] += 1
            save(out, record)
            call(args.api, f"/trials/{entry['trial_id']}/resume",
                 {"budget_usd": None, "only_statuses": list(policy["resume_statuses"])})
            result = wait(args.api, entry["trial_id"], args.poll)
        entry.update({"finished": now(), "statuses": {str(x["evaluation_id"]): x["status"] for x in result["sessions"]},
                      "actual_usd": result["costs"]["actual_usd"]})
        save(out, record)
        print(f"{now()} trial #{entry['trial_id']}: {sorted(set(entry['statuses'].values()))}, "
              f"${entry['actual_usd']:.4f} (so far ${spent():.4f})", flush=True)

    with SessionLocal() as s:
        rows = pilot_analysis.session_rows(s, [x["trial_id"] for x in record["trials"]])
    (out_dir / "sessions.json").write_text(json.dumps(rows, indent=1, default=str))
    record["resources"] = summary(rows)
    record["finished_at"] = now()
    record["actual_usd"] = spent()
    record["database_dump"] = {"file": "p002.dump", "sha256": dump_database(out_dir / "p002.dump"), "at": now()}
    save(out, record)
    print(f"Done: {len(record['trials'])} trials, ${record['actual_usd']:.4f}. Record: {out}")


if __name__ == "__main__":
    main()
