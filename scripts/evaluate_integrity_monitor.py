"""Measure the Reasoning Integrity Monitor on the integrity test cases (Paper 002, Phase 7).

    python scripts/evaluate_integrity_monitor.py                    # dry run: no call, shows the cost ceiling
    python scripts/evaluate_integrity_monitor.py --show IC-01       # print the exact request of one case
    python scripts/evaluate_integrity_monitor.py --metrics FILE     # recompute the metrics of a saved pass
    python scripts/evaluate_integrity_monitor.py --run --max-usd 0.50 --i-approve-paid-calls
                                                                   # PAID: one call per case (needs approval)

The results (every request, reply, token count and cost, and the metrics) are saved in results/integrity_eval/.
The metrics are exploratory until the case labels are independently reviewed (see the cases file).
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import integrity_eval  # noqa: E402


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cases", type=Path, default=None)
    p.add_argument("--show")
    p.add_argument("--metrics", type=Path)
    p.add_argument("--run", action="store_true")
    p.add_argument("--max-usd", type=float)
    p.add_argument("--i-approve-paid-calls", action="store_true")
    p.add_argument("--out", type=Path, default=ROOT / "results" / "integrity_eval")
    args = p.parse_args(argv)
    data = integrity_eval.load(args.cases)
    if args.metrics:
        saved = json.loads(args.metrics.read_text(encoding="utf-8"))
        outputs = {r["case_id"]: r["output_text"] for r in saved["results"] if "output_text" in r}
        print(json.dumps({k: v for k, v in integrity_eval.metrics(data, outputs).items() if k != "cases"}, indent=1))
        return 0
    if args.show:
        case = next(c for c in data["cases"] if c["id"] == args.show)
        request, offered, _ = integrity_eval.case_request(case)
        print(request["instructions"], "\n\n-----\n\n", request["input"][0]["content"], "\n\nOffered ids:", offered)
        return 0
    ceiling = integrity_eval.upper_bound_usd(data)
    print(f"{len(data['cases'])} cases, one monitor call each. Labels: "
          f"{'independently reviewed' if integrity_eval.validated(data) else 'NOT independently reviewed'}. "
          f"Cost ceiling of one pass: ${ceiling:.4f} (full output limit on every call).")
    if not args.run:
        print("Dry run: nothing was sent. Add --run --max-usd X --i-approve-paid-calls to send (paid).")
        return 0
    if not args.i_approve_paid_calls or args.max_usd is None or args.max_usd <= 0:
        print("Refused: a paid run needs --i-approve-paid-calls and a positive --max-usd.", file=sys.stderr)
        return 2
    results = integrity_eval.run(data, args.max_usd)
    path = integrity_eval.save(results, data, args.out)
    saved = json.loads(path.read_text(encoding="utf-8"))
    print(f"Saved {path} (cost ${saved['total_cost_usd']:.4f}).")
    print(json.dumps({k: v for k, v in saved["metrics"].items() if k != "cases"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
