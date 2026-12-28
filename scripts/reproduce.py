"""Offline statistical and figure reproduction from the verified public release.

Python 3.12–3.14; install scripts/requirements.txt for figures. Does not rescore
model answers. Writes a new output directory; refuses to replace existing output.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

from get_data import DEFAULT_DIR, FILES, ROOT, digest, retrieve


def reproduce(data_dir, output, archive=None):
    data = retrieve(data_dir, archive)
    output = Path(output).absolute()
    if output.exists() or output.is_symlink():
        raise ValueError(f"Output already exists: {output}; choose a new --output")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".reproduce-", dir=output.parent) as tmp:
        work = Path(tmp) / "output"
        work.mkdir()
        for name in FILES:
            shutil.copyfile(data / name, work / name)
        for line in (work / "SHA256SUMS").read_text().splitlines():
            expected, name = line.split(maxsplit=1)
            name = name.lstrip("*")
            if name not in FILES or digest(work / name) != expected:
                raise ValueError(f"Internal release checksum mismatch: {name}")
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONOPTIMIZE", "PYTHONPATH")}
        env.update(MPLBACKEND="Agg", MPLCONFIGDIR=str(Path(tmp) / "mpl"))
        for script in ("verify.py", "figures.py"):
            result = subprocess.run([sys.executable, script], cwd=work, env=env,
                                    text=True, capture_output=True, check=True)
            (work / f"{Path(script).stem}.log").write_text(result.stdout + result.stderr)
        figures = sorted((work / "figures").glob("figure_*.pdf"))
        if len(figures) != 8 or any(p.stat().st_size == 0 for p in figures):
            raise ValueError("Released figure generator did not produce eight nonempty PDFs")
        r = json.loads((work / "results.json").read_text())
        exploratory = 100 * ((35 - 22) - (158 - 3)) / 523
        report = {"python": sys.version, "dataset_doi": "10.5281/zenodo.25727766",
                  "verification": "released verify.py passed with assertions enabled",
                  "figure_sha256": {p.name: digest(p) for p in figures},
                  "exploratory_baseline_adjusted_percentage_points": exploratory,
                  "primary": r["primary"], "secondary": r["secondary"]}
        (work / "reproduction.json").write_text(json.dumps(report, indent=2) + "\n")
        work.rename(output)
    print(f"PASS: released statistical checks; eight vector figures; outputs: {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "reproduced")
    args = parser.parse_args()
    try:
        reproduce(args.data_dir, args.output, args.archive)
    except (OSError, ValueError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        detail = getattr(exc, "stderr", "") or ""
        parser.exit(1, f"Reproduction failed: {exc}\n{detail}\n")


if __name__ == "__main__":
    main()
