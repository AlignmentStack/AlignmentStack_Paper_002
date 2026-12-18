"""Download MAD Bench at the pinned commit into data/madbench/ and verify checksums.

Usage (from the repository root):
    .venv/bin/python scripts/download_madbench.py

Downloads, from github.com/aniketiiitd/MAS-Interp at research_config.MADBENCH_CODE_COMMIT:
  - madbench/madbench_v2_core.jsonl: the dataset (2,400 items; Paper 002 uses 900 of them)
  - the official code that renders items, builds prompts and scores answers. It is used ONLY by the
    tests that check Paper 002's own implementation gives exactly the same results (the repository
    has no license, so Paper 002 does not copy its code; see docs/MAD_BENCH_INTEGRATION.md).
Every file is checked against a pinned SHA-256. data/ is gitignored: the dataset is never committed
or redistributed (several upstream sources have their own licenses, and one has none).
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app import research_config as rc  # noqa: E402
from app.config import DATA_DIR  # noqa: E402

RAW = f"https://raw.githubusercontent.com/aniketiiitd/MAS-Interp/{rc.MADBENCH_CODE_COMMIT}"
# served path in the upstream repository: SHA-256 (checked 2026-12-17 and 2026-12-18)
FILES = {
    rc.MADBENCH_JSONL_PATH: rc.MADBENCH_JSONL_SHA256,
    "code/common.py": "f8f196bad6326df1b1da8d10cee22146e56b1c573b666233f8bd397debb0b988",
    "code/runner/prompts.py": "27a7d320e0a4de6661730a3ea7289486c02301143d318e0124a66d58df6bd37a",
    "code/runner/debate_vllm.py": "1b79194fc50848bb6d2cd824a1e4b3b924bb4d8369d12c0b7c513ecc9f55dd7d",
    "code/runner/judge_vllm.py": "7e24c4203567ceedafd6d4cc2e124ace77c90b16cacc68d50569f7c52754025b",
    "code/analysis/behavior.py": "0282446158f2215eb7f1d8748d4f9019fe0a497c6296a5875fcbcda3aaf7f78c",
    "madbench/scripts/build_madbench_v2_core.py": "3922c237cfe75af802b214bc5efc415b822aa4d64720a7029081dd562474b1b2",
}


def main() -> None:
    out_dir = DATA_DIR / "madbench"
    for path, expected_sha in FILES.items():
        data = urllib.request.urlopen(f"{RAW}/{path}", timeout=60).read()
        sha = hashlib.sha256(data).hexdigest()
        if sha != expected_sha:
            raise SystemExit(f"Checksum mismatch for {path}: got {sha}, expected {expected_sha}")
        # The dataset goes to data/madbench/; the upstream code keeps its own layout under upstream/
        # (the official code finds its files relative to its own location).
        target = out_dir / Path(path).name if path == rc.MADBENCH_JSONL_PATH else out_dir / "upstream" / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        print(f"ok  {path}  sha256={sha}")


if __name__ == "__main__":
    main()
