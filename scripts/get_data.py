"""Retrieve Zenodo replication data v1.0.0; standard library, Python 3.12–3.14.

Linux is supported. Retrieval needs HTTPS; reuse and extraction work offline.
No model calls, API keys, database or benchmark downloads are involved.
"""
import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import stat
import tempfile
import urllib.error
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FILENAME = "AlignmentStack_Paper_002_Data_v1.0.zip"
URL = f"https://zenodo.org/records/25727766/files/{FILENAME}?download=1"
SHA256 = "ee9e1bde016c236d9fa9aa185f12e3157b0ef5048ba26ea1671bc3a58ae58530"
FILES = {"README.md", "clusters.csv", "results.json", "provenance.json",
         "verify.py", "figures.py", "verification.txt", "SHA256SUMS"}
DEFAULT_DIR = ROOT / "replication_data"
MAX_BYTES = 10_000_000


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_archive(path):
    if Path(path).is_symlink() or digest(path) != SHA256:
        raise ValueError(f"SHA-256 mismatch or symbolic link: {path}; remove it and download again")


def download(destination):
    """Publish only a complete, checksum-verified download; never replace a file."""
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        verify_archive(destination)
        return
    fd, name = tempfile.mkstemp(prefix=".download-", dir=destination.parent)
    partial = Path(name)
    try:
        with os.fdopen(fd, "wb") as out:
            request = urllib.request.Request(URL, headers={"User-Agent": "AlignmentStack-Paper002/1.0.0"})
            with urllib.request.urlopen(request, timeout=60) as response:
                size = 0
                while chunk := response.read(65536):
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise ValueError("Download exceeds the release size limit")
                    out.write(chunk)
        verify_archive(partial)
        os.link(partial, destination)  # exclusive creation, including against racing writers
    finally:
        partial.unlink(missing_ok=True)


def safe_extract(archive, destination):
    """Validate the whole ZIP before writing; extract into a new sibling directory."""
    destination = Path(destination)
    with zipfile.ZipFile(archive) as z:
        names = set()
        total = 0
        for entry in z.infolist():
            path = PurePosixPath(entry.filename)
            mode = entry.external_attr >> 16
            if (path.is_absolute() or ".." in path.parts or "\\" in entry.filename
                    or ":" in entry.filename or entry.is_dir()
                    or stat.S_ISLNK(mode) or path.as_posix() != entry.filename
                    or len(path.parts) != 1 or entry.filename in names):
                raise ValueError(f"Unsafe or duplicate archive member: {entry.filename!r}")
            names.add(entry.filename)
            total += entry.file_size
        if names != FILES or total > MAX_BYTES:
            raise ValueError("Unexpected archive contents or excessive expanded size")
        if destination.is_symlink():
            raise ValueError(f"Refusing symbolic-link destination: {destination}")
        if destination.exists():
            # Reuse only when every released file is byte-identical; overwrite nothing.
            for name in names:
                p = destination / name
                if p.is_symlink() or not p.is_file() or p.read_bytes() != z.read(name):
                    raise ValueError(f"Existing data differs from release: {p}; choose a new --data-dir")
            return
        with tempfile.TemporaryDirectory(prefix=".extract-", dir=destination.parent) as tmp:
            staging = Path(tmp) / "dataset"
            staging.mkdir()
            for name in sorted(names):
                (staging / name).write_bytes(z.read(name))  # CRC checked by zipfile
            # Linux rename refuses an existing nonempty directory; do not replace empty directories either.
            if destination.exists() or destination.is_symlink():
                raise ValueError(f"Destination appeared during extraction: {destination}")
            staging.rename(destination)


def retrieve(data_dir=DEFAULT_DIR, archive=None):
    data_dir = Path(data_dir).absolute()
    if data_dir.is_symlink():
        raise ValueError("Data directory must not be a symbolic link")
    data_dir.mkdir(parents=True, exist_ok=True)
    source = Path(archive).absolute() if archive else data_dir / FILENAME
    if archive:
        verify_archive(source)
    else:
        download(source)
    safe_extract(source, data_dir / "dataset")
    return data_dir / "dataset"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--archive", type=Path, help="Use an existing ZIP, verified against the pinned SHA-256")
    args = parser.parse_args()
    try:
        path = retrieve(args.data_dir, args.archive)
    except (OSError, ValueError, zipfile.BadZipFile, urllib.error.URLError) as exc:
        parser.exit(1, f"Dataset retrieval failed: {exc}\n")
    print(f"Verified Zenodo v1.0.0 (SHA-256 {SHA256}); data: {path}")


if __name__ == "__main__":
    main()
