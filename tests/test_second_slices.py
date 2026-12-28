"""Exercise the two independent half checks without shipping any corpus text."""

import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aca.core import ACAError
from examples import prefix_inputs
from examples import slice_inputs as slices


def sha(data):
    return hashlib.sha256(data).hexdigest()


class SecondSlices(unittest.TestCase):
    def test_prefix_and_exact_extent(self):
        old = {"english": {"name": "sample.50MB", "size": 5, "sha256": sha(b"first")}}
        with (
            patch.object(slices, "LENGTH", 5),
            patch.object(prefix_inputs, "manifest", return_value=old),
        ):
            self.assertEqual(slices.split(gzip.compress(b"firstlater"), "lateenglish"), b"later")
            for raw in [b"wronglater", b"firstlate", b"firstlaters"]:
                with self.assertRaises((ACAError, ValueError)):
                    slices.split(gzip.compress(raw), "lateenglish")
            with self.assertRaises(ACAError):
                slices.split(gzip.compress(b"firstlater") + gzip.compress(b""), "lateenglish")

    def test_download_and_local_slice(self):
        # Create local inputs from fixed, tiny payloads.
        with tempfile.TemporaryDirectory() as temp, patch.object(slices, "LENGTH", 5):
            root = Path(temp)
            old = {}
            rows = {}
            for idx, (case, key) in enumerate(slices.CASES.items()):
                first, last = bytes([idx]) * 5, bytes([idx + 5]) * 5
                old[key] = {"name": key, "sha256": sha(first)}
                raw = gzip.compress(first + last, mtime=0)
                row = rows[case] = slices.source(case)
                row.update(download_bytes=len(raw), download_sha256=sha(raw), sha256=sha(last))
                (root / row["url"].rsplit("/", 1)[1]).write_bytes(raw)
            catalog = root / "catalog.json"
            catalog.write_text(json.dumps(rows))
            sizes = {key: rows[case]["download_bytes"] for case, key in slices.CASES.items()}
            with (
                patch.object(slices, "MANIFEST", catalog),
                patch.object(slices, "SOURCE_BYTES", sizes),
                patch.object(prefix_inputs, "manifest", return_value=old),
            ):
                target = root / "out"
                slices.collect(target, downloads=root)
                self.assertEqual(len(list(target.iterdir())), 3)
                for name, digest in slices.files().values():
                    actual = (target / name).read_bytes()
                    self.assertEqual([len(actual), sha(actual)], slices.members("library")[name])
                    self.assertEqual(sha(actual), digest)
                with self.assertRaises(FileExistsError):
                    slices.collect(target, downloads=root)
                rows["lateenglish"]["sha256"] = "0" * 64
                catalog.write_text(json.dumps(rows))
                with self.assertRaises(ValueError):
                    slices.collect(root / "invalid", downloads=root)
                self.assertFalse(list((root / "invalid").iterdir()))
                rows["lateenglish"]["name"] = "../other"
                catalog.write_text(json.dumps(rows))
                with self.assertRaises(ACAError):
                    slices.manifest()
                self.assertFalse((root / "other").exists())
