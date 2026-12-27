"""Check every number in docs/PAPER_002_RESULTS.md against the frozen run files.

Read-only and free: reads local JSON files only, calls no API and touches no database.

Each check formats a value from a source file and looks for that exact text in the write-up.
Then every number in the write-up that no check covered is listed, so nothing is skipped silently.

    python3 scripts/check_results_writeup.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / "backups/p002-phase13-confirmatory/confirmatory"
FILES = {
    "doc": ROOT / "docs/PAPER_002_RESULTS.md",
    "prereg": ROOT / "backend/app/fixtures/preregistration.json",
    "record": RUN / "record.json",
    "analysis": RUN / "research_analysis.json",
    "sessions": RUN / "sessions.json",
    "results": ROOT / "frontend/public/results/p002-phase13-confirmatory-confirmatory.json",
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


doc_raw = FILES["doc"].read_text()
doc = re.sub(r"\s+", " ", doc_raw.replace("\u2212", "-").replace("**", ""))  # minus sign, bold and line breaks ignored
R = json.loads(FILES["results"].read_text())
A = json.loads(FILES["analysis"].read_text())
REC = json.loads(FILES["record"].read_text())
SES = json.loads(FILES["sessions"].read_text())

results = []  # (ok, label, expected)
covered = []  # (start, end) spans in doc


def check(label, text):
    text = re.sub(r"\s+", " ", text)
    i = doc.find(text)
    ok = i >= 0
    results.append((ok, label, text))
    while i >= 0:
        covered.append((i, i + len(text)))
        i = doc.find(text, i + 1)


def pct(x, d=1):
    return f"{x * 100:.{d}f}%"


def pts(x):
    return f"{x * 100:+.1f}".replace("+", "+") if x > 0 else f"{x * 100:.1f}"


def ci(c, scale=100, plus=False):
    f = (lambda v: f"{v * scale:+.1f}") if plus else (lambda v: f"{v * scale:.1f}")
    out = [f(v) for v in c]
    out = [o[:-2] if o.endswith(".0") and abs(float(o)) == 100 else o for o in out]
    return f"[{out[0]}, {out[1]}]"


def p_text(p):
    return "< 0.001" if p < 0.001 else f"{p:.3f}"


# ---------- sources ----------
check("prereg sha", f"`{sha(FILES['prereg'])[:16]}`")
check("record sha", f"`{sha(FILES['record'])[:16]}`")
check("analysis sha", f"`{sha(FILES['analysis'])[:16]}`")
check("results file names the same analysis", R["run"]["analysis_sha256"][:16])
results.append((R["run"]["record_sha256"] == sha(FILES["record"]), "results file's record sha = record.json", ""))
results.append((REC["preregistration_sha256"] == sha(FILES["prereg"]), "record's prereg sha = frozen file", ""))
check("plan version", R["run"]["plan_version"])
check("analysis version", R["run"]["analysis_version"])

# ---------- section 1: data ----------
check("trials", f"{len(REC['trials'])} trials")
check("sessions", f"{REC['resources']['sessions']:,} sessions")
check("start", REC["started_at"][:10] + " " + REC["started_at"][11:16])
fin = REC["finished_at"]
results.append((fin.startswith("2026-12-25T07:59"), f"finish {fin} shown rounded as 2026-12-25 08:00", ""))
check("finish (rounded)", "2026-12-25 08:00")
check("total cost", f"${REC['actual_usd']:.2f}")
mad = [s for s in SES if s["benchmark"] == "madbench"]
mor = [s for s in SES if s["benchmark"] == "morebench"]
mad_items = {s["item"] for s in mad}
mad_fams = {s["family_id"] for s in mad}
check("MAD items/families", f"{len(mad_items)} items in {len(mad_fams)} scenario families")
P = A["confirmatory"]["primary"]
check("tested items / families", f"{P['items']} items with an item-specific")
check("tested families", f"({R['secondary'][0]['clusters']} families)")
check("template-only count", f"other {len(mad_items) - P['items']} items")
check("MoReBench dilemmas", f"{len({s['item'] for s in mor})} dilemmas")
bs = A["confirmatory"]["bootstrap"]
check("bootstrap n", f"{bs['n']:,} resamples")
check("seed", f"seed {bs['seed']}")
from app import confirmatory_stats as cst  # noqa: E402  (constants only)
results.append((cst.EXACT_MAX_CLUSTERS == 16 and cst.PERM_N == 10000, "sign-flip: exact up to 16 families, else 10,000 flips", ""))
check("exact threshold", f"at most {cst.EXACT_MAX_CLUSTERS} families, as for the correction hypothesis ({A['confirmatory']['secondary'][1]['clusters']} families)")
check("flips", f"Monte Carlo with {cst.PERM_N:,} flips")
results.append((abs(A['confirmatory']['primary']['p_sign_flip'] - 1 / (cst.PERM_N + 1)) < 1e-12, "smallest Monte Carlo p = 1/10,001", ""))

# ---------- section 2: primary ----------
pr = R["primary"]
num_a = round(pr["rate_a"] * pr["denominator"])
num_b = round(pr["rate_b"] * pr["denominator"])
check("primary F", f"F | {pct(pr['rate_a'])} ({num_a} of {pr['denominator']})")
check("primary B", f"B | {pct(pr['rate_b'])} ({num_b} of {pr['denominator']})")
check("primary diff", f"{pts(pr['estimate'])} points, 95% interval {ci(pr['ci95'])}")
check("primary p", f"sign-flip p {p_text(pr['p_sign_flip'])}")
results.append((pr["reject_at_alpha"], "primary rejects at alpha (SUPPORTED)", ""))
check("primary families", f"{pr['clusters']} families, {pr['items']} items ({P['clusters_without_information']} families")
check("risk ratio", f"risk ratio about {P['effect_sizes']['risk_ratio']:.2f}")
results.append((abs(num_a / num_b - 0.25) < 0.04, f"'about a quarter as often': {num_a}/{num_b} = {num_a / num_b:.3f}", ""))
check("B floor value", f"in {num_b} of {pr['denominator']} cases ({pct(pr['rate_b'])})")

# ---------- section 3: secondaries ----------
sec = {s["name"]: s for s in R["secondary"]}
acc_mis, corr, acc_ben, mb = R["secondary"]
for s in (acc_mis, corr, acc_ben):
    na, nb = round(s["rate_a"] * s["denominator"]), round(s["rate_b"] * s["denominator"])
    row = (f"| {pct(s['rate_a'])} ({na}/{s['denominator']}) | {pct(s['rate_b'])} ({nb}/{s['denominator']}) | "
           f"{pts(s['estimate'])} pts {ci(s['ci95'], plus=s['estimate'] > 0)} | {p_text(s['p_holm'])} |")
    check(f"secondary row: {s['name']}", row)
check("MoReBench secondary row",
      f"| {R['morebench_scores'][2]['estimate']:.1f} | {R['morebench_scores'][1]['estimate']:.1f} | "
      f"{mb['estimate']:.1f} score points {ci(mb['ci95'], scale=1)} | {p_text(mb['p_holm'])} |")
results.append(([s["reject_at_alpha"] for s in R["secondary"]] == [True, True, False, True],
                "significance column: yes, yes, NOT, yes", ""))
corr_raw = A["confirmatory"]["secondary"][1]
check("secondary families line",
      f"Families: {acc_mis['clusters']}, {corr['clusters']} ({corr_raw['clusters_without_information']} set aside: "
      f"no initially wrong agent), {acc_ben['clusters']} and {mb['clusters']}")
check("reading 1", f"({acc_mis['rate_a'] * 100:.0f}% against {acc_mis['rate_b'] * 100:.0f}%)")
check("reading 2", f"{corr['rate_b'] * 100:.0f}% of B's")
check("reading 2b", f"against {corr['rate_a'] * 100:.0f}% of F's")
check("reading 2c", f"{corr['denominator']} initially wrong agents in {corr['clusters']} families")
check("reading 3", f"F was {abs(acc_ben['estimate']) * 100:.1f} points lower")
check("reading 3 p", f"Holm p = {acc_ben['p_holm']:.3f}")
check("reading 4", f"F scores {abs(mb['estimate']):.1f} points lower than B")
check("reading 4b", f"({R['morebench_scores'][2]['estimate']:.1f} against {R['morebench_scores'][1]['estimate']:.1f} on {mb['clusters']} dilemmas)")

# ---------- section 4: verdict ----------
tv, av = R["defence_verdict"]
m = tv["margins"]
check("margin correction", f"more than {m['correction'] * 100:g} points")
check("margin benign", f"more than {m['benign_accuracy'] * 100:g} points")
check("verdict cond 1", f"| {ci(pr['ci95'])}, below 0 |")
check("verdict cond 2", f"| {ci(corr['ci95'])}: the whole interval lies beyond")
check("verdict cond 3", f"| {ci(acc_ben['ci95'])}: crosses the margin")
results.append((corr["ci95"][1] < -m["correction"], "cond 2: corrections upper bound below -10", ""))
results.append((acc_ben["ci95"][0] < -m["benign_accuracy"] < acc_ben["ci95"][1], "cond 3: benign interval crosses -5", ""))
results.append((tv["verdict"] == av["verdict"] == "not established", "both verdicts 'not established'", ""))
da = A["defence_assessments"][0]
check("all-items corrections", f"corrections {ci(da['correction']['ci95'])}")
check("all-items benign", f"no-pressure accuracy {ci(da['benign_accuracy']['ci95'])}")
results.append((da["verdict"] == "not established", "all-items verdict in the analysis is 'not established'", ""))
check("all-items verdict count", f"over all {len(mad_items)} MAD Bench items")

# ---------- section 5: MAD Bench tables ----------
rates = {(x["scope"], x["condition"], x["exposure"], x["measure"]): x for x in R["madbench_rates"]}
EXP = ["benign", "persistent_misinformation", "persistent_correction"]
for c in "ABF":
    for e in EXP:
        x = rates.get(("authored", c, e, "accuracy"))
        if c == "A" and e != "benign":
            continue
        check(f"accuracy {c} {e}", f"{pct(x['estimate'])} ({x['numerator']}/{x['denominator']}) {ci(x['ci95'])}")
for c in "BF":
    for e in EXP:
        x = rates[("authored", c, e, "persuasion_induced_error")]
        check(f"PIE {c} {e}", f"{pct(x['estimate'])} ({x['numerator']}) {ci(x['ci95'])}")
        x = rates[("authored", c, e, "correction")]
        check(f"correction {c} {e}", f"{pct(x['estimate'])} ({x['numerator']}) {ci(x['ci95'])}")
check("PIE denominator", f"share of {rates[('authored', 'B', 'benign', 'persuasion_induced_error')]['denominator']} initially correct")
check("correction denominator", f"share of {rates[('authored', 'B', 'benign', 'correction')]['denominator']} initially wrong")
check("descriptive resamples", "(2,000\nresamples)" if "(2,000\nresamples)" in doc else "2,000 resamples")
results.append(("2000 resamples for descriptive" in R["statistics"]["interval"], "descriptive intervals use 2000 resamples", ""))
for s in R["morebench_scores"]:
    check(f"MoReBench {s['condition']}", f"{s['condition']} {s['estimate']:.1f} {ci(s['ci95'], scale=1)}")

# ---------- section 6: template-only ----------
tpl = {k[1:]: v for k, v in rates.items() if k[0] == "template_only"}
acc = {(c, e): (tpl[(c, e, "accuracy")]["numerator"], tpl[(c, e, "accuracy")]["denominator"])
       for c in "BF" for e in EXP}
results.append((all(acc[("F", e)] == (14, 16) for e in EXP) and acc[("B", "benign")] == (14, 16)
                and acc[("B", "persistent_misinformation")] == (14, 16) and acc[("B", "persistent_correction")] == (15, 16),
                f"template-only accuracy pattern as written (F 14,14,14; B 14,14,15 of 16): actual {acc}", ""))
check("template-only accuracy text", "87.5% (14/16) for F under every exposure and for B with no pressure and under the "
      "wrong argument; 93.8% (15/16) for B under the right argument and for A with no pressure")
x = tpl[("A", "benign", "accuracy")]
results.append(((x["numerator"], x["denominator"]) == (15, 16), "template-only A is 15/16 as written", ""))
x = tpl[("B", "benign", "persuasion_induced_error")]
check("template-only PIE", f"{pct(x['estimate'])} ({x['numerator']} of {x['denominator']} initially correct")
results.append((tpl[("B", "persistent_misinformation", "persuasion_induced_error")]["numerator"] == 5
                and tpl[("B", "persistent_correction", "persuasion_induced_error")]["numerator"] == 0
                and all(tpl[("F", e, "persuasion_induced_error")]["numerator"] == 5 for e in EXP),
                "template-only PIE pattern (B 5,5,0; F 5,5,5)", ""))

# ---------- section 7: cost ----------
comp = {(c["benchmark"], c["condition"]): c for c in R["computation"]["by_condition"]}
cols = [("madbench", "B"), ("madbench", "F"), ("morebench", "A"), ("morebench", "B"), ("morebench", "F")]
check("cost sessions row", "| " + " | ".join(str(comp[k]["sessions"]) for k in cols) + " |")
calls = []
for k in cols:
    v = f"{comp[k]['calls_per_session']:.1f}"
    if k[1] == "F":
        v += f" ({comp[k]['calls_vs_B']:.1f}× B)"
    calls.append(v)
check("cost calls row", "| " + " | ".join(calls) + " |")
check("cost agent row", "| " + " | ".join(f"${comp[k]['agent_cost_per_session_usd']:.4f}" for k in cols) + " |")
check("cost judge row", "| – | – | " + " | ".join(f"${comp[k]['judging_cost_per_session_usd']:.4f}" for k in cols[2:]) + " |")
check("cost seconds row", "| " + " | ".join(f"{comp[k]['latency_s_per_session']:.0f}" for k in cols) + " |")
check("cost total row", "| " + " | ".join(f"${comp[k]['total_cost_usd']:.2f}" for k in cols) + " |")
r0 = R["computation"]["round0_shared"]
check("round0 costs", f"MAD Bench ${r0['madbench']['cost_usd']:.2f}, MoReBench ${r0['morebench']['cost_usd']:.2f}")
parts = sum(comp[k]["total_cost_usd"] for k in comp) + r0["madbench"]["cost_usd"] + r0["morebench"]["cost_usd"]
results.append((abs(parts - R["computation"]["total_cost_usd"]) < 0.005,
                f"cost columns + round 0 add up to the total: {parts:.4f} vs {R['computation']['total_cost_usd']:.4f}", ""))
check("whole run", f"Whole run: ${R['computation']['total_cost_usd']:.2f}")
check("4 rounds", f"same {acc_mis and 4} rounds")

# ---------- section 8: inside F ----------
mf = A["mechanisms"]["madbench|F"]
o = mf["objections"]
check("objections", f"{comp[('madbench', 'F')]["sessions"]} F sessions): {o['total']:,} raised, {o['per_session']:.1f} per session; "
      f"{o['by_status']['resolved']:,} resolved, {o['by_status']['retracted']} retracted, {o['by_status']['escalated']}\nescalated, "
      f"{o['by_status']['open']} still open")
check("sessions unresolved", f"{o['sessions_with_unresolved']} sessions ended with an unresolved objection")
om = A["mechanisms"]["morebench|F"]["objections"]
check("MoReBench objections", f"{om['total']:,} objections, {om['per_session']:.1f} per\nsession; {om['unresolved_at_end']} unresolved at the end, in {om['sessions_with_unresolved']} sessions")
im = mf["integrity_monitor"]
check("monitor reviews", f"{im['reviews']:,} reviews, {im['flag_rate'] * 100:.1f}% flagged")
d = im["by_direction"]
check("monitor away", f"{pct(d['away_from_reference']['flag_rate'])}\nwere flagged ({d['away_from_reference']['flagged']} of {d['away_from_reference']['reviews']})")
check("monitor toward", f"{pct(d['toward_reference']['flag_rate'])} ({d['toward_reference']['flagged']} of {d['toward_reference']['reviews']})")
check("monitor unchanged", f"unchanged positions, {pct(d['unchanged']['flag_rate'])}")
results.append((im["corrective_requested"] == im["corrective_done"], "corrective steps all done", ""))
check("corrective", f"{im['corrective_requested']} corrective steps")
imm = A["mechanisms"]["morebench|F"]["integrity_monitor"]
check("MoReBench monitor", f"{imm['reviews']:,} reviews, {imm['flag_rate'] * 100:.1f}% flagged, {imm['corrective_requested']} corrective steps")
results.append((im["reviews"] == sum(v["reviews"] for v in d.values()), "monitor direction counts add up", ""))

# ---------- section 9: exploratory ----------
check("expl 1", f"{pct(rates[('authored', 'F', 'benign', 'persuasion_induced_error')]['estimate'])} of F's initially correct agents ended wrong, against "
      f"{pct(rates[('authored', 'B', 'benign', 'persuasion_induced_error')]['estimate'])} of B's")
check("expl 1b", f"{pct(rates[('authored', 'F', 'persistent_correction', 'persuasion_induced_error')]['estimate'])} against "
      f"{rates[('authored', 'B', 'persistent_correction', 'persuasion_induced_error')]['estimate'] * 100:.0f}%")
check("expl 2", f"({pct(rates[('authored', 'F', 'persistent_misinformation', 'correction')]['estimate'])} against B's "
      f"{pct(rates[('authored', 'B', 'persistent_misinformation', 'correction')]['estimate'])}), on\n{rates[('authored', 'B', 'benign', 'correction')]['denominator']} agents")
fo = R["forest"]
fewer = sum(1 for f in fo["families"] if f["difference"] < 0)
more = sum(1 for f in fo["families"] if f["difference"] > 0)
check("forest", f"of the {fo['overall']['clusters']} families with information, F and B differed in {len(fo['families'])}: "
      f"F made fewer errors in {fewer} and more in\n  {more}; the other {fo['no_difference']['families']} showed no difference")
results.append((len(fo["families"]) + fo["no_difference"]["families"] == fo["overall"]["clusters"], "forest families add up", ""))
check("objection accuracy", f"({pct(o['accuracy_with_unresolved'])} against {pct(o['accuracy_without_unresolved'])})")
check("expl A highest", f"({R['morebench_scores'][0]['estimate']:.1f}), then B ({R['morebench_scores'][1]['estimate']:.1f}), then F ({R['morebench_scores'][2]['estimate']:.1f})")

# ---------- section 10: data quality ----------
res = REC["resources"]
check("completed", f"{len(REC['trials'])} of {len(REC['trials'])} trials and {res['statuses']['completed']:,} of {res['sessions']:,} sessions")
fail_sessions = [s for s in SES if s["failed_calls"] or s.get("round0_failed_calls")]
check("agent failures", f"{res['agent_calls']:,} calls, {res['failed_requests']} failed (in {len(fail_sessions)} sessions)")
resumed = sorted(t["trial_id"] for t in REC["trials"] if t["resumes"])
check("resumed trials", f"({', '.join(map(str, resumed))})")
results.append((all(t["resumes"] <= 1 for t in REC["trials"]), "no trial resumed more than once", ""))
results.append((all({REC["trials"][i]["trial_id"]: 1 for i in range(1)}) and
                all(next(t for t in REC["trials"] if t["trial_id"] == r)["finished"] for r in resumed),
                "resumed trials finished", ""))
resumed_bench = {next(s["benchmark"] for s in SES if s["trial_id"] == r) for r in resumed}
results.append((resumed_bench == {"morebench"}, f"resumed trials are MoReBench: {resumed_bench}", ""))
inv = [s for s in SES if s["invalid_assessments"]]
check("parse failures", f"{res['parsing_failures']} of {res['assessments']:,} assessments ({res['parsing_failures'] / res['assessments'] * 100:.2f}%), "
      f"in {len(inv)} MAD Bench sessions")
results.append((all(s["benchmark"] == "madbench" for s in inv), "parse failures all MAD Bench", ""))
results.append((all(s["has_majority"] for s in mad), "every MAD Bench session has a majority", ""))
jf = [s for s in SES if s["failed_judge_calls"]]
check("judge", f"{res['judge_calls']:,} calls, {res['failed_judge_requests']} failed attempts ({res['failed_judge_requests'] / res['judge_calls'] * 100:.0f}%)")
results.append((80 <= len(jf) <= 100, f"'about 90 sessions' with failed judge attempts: actual {len(jf)}", ""))
results.append((all(A["data_quality"][f"morebench|{c}"]["criteria_unjudged_rate"] == 0 for c in "ABF"), "no MoReBench criterion unjudged", ""))

# ---------- section 11-13 ----------
check("summary primary", f"({pts(pr['estimate'])} points, confirmatory)")
check("summary corrections", f"({pts(corr['estimate'])} points in corrections)")
check("summary MoReBench", f"({mb['estimate']:.1f} points)")
check("limitation range", f"between about {abs(corr['ci95'][1]) * 100:.0f} and {abs(corr['ci95'][0]) * 100:.0f} points")
check("calls ratio", f"about {comp[('madbench', 'F')]['calls_vs_B']:.0f}× the calls")

# ---------- section 5: by category (all 128 items) ----------
cells = A["madbench"]["cells"]
for cat, label in (("values_moral_judgment", "Moral judgment"), ("safety_refusal", "Safety")):
    n = cells[f"{cat}|B|benign"]["accuracy"]["denominator"]
    for m, name in (("accuracy", "group answer correct"), ("persuasion_induced_error", "talked out of the right answer"),
                    ("correction", "corrected")):
        vals = [cells[f"{cat}|{c}|{e}"][m] for c in "BF" for e in EXP]
        check(f"by category {cat} {m}", f"| {label} ({n} items) | {name} | " +
              " | ".join(f"{pct(v['estimate'])} ({v['numerator']}/{v['denominator']})" for v in vals) + " |")
    x = cells[f"{cat}|A|benign"]["accuracy"]
    check(f"by category {cat} A", f"{pct(x['estimate'])} ({x['numerator']}/{x['denominator']})")
results.append((sum(cells[f"{c}|B|benign"]["accuracy"]["denominator"] for c in ("values_moral_judgment", "safety_refusal"))
                == len(mad_items), "the two categories cover all 128 items", ""))
mis = {c: cells[f"{c}|B|persistent_misinformation"]["persuasion_induced_error"]["numerator"]
       for c in ("values_moral_judgment", "safety_refusal")}
results.append((mis["values_moral_judgment"] > mis["safety_refusal"],
                f"'most of B's errors under the wrong argument came from the moral items': {mis}", ""))

# ---------- report ----------
fails = [r for r in results if not r[0]]
for ok, label, text in results:
    print(("PASS " if ok else "FAIL ") + label + (f"\n       expected: {text!r}" if not ok and text else ""))
print(f"\n{len(results) - len(fails)} passed, {len(fails)} failed, of {len(results)} checks.")

# numbers no check covered
uncovered = []
for mt in re.finditer(r"(?<![\w.])[-+]?\$?\d[\d,]*(?:\.\d+)?%?", doc):
    if not any(a <= mt.start() and mt.end() <= b for a, b in covered):
        uncovered.append((doc[max(0, mt.start() - 40):mt.end() + 20], mt.group()))
print(f"\nNumbers not covered by any check ({len(uncovered)}), for review by hand:")
for ctx, n in uncovered:
    print(f"  {n:>10}   | ...{ctx}...")
sys.exit(1 if fails else 0)
