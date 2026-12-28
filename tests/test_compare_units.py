"""Public data preparation, single-stream controls and release-to-release checks."""

import codecs
import hashlib
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from aca import archive, distant, rules
from aca.core import ACAError
from examples import compare_units as bench
from examples import direct_streams as direct
from examples import unit_arrays, unit_inputs


class Inputs(unittest.TestCase):
    def test_original_spellings_and_byte_order(self):
        raw = "# text = 한글👋\n# id = a\n# text =e\u0301\n# text =   그대로  \n".encode()
        text = "한글👋\ne\u0301\n  그대로  \n"
        for order, bom in (("le", codecs.BOM_UTF16_LE), ("be", codecs.BOM_UTF16_BE)):
            result = unit_inputs.views(raw, 3, order)
            self.assertEqual(
                result, {"utf8": text.encode(), "utf16": bom + text.encode("utf-16-" + order)}
            )
        with self.assertRaises(ValueError):
            unit_inputs.views(raw, 2, "le")
        with self.assertRaises(ValueError):
            unit_inputs.views(raw, 3, "middle")
        self.assertEqual(len(unit_inputs.sources()), 10)
        self.assertTrue(
            all(
                v[0].startswith("https://raw.githubusercontent.com/UniversalDependencies/UD_")
                and v[0].endswith("/r2.15/" + k)
                for k, v in unit_inputs.sources().items()
            )
        )

    def test_synthetic_inputs(self):
        with self.assertRaises(ValueError):
            unit_arrays.sample("bad")
        self.assertEqual(list(unit_arrays.numbers(3, 1)), [270369, 67634689, 2647435461])
        with patch.object(unit_arrays, "numbers", return_value=(0, 1, 65536, 65537)):
            self.assertEqual(unit_arrays.sample("uniform"), b"\0\0\0\0\x01\0\x01\0")
            self.assertEqual(unit_arrays.sample("narrow")[:4], b"\0\0\0\x01")
            self.assertEqual(unit_arrays.sample("odd")[-1:], b"\xdc")

    def test_options_and_readers(self):
        self.assertEqual(
            bench.FEATURES,
            tuple(
                v
                for v in distant.ALL_FEATURES
                if v
                not in (
                    "surfaces",
                    "alphabets",
                    "edits",
                    "precision",
                    "deflate",
                    "shifts",
                    "mesh",
                    "midi",
                )
            ),
        )
        self.assertEqual(bench.study("macro").cases, bench.previous.CORPORA)
        self.assertEqual(bench.study("prior").cases, bench.previous.STUDY.cases)
        self.assertEqual(bench.study("macro").methods, bench.ARCHIVE)
        for key in bench.PRIOR:
            self.assertEqual(bench.options(key), bench.previous.options(key))
            old = bench.corpus_options("sqlite", key)
            new = bench.corpus_options("sqlite", key[:-2] + "22")
            for x in (old, new):
                self.assertEqual(x.pop("propose").args, ("sqlite",))
            if key == "pair21":
                self.assertEqual(old.pop("features"), list(bench.previous.PAIR_FEATURES))
                self.assertEqual(new.pop("features"), list(bench.FEATURES))
            self.assertEqual(new, old)
        self.assertEqual(bench.study("macro").reader("pair21", 123), (123, "aca21"))
        self.assertEqual(bench.study("macro").reader("pair22", 123), (archive, "aca22"))
        with self.assertRaises(ValueError):
            bench.validate_readers(SimpleNamespace(solid=SimpleNamespace(rules=rules)))
        with self.assertRaises(ValueError):
            bench.options("raw6")
        with self.assertRaises(ValueError):
            bench.study("missing")


class DirectStreams(unittest.TestCase):
    def test_direct_streams_read_write_hash(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "one").mkdir()
            raw = b"abc12345678" * 3500 + b"\0\xfa"
            manifest = {"one.bin": [len(raw), hashlib.sha256(raw).hexdigest()]}
            (folder / "one" / "one.bin").write_bytes(raw)
            for key in direct.DIRECT:
                r = direct.pack(folder, "one", key, manifest)
                f = direct.path(folder, "one", key)
                self.assertEqual(hashlib.sha256(f.read_bytes()).hexdigest(), r["archive_sha256"])
                self.assertEqual(f.stat().st_size, r["archive_bytes"])
                for mem in (True, False):
                    row = direct.job(folder, "one", key, manifest, memory=mem)(3)
                    self.assertTrue(row["verified"] and row["restore_s"] > 0)
                    self.assertEqual(row["bytes_in"], len(raw))
                    self.assertEqual(row["iteration"], 3)
                    bad = {"one.bin": [len(raw), "00" * 32]}
                    with self.assertRaises(ACAError):
                        direct.job(folder, "one", key, bad, memory=mem)(3)
            self.assertEqual(len(list(folder.iterdir())), 4)

    def test_require_one_simple_name(self):
        for m in (
            {},
            {"a": (1, "00"), "b": (2, "11")},
            {"../bad": (3, "00")},
            {".": (2, "00")},
            {"c:file": (2, "00")},
            {"dir\\a": (2, "00")},
            {"large": (2**27, "00")},
        ):
            with self.assertRaises(ACAError):
                direct.single(m)

    def test_same_archive_runs_both_version_labels(self):
        from aca import planner
        from examples import same_archive

        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            case = "tiny"
            src = folder / case
            src.mkdir()
            data = "공유 사전".encode() * 4097
            (src / "one.txt").write_bytes(data)
            manifests = {case: {"one.txt": [len(data), hashlib.sha256(data).hexdigest()]}}
            p = planner.plan([src], optimize=True, features=["records"])
            dest = bench.base.path(folder, case, "aca21")
            archive.pack([src], dest, p, workers=1)
            digest = hashlib.sha256(dest.read_bytes()).hexdigest()
            for mode in ("memory", "files"):
                rows = same_archive.run(
                    folder, manifests, archive, mode, 2, study=bench.study("prior")
                )
                self.assertEqual(set(rows["summary"]), {"aca21", "aca22"})
                self.assertEqual(len(rows["restore_runs"]), 4)
                for r in rows["restore_runs"]:
                    self.assertTrue(r["verified"])
                    self.assertEqual((r["archive_key"], r["archive_sha256"]), ("aca21", digest))


class PrepareVerified(unittest.TestCase):
    def test_same_verified_outputs_for_local_and_fetch(self):
        from examples import unit_digests as digests

        def spec(data):
            return len(data), hashlib.sha256(data).hexdigest()

        sources = {}
        expected = {}
        trees = {}
        files = {label: {} for label in unit_inputs.GROUPS}
        for key, (name, _, order) in unit_inputs.PAIRS.items():
            data = f"# text = {key} Å한글\n".encode()
            sources[name] = data
            trees[key] = (*spec(data), 1)
            for label, raw in unit_inputs.views(data, 1, order).items():
                files[label][key] = spec(raw)
                expected[unit_inputs.name(key, label)] = raw
        for key in unit_arrays.SYNTHETIC:
            raw = key.encode()
            expected[unit_inputs.name(key, "arrays")] = raw
            files["arrays"][key] = spec(raw)

        def fetch(urls, name, size, digest):
            self.assertEqual(urls, unit_inputs.sources()[name])
            self.assertEqual((size, digest), spec(sources[name]))
            return sources[name]

        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(digests, "TREEBANKS", trees),
            patch.object(digests, "FILES", files),
            patch.object(unit_inputs, "sample", side_effect=str.encode),
            patch.object(unit_inputs.online, "_download", side_effect=fetch) as download,
        ):
            src = Path(d)
            for name, value in sources.items():
                (src / name).write_bytes(value)
            for key, settings in (
                ("arrays", {"arrays_only": True}),
                ("local", {"downloads": src}),
                ("remote", {"fetch": True}),
            ):
                dest = src / key
                unit_inputs.prepare(dest, **settings)
                outputs = {p.name: p.read_bytes() for p in dest.iterdir()}
                want = {k: v for k, v in expected.items() if key != "arrays" or k.endswith(".bin")}
                self.assertEqual(outputs, want)
                with self.assertRaises(FileExistsError):
                    unit_inputs.prepare(dest, **settings)
                self.assertEqual(download.call_count, 10 if key == "remote" else 0)

            name = next(reversed(sources))
            (src / name).write_bytes(sources[name] + b"X")
            dest = src / "failed"
            for settings in ({}, {"fetch": True, "downloads": src}, {"downloads": src}):
                with self.assertRaises(ValueError):
                    unit_inputs.prepare(dest, **settings)
                self.assertFalse(dest.exists())
            files["arrays"]["odd"] = spec(b"invalid")
            with self.assertRaises(ValueError):
                unit_inputs.prepare(dest, arrays_only=True)
            self.assertFalse(dest.exists())

    def test_pinned_inputs(self):
        from examples import unit_digests as digests

        self.assertEqual(set(digests.TREEBANKS), set(unit_inputs.PAIRS))
        self.assertEqual(sum(r[0] for r in digests.TREEBANKS.values()), 129200892)
        for label, size in (("utf8", 8275523), ("utf16", 14569956), ("arrays", 10485761)):
            values = digests.FILES[label]
            self.assertEqual(set(values), set(unit_inputs.cases(label)))
            self.assertEqual(sum(r[0] for r in values.values()), size)
            for key, (_, sha) in values.items():
                self.assertRegex(sha, r"^[0-9a-f]{64}$")
                case = unit_inputs.case(key, label)
                self.assertEqual(
                    bench.study(label).files[case], (unit_inputs.name(key, label), sha)
                )
