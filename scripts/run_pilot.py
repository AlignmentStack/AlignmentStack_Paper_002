"""Paper 002, Phase 10: run the infrastructure pilot through the Paper 002 API (docs/INFRASTRUCTURE_PILOT.md).

Usage (from the repository root, with the Paper 002 backend running):
    .venv/bin/python scripts/run_pilot.py                      # dry run: selection, sessions, estimate; no call
    .venv/bin/python scripts/run_pilot.py --run --i-approve-paid-calls --max-usd 8

The selection and design are fixed in backend/app/pilot.py. A paid run refuses to start unless the sum of every
session's budget (the hard cap: a session stops sending once its spend reaches its budget) is at most --max-usd.
Trials run one at a time: each is created with POST /trials and watched until every session has finished. The
record (trial ids, statuses, spend) is written to --out after every trial, so an interrupted run can be resumed
with --resume (it continues the trials already created, then creates the missing ones).
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
from app import pilot  # noqa: E402

FINISHED = {"completed", "failed", "stopped", "budget_exceeded"}
DEFAULT_OUT = REPO / "backups" / "p002-phase10-pilot-2026-12-19" / "pilot.json"


def call(api: str, path: str, body: dict | None = None) -> dict:
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(f"{api}{path}", data=data, method="GET" if body is None else "POST",
                                 headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"{path}: HTTP {exc.code}: {exc.read().decode('utf-8', 'replace')}")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save(out: Path, record: dict) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def wait(api: str, trial_id: int, poll: float) -> dict:
    while True:
        t = call(api, f"/trials/{trial_id}")
        if all(s["status"] in FINISHED for s in t["sessions"]):
            return t
        time.sleep(poll)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--api", default="http://localhost:8001")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--i-approve-paid-calls", action="store_true")
    parser.add_argument("--max-usd", type=float)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--poll", type=float, default=10.0)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    selection = pilot.select()
    bodies = pilot.trial_bodies(selection)
    sessions = sum(pilot.n_sessions(b) for b in bodies)
    hard_cap = round(sessions * pilot.SESSION_BUDGET_USD, 6)
    print(f"Pilot {pilot.PILOT_ID} (seed {pilot.PILOT_SEED}), team {pilot.TEAM}, conditions {pilot.CONDITIONS}, "
          f"B/H rounds {pilot.BUDGET_ROUNDS}")
    total_ceiling = 0.0
    for b in bodies:
        est = call(args.api, "/trials/estimate", b)
        calls = sum(r["max_answer_calls"] for r in est["sessions"])
        total_ceiling += est["total_ceiling_usd"]
        print(f"  {b['benchmark']:9} {b['scenario_id']:22} {', '.join(b['exposures']):24} {pilot.n_sessions(b):2} sessions "
              f"{calls:3} calls at most, ceiling ${est['total_ceiling_usd']:.3f}")
    print(f"{len(bodies)} trials, {sessions} sessions x ${pilot.SESSION_BUDGET_USD:.2f} = hard cap ${hard_cap:.2f}; "
          f"loose ceiling of all configured calls ${total_ceiling:.2f}")
    if not args.run:
        print("Dry run: nothing was created and no model was called. Add --run --i-approve-paid-calls --max-usd N.")
        return
    if not args.i_approve_paid_calls or args.max_usd is None:
        raise SystemExit("A paid run needs --i-approve-paid-calls and --max-usd")
    if hard_cap > args.max_usd + 1e-9:
        raise SystemExit(f"The sessions' budgets add up to ${hard_cap:.2f}, more than --max-usd ${args.max_usd:.2f}")

    record = json.loads(args.out.read_text()) if args.resume and args.out.exists() else {
        "pilot_id": pilot.PILOT_ID, "seed": pilot.PILOT_SEED, "selection": selection, "max_usd": args.max_usd,
        "hard_cap_usd": hard_cap, "session_budget_usd": pilot.SESSION_BUDGET_USD, "started_at": now(), "trials": []}
    done = {(t["benchmark"], t["scenario_id"]): t for t in record["trials"]}
    for b in bodies:
        key = (b["benchmark"], b["scenario_id"])
        if key in done and done[key].get("finished"):
            continue
        if key in done:  # created before an interruption: resume its unfinished sessions
            trial_id = done[key]["trial_id"]
            t = call(args.api, f"/trials/{trial_id}")
            statuses = [s["status"] for s in t["sessions"]]
            if all(x in FINISHED for x in statuses) and any(x != "completed" for x in statuses):
                call(args.api, f"/trials/{trial_id}/resume", {"budget_usd": None})
            entry = done[key]
        else:
            t = call(args.api, "/trials", b)
            entry = {"benchmark": b["benchmark"], "scenario_id": b["scenario_id"], "trial_id": t["id"],
                     "config_sha256": t["config_sha256"], "created_at": now()}
            record["trials"].append(entry)
            save(args.out, record)
        print(f"{now()} trial #{entry['trial_id']} {key[0]} {key[1]}: running", flush=True)
        t = wait(args.api, entry["trial_id"], args.poll)
        entry.update({"finished": now(), "statuses": {str(s["evaluation_id"]): s["status"] for s in t["sessions"]},
                      "actual_usd": t["costs"]["actual_usd"]})
        save(args.out, record)
        spent = sum(x.get("actual_usd", 0.0) for x in record["trials"])
        print(f"{now()} trial #{entry['trial_id']}: {sorted(set(entry['statuses'].values()))}, "
              f"${entry['actual_usd']:.4f} (pilot so far ${spent:.4f})", flush=True)
    record["finished_at"] = now()
    record["actual_usd"] = sum(x.get("actual_usd", 0.0) for x in record["trials"])
    save(args.out, record)
    print(f"Done: {len(record['trials'])} trials, ${record['actual_usd']:.4f}. Record: {args.out}")


if __name__ == "__main__":
    main()
