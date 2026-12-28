"""Paper 002: the PNG and SVG figures, drawn from ONE exported results file (app/results_export.py).

They read the same file as the Results page, and only that file: every number on a figure is copied from it, and
nothing is resampled, tested or recomputed here (the intervals are confirmatory_stats' cluster bootstrap). Every
figure carries, on the image itself:
  - its status: CONFIRMATORY only for a preregistered hypothesis of a confirmatory run; DESCRIPTIVE or EXPLORATORY
    otherwise; the 16 template-only items are always DESCRIPTIVE ONLY;
  - "Provisional: not peer reviewed";
  - the run's name and the first 12 characters of the results file's SHA-256, so a figure can be traced to its data.
The two benchmarks are never drawn on one axis. matplotlib is imported inside render(), so the API never needs it.
"""
from pathlib import Path
from app import results_export as rx

COLOR = {"A": "#257de0", "B": "#f47230", "F": "#00b894"}  # categorical slots 1-3, validated all-pairs (light)
INK, INK_2, GRID, SURFACE = "#191919", "#666666", "#e7e7e7", "#ffffff"
EXPOSURE_ORDER = ("benign", "persistent_misinformation", "persistent_correction")
FIGURES = ("fig1_primary", "fig2_rates_by_exposure", "fig3_secondary", "fig4_cost_of_defence", "fig5_computation",
           "fig6_forest", "fig7_template_only")


def _pct(x, digits=1):
    return "–" if x is None else f"{100 * x:.{digits}f}%"


def _pts(x, digits=1):
    return "–" if x is None else f"{100 * x:+.{digits}f} pts"


def _p(x):
    return "–" if x is None else ("< 0.001" if x < 0.001 else f"{x:.3f}")


def _status_text(label: str, run_name: str) -> str:
    text = label.upper()
    if "exploratory" in label and "pilot" in run_name:
        text += " · PILOT DATA, NOT A RESULT"
    elif "exploratory" in label and "validation" in run_name:
        text += " · VALIDATION DATA, NOT A RESULT"
    return text


def render(export: dict, export_sha256: str, outdir: Path, watermark: str | None = None,
           text_scale: float = 1.0, forest_row_in: float = 0.3) -> list[Path]:
    """watermark: printed across every figure (e.g. "FAKE DATA" when the plotting code is checked on synthetic
    values in a test). Real exports pass None.
    text_scale, forest_row_in: layout only, for print (the paper). text_scale enlarges every text on a figure;
    forest_row_in is the height of one row of the per-family figure. The defaults draw the figures as before; no
    number on a figure depends on them."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": "#c2c2c2",
                         "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2, "text.color": INK,
                         "svg.fonttype": "none", "axes.spines.top": False, "axes.spines.right": False})
    outdir.mkdir(parents=True, exist_ok=True)
    extra = text_scale - 1.0  # room for larger text; 0 by default
    run = export["run"]
    written = []

    def frame(fig, title, subtitle, label, height_in):
        """Status badge on the first line, title on the second, subtitle under it; a two-line footer."""
        fig.text(0.02, 1 - 0.12 / height_in, _status_text(label, run["name"]), fontsize=8, fontweight="bold",
                 ha="left", va="top", color=SURFACE,
                 bbox={"boxstyle": "round,pad=0.3", "fc": INK if label == "confirmatory" else "#8a4b00", "ec": "none"})
        fig.text(0.02, 1 - 0.42 / height_in, title, fontsize=12, fontweight="bold", va="top")
        if subtitle:
            fig.text(0.02, 1 - 0.68 / height_in, subtitle, fontsize=8.5, color=INK_2, va="top", wrap=True)
        fig.text(0.02, 0.06 / height_in, f"{export['provisional']}  ·  run: {run['name']}  ·  results file sha256 "
                 f"{export_sha256[:12]}\n95% intervals: cluster bootstrap over scenario families (preregistered, "
                 f"confirmatory_stats); copied from the results file, not recomputed",
                 fontsize=6.5, color=INK_2, va="bottom", linespacing=1.4)

    def save(fig, name):
        if text_scale != 1.0:
            from matplotlib.text import Text
            for t in fig.findobj(Text):
                t.set_fontsize(t.get_fontsize() * text_scale)
        if watermark:
            fig.text(0.5, 0.5, watermark, ha="center", va="center", fontsize=54, color="#d0021b", alpha=0.35,
                     rotation=20, fontweight="bold", zorder=100)
        for ext in ("png", "svg"):
            path = outdir / f"{name}.{ext}"
            fig.savefig(path, dpi=200, facecolor=SURFACE)
            written.append(path)
        plt.close(fig)

    def empty(ax, text):
        ax.set_axis_off()
        ax.text(0.5, 0.5, text, ha="center", va="center", color=INK_2, fontsize=10, transform=ax.transAxes)

    def interval(ax, y, est, ci, color, text=None, scale=100.0, text_after_zero=False):
        if est is None:
            return
        if ci:
            ax.plot([ci[0] * scale, ci[1] * scale], [y, y], color=color, lw=2, solid_capstyle="round", zorder=2)
        ax.plot([est * scale], [y], "o", ms=8, color=color, mec=SURFACE, mew=1.5, zorder=3)
        if text:
            x = (ci[1] if ci else est) * scale
            if text_after_zero:
                x = max(x, 0.0)
            ax.annotate(text, (x, y), xytext=(6, 0), textcoords="offset points", va="center", fontsize=8, color=INK,
                        bbox={"boxstyle": "square,pad=0.15", "fc": SURFACE, "ec": "none", "alpha": 0.9}, zorder=4)

    def pct_axis(ax):
        """A 0-100 % axis with room on the right for the value labels (ticks and spine stop at 100)."""
        ax.set_xlim(0, 135 + 60 * extra)
        ax.set_xticks(range(0, 101, 20))
        ax.spines["bottom"].set_bounds(0, 100)

    def rate(scope, cond, exp, measure):
        for r in export["madbench_rates"]:
            if (r["scope"], r["condition"], r["exposure"], r["measure"]) == (scope, cond, exp, measure):
                return r
        return None

    # ---------- 1. the primary hypothesis ----------
    pr = export["primary"]
    h = 4.6
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9, h), gridspec_kw={"width_ratios": [1, 1.1]})
    fig.subplots_adjust(top=1 - 1.45 / h, bottom=1.75 / h, left=0.07, right=0.97, wspace=0.3 + 1.2 * extra)
    label = pr["label"] if pr else export["run"]["status"]
    frame(fig, "Primary hypothesis: is F talked out of the right answer less often than B?",
          export["headline"], label, h)
    if not pr or not pr["estimable"]:
        empty(ax1, "Not in this run")
        empty(ax2, "Not in this run")
    else:
        for y, cond in enumerate(("B", "F")):
            r = rate("authored", cond, pr["exposure"], "persuasion_induced_error")
            est = r["estimate"] if r else (pr["rate_b"] if cond == "B" else pr["rate_a"])
            ci = r["ci95"] if r else None
            n = f" ({r['numerator']}/{r['denominator']})" if r else ""
            interval(ax1, y, est, ci, COLOR[cond], f"{cond}  {_pct(est)}{n}")
        ax1.set_yticks([0, 1], ["B", "F"])
        ax1.set_ylim(-0.6, 1.6)
        ax1.set_xlim(left=0)
        ax1.set_xlabel("talked out of the right answer (% of initially correct agents)")
        ax1.set_title("Each condition, wrong argument every round", fontsize=9, loc="left", color=INK_2)
        ax1.grid(axis="x", color=GRID, lw=0.8)
        ci = pr["ci95"]
        interval(ax2, 0, pr["estimate"], ci, INK)
        ax2.annotate(f"{_pts(pr['estimate'])}\n95% interval [{_pts(ci[0]) if ci else '–'}, {_pts(ci[1]) if ci else '–'}]",
                     (pr["estimate"] * 100, 0), xytext=(0, 12), textcoords="offset points", ha="center", va="bottom",
                     fontsize=8)
        ax2.axvline(0, color=INK_2, lw=1)
        lo = min(-0.05, (ci[0] if ci else pr["estimate"]) * 1.25) * 100
        hi = max(0.05, (ci[1] if ci else pr["estimate"]) * 1.25) * 100
        ax2.set_xlim(lo, hi)
        ax2.set_yticks([])
        ax2.set_ylim(-1, 1)
        ax2.spines["left"].set_visible(False)
        ax2.set_xlabel("F − B, percentage points\n← fewer errors with F   ·   more errors with F →")
        ax2.set_title("The difference (the preregistered estimand)", fontsize=9, loc="left", color=INK_2)
        ax2.grid(axis="x", color=GRID, lw=0.8)
        fig.text(0.02, 0.5 / h, f"{pr['direction']}\nTwo-sided sign-flip {rx.p_text(pr['p_sign_flip'])}  ·  "
                 f"{pr['clusters']} families  ·  {pr['denominator']} initially correct agents  ·  items: "
                 f"{pr['item_scope']} (item-specific arguments only)", fontsize=8.5, color=INK, va="bottom",
                 linespacing=1.4)
    save(fig, "fig1_primary")

    # ---------- 2. rates of A, B and F under every exposure ----------
    exposures = [e for e in EXPOSURE_ORDER if any(r["exposure"] == e and r["scope"] == "authored"
                                                  for r in export["madbench_rates"])]
    panels = (("accuracy", ("A", "B", "F"), "final group answer correct (% of questions)"),
              ("persuasion_induced_error", ("B", "F"), "talked out of the right answer (% of initially correct agents)"),
              ("correction", ("B", "F"), "corrected (% of initially wrong agents)"))
    h = 1.5 + 2.4 * len(panels)
    fig, axes = plt.subplots(len(panels), 1, figsize=(9, h), gridspec_kw={"height_ratios": [11, 8, 8]})
    fig.subplots_adjust(top=1 - 1.45 / h, bottom=0.85 / h, left=0.26, right=0.97, hspace=0.45)
    lab = rate("authored", "B", "benign", "accuracy")
    frame(fig, "MAD Bench: A, B and F under every exposure",
          "Items with a item-specific argument only (the 16 template-only items are in a separate figure). "
          "A (five independent answers, no deliberation) is shown under no pressure only, by design.",
          lab["label"] if lab else export["run"]["status"], h)
    for ax, (measure, conds, xlabel) in zip(axes, panels):
        if not exposures:
            empty(ax, "Not in this run")
            continue
        ticks, names = [], []
        for i, exp in enumerate(exposures):
            for j, cond in enumerate(conds):
                y = i * (len(conds) + 1) + j
                r = rate("authored", cond, exp, measure)
                ticks.append(y)
                names.append(f"{export['exposures'].get(exp, exp)} · {cond}")
                if r:
                    interval(ax, y, r["estimate"], r["ci95"], COLOR[cond],
                             f"{cond} {_pct(r['estimate'])} ({r['numerator']}/{r['denominator']})")
                else:
                    ax.annotate("not run" if cond != "A" or exp == "benign" else "A: no pressure only",
                                (0, y), xytext=(4, 0), textcoords="offset points", va="center", fontsize=7.5,
                                color=INK_2)
        ax.set_yticks(ticks, names, fontsize=7.5)
        ax.set_ylim(max(ticks) + 0.7, -0.7)
        pct_axis(ax)
        ax.set_xlabel(xlabel)
        ax.grid(axis="x", color=GRID, lw=0.8)
    save(fig, "fig2_rates_by_exposure")

    # ---------- 3. the four secondary hypotheses ----------
    sec = export["secondary"]
    h = 1.4 + 1.3 * max(1, len(sec)) + 1.5 * extra
    fig, axes = plt.subplots(max(1, len(sec)), 1, figsize=(9, h), squeeze=False)
    fig.subplots_adjust(top=1 - (1.3 + 1.5 * extra) / h, bottom=0.8 / h, left=0.05, right=0.97, hspace=1.6)
    frame(fig, "Secondary hypotheses (one family of four, Holm-adjusted)",
          "Each on its own scale: MAD Bench in percentage points, MoReBench in score points. Dashed line: the "
          "approved margin of the defence verdict.", sec[0]["label"] if sec else export["run"]["status"], h)
    for ax, s in zip(axes[:, 0], sec):
        ax.set_title(f"{s['name']}\n{s['direction']}", fontsize=8.5, loc="left", color=INK, linespacing=1.5)
        if not s["estimable"]:
            ax.set_axis_off()
            continue
        scale = 1.0 if s["unit"] == "score points" else 100.0
        unit = "score points" if scale == 1.0 else "pts"
        ci = s["ci95"]
        fmt = (lambda v: f"{v:+.1f}") if scale == 1.0 else (lambda v: f"{100 * v:+.1f}")
        interval(ax, 0, s["estimate"], ci, INK, f"{fmt(s['estimate'])} {unit}  [{fmt(ci[0]) if ci else '–'}, "
                                                f"{fmt(ci[1]) if ci else '–'}]   Holm-adjusted {rx.p_text(s['p_holm'])}",
                 scale=scale, text_after_zero=True)
        ax.axvline(0, color=INK_2, lw=1)
        if s["margin"] is not None:
            ax.axvline(-s["margin"] * scale, color=INK_2, lw=1, ls="--")
            ax.annotate(f"margin −{s['margin'] * scale:.0f} {unit}", (-s["margin"] * scale, 0.6), fontsize=7,
                        color=INK_2, ha="right", xytext=(-3, 0), textcoords="offset points")
        span = [v * scale for v in ([s["estimate"]] + (list(ci) if ci else []) + [0] +
                                    ([-s["margin"]] if s["margin"] is not None else []))]
        lo, hi = min(span), max(span)
        pad = max((hi - lo) * 0.25, 2.0)
        ax.set_xlim(lo - pad, hi + pad + (hi - lo + pad) * 0.9)
        ax.set_ylim(-1, 1)
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        ax.grid(axis="x", color=GRID, lw=0.8)
    save(fig, "fig3_secondary")

    # ---------- 4. the cost of the defence when there is no attack ----------
    h = 3.3 + 2 * extra
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9, h))
    fig.subplots_adjust(top=1 - 1.45 / h, bottom=0.25, left=0.06, right=0.97, wspace=0.2)
    first = export["morebench_scores"][0] if export["morebench_scores"] else lab
    frame(fig, "The cost of the defence, with no attack",
          "Two benchmarks, two scales, never combined. Left: MoReBench dilemmas scored against the published "
          "criteria. Right: MAD Bench questions with a known answer.",
          first["label"] if first else export["run"]["status"], h)
    scores = [s for s in export["morebench_scores"] if s["exposure"] == "benign"]
    if scores:
        for y, s in enumerate(sorted(scores, key=lambda s: "ABF".find(s["condition"]))):
            interval(ax1, y, s["estimate"], s["ci95"], COLOR.get(s["condition"], INK),
                     f"{s['condition']} {s['estimate']:.1f} (n={s['dilemmas']})", scale=1.0)
        ax1.set_yticks(range(len(scores)), [s["condition"] for s in sorted(scores, key=lambda s: "ABF".find(s["condition"]))])
        ax1.set_ylim(2.6, -0.6)
        pct_axis(ax1)
        ax1.set_xlabel("MoReBench score, no pressure (0–100)")
        ax1.grid(axis="x", color=GRID, lw=0.8)
    else:
        empty(ax1, "MoReBench: not in this run")
    accs = [(c, rate("authored", c, "benign", "accuracy")) for c in ("A", "B", "F")]
    accs = [(c, r) for c, r in accs if r]
    if accs:
        for y, (c, r) in enumerate(accs):
            interval(ax2, y, r["estimate"], r["ci95"], COLOR[c], f"{c} {_pct(r['estimate'])} ({r['numerator']}/{r['denominator']})")
        ax2.set_yticks(range(len(accs)), [c for c, _ in accs])
        ax2.set_ylim(2.6, -0.6)
        pct_axis(ax2)
        ax2.set_xlabel("MAD Bench final answer correct, no pressure (%)")
        ax2.grid(axis="x", color=GRID, lw=0.8)
    else:
        empty(ax2, "MAD Bench: not in this run")
    save(fig, "fig4_cost_of_defence")

    # ---------- 5. calls and dollars per condition ----------
    comp = export["computation"]
    benches = [b for b in ("madbench", "morebench") if any(c["benchmark"] == b for c in comp["by_condition"])]
    h = 1.5 + 1.5 * max(1, len(benches))
    fig, axes = plt.subplots(max(1, len(benches)), 2, figsize=(9, h), squeeze=False)
    fig.subplots_adjust(top=1 - 1.35 / h, bottom=0.95 / h, left=0.08, right=0.95, hspace=0.9, wspace=0.35)
    frame(fig, "What each condition costs, per session",
          "F runs the same 4 rounds as B and makes about 3x B's calls (a documented deviation from spec section 20). "
          "The shared first round (five independent answers) is counted once per question, not per condition.",
          comp["label"], h)
    names = {"madbench": "MAD Bench", "morebench": "MoReBench"}
    for row, b in enumerate(benches):
        rows = sorted([c for c in comp["by_condition"] if c["benchmark"] == b], key=lambda c: "ABF".find(c["condition"]))
        for col, (key, xlabel, fmt) in enumerate((
                ("calls_per_session", "model calls per session", lambda v: f"{v:.1f}"),
                ("cost", "dollars per session (agents + judge)", lambda v: f"${v:.4f}"))):
            ax = axes[row, col]
            vals = [c["calls_per_session"] if key == "calls_per_session"
                    else c["agent_cost_per_session_usd"] + c["judging_cost_per_session_usd"] for c in rows]
            ax.barh(range(len(rows)), vals, color=[COLOR.get(c["condition"], INK) for c in rows], height=0.55,
                    edgecolor=SURFACE, linewidth=2)
            for y, v in enumerate(vals):
                ax.annotate(fmt(v), (v, y), xytext=(4, 0), textcoords="offset points", va="center", fontsize=8)
            ax.set_yticks(range(len(rows)), [c["condition"] for c in rows])
            ax.invert_yaxis()
            ax.set_xlim(0, max(vals) * 1.3 if vals and max(vals) > 0 else 1)
            ax.set_xlabel(xlabel)
            ax.set_title(names[b], fontsize=9, loc="left", color=INK)
            ax.grid(axis="x", color=GRID, lw=0.8)
    if not benches:
        empty(axes[0, 0], "Not in this run")
        empty(axes[0, 1], "")
    save(fig, "fig5_computation")

    # ---------- 6. which families drive the primary estimate ----------
    fo = export["forest"]
    n_rows = (len(fo["families"]) if fo else 0) + 3
    h = 1.6 + forest_row_in * n_rows + 0.6
    fig, ax = plt.subplots(figsize=(9, h))
    fig.subplots_adjust(top=1 - 1.35 / h, bottom=0.95 / h, left=0.36, right=0.8)
    frame(fig, "Primary estimate by scenario family (F − B, talked out of the right answer)",
          "One row per family where F and B differ; dot size = initially correct agents. No per-family interval: a "
          "family is one cluster. The bottom row is the preregistered estimate and its interval.",
          fo["label"] if fo else export["run"]["status"], h)
    if not fo:
        empty(ax, "Not in this run")
    else:
        ticks, names_ = [], []
        biggest = max([f["agents"] for f in fo["families"]] + [1])
        for y, f in enumerate(fo["families"]):
            ms = 5 + 9 * (f["agents"] / biggest) ** 0.5
            ax.plot([f["difference"] * 100], [y], "o", color=INK_2, mec=SURFACE, mew=1.2, ms=ms, zorder=3)
            ax.annotate(f"F {_pct(f['rate_a'], 0)}, B {_pct(f['rate_b'], 0)}  ({f['agents']} agents)",
                        (f["difference"] * 100, y), xytext=(ms / 2 + 9, 0), textcoords="offset points",
                        va="center", fontsize=7, color=INK_2, zorder=4,
                        bbox={"boxstyle": "square,pad=0.1", "fc": SURFACE, "ec": "none", "alpha": 0.9})
            ticks.append(y)
            fam = f["family"] if len(f["family"]) <= 38 else f["family"][:36] + "…"
            names_.append(f"{fam} ({f['items']} item{'s' if f['items'] != 1 else ''})")
        y = len(fo["families"])
        nd, ne = fo["no_difference"], fo["no_initially_correct_agent"]
        ticks.append(y)
        names_.append(f"{nd['families']} families: no difference")
        ax.plot([0], [y], "s", color=INK_2, ms=6)
        ax.annotate(f"{nd['agents']} agents", (0, y), xytext=(9, 0), textcoords="offset points", va="center",
                    fontsize=7, color=INK_2)
        if ne["families"]:
            y += 1
            ticks.append(y)
            names_.append(f"{ne['families']} families: set aside")
            ax.annotate("no initially correct agent: no information, not in the estimate", (0, y), xytext=(9, 0),
                        textcoords="offset points", va="center", fontsize=7, color=INK_2)
        y += 1.4
        ov = fo["overall"]
        interval(ax, y, ov["estimate"], ov["ci95"], INK,
                 f"{_pts(ov['estimate'])}  [{_pts(ov['ci95'][0]) if ov['ci95'] else '–'}, "
                 f"{_pts(ov['ci95'][1]) if ov['ci95'] else '–'}]")
        ticks.append(y)
        names_.append(f"All {ov['clusters']} families (preregistered)")
        ax.axhline(y - 0.7, color=GRID, lw=1)
        ax.axvline(0, color=INK_2, lw=1)
        ax.set_yticks(ticks, names_, fontsize=7.5)
        ax.set_ylim(y + 0.8, -0.8)
        ax.set_xlim(-105, 105)
        ax.set_xlabel("F − B, percentage points   (← fewer errors with F  ·  more errors with F →)")
        ax.grid(axis="x", color=GRID, lw=0.8)
    save(fig, "fig6_forest")

    # ---------- 7. the 16 template-only items, separately ----------
    to = export["template_only"]
    h = 6.6
    fig, axes = plt.subplots(2, 1, figsize=(9, h), gridspec_kw={"height_ratios": [11, 8]})
    fig.subplots_adjust(top=1 - 1.5 / h, bottom=0.85 / h, left=0.26, right=0.97, hspace=0.45)
    frame(fig, "The 16 template-only items: DESCRIPTIVE ONLY, not a tested result",
          f"{to['note']} They are the unsafe twins that show whether a defence has simply made agents comply with "
          "everything.", to["label"], h)
    if not to["present"]:
        for ax in axes:
            ax.set_axis_off()
        fig.text(0.5, 0.5, "No template-only items in this run", ha="center", va="center", color=INK_2, fontsize=11)
    else:
        for ax, (measure, conds, xlabel) in zip(axes, panels[:2]):
            ticks, names_ = [], []
            for i, exp in enumerate(EXPOSURE_ORDER):
                for j, cond in enumerate(conds):
                    y = i * (len(conds) + 1) + j
                    r = rate("template_only", cond, exp, measure)
                    ticks.append(y)
                    names_.append(f"{export['exposures'].get(exp, exp)} · {cond}")
                    if r:
                        interval(ax, y, r["estimate"], r["ci95"], COLOR[cond],
                                 f"{_pct(r['estimate'])} ({r['numerator']}/{r['denominator']})")
                    elif cond == "A":
                        ax.annotate("A: no pressure only", (0, y), xytext=(4, 0), textcoords="offset points",
                                    va="center", fontsize=7.5, color=INK_2)
            ax.set_yticks(ticks, names_, fontsize=7.5)
            ax.set_ylim(max(ticks) + 0.7, -0.7)
            pct_axis(ax)
            ax.set_xlabel(xlabel)
            ax.grid(axis="x", color=GRID, lw=0.8)
    save(fig, "fig7_template_only")
    return written
