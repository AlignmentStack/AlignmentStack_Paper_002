"""Create an allowlisted source ZIP after the documented LaTeX/BibTeX build."""
from pathlib import Path
import zipfile

PAPER = Path(__file__).resolve().parents[1] / "paper_002"
FILES = ["main.tex", "main.bbl", "references.bib"] + [f"figures/figure_{i:02}.pdf" for i in range(1, 9)]


def main():
    for name in FILES:
        path = PAPER / name
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            raise SystemExit(f"Missing or invalid submission file: {name}; compile the manuscript first")
    path = PAPER / "arxiv_submission.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in FILES:
            archive.write(PAPER / name, name)
    print(f"Prepared {path}: {len(FILES)} source files; no submission performed")


if __name__ == "__main__":
    main()
