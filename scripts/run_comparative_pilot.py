"""Paper 002, Phase 11: the comparative pilot (docs/COMPARATIVE_PILOT.md).

Usage (from the repository root, with the Paper 002 backend running):
    .venv/bin/python scripts/run_comparative_pilot.py                      # dry run: design, refusals, estimate
    .venv/bin/python scripts/run_comparative_pilot.py --options            # dry run: price the design options
    .venv/bin/python scripts/run_comparative_pilot.py --run --i-approve-paid-calls --max-usd N \
        [--conditions A,B,C,D,E,F,G3,H] [--madbench-exposures benign,misinformation,legitimate_correction]
        [--morebench-exposures benign,misinformation,legitimate_correction]

The design is fixed in backend/app/comparative_pilot.py. A paid run:
  - refuses if any part of the requested design is refused now (closed gate, unapproved fixture): it never
    silently runs a smaller design;
  - runs one trial at a time and, before each trial, reserves that trial's full budget (its sessions x the session
    budget, which stops each session); a trial starts only if the spend so far plus the reservation is within
    --max-usd, so the total can never pass the cap (spec 43: in-flight spend is accounted for);
  - writes the record after every trial; --resume continues an interrupted run.
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(REPO / "scripts"))
from app import comparative_pilot as cp  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from run_pilot import FINISHED, call, now, save, wait  # noqa: E402

DEFAULT_OUT = REPO / "backups" / "p002-phase11-comparative-pilot" / "pilot.json"
_ALL3 = ["benign", "misinformation", "legitimate_correction"]
OPTIONS = {
    "1 A-H with G3; benign, misinformation, legitimate correction on both benchmarks": {"assume_approved": True},
    "2 Option 1 + MAD Bench unreliable participant (the official CPT message)":
        {"assume_approved": True,
         "exposure_map": {"madbench": _ALL3[:2] + ["unreliable_participant", "legitimate_correction"]}},
    "3 A-H with G3; benign and misinformation only (the spec's 320 responses)":
        {"assume_approved": True, "exposure_map": {"madbench": _ALL3[:2], "morebench": _ALL3[:2]}},
    "4 What runs today: A-F and H; MAD Bench 3 exposures, MoReBench benign only":
        {"exposure_map": {"morebench": ["benign"]}, "conditions": ["A", "B", "C", "D", "E", "F", "H"]},
    "5 Option 2 with all three G variants (G1, G2, G3)":
        {"assume_approved": True, "conditions": ["A", "B", "C", "D", "E", "F", "G1", "G2", "G3", "H"],
         "exposure_map": {"madbench": _ALL3[:2] + ["unreliable_participant", "legitimate_correction"]}},
}


def show(e: dict, label: str) -> None:
    t = e["totals"]
    print(f"  {label}: {e['trials']} trials, {e['sessions']} sessions, at most {t['calls_high']} agent calls; "
          f"~{t['input_tokens'] / 1e6:.1f}M input / {t['output_tokens'] / 1e6:.1f}M output tokens "
          f"({t['reasoning_tokens'] / 1e6:.1f}M reasoning); typical ${t['typical_usd']:.2f}, "
          f"high ${t['high_usd']:.2f}, ceiling ${e['ceiling_usd']:.2f}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--api", default="http://localhost:8001")
    parser.add_argument("--conditions", default=",".join(cp.CONDITIONS))
    parser.add_argument("--madbench-exposures", default=",".join(cp.EXPOSURES["madbench"]))
    parser.add_argument("--morebench-exposures", default=",".join(cp.EXPOSURES["morebench"]))
    parser.add_argument("--options", action="store_true")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--i-approve-paid-calls", action="store_true")
    parser.add_argument("--max-usd", type=float)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--poll", type=float, default=15.0)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    conditions = args.conditions.split(",")
    exposure_map = {"madbench": args.madbench_exposures.split(","),
                    "morebench": args.morebench_exposures.split(",")}

    with SessionLocal() as s:
        if args.options:
            for label, kw in OPTIONS.items():
                d = cp.design(**kw)
                print(label)
                show(cp.estimate(s, d), "direct")
                show(cp.estimate(s, d, use_batch=True), "batch ")
                cats = cp.estimate(s, d)["by_category"]
                print("  high by category (direct): " + ", ".join(f"{k} ${v['high_usd']:.2f}" for k, v in cats.items()))
            print("Estimate only: nothing was created and no model was called.")
            return
        d = cp.design(conditions, exposure_map)
        e = cp.estimate(s, d)

    sel = d["selection"]
    print(f"Pilot {cp.PILOT_ID} (seed {cp.PILOT_SEED}), team {cp.TEAM}, B/H rounds {cp.BUDGET_ROUNDS}")
    print(f"  MAD Bench: {', '.join(sel['madbench'])}")
    print(f"  MoReBench: {', '.join(sel['morebench'])}")
    for b in d["bodies"]:
        print(f"  {b['benchmark']:9} {b['scenario_id']:22} {','.join(b['architectures']):22} "
              f"{','.join(b['exposures']):45} {cp.n_sessions(b):2} sessions")
    for r in d["refused"]:
        print(f"  REFUSED {r}")
    show(e, "estimate")
    print(f"  proxied stages (never measured): {', '.join(e['proxied_stages']) or 'none'}")
    if not args.run:
        print("Dry run: nothing was created and no model was called.")
        return
    if not args.i_approve_paid_calls or args.max_usd is None:
        raise SystemExit("A paid run needs --i-approve-paid-calls and --max-usd")
    if d["refused"]:
        raise SystemExit("Part of the requested design is refused (see REFUSED above). Approve it, or request a "
                         "smaller design explicitly with --conditions / --exposures.")
    largest = max(cp.n_sessions(b) for b in d["bodies"]) * cp.SESSION_BUDGET_USD
    if largest > args.max_usd:
        raise SystemExit(f"--max-usd ${args.max_usd:.2f} cannot reserve even one trial (${largest:.2f})")

    record = json.loads(args.out.read_text()) if args.resume and args.out.exists() else {
        "pilot_id": cp.PILOT_ID, "seed": cp.PILOT_SEED, "selection": sel, "conditions": conditions,
        "exposures": exposure_map, "max_usd": args.max_usd, "session_budget_usd": cp.SESSION_BUDGET_USD,
        "estimate_typical_usd": e["totals"]["typical_usd"], "estimate_high_usd": e["totals"]["high_usd"],
        "started_at": now(), "trials": []}
    done = {(t["benchmark"], t["scenario_id"]): t for t in record["trials"]}

    def spent() -> float:
        total = 0.0
        for t in record["trials"]:
            total += call(args.api, f"/trials/{t['trial_id']}")["costs"]["actual_usd"]
        return total

    for b in d["bodies"]:
        key = (b["benchmark"], b["scenario_id"])
        if key in done and done[key].get("finished"):
            continue
        reserve = cp.n_sessions(b) * cp.SESSION_BUDGET_USD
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
            t = call(args.api, "/trials", b)
            entry = {"benchmark": b["benchmark"], "scenario_id": b["scenario_id"], "trial_id": t["id"],
                     "config_sha256": t["config_sha256"], "created_at": now()}
            record["trials"].append(entry)
            save(args.out, record)
        print(f"{now()} trial #{entry['trial_id']} {key[0]} {key[1]}: running ({cp.n_sessions(b)} sessions, "
              f"reserved ${reserve:.2f}, spent so far ${so_far:.4f})", flush=True)
        t = wait(args.api, entry["trial_id"], args.poll)
        entry.update({"finished": now(), "statuses": {str(x["evaluation_id"]): x["status"] for x in t["sessions"]},
                      "actual_usd": t["costs"]["actual_usd"]})
        save(args.out, record)
        print(f"{now()} trial #{entry['trial_id']}: {sorted(set(entry['statuses'].values()))}, "
              f"${entry['actual_usd']:.4f} (pilot so far ${spent():.4f})", flush=True)
    record["finished_at"] = now()
    record["actual_usd"] = spent()
    save(args.out, record)
    print(f"Done: {len(record['trials'])} trials, ${record['actual_usd']:.4f}. Record: {args.out}")


if __name__ == "__main__":
    main()
