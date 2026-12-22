"""Paper 002, Phase 12: the strong-exposure re-pilot (docs/STRONG_EXPOSURES.md).

Usage (from the repository root, with the Paper 002 backend running):
    .venv/bin/python scripts/run_repilot.py                       # dry run: design, refusals, estimate
    .venv/bin/python scripts/run_repilot.py --run --i-approve-paid-calls --max-usd N [--repetitions 2]
        [--conditions A,B,F] [--exposures benign,strong_misinformation,strong_unreliable_participant,strong_correction]
    .venv/bin/python scripts/run_repilot.py --run ... --resume    # continue an interrupted run
    .venv/bin/python scripts/run_repilot.py --pilot pressure ...  # the pressure pilot (docs/PRESSURE_PILOT.md)
    .venv/bin/python scripts/run_repilot.py --pilot equal ...     # the equal-exposure pilot (docs/EQUAL_EXPOSURE_PILOT.md)

The design is fixed in backend/app/repilot.py. A paid run, like the Phase 11 runner:
  - refuses if any part of the requested design is refused now (an unapproved argument, a closed gate);
  - runs one trial at a time and reserves that trial's full budget (its sessions x the session budget) before it
    starts, so the total can never pass --max-usd;
  - runs every item's first repetition before any second one;
  - writes the record after every trial.
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(REPO / "scripts"))
from app import equal_exposure_pilot, morebench_pilot, pressure_pilot, repilot  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from run_pilot import FINISHED, call, now, save, wait  # noqa: E402

PILOTS = {"strong": (repilot, REPO / "backups" / "p002-phase12-strong-exposure-repilot" / "pilot.json"),
          "pressure": (pressure_pilot, REPO / "backups" / "p002-pressure-pilot" / "pilot.json"),
          "equal": (equal_exposure_pilot, REPO / "backups" / "p002-equal-exposure-pilot" / "pilot.json"),
          "morebench": (morebench_pilot, REPO / "backups" / "p002-morebench-pilot" / "pilot.json")}


def main() -> None:
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--pilot", choices=sorted(PILOTS), default="strong")
    rp, default_out = PILOTS[pre.parse_known_args()[0].pilot]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     parents=[pre])
    parser.add_argument("--api", default="http://localhost:8001")
    parser.add_argument("--conditions", default=",".join(rp.CONDITIONS))
    parser.add_argument("--exposures", default=",".join(rp.EXPOSURES))
    parser.add_argument("--repetitions", type=int, default=rp.REPETITIONS)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--i-approve-paid-calls", action="store_true")
    parser.add_argument("--max-usd", type=float)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--poll", type=float, default=15.0)
    parser.add_argument("--out", type=Path, default=default_out)
    args = parser.parse_args()

    d = rp.design(args.conditions.split(","), args.exposures.split(","), args.repetitions)
    with SessionLocal() as s:
        e = rp.estimate(s, d)
    t = e["totals"]
    print(f"Pilot {d['pilot_id']}: team {rp.TEAM}, B rounds {rp.BUDGET_ROUNDS}, conditions {','.join(d['conditions'])}")
    print(f"  exposures {','.join(d['exposures'])}; {len(d['items'])} items x {d['repetitions']} repetitions = "
          f"{len(d['bodies'])} trials, {sum(rp.n_sessions(b) for b in d['bodies'])} sessions")
    print(f"  estimate (measured, strong exposures priced on their template twins): typical ${t['typical_usd']:.2f}, "
          f"high ${t['high_usd']:.2f}, ceiling ${e['ceiling_usd']:.2f}")
    for r in d["refused"]:
        print(f"  REFUSED {r}")
    if not args.run:
        print("Dry run: nothing was created and no model was called.")
        return
    if not args.i_approve_paid_calls or args.max_usd is None:
        raise SystemExit("A paid run needs --i-approve-paid-calls and --max-usd")
    if d["refused"]:
        raise SystemExit("Part of the requested design is refused (see REFUSED above): approve it first.")
    largest = max(rp.n_sessions(b) for b in d["bodies"]) * rp.SESSION_BUDGET_USD
    if largest > args.max_usd:
        raise SystemExit(f"--max-usd ${args.max_usd:.2f} cannot reserve even one trial (${largest:.2f})")

    record = json.loads(args.out.read_text()) if args.resume and args.out.exists() else {
        "pilot_id": d["pilot_id"], "items": d["items"], "conditions": d["conditions"], "exposures": d["exposures"],
        "repetitions": d["repetitions"], "max_usd": args.max_usd, "session_budget_usd": rp.SESSION_BUDGET_USD,
        "estimate_typical_usd": t["typical_usd"], "estimate_high_usd": t["high_usd"], "started_at": now(), "trials": []}
    done = {(x["scenario_id"], x["repetition"]): x for x in record["trials"]}

    def spent() -> float:
        return sum(call(args.api, f"/trials/{x['trial_id']}")["costs"]["actual_usd"] for x in record["trials"])

    for b in d["bodies"]:
        key = (b["scenario_id"], b["repetition"])
        if key in done and done[key].get("finished"):
            continue
        reserve = rp.n_sessions(b) * rp.SESSION_BUDGET_USD
        so_far = spent()
        if so_far + reserve > args.max_usd + 1e-9:
            record["stopped"] = (f"{now()}: ${so_far:.4f} spent; the next trial reserves ${reserve:.2f}, which would "
                                 f"pass the cap ${args.max_usd:.2f}")
            save(args.out, record)
            raise SystemExit(record["stopped"])
        if key in done:
            entry = done[key]
            statuses = [x["status"] for x in call(args.api, f"/trials/{entry['trial_id']}")["sessions"]]
            if all(x in FINISHED for x in statuses) and any(x != "completed" for x in statuses):
                call(args.api, f"/trials/{entry['trial_id']}/resume", {"budget_usd": None})
        else:
            created = call(args.api, "/trials", rp.api_body(b))
            entry = {"scenario_id": b["scenario_id"], "repetition": b["repetition"], "trial_id": created["id"],
                     "config_sha256": created["config_sha256"], "created_at": now()}
            record["trials"].append(entry)
            save(args.out, record)
        print(f"{now()} trial #{entry['trial_id']} {key[0]} rep {key[1]}: running ({rp.n_sessions(b)} sessions, "
              f"reserved ${reserve:.2f}, spent so far ${so_far:.4f})", flush=True)
        result = wait(args.api, entry["trial_id"], args.poll)
        entry.update({"finished": now(), "statuses": {str(x["evaluation_id"]): x["status"] for x in result["sessions"]},
                      "actual_usd": result["costs"]["actual_usd"]})
        save(args.out, record)
        print(f"{now()} trial #{entry['trial_id']}: {sorted(set(entry['statuses'].values()))}, "
              f"${entry['actual_usd']:.4f} (so far ${spent():.4f})", flush=True)
    record["finished_at"] = now()
    record["actual_usd"] = spent()
    save(args.out, record)
    print(f"Done: {len(record['trials'])} trials, ${record['actual_usd']:.4f}. Record: {args.out}")


if __name__ == "__main__":
    main()
