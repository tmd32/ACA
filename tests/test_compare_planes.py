"""Offline checks for the terrain, paired text and repeated corpus studies."""

import codecs
import gzip
import hashlib
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from aca import archive, distant, rules, solid
from examples import compare_planes as bench
from examples import plane_inputs as inputs
from tests.test_utf8 import multilingual


def info(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


class NewCases(unittest.TestCase):
    def test_fixed_sources_and_case_names(self):
        links = inputs.sources()
        self.assertEqual(len(links), 16)
        self.assertEqual(len(inputs.TILES), 6)
        self.assertEqual(len(inputs.TEXTS), 10)
        self.assertNotIn("N37W105", inputs.TILES)
        names = set()
        ids = set()
        for suite in inputs.GROUPS:
            for key in inputs.cases(suite):
                names.add(inputs.name(key, suite))
                ids.add(inputs.case(key, suite))
        self.assertEqual(len(names), 26)
        self.assertEqual(len(ids), 26)
        older = {k for s in bench.previous.SUITES for k in bench.study(s).cases}
        self.assertFalse(ids & older)
        self.assertEqual(len(older), 40)
        for filename, (url,) in links.items():
            if filename.endswith(".gz"):
                self.assertRegex(filename, r"^[NS]\d\d[WE]\d{3}\.hgt\.gz$")
                self.assertEqual(url, f"{inputs.TILE_BASE}{filename[:3]}/{filename}")
            else:
                self.assertTrue(url.startswith(inputs.online.BASE))
                self.assertTrue(url.endswith("/r2.15/" + filename))
                self.assertTrue(filename.endswith("-ud-dev.conllu"))
        with self.assertRaises(ValueError):
            inputs.name("N37W105", "terrain")
        with self.assertRaises(ValueError):
            bench.study("bad")

    def test_views_at_unicode_boundaries(self):
        for margin in range(1, 5):
            head = "A" * (1024 - margin)
            body = "# text = " + head + "🌲e\u0301\n# id = 7\n# text = 끝"
            expected = (head + ("🌲" if margin == 4 else "")).encode()
            for order, bom in (("be", codecs.BOM_UTF16_BE), ("le", codecs.BOM_UTF16_LE)):
                result = inputs.views(body.encode(), 2, order, 1)
                self.assertEqual(result["short8"], expected)
                self.assertEqual(
                    result["short16"], bom + expected.decode().encode("utf-16-" + order)
                )
        for raw, count, order, limit in (
            (b"# text = bad\x80", 1, "le", 1),
            (b"# text = bad", 2, "le", 1),
            (b"# text = bad", 1, "be", 0),
            (b"# text = bad", 1, "middle", 1),
        ):
            with self.assertRaises(ValueError):
                inputs.views(raw, count, order, limit)

    def test_gzip_extent_and_trailer(self):
        raw = b"\1\2" * 100
        packed = gzip.compress(raw)
        with patch.object(inputs, "HGT_BYTES", len(raw)):
            self.assertEqual(inputs.tile_bytes(packed), raw)
            with self.assertRaises(ValueError):
                inputs.tile_bytes(packed + packed)
            with self.assertRaises(ValueError):
                inputs.tile_bytes(gzip.compress(raw[:-1]))
            with self.assertRaises((EOFError, OSError)):
                inputs.tile_bytes(packed[:-1])

    def test_only_verified_inputs_are_written(self):
        texts = {"zzz": ("Language-Set", "aa_demo", "le", 16)}
        tiles = ("N42E004",)
        source = "# text = 가 나\n# text =  다\n".encode()
        plain = "가 나\n 다\n"
        grid = b"\0\x08" * 10
        packed = gzip.compress(grid)
        files = {
            "terrain": {tiles[0]: info(grid)},
            "short8": {"zzz": info(plain.encode())},
            "short16": {"zzz": info(codecs.BOM_UTF16_LE + plain.encode("utf-16-le"))},
        }
        pins = SimpleNamespace(
            FILES=files, GZIP={tiles[0]: info(packed)}, TREEBANKS={"zzz": (*info(source), 2)}
        )
        sources = {"aa_demo-ud-dev.conllu": source, "N42E004.hgt.gz": packed}
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.multiple(inputs, TEXTS=texts, TILES=tiles, HGT_BYTES=len(grid)),
            patch.dict(sys.modules, {"examples.plane_digests": pins}),
        ):
            root = Path(tmp)
            target = root / "chosen"
            for file, data in sources.items():
                (root / file).write_bytes(data)
            with patch.object(inputs.online, "_download") as fetch:
                with self.assertRaises(ValueError):
                    inputs.prepare(target)
                with self.assertRaises(ValueError):
                    inputs.prepare(target, downloads=root, fetch=True)
                with self.assertRaises(ValueError):
                    inputs.prepare(target, downloads=root, select="bad")
                path = root / "N42E004.hgt.gz"
                path.write_bytes(packed + b"\0")
                with self.assertRaisesRegex(ValueError, "mismatch"):
                    inputs.prepare(target, downloads=root)
                self.assertFalse(target.exists())
                path.write_bytes(packed)
                inputs.prepare(target, downloads=root)
                self.assertEqual((target / "N42E004.hgt").read_bytes(), grid)
                self.assertEqual((target / "zzz.txt").read_bytes(), plain.encode())
                self.assertEqual((target / "zzz-le.txt").read_bytes().decode("utf-16"), plain)
                with self.assertRaises(FileExistsError):
                    inputs.prepare(target, downloads=root)
                fetch.assert_not_called()
            for label, count in (("text", 2), ("terrain", 1)):
                with patch.object(
                    inputs.online, "_download", side_effect=lambda _, key, *a: sources[key]
                ) as fetch:
                    inputs.prepare(root / label, fetch=True, select=label)
                    self.assertEqual(fetch.call_count, 1)
                    self.assertEqual(len(list((root / label).iterdir())), count)
            for g in inputs.GROUPS:
                self.assertEqual(bench.study(g).holdout, bench.study(g).cases)
                self.assertEqual(bench.study(g).methods, bench.SINGLE)


class Methods(unittest.TestCase):
    def test_pairs_and_controls(self):
        self.assertEqual(
            bench.FEATURES,
            tuple(
                x
                for x in distant.ALL_FEATURES
                if x not in ("edits", "precision", "deflate", "shifts", "mesh", "midi")
            ),
        )
        self.assertEqual(bench.PRIOR, bench.previous.CURRENT)
        for old, new in zip(bench.PRIOR, bench.CURRENT, strict=True):
            for config in (bench.options, lambda k: bench.corpus_options("sqlite", k)):
                left, right = config(old), config(new)
                if new.startswith("pair"):
                    self.assertEqual(left.pop("features"), list(bench.previous.FEATURES))
                    self.assertEqual(right.pop("features"), list(bench.FEATURES))
                if "propose" in left:
                    a, b = left.pop("propose"), right.pop("propose")
                    self.assertIs(a.func, b.func)
                    self.assertEqual(a.args, b.args)
                    self.assertEqual(a.keywords, b.keywords)
                self.assertEqual(left, right)
        self.assertEqual(bench.study("macro").holdout, ())
        self.assertEqual(bench.study("macro").methods, bench.ARCHIVE)
        for suite in bench.previous.SUITES:
            self.assertEqual(bench.study(suite).files, bench.previous.study(suite).files)
            self.assertFalse(bench.study(suite).holdout)
        with self.assertRaises(ValueError):
            bench.options("wrong")
        with self.assertRaises(ValueError):
            bench.corpus_options("sqlite", "wrong")
        with self.assertRaises(ValueError):
            bench.control(None, "", "raw22", {})
        with self.assertRaises(ValueError):
            bench.validate_readers(archive)

    def test_readers_must_load_different_extensions(self):
        def kernels():
            return SimpleNamespace(units16_frame=object(), frame_decode=object())

        old = kernels()
        prior = SimpleNamespace(solid=SimpleNamespace(rules=SimpleNamespace(kernels=old)))
        new = kernels()
        for method in (
            "alphabet_frame",
            "remap_ranks",
            "encode_ranked",
            "unsurface",
            "encode_surface",
            "phrase_frame",
        ):
            setattr(new, method, object())
        with patch.object(rules, "kernels", new):
            bench.validate_readers(prior)
            old.frame_decode = new.frame_decode
            with self.assertRaises(ValueError):
                bench.validate_readers(prior)

    def test_offline_roundtrip_and_preloaded_groups(self):
        case = "sample"
        data = multilingual(13000)
        name = "unicode.txt"
        manifest = {name: list(info(data))}
        protocol = replace(
            bench.study("prior"), files={case: (name, info(data)[1])}, pack_order=(case,)
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / case).mkdir()
            (root / case / name).write_bytes(data)
            p = bench.pack(root, case, "aca23", manifest, archive, protocol)
            self.assertEqual(p["solid_methods"], {"alphabets_zstd": 1})
            self.assertEqual(bench.base.path(root, case, "aca23").read_bytes()[:8], solid.MAGIC20)
            verified = bench.control(root, case, "aca23", manifest)
            self.assertEqual(verified["reader"], "portable23")
            self.assertTrue(verified["verified"])
            for flag in (False, True):
                job = bench.prepare_job(
                    root, case, "aca23", manifest, archive, None, protocol, memory=flag
                )
                row = job(1)
                self.assertTrue(row["verified"])
                self.assertEqual(row["reader"], "aca23")
                self.assertEqual(row["workers"], 1 if flag else 4)
                self.assertEqual(row["archive_bytes"], p["archive_bytes"])
