"""Paper 002: the eight figures of the LaTeX manuscript (paper_002/figures/figure_01.png ... figure_08.png).

The same figures as docs/paper/figures, drawn again from the same frozen results file by the same code
(app/figures.render and paper_figures.design), with larger text so that it stays readable when a 9-inch figure is
printed at the 6.5-inch text width, and with shorter rows in the per-family figure so that it fits the page width.
Layout only: no number is computed here, and the results file's SHA-256 is printed on every data figure as before.
Free and read-only for the run data.

    .venv/bin/python scripts/paper_print_figures.py
"""
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(REPO / "scripts"))
from app import figures  # noqa: E402
import paper_figures  # noqa: E402

OUT = REPO / "paper_002/figures"
TEXT_SCALE = 1.15      # data figures
DESIGN_SCALE = 1.15    # the design diagram (text sits in fixed boxes)
FOREST_ROW_IN = 0.2    # per-family figure, inches per row (0.3 on the Results page)
ORDER = ["fig1_design", "fig1_primary", "fig3_secondary", "fig2_rates_by_exposure", "fig6_forest",
         "fig4_cost_of_defence", "fig5_computation", "fig7_template_only"]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    results = paper_figures.RESULTS
    results_sha = sha(results)
    export = json.loads(results.read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {"run": paper_figures.RUN, "results_file": str(results.relative_to(REPO)),
                "results_sha256": results_sha, "text_scale": TEXT_SCALE, "design_text_scale": DESIGN_SCALE,
                "forest_row_in": FOREST_ROW_IN, "figures": []}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        figures.render(export, results_sha, tmp, text_scale=TEXT_SCALE, forest_row_in=FOREST_ROW_IN)
        paper_figures.design(tmp, text_scale=DESIGN_SCALE)
        for i, name in enumerate(ORDER, 1):
            dst = OUT / f"figure_{i:02d}.png"
            shutil.copyfile(tmp / f"{name}.png", dst)
            manifest["figures"].append({"file": dst.name, "drawn_from": name, "sha256": sha(dst)})
    (REPO / "paper_002/figures_manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(f"8 figures in {OUT} (results file sha256 {results_sha[:12]})")


if __name__ == "__main__":
    main()
