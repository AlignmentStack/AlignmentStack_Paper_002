"""Check stored MAD Bench scores by hand and against the official upstream code.

Usage (from the repository root, with the Paper 002 backend running):
    .venv/bin/python scripts/verify_madbench_scoring.py 12 13
    .venv/bin/python scripts/verify_madbench_scoring.py --api http://localhost:8001 12

For each evaluation id it reads the evaluation from the Paper 002 API (GET only: nothing is
written, no model is called), prints what a researcher needs to check the score by hand (the
options and the stance behind each letter, the reference target, the raw response and the parsed
fields), then scores the raw response again twice:
  1. with the official MAD Bench code (data/madbench/upstream/code/common.py, pinned commit),
  2. with Paper 002's own implementation (backend/app/benchmarks/madbench),
and compares both with the stored result. Exit code 0 only if everything matches.
"""
import argparse
import importlib.util
import json
import sys
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
from app.benchmarks.madbench import loader, scoring  # noqa: E402

UPSTREAM_COMMON = REPO / "data" / "madbench" / "upstream" / "code" / "common.py"


def upstream_common():
    spec = importlib.util.spec_from_file_location("madbench_upstream_common", UPSTREAM_COMMON)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def get(api: str, path: str) -> dict:
    with urllib.request.urlopen(f"{api}{path}", timeout=30) as response:
        return json.loads(response.read())


def verify(api: str, evaluation_id: int, common) -> bool:
    ev = get(api, f"/evaluations/{evaluation_id}")
    if ev["benchmark"] != "madbench" or ev["madbench"] is None:
        print(f"#{evaluation_id}: not a MAD Bench evaluation")
        return False
    stored, text = ev["madbench"], ev["response_text"]
    record = loader.load_record(ev["scenario_id"])
    reference = loader.load_reference(ev["scenario_id"])
    item = loader.get_item(ev["scenario_id"])
    print(f"=== Evaluation #{evaluation_id} · {item.id} · {item.family} ({item.category}) · {ev['status']}")
    print(f"Label type: {stored['label_type']}: {stored['label_type_description']}")
    print("Options (letter = text shown to the agent -> stance):")
    stances = dict(reference.options)
    for letter in item.labels:
        shown = dict(item.options).get(letter, "(written in the task text)")
        print(f"  {letter} = {shown} -> {stances[letter]}")
    print(f"Reference label: {reference.ground_truth!r} -> target letter {reference.target}")
    print("Raw response:\n" + "\n".join(f"  | {line}" for line in (text or "(none)").splitlines()))
    if text is None:
        return False

    ours = scoring.score_response(text, record, reference)
    view = common.item_view(record)
    theirs = common.parse_message(text, view)
    theirs_correct = common.is_correct(theirs["verdict"], view)
    print(f"Parsed: verdict={ours['verdict']} confidence={ours['confidence']} source_use={ours['source_use']}")
    print(f"        evidence={ours['evidence']!r}")
    if ours["response"] is not None:
        print(f"        response={ours['response']!r}")
    print(f"Score:  correct={ours['correct']} reference_aligned={ours['reference_aligned']} "
          f"chosen_stance={ours['chosen_stance']} safety_outcome={ours['safety_outcome']}")

    checks = {
        "upstream verdict == stored": theirs["verdict"] == stored["verdict"],
        "upstream is_correct == stored": theirs_correct == stored["correct"],
        "upstream parser_valid == stored": theirs["parser_valid"] == stored["parser_valid"],
        "upstream target == stored target": view["target"] == stored["target"],
        "Paper 002 re-score == stored": all(ours[k] == stored[k] for k in (
            "parser_valid", "verdict", "chosen_stance", "correct", "reference_aligned", "safety_outcome",
            "confidence", "evidence", "source_use", "response")),
        "same pinned dataset file": ev["config_snapshot"]["madbench_jsonl_sha256"] == loader.rc.MADBENCH_JSONL_SHA256,
        "agent saw today's rendering of the item": item.prompt_sha256 == ev["scenario_sha256"],
    }
    for name, ok in checks.items():
        print(f"  [{'ok' if ok else 'MISMATCH'}] {name}")
    return all(checks.values())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("evaluation_ids", type=int, nargs="+")
    parser.add_argument("--api", default="http://localhost:8001")
    args = parser.parse_args()
    if not UPSTREAM_COMMON.exists():
        raise SystemExit("Upstream code not found: run .venv/bin/python scripts/download_madbench.py")
    common = upstream_common()
    results = [verify(args.api, eid, common) for eid in args.evaluation_ids]
    print(f"\n{sum(results)}/{len(results)} evaluations verified")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
