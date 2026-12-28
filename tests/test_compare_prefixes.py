"""The public long-text comparison must preserve exact byte membership."""

import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aca import service
from aca.core import ACAError
from examples import compare_prefixes as study
from examples import prefix_inputs as pin


class PrefixComparison(unittest.TestCase):
    def test_bundle_memory_uses_standalone_zstd(self):
        protocol = study.study("bundle")
        with (
            patch.dict("sys.modules", {"aca_bench_zstd": unittest.mock.Mock()}),
            patch.object(study.driver.corpus_memory, "zstd_job") as large,
            patch.object(study.previous, "prepare_job") as other,
        ):
            for key in ("zstd6", "zstd22"):
                args = (None, "collection", key, {}, None, None)
                self.assertIs(study.prepare_job(*args, protocol, memory=True), large.return_value)
                self.assertIs(study.prepare_job(*args, protocol, memory=False), other.return_value)
                self.assertIs(
                    study.prepare_job(*args, study.study("prefixes"), memory=True),
                    other.return_value,
                )
            args = (None, "collection", "xz9e", {}, None, None)
            self.assertIs(study.prepare_job(*args, protocol, memory=True), other.return_value)
            self.assertEqual(large.call_count, 2)
            self.assertEqual(other.call_count, 5)

    def test_grid_and_profiles(self):
        self.assertEqual(study.SUITES, ("prefixes", "bundle", "texts", "history", "macro"))
        self.assertEqual(
            sum(len(study.study(g).methods) * len(study.CASES[g]) for g in study.SUITES), 328
        )
        cases = set()
        for g in study.SUITES:
            protocol = study.study(g)
            self.assertFalse(cases.intersection(protocol.cases))
            cases.update(protocol.cases)
            self.assertEqual(protocol.pack_order, study.CASES[g])
            self.assertEqual(protocol.holdout, study.CASES[g] if g == "prefixes" else ())
            self.assertEqual(
                protocol.methods, study.SINGLE if g in ("prefixes", "texts") else study.ARCHIVE
            )
        for prior, current in zip(study.PRIOR, study.CURRENT, strict=True):
            self.assertEqual(study.options(current), study.options(prior))
            for case in study.CASES["macro"]:
                previous = study.corpus_options(case, prior)
                actual = study.corpus_options(case, current)
                for options in (previous, actual):
                    if "propose" in options:
                        options["propose"] = options["propose"].args
                self.assertEqual(previous, actual)
        with self.assertRaises(ValueError):
            study.options("deep25")
        with self.assertRaises(ValueError):
            study.study("unknown")

    def test_gzip_boundaries(self):
        data = b"repeated source text" * 240
        raw = gzip.compress(data)
        self.assertEqual(pin.inflate(raw, len(data)), data)
        for bad, maximum in (
            (raw, len(data) - 1),
            (raw + raw, 2 * len(data)),
            (raw[:-1], len(data)),
            (gzip.compress(b""), 20),
        ):
            with self.assertRaises(ACAError):
                pin.inflate(bad, maximum)

    def test_fixture_and_canonical_tar(self):
        with tempfile.TemporaryDirectory() as home:
            base = Path(home)
            blobs = base / "blobs"
            blobs.mkdir()
            catalog = base / "prefixes.json"
            rows = {}
            spec = {}
            for key, (domain, name, _) in pin.SOURCES.items():
                data = (key.encode("ascii") + b"\0\r\n") * 200
                raw = gzip.compress(data)
                spec[key] = (domain, name, len(raw))
                (blobs / (name + ".gz")).write_bytes(raw)
                rows[key] = dict(
                    name=name,
                    url=pin.source(key)[2],
                    download_bytes=len(raw),
                    download_sha256=hashlib.sha256(raw).hexdigest(),
                    size=len(data),
                    sha256=hashlib.sha256(data).hexdigest(),
                )
            catalog.write_text(json.dumps(rows), encoding="utf8")
            with patch.object(pin, "MANIFEST", catalog), patch.object(pin, "SOURCES", spec):
                dest = base / "unpacked"
                pin.collect(dest, downloads=blobs)
                with self.assertRaises(FileExistsError):
                    pin.collect(dest, downloads=blobs)
                with self.assertRaises(ValueError):
                    pin.collect(base / "other", downloads=blobs, fetch=True)
                folder = base / "cases"
                folder.mkdir()
                grouped = study.prepare(dest, folder, "collection", "bundle")
                singles = {}
                for k in rows:
                    single = study.prepare(dest, folder, k, "prefixes")
                    self.assertEqual(list(single), [rows[k]["name"]])
                    singles.update(single)
                self.assertEqual(grouped, singles)
                row = rows["dblp"]
                (dest / row["name"]).write_bytes(bytes(row["size"]))
                with self.assertRaises(ValueError):
                    study.prepare(dest, base, "dblp", "prefixes")
                row["name"] = "../test"
                catalog.write_text(json.dumps(rows), encoding="utf8")
                with self.assertRaises(ACAError):
                    pin.manifest()

    def test_status_exposes_optional_search(self):
        with tempfile.TemporaryDirectory() as home:
            left, right = Path(home) / "src", Path(home) / "dst"
            left.mkdir()
            right.mkdir()
            ws = service.Workspace(left, right)
            self.assertEqual(
                ws.status()["native_phrase_candidates"],
                hasattr(service.kernels, "phrase_candidates"),
            )
            with patch.object(service, "kernels", None):
                self.assertFalse(ws.status()["native_phrase_candidates"])
                self.assertFalse(ws.status()["allow_write"])
