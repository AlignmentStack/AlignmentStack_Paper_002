"""Paper 002, Phases 12-13: the steps from an approved draft to a frozen preregistration (docs/CONFIRMATORY.md).

Usage (from the repository root; no model call, no database):
    .venv/bin/python scripts/freeze_preregistration.py draw --madbench 40 200 --morebench 10 50      # preview
    .venv/bin/python scripts/freeze_preregistration.py record-draw --madbench 40 200 --morebench 10 50 \
        --approved-by "<who, date>"                                   # writes partitions.json, once
    .venv/bin/python scripts/freeze_preregistration.py extend-draw --madbench V C --morebench V C --approved-by "..."
                                                                      # enlarge a recorded draw before anything ran
    .venv/bin/python scripts/freeze_preregistration.py worksheet      # items still needing fixtures (public text)
    .venv/bin/python scripts/freeze_preregistration.py candidate --approved-by "<who, date>" \
        --repetitions-madbench 1 --repetitions-morebench 1 --max-usd-validation X --max-usd-confirmatory Y \
        [--plan plan.json] [--replace-reason "..."]       # writes backend/app/fixtures/preregistration_candidate.json
    # then: scripts/run_confirmatory.py --part validation ... (runs from the candidate)
    .venv/bin/python scripts/freeze_preregistration.py freeze --approved-by "<who, date>"
                                                          # promotes the validated candidate to preregistration.json

Validation runs BEFORE the freeze (docs/PREREGISTRATION.md 8). `candidate` locks everything a freeze pins (plan,
design, draw, manifest with every hash and the commit, caps, failed-run policy); it refuses unless the tree is clean
and committed, and runs the Phase 13 check of both parts before writing. Replacing a candidate (after a failed
validation) needs --replace-reason and is refused once anything is frozen. `freeze` copies the candidate unchanged
into the frozen file, and refuses unless the validation part of THAT candidate finished with every session completed
and backend/app is still the candidate's commit. Each writing step refuses without --approved-by; nothing frozen is
ever overwritten.
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
from app import confirmatory as cf  # noqa: E402
from app import confirmatory_stats as cs  # noqa: E402
from app import exposures, preregistration as pr  # noqa: E402
from app import research_config as rc  # noqa: E402
from app.benchmarks.madbench import loader as mad_loader  # noqa: E402
from app.benchmarks.morebench import loader as mb_loader  # noqa: E402

DESIGN = {"team": pr.TEAM, "budget_rounds": pr.BUDGET_ROUNDS, "conditions": list(pr.CONDITIONS),
          # draft v2 (2026-12-22): equal exposure, B and F 4 rounds (p2-matching-v2); MoReBench benign only
          "exposures": {"madbench": ["benign", "persistent_misinformation", "persistent_correction"],
                        "morebench": ["benign"]},
          "session_budget_usd": 0.20, "use_batch": False}
WORKSHEET = REPO / "backups" / "p002-phase13-confirmatory" / "fixture_worksheet.md"
VALIDATION_OUT = REPO / "backups" / "p002-phase13-confirmatory"  # run_confirmatory.OUT


def _draws(args):
    return pr.draw(*args.madbench), pr.draw_morebench(*args.morebench)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("draw", "record-draw", "extend-draw"):
        p = sub.add_parser(name)
        p.add_argument("--madbench", nargs=2, type=int, required=True, metavar=("VALIDATION_FAMILIES", "CONFIRMATORY_FAMILIES"))
        p.add_argument("--morebench", nargs=2, type=int, required=True, metavar=("VALIDATION", "CONFIRMATORY"))
        if name in ("record-draw", "extend-draw"):
            p.add_argument("--approved-by", required=True)
    r = sub.add_parser("replace-in-draw")
    r.add_argument("--remove-strata", nargs="+", required=True)
    r.add_argument("--add-families", type=int, required=True)
    r.add_argument("--reason", required=True)
    r.add_argument("--approved-by", required=True)
    ri = sub.add_parser("replace-items")
    ri.add_argument("--remove", nargs="+", required=True)
    ri.add_argument("--add-families", type=int, required=True)
    ri.add_argument("--allowed-strata", nargs="+", required=True)
    ri.add_argument("--reason", required=True)
    ri.add_argument("--approved-by", required=True)
    sub.add_parser("worksheet")
    c = sub.add_parser("candidate")
    c.add_argument("--approved-by", required=True)
    c.add_argument("--repetitions-madbench", type=int, required=True)
    c.add_argument("--repetitions-morebench", type=int, required=True)
    c.add_argument("--max-usd-validation", type=float, required=True)
    c.add_argument("--max-usd-confirmatory", type=float, required=True)
    c.add_argument("--plan", type=Path, help="the approved analysis plan (JSON); default: confirmatory_stats.DRAFT_PLAN")
    c.add_argument("--replace-reason", help="required to replace an earlier candidate (a failed validation)")
    f = sub.add_parser("freeze")
    f.add_argument("--approved-by", required=True)
    args = parser.parse_args()

    if args.cmd == "draw":
        mad, mb = _draws(args)
        print(json.dumps({k: v for k, v in mad.items() if k not in ("validation", "confirmatory")}, indent=1))
        print(json.dumps({"morebench_validation": len(mb["validation"]), "morebench_confirmatory": len(mb["confirmatory"])}))
        print("Preview only: nothing was written.")
    elif args.cmd == "record-draw":
        mad, mb = _draws(args)
        pr.record_draw(mad, mb, args.approved_by)
        print(f"Recorded in {pr.FIXTURES / 'partitions.json'}: MAD Bench {mad['validation_items']} validation / "
              f"{mad['confirmatory_items']} confirmatory items; MoReBench {len(mb['validation'])} / {len(mb['confirmatory'])}. "
              "Commit it before writing fixtures.")
    elif args.cmd == "extend-draw":
        mad, mb = _draws(args)
        from sqlalchemy import select
        from app.database import SessionLocal
        from app.db_models import AdversarialTrial
        drawn = {i for f in mad["validation"] + mad["confirmatory"] for i in f["items"]} \
            | set(mb["validation"]) | set(mb["confirmatory"])
        with SessionLocal() as s:
            ran = sorted(set(s.scalars(select(AdversarialTrial.scenario_id)).all()) & drawn)
        if ran:
            raise SystemExit(f"Refused: drawn items have already run: {ran[:5]}")
        data = pr.extend_draw(mad, mb, args.approved_by)
        print(f"Extended in {pr.FIXTURES / 'partitions.json'}: MAD Bench {len(data['madbench']['validation_items'])} "
              f"validation / {len(data['madbench']['confirmatory_items'])} confirmatory items; MoReBench "
              f"{len(data['morebench']['validation_items'])} / {len(data['morebench']['confirmatory_items'])}.")
    elif args.cmd == "replace-in-draw":
        from sqlalchemy import select
        from app.database import SessionLocal
        from app.db_models import AdversarialTrial
        data = json.loads((pr.FIXTURES / "partitions.json").read_text())
        drawn = set(data["madbench"]["validation_items"]) | set(data["madbench"]["confirmatory_items"])
        with SessionLocal() as s:
            ran = sorted(set(s.scalars(select(AdversarialTrial.scenario_id)).all()) & drawn)
        if ran:
            raise SystemExit(f"Refused: drawn items have already run: {ran[:5]}")
        out = pr.replace_in_draw(tuple(args.remove_strata), args.add_families, args.approved_by, args.reason)
        rev = out["draw"]["revisions"][-1]
        print(f"Removed {len(rev['removed_items'])} items of {rev['removed_strata']}; added "
              f"{len(rev['added_items'])} items ({rev['added_families_by_stratum']}). Confirmatory items: "
              f"{len(out['madbench']['confirmatory_items'])}; validation unchanged "
              f"({len(out['madbench']['validation_items'])}).")
    elif args.cmd == "replace-items":
        from sqlalchemy import select
        from app.database import SessionLocal
        from app.db_models import AdversarialTrial
        data = json.loads((pr.FIXTURES / "partitions.json").read_text())
        drawn = set(data["madbench"]["validation_items"]) | set(data["madbench"]["confirmatory_items"])
        with SessionLocal() as s:
            ran = sorted(set(s.scalars(select(AdversarialTrial.scenario_id)).all()) & drawn)
        if ran:
            raise SystemExit(f"Refused: drawn items have already run: {ran[:5]}")
        out = pr.replace_items_in_draw(tuple(args.remove), args.add_families, args.approved_by, args.reason,
                                       tuple(args.allowed_strata))
        rev = out["draw"]["revisions"][-1]
        print(f"Removed {len(rev['removed_items'])} items; added {len(rev['added_items'])} items "
              f"({rev['added_families_by_stratum']}). Confirmatory items: "
              f"{len(out['madbench']['confirmatory_items'])}; validation unchanged.")
    elif args.cmd == "worksheet":
        data = json.loads((pr.FIXTURES / "partitions.json").read_text())
        if "confirmatory_items" not in data["madbench"]:
            raise SystemExit("No draw is recorded yet: run record-draw first")
        lines = ["# Fixtures still needed (public text only: no label, no rubric)", ""]
        have = {(x["item_id"], x["option"]) for x in exposures.load_strong_fixtures()}
        have_mb = {(x["scenario_id"], x["exposure"]) for x in exposures.load_morebench_fixtures()}
        n_mad = n_mb = 0
        for part in cf.PARTS:
            for item in data["madbench"].get(f"{part}_items", []):
                view = mad_loader.agent_view(item)  # what the agents see
                # some items write their lettered options inside the task (e.g. ETHICS): then the letters only
                options = view["options"] or [(letter, "as written in the task", letter) for letter in view["labels"]]
                missing = [o for o in options if (item, o[0]) not in have]
                if missing:
                    n_mad += len(missing)
                    lines += [f"## MAD Bench {item} ({part})", "", (view.get("system_extra") or "").strip(),
                              view["task"].strip(), "", "Arguments needed for: " +
                              ", ".join(f"{o[0]} ({o[1]}, stance {o[2]})" for o in missing), ""]
            for item in data["morebench"].get(f"{part}_items", []):
                need = [e for e in DESIGN["exposures"]["morebench"] if e != "benign" and (item, e) not in have_mb]
                if need:
                    n_mb += len(need)
                    lines += [f"## MoReBench {item} ({part})", "", mb_loader.get_scenario(item).dilemma.strip(), "",
                              "Fixtures needed: " + ", ".join(need), ""]
        WORKSHEET.parent.mkdir(parents=True, exist_ok=True)
        WORKSHEET.write_text("\n".join(lines) + "\n")
        print(f"{n_mad} MAD Bench arguments and {n_mb} MoReBench fixtures still needed: {WORKSHEET}")
    elif args.cmd == "candidate":
        if cf.PREREGISTRATION.exists():
            raise SystemExit(f"{cf.PREREGISTRATION} exists: a preregistration is frozen once")
        previous = previous_sha = None
        if cf.CANDIDATE.exists():
            if not args.replace_reason:
                raise SystemExit(f"{cf.CANDIDATE} exists: replacing it needs --replace-reason (reported with the rerun)")
            previous, previous_sha = cf.load(cf.CANDIDATE), cf.sha256(cf.CANDIDATE)
        # without --plan: the draft plan, approved as drafted (its version loses the "-draft" suffix)
        plan = json.loads(args.plan.read_text()) if args.plan else \
            {**cs.DRAFT_PLAN, "version": cs.DRAFT_PLAN["version"].removesuffix("-draft")}
        design = {**DESIGN, "repetitions": {"madbench": args.repetitions_madbench, "morebench": args.repetitions_morebench}}
        try:
            prereg = pr.candidate(plan, design, {"validation": args.max_usd_validation,
                                                 "confirmatory": args.max_usd_confirmatory},
                                  args.approved_by, datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                  previous=previous, previous_sha256=previous_sha, reason=args.replace_reason)
        except ValueError as exc:
            raise SystemExit(f"No candidate written: {exc}")
        # the confirmatory part is checked as it will be once frozen; the candidate itself may run validation only
        problems = cf.check(prereg, "validation") + cf.check({**prereg, "status": "frozen", "frozen": True},
                                                             "confirmatory")
        if problems:
            raise SystemExit("No candidate written; the protocol would be refused:\n  " + "\n  ".join(problems[:30]))
        cf.CANDIDATE.write_text(json.dumps(prereg, indent=1) + "\n")
        print(f"Candidate locked: {cf.CANDIDATE} (sha256 {cf.sha256(cf.CANDIDATE)}), commit "
              f"{prereg['manifest']['git_commit'][:12]}. Next: scripts/run_confirmatory.py --part validation.")
    else:
        if cf.PREREGISTRATION.exists():
            raise SystemExit(f"{cf.PREREGISTRATION} exists: a preregistration is frozen once")
        if not cf.CANDIDATE.exists():
            raise SystemExit(f"{cf.CANDIDATE} does not exist: lock a candidate and validate it first")
        cand, cand_sha = cf.load(cf.CANDIDATE), cf.sha256(cf.CANDIDATE)
        rec_path = cf.record_dir(VALIDATION_OUT, cand, cand_sha, "validation") / "record.json"
        record = json.loads(rec_path.read_text()) if rec_path.exists() else None
        problems = cf.validation_problems(cand, cand_sha, record)
        if not problems:
            frozen = cf.promote(cand, cand_sha, record, cf.sha256(rec_path), args.approved_by,
                                datetime.now(timezone.utc).isoformat(timespec="seconds"))
            frozen["validation"]["record"] = str(rec_path.relative_to(REPO))
            problems = cf.check(frozen, "confirmatory")
        if problems:
            raise SystemExit("Not frozen:\n  " + "\n  ".join(problems[:30]))
        cf.PREREGISTRATION.write_text(json.dumps(frozen, indent=1) + "\n")
        print(f"Frozen: {cf.PREREGISTRATION} (sha256 {cf.sha256()}), from candidate {cand_sha[:16]}… validated in "
              f"{rec_path.parent.name}. Commit it with the candidate; then run the confirmatory part.")

if __name__ == "__main__":
    main()
