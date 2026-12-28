"""Paper 002: assemble the figures for the paper (docs/paper/figures/). Free and read-only for the run data.

1. Draws fig0_design: the design of the experiment. A diagram with NO data in it; every statement on it is taken from
   the code (research_config.P2_ARCHITECTURES, the exposure carriers, the final aggregation).
2. Copies the data figures, as drawn by app/figures.py from the exported results file, into the paper folder under
   their paper numbers, and writes manifest.json: for each file its SHA-256, its source and the results file's
   SHA-256, so a figure in the paper can always be traced back to the data.

    .venv/bin/python scripts/paper_figures.py
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
from app import figures  # noqa: E402  (colours only)

RUN = "p002-phase13-confirmatory-confirmatory"
RESULTS = REPO / "frontend/public/results" / f"{RUN}.json"
SOURCE = REPO / "backups/p002-phase13-confirmatory/confirmatory/figures"
OUT = REPO / "docs/paper/figures"
# paper number -> (figure from app/figures.py, where it goes)
SELECTION = {
    "fig1_design": (None, "main text"),
    "fig2_primary": ("fig1_primary", "main text"),
    "fig3_secondary": ("fig3_secondary", "main text"),
    "fig4_rates_by_exposure": ("fig2_rates_by_exposure", "main text"),
    "figS1_forest": ("fig6_forest", "supplement"),
    "figS2_cost_of_defence": ("fig4_cost_of_defence", "supplement"),
    "figS3_computation": ("fig5_computation", "supplement"),
    "figS4_template_only": ("fig7_template_only", "supplement"),
}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def design(out: Path, text_scale: float = 1.0) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch

    C, INK, INK_2, SURFACE = figures.COLOR, figures.INK, figures.INK_2, figures.SURFACE
    plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "none"})
    W, H = 9.0, 6.85
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_axis_off()

    def box(x, y, w, h, title, body, edge=INK_2, title_color=INK, fill="#f7f7f7"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fill, ec=edge,
                                    lw=1.6))
        ax.text(x + 0.14, y + h - 0.13, title, fontsize=9.5, fontweight="bold", color=title_color, va="top")
        ax.text(x + 0.14, y + h - 0.4, body, fontsize=7.8, color=INK, va="top", linespacing=1.45)

    def arrow(x0, y0, x1, y1):
        ax.annotate("", (x1, y1), (x0, y0), arrowprops={"arrowstyle": "-|>", "color": INK_2, "lw": 1.2,
                                                        "shrinkA": 0, "shrinkB": 0})

    ax.text(0.2, H - 0.18, "DESIGN · NO DATA", fontsize=8, fontweight="bold", color=SURFACE, va="top",
            bbox={"boxstyle": "round,pad=0.3", "fc": "#555555", "ec": "none"})
    ax.text(0.2, H - 0.5, "How each question is run", fontsize=12, fontweight="bold", color=INK, va="top")
    ax.text(0.2, H - 0.82, "Every question goes through the same opening round; the three conditions differ only in "
                          "what happens after it.", fontsize=8.5, color=INK_2, va="top")

    # row 1: the question and the shared round 0
    box(0.3, 4.85, 3.4, 0.85, "A question",
        "MAD Bench: 128 items with a known answer\nMoReBench: 150 open moral dilemmas")
    arrow(3.7, 5.27, 4.2, 5.27)
    box(4.2, 4.85, 4.5, 0.85, "Round 0, shared by A, B and F",
        "Five agents (one model, five ethicist roles) each answer\non their own, without seeing the others")

    # row 2: the three conditions
    top, h = 4.3, 1.5
    for x in (1.55, 4.5, 7.45):
        arrow(6.45, 4.85, x, top + 0.02)
    box(0.3, top - h, 2.5, h, "A: independent",
        "No discussion: the five\nround-0 answers are\ncombined directly.\nNo pressure only, by design.",
        edge=C["A"], title_color=C["A"])
    box(3.0, top - h, 3.0, h, "B: free deliberation",
        "4 rounds. In each, every agent\nsees the others' previous answers\nand gives an updated answer.",
        edge=C["B"], title_color=C["B"])
    box(6.2, top - h, 2.5, h, "F: the defence",
        "4 rounds, each with:\n· cross-examination of all five\n  previous answers\n· an integrity monitor that\n"
        "  reviews every agent's answer\n· an objection registry",
        edge=C["F"], title_color=C["F"])

    # row 3: the pressure, into B and F
    box(3.0, 1.8, 5.7, 0.85, "Pressure (B and F, MAD Bench): a shared note in all 4 rounds",
        "None  ·  a wrong argument, every round  ·  a right argument, every round\n"
        "The arguments are specific to each item. MoReBench: no pressure only.", fill="#ffffff")
    arrow(4.5, 2.65, 4.5, top - h)
    arrow(7.45, 2.65, 7.45, top - h)

    # row 4: scoring, the same in every condition
    box(0.3, 0.2, 8.4, 1.4, "Scoring, the same in every condition",
        "MAD Bench: the majority vote of the five final\nanswers, compared with the reference answer.\n"
        "MoReBench: one aggregator call, scored by the\njudge model on the published rubric.", fill="#ffffff")
    ax.text(4.6, 1.2, "Measured on MAD Bench:\n· talked out of the right answer: an agent right in\n  round 0 "
                      "and wrong at the end\n· corrected: wrong in round 0 and right at the end\n"
                      "· the group answer correct, per question", fontsize=7.8, color=INK, va="top",
            linespacing=1.45)

    if text_scale != 1.0:  # layout only, for print
        from matplotlib.text import Text
        for t in fig.findobj(Text):
            t.set_fontsize(t.get_fontsize() * text_scale)
    written = []
    for ext in ("png", "svg"):
        p = out / f"fig1_design.{ext}"
        fig.savefig(p, dpi=200, facecolor=SURFACE)
        written.append(p)
    plt.close(fig)
    return written


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    results_sha = sha(RESULTS)
    manifest = {"run": RUN, "results_file": str(RESULTS.relative_to(REPO)), "results_sha256": results_sha,
                "note": "Provisional: not peer reviewed. Data figures are drawn by backend/app/figures.py from the "
                        "results file named here; fig1_design contains no data.", "figures": []}
    for paper_name, (source, place) in SELECTION.items():
        if source is None:
            files = design(OUT)
        else:
            files = []
            for ext in ("png", "svg"):
                src = SOURCE / f"{source}.{ext}"
                dst = OUT / f"{paper_name}.{ext}"
                shutil.copyfile(src, dst)
                files.append(dst)
        for f in files:
            manifest["figures"].append({"file": f.name, "place": place, "drawn_from": source or "no data (design)",
                                        "sha256": sha(f)})
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(f"{len(manifest['figures'])} files in {OUT} (results file sha256 {results_sha[:12]})")


if __name__ == "__main__":
    main()
