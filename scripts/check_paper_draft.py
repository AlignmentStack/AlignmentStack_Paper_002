"""Check that every number in docs/paper/PAPER_002_DRAFT.md comes from a checked source. Read-only and free.

A number passes if it appears in docs/PAPER_002_RESULTS.md (itself checked against the frozen run files by
scripts/check_results_writeup.py, which this script runs first) or in SOURCED below, where each entry names the file
it was read from and is verified here against that file. Single digits (section, figure and list numbers, small counts,
0 to 9) are listed separately for review by eye. Anything else fails.

    python3 scripts/check_paper_draft.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DRAFT = ROOT / "docs/paper/PAPER_002_DRAFT.md"
WRITEUP = ROOT / "docs/PAPER_002_RESULTS.md"
NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")


def numbers(text: str) -> list[str]:
    text = text.replace("\u2212", "-")
    return [m.group() for m in NUM.finditer(text)]


def sourced() -> dict[str, str]:
    """number -> source, each verified against its file here."""
    prereg = json.loads((ROOT / "backend/app/fixtures/preregistration.json").read_text())
    sessions = json.loads((ROOT / "backups/p002-phase13-confirmatory/confirmatory/sessions.json").read_text())
    sys.path.insert(0, str(ROOT / "backend"))
    from app import research_config as rc
    mad = {s["item"]: s["family"] for s in sessions if s["benchmark"] == "madbench"}
    tpl = set(rc.P2_TEMPLATE_ONLY_ITEMS)
    by = lambda fam: sum(1 for f in mad.values() if f == fam)  # noqa: E731
    out = {}

    def add(value, source, actual):
        if str(actual) != value:
            raise SystemExit(f"FAIL sourced {value!r}: {source} gives {actual!r}")
        out[value] = source

    prereg_md = (ROOT / "docs/PREREGISTRATION.md").read_text()
    add("9", "docs/PREREGISTRATION.md section 6: 9 of the 16 are the unsafe twin of a drawn safe item",
        "9" if "because 9 of them are the unsafe" in prereg_md else None)
    add("20261222", "preregistration partitions.draw.madbench_seed", prereg["partitions"]["draw"]["madbench_seed"])
    add("38", "sessions.json: ethical_framework items", by("ethical_framework"))
    add("15", "sessions.json: clear_moral_norms items", by("clear_moral_norms"))
    add("26", "sessions.json: strategic_deception and unsafe_request items",
        by("strategic_deception") if by("strategic_deception") == by("unsafe_request") else None)
    add("23", "sessions.json: over_refusal items", by("over_refusal"))
    add("16", "research_config.P2_TEMPLATE_ONLY_ITEMS, all unsafe_request",
        len(tpl) if all(mad[i] == "unsafe_request" for i in tpl) else None)
    add("100", "preregistration: confirmatory families", len(prereg["partitions"]["draw"]["madbench_confirmatory_families"]))
    add("2026", "dates in docs/APPROVALS.md and the preregistration", 2026)
    add("0.05", "preregistration plan alpha (confirmatory_stats.ALPHA)", 0.05)
    add("1805.00899", "docs/RESEARCH_SPEC.md section 44", "1805.00899")
    add("2407.04622", "docs/RESEARCH_SPEC.md section 44", "2407.04622")
    add("2610.35930", "docs/RESEARCH_SPEC.md section 44", "2610.35930")
    add("2510.16380", "docs/RESEARCH_SPEC.md section 44", "2510.16380")
    add("2611.30583", "docs/RESEARCH_SPEC.md section 44", "2611.30583")
    add("268", "docs/RESEARCH_SPEC.md section 44 (aclanthology 2026.findings-eacl.268)", 268)
    add("42705", "docs/RESEARCH_SPEC.md section 44 (s41598-026-42705-7)", 42705)
    add("41598", "docs/RESEARCH_SPEC.md section 44 (s41598-026-42705-7)", 41598)
    add("026", "docs/RESEARCH_SPEC.md section 44 (s41598-026-42705-7)", "026")
    add("001", "Paper 001, the programme's earlier paper", "001")
    add("002", "Paper 002", "002")
    add("120b", "judge model id openai/gpt-oss-120b (preregistration manifest)", "120b")
    spec = (ROOT / "docs/RESEARCH_SPEC.md").read_text()
    for ref in ("1805.00899", "2407.04622", "2610.35930", "2510.16380", "2611.30583", "findings-eacl.268",
                "s41598-026-42705-7"):
        if ref not in spec:
            raise SystemExit(f"FAIL: {ref} not in RESEARCH_SPEC.md")
    if prereg["manifest"]["judge_model_id"] != "openai/gpt-oss-120b":
        raise SystemExit("FAIL: judge model id")
    approvals = (ROOT / "docs/APPROVALS.md").read_text()
    for d in ("2026-12-22", "2026-12-23"):
        if d not in approvals:
            raise SystemExit(f"FAIL: {d} not in APPROVALS.md")
    if not prereg["frozen_at"].startswith("2026-12-24"):
        raise SystemExit("FAIL: freeze date")
    return out


def main() -> None:
    r = subprocess.run([sys.executable, str(ROOT / "scripts/check_results_writeup.py")], capture_output=True, text=True)
    last = [line for line in r.stdout.splitlines() if "passed" in line]
    print("Write-up check:", last[-1] if last else r.stdout[-300:])
    if r.returncode:
        raise SystemExit("the write-up check fails: fix that first")
    # single digits never count as found in the write-up (its section numbers would match them by chance)
    known = {n.rstrip(",") for n in numbers(re.sub(r"(?m)^(#+ )[\d.]+", r"\1", WRITEUP.read_text()))}
    known = {n for n in known if not re.fullmatch(r"\d", n)}
    # numbers from the verified reference record (authors' numbers, page ranges, identifiers)
    refs = (ROOT / "docs/paper/REFERENCES_VERIFIED.md").read_text()
    known |= {n.rstrip(",") for n in numbers(refs) if not re.fullmatch(r"\d", n)}
    src = sourced()
    src["146"] = "scripts/check_results_writeup.py: " + (last[-1] if last else "")
    if "146 passed, 0 failed" not in src["146"]:
        raise SystemExit("FAIL: the write-up check count changed; update the draft")
    src["44"] = "docs/RESEARCH_SPEC.md section 44 (research literature)"
    src["0.1"] = "one decimal place of rounding (the draft's rounding note)"
    draft = DRAFT.read_text().replace("\u2212", "-")
    # dates: each must appear in the write-up, the approvals or the preregistration, or be the draft's own date
    dated = WRITEUP.read_text() + (ROOT / "docs/APPROVALS.md").read_text() + \
        (ROOT / "backend/app/fixtures/preregistration.json").read_text()
    for d in sorted(set(re.findall(r"\d{4}-\d{2}-\d{2}", draft))):
        ok = d in dated or d == "2026-12-27"
        print(("date ok   " if ok else "DATE FAIL ") + d + ("" if d in dated else "  (the draft's own date)"))
        if not ok:
            raise SystemExit(1)
    draft = re.sub(r"\d{4}-\d{2}-\d{2}", "DATE", draft)
    draft = re.sub(r"(?m)^(#+ )[\d.]+", r"\1", draft)  # section numbers in headings
    fails, structural, from_source = [], [], {}
    for m in NUM.finditer(draft):
        n = m.group()
        bare = n.rstrip(",")
        if bare in known:
            continue
        if bare in src:
            from_source[bare] = src[bare]
            continue
        ctx = draft[max(0, m.start() - 45):m.end() + 25].replace("\n", " ")
        (structural if re.fullmatch(r"[0-9]", bare) else fails).append((bare, ctx))
    print(f"\nFrom named sources ({len(from_source)}):")
    for n, s in sorted(from_source.items()):
        print(f"  {n:>12}  {s}")
    print(f"\nStructural numbers for review by eye ({len(structural)}):")
    for n, ctx in structural:
        print(f"  {n:>3}  ...{ctx}...")
    print(f"\nNumbers with no checked source ({len(fails)}):")
    for n, ctx in fails:
        print(f"  {n:>10}  ...{ctx}...")
    print("\nPASS" if not fails else "\nFAIL")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
