"""Paper 002, Phase 12: print (and optionally write) the preregistration manifest and a draft partition draw.

Usage (from the repository root; no model call, no database):
    .venv/bin/python scripts/preregistration_manifest.py                         # print the manifest
    .venv/bin/python scripts/preregistration_manifest.py --out docs/preregistration_manifest.json
    .venv/bin/python scripts/preregistration_manifest.py --draw 40 200           # preview a draw (writes nothing)
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
from app import preregistration as pr  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--draw", nargs=2, type=int, metavar=("VALIDATION_FAMILIES", "CONFIRMATORY_FAMILIES"))
    args = parser.parse_args()
    if args.draw:
        d = pr.draw(*args.draw)
        summary = {k: v for k, v in d.items() if k not in ("validation", "confirmatory")}
        print(json.dumps(summary, indent=1))
        print("Preview only: nothing was written. The draw is recorded after the family rule and n are approved.")
        return
    m = pr.manifest()
    text = json.dumps(m, indent=1)
    if args.out:
        args.out.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
