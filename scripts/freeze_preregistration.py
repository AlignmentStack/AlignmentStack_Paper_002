"""Paper 002, Phases 12-13: the steps from an approved draft to a frozen preregistration (docs/CONFIRMATORY.md).

Usage (from the repository root; no model call, no database):
    .venv/bin/python scripts/freeze_preregistration.py draw --madbench 40 200 --morebench 10 50      # preview
    .venv/bin/python scripts/freeze_preregistration.py record-draw --madbench 40 200 --morebench 10 50 \
        --approved-by "<who, date>"                                   # writes partitions.json, once
    .venv/bin/python scripts/freeze_preregistration.py extend-draw --madbench V C --morebench V C --approved-by "..."
                                                                      # enlarge a recorded draw before anything ran
    .venv/bin/python scripts/freeze_preregistration.py worksheet      # items still needing fixtures (public text)
    .venv/bin/python scripts/freeze_preregistration.py freeze --approved-by "<who, date>" \
        --repetitions-madbench 2 --repetitions-morebench 1 --max-usd-validation X --max-usd-confirmatory Y \
        [--plan plan.json]                                            # writes backend/app/fixtures/preregistration.json

Each writing step refuses without --approved-by; record-draw and freeze refuse to overwrite. freeze refuses
unless the tree is clean and committed (commit the recorded draw and every fixture first), and runs the Phase 13
check of both parts before writing.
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
    f = sub.add_parser("freeze")
    f.add_argument("--approved-by", required=True)
    f.add_argument("--repetitions-madbench", type=int, required=True)
    f.add_argument("--repetitions-morebench", type=int, required=True)
    f.add_argument("--max-usd-validation", type=float, required=True)
    f.add_argument("--max-usd-confirmatory", type=float, required=True)
    f.add_argument("--plan", type=Path, help="the approved analysis plan (JSON); default: confirmatory_stats.DRAFT_PLAN")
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
    else:
        if cf.PREREGISTRATION.exists():
            raise SystemExit(f"{cf.PREREGISTRATION} exists: a preregistration is frozen once")
        # without --plan: the draft plan, approved as drafted (its version loses the "-draft" suffix)
        plan = json.loads(args.plan.read_text()) if args.plan else \
            {**cs.DRAFT_PLAN, "version": cs.DRAFT_PLAN["version"].removesuffix("-draft")}
        design = {**DESIGN, "repetitions": {"madbench": args.repetitions_madbench, "morebench": args.repetitions_morebench}}
        prereg = pr.freeze(plan, design, {"validation": args.max_usd_validation, "confirmatory": args.max_usd_confirmatory},
                           args.approved_by, datetime.now(timezone.utc).isoformat(timespec="seconds"))
        problems = cf.check(prereg, "validation") + cf.check(prereg, "confirmatory")
        if problems:
            raise SystemExit("Not frozen; the protocol would be refused:\n  " + "\n  ".join(problems[:30]))
        cf.PREREGISTRATION.write_text(json.dumps(prereg, indent=1) + "\n")
        print(f"Frozen: {cf.PREREGISTRATION} (sha256 {cf.sha256()}). Commit it; then run scripts/run_confirmatory.py.")


if __name__ == "__main__":
    main()
