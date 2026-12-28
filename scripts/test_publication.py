"""Offline adversarial tests for retrieval, extraction and reproduction boundaries."""
import io
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import get_data as data
import reproduce


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.archive = self.root / "data.zip"
        self.contents = {name: name.encode() for name in data.FILES}
        self.make_zip(self.contents)
        self.pin = data.digest(self.archive)

    def make_zip(self, contents):
        with zipfile.ZipFile(self.archive, "w") as z:
            for name, content in contents.items():
                z.writestr(name, content)

    def test_checksum_rejects_changed_and_truncated(self):
        with patch.object(data, "SHA256", self.pin):
            data.verify_archive(self.archive)
            self.archive.write_bytes(self.archive.read_bytes()[:-4])
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                data.verify_archive(self.archive)

    def test_verified_reuse_never_downloads(self):
        with patch.object(data, "SHA256", self.pin), patch.object(data.urllib.request, "urlopen") as request:
            data.download(self.archive)
        request.assert_not_called()

    def test_good_download_is_published(self):
        destination = self.root / "download.zip"
        with patch.object(data, "SHA256", self.pin), patch.object(
                data.urllib.request, "urlopen", return_value=io.BytesIO(self.archive.read_bytes())):
            data.download(destination)
        self.assertEqual(destination.read_bytes(), self.archive.read_bytes())

    def test_corrupt_download_never_published(self):
        destination = self.root / "download.zip"
        with patch.object(data.urllib.request, "urlopen", return_value=io.BytesIO(b"incomplete")):
            with self.assertRaises(ValueError):
                data.download(destination)
        self.assertFalse(destination.exists())
        self.assertEqual(list(self.root.glob(".download-*")), [])

    def test_oversized_download_rejected(self):
        with patch.object(data, "MAX_BYTES", 2), patch.object(
                data.urllib.request, "urlopen", return_value=io.BytesIO(b"too large")):
            with self.assertRaisesRegex(ValueError, "size limit"):
                data.download(self.root / "download.zip")

    def test_safe_extraction_and_reuse(self):
        destination = self.root / "dataset"
        data.safe_extract(self.archive, destination)
        (destination / "unrelated").write_text("keep me")
        data.safe_extract(self.archive, destination)
        self.assertEqual((destination / "unrelated").read_text(), "keep me")
        for name, content in self.contents.items():
            self.assertEqual((destination / name).read_bytes(), content)

    def test_changed_existing_data_never_overwritten(self):
        destination = self.root / "dataset"
        destination.mkdir()
        (destination / "README.md").write_text("unrelated work")
        with self.assertRaises(ValueError):
            data.safe_extract(self.archive, destination)
        self.assertEqual((destination / "README.md").read_text(), "unrelated work")

    def test_traversal_absolute_windows_and_nested_paths(self):
        for name in ["../escape", "/escape", "C:/escape", "..\\escape", "nested/README.md", "./README.md"]:
            with self.subTest(name=name):
                self.make_zip({**self.contents, name: b"bad"})
                with self.assertRaises(ValueError):
                    data.safe_extract(self.archive, self.root / "dataset")
                self.assertFalse((self.root / "dataset").exists())

    def test_symlink_member_rejected(self):
        with zipfile.ZipFile(self.archive, "a") as z:
            entry = zipfile.ZipInfo("link")
            entry.create_system = 3
            entry.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(entry, "../outside")
        with self.assertRaises(ValueError):
            data.safe_extract(self.archive, self.root / "dataset")

    def test_symlink_destination_rejected(self):
        destination = self.root / "dataset"
        destination.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            data.safe_extract(self.archive, destination)

    def test_existing_member_symlink_rejected(self):
        destination = self.root / "dataset"
        data.safe_extract(self.archive, destination)
        (destination / "README.md").unlink()
        (destination / "README.md").symlink_to(self.archive)
        with self.assertRaises(ValueError):
            data.safe_extract(self.archive, destination)

    def test_unexpected_missing_and_large_contents_rejected(self):
        for contents in [{"README.md": b"only one"}, {**self.contents, "extra": b"unexpected"}]:
            self.make_zip(contents)
            with self.assertRaises(ValueError):
                data.safe_extract(self.archive, self.root / "dataset")
        self.make_zip(self.contents)
        with patch.object(data, "MAX_BYTES", 1):
            with self.assertRaises(ValueError):
                data.safe_extract(self.archive, self.root / "dataset")

    def test_duplicate_members_rejected(self):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with zipfile.ZipFile(self.archive, "a") as z:
                z.writestr("README.md", "duplicate")
        with self.assertRaises(ValueError):
            data.safe_extract(self.archive, self.root / "dataset")

    def test_reproduction_refuses_existing_output(self):
        output = self.root / "output"
        output.mkdir()
        with patch.object(reproduce, "retrieve", return_value=self.root):
            with self.assertRaisesRegex(ValueError, "Output already exists"):
                reproduce.reproduce(self.root, output)

    def test_reproduction_rejects_tampered_manifest_before_execution(self):
        folder = self.root / "dataset"
        data.safe_extract(self.archive, folder)
        (folder / "SHA256SUMS").write_text("0" * 64 + "  verify.py\n")
        with patch.object(reproduce, "retrieve", return_value=folder), patch.object(
                reproduce.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                reproduce.reproduce(self.root, self.root / "output")
        run.assert_not_called()
        self.assertFalse((self.root / "output").exists())


if __name__ == "__main__":
    unittest.main()
