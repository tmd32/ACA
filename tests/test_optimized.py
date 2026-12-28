"""AC11. Compare portable and native implementations and enforce format boundaries."""

import copy
import hashlib
import io
import random
import sqlite3
import unittest
from compression import zstd
from contextlib import closing
from unittest.mock import patch

from aca import distant, fit, markup, relational, rules, solid
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import BLOCK, ACAError
from aca.planner import check_plan

from .test_engine import Fixtures
from .test_structural import documents

K = rules.kernels


def table(page=1024, n=1450, start=0):
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute(f"PRAGMA page_size={page}")
        db.execute("CREATE TABLE position(x,y,price,obj,raw)")
        db.executemany(
            "INSERT INTO position(rowid,x,y,price,obj,raw) VALUES(?,?,?,?,?,?)",
            (
                (
                    start + i,
                    i % 311,
                    i % 25,
                    1.5 + (i % 25) * 7,
                    b"abc" + bytes([i % 29]),
                    i % 299 - 24,
                )
                for i in range(n)
            ),
        )
        db.execute("CREATE INDEX xy ON position(x,y)")
        db.execute("DELETE FROM position WHERE rowid % 17 = 1")
        db.commit()
        return db.serialize()


class Layouts(unittest.TestCase):
    def roundtrip(self, mod, src, page=1024):
        enc, stats = mod.transform(src, page) if mod is relational else mod.transform(src)
        self.assertEqual(mod.inverse(enc, len(src)), src)
        self.assertEqual(mod.inverse(enc, len(src), K), src)
        return enc, stats

    def test_keys(self):
        src = (
            (
                b'\0\xff{"variant-a":"", "variant-b":null, "variant-a":0,'
                rb'"quote":"a\"{\\\"b","x":1e+7,"hangul":"\ub77c"}'
                b"\xf0\n"
            )
            * 70
            + documents()
            + b'\0\0{"x":3'
        )
        _, stats = self.roundtrip(markup, src)
        self.assertGreater(stats["keys"], stats["streams"])
        self.assertEqual(stats["fields"], 70 * 6 + 900 * 5 + 1)
        self.assertIsNone(markup.transform(b'{"once":0}' * 2 + bytes(256)))
        # A full set of selected keys coexists with unmatched and duplicate keys.
        word = b",".join(b'"k%d":"a"' % i for i in range(381))
        _, stats = self.roundtrip(markup, word * 7)
        self.assertEqual(stats["keys"], 255)

    def test_linked_pages(self):
        for p, start in [(512, 0), (1024, 126), (4096, 32763), (8192, 8388606)]:
            b = table(p, start=start)
            # Swapping whole pages makes references independent of physical order.
            chunks = [b[i : i + p] for i in range(0, len(b), p)]
            _, s = self.roundtrip(relational, b"".join(reversed(chunks)) + b"tail", p)
            self.assertGreater(s["links"], 200)
            self.assertGreater(s["field_predictions"], 100)
            self.assertLessEqual(s["links"] + s["bases"], s["rows"])

    def test_mixed_and_skipped(self):
        self.assertIsNone(relational.transform(bytes(1024), 512))
        self.assertIsNone(relational.transform(bytes(1024), 1023))
        self.assertIsNone(relational.transform(bytes(1024 * 2), 4096))
        b = table()
        for i in range(0, len(b), 1024):
            if b[i] == 13 and int.from_bytes(b[i + 3 : i + 5], "big") >= 2:
                break
        else:
            self.fail("Missing leaf page")
        # Duplicate pointers leave a whole page as literal bytes.
        damaged = b[: i + 10] + b[i + 8 : i + 10] + b[i + 12 :]
        self.roundtrip(relational, damaged)
        # An entire huge rowid page is deliberately ineligible.
        _, s = self.roundtrip(relational, table(start=1 << 42))
        self.assertEqual(s.get("bases", 0), 0)
        self.assertFalse(s.get("links"))
        for n in (0, 1, 127, 128, 32767, 32768, 8388607, 8388608, (1 << 31) - 1):
            t, v = relational._int(n)
            self.assertEqual(n, t - 8 if t in (8, 9) else int.from_bytes(v, "big", signed=True))

    def test_layout_frames(self):
        for mod, b, kind in (
            (markup, documents(), solid.KEYS_ZSTD),
            (relational, table(), solid.ROWS_ZSTD),
        ):
            body, _ = self.roundtrip(mod, b)
            digest = hashlib.sha256(b).digest()
            for add, name in enumerate(("zstd-22", "lzma2-text")):
                from aca.routing import frame

                block = frame(body, name)
                for direct in (False, True):
                    self.assertEqual(
                        solid.expand(kind + add, block, len(b), digest, wide=True, direct=direct), b
                    )
                    for raw, size, h in (
                        (block[:-1], len(b), digest),
                        (block + b"x", len(b), digest),
                        (block, len(b) - 1, digest),
                        (block, len(b), bytes(32)),
                    ):
                        with self.assertRaises(ACAError):
                            solid.expand(kind + add, raw, size, h, wide=True, direct=direct)
            with self.assertRaises(ACAError):
                solid.expand(kind, b"x", len(b), digest, wide=False)

    def test_malformed(self):
        for mod, data in ((markup, documents()[:750]), (relational, table(n=120))):
            body, _ = self.roundtrip(mod, data)
            for bad in (
                b"",
                body[:7],
                body[:-1],
                body + b"\0",
                b"\xff" + body[1:] if mod == relational else b"\0" + body[1:],
            ):
                for ker in (None, K):
                    with self.assertRaises(ACAError):
                        mod.inverse(bad, len(data), ker)

    @unittest.skipUnless(hasattr(K, "unkeys") and hasattr(K, "unrows"), "Build AC11 kernels")
    def test_native_layout_parity(self):
        rng = random.Random(9601)
        for mod, b in ((markup, documents()[:1160]), (relational, table(n=170))):
            body, _ = self.roundtrip(mod, b)
            for _ in range(260):
                c = bytearray(body)
                j = rng.randrange(len(c))
                c[j] ^= rng.randint(1, 255)
                changed = bytes(c)
                try:
                    expected = mod.inverse(changed, len(b))
                except ACAError:
                    with self.assertRaises(ACAError):
                        mod.inverse(changed, len(b), K)
                else:
                    self.assertEqual(mod.inverse(changed, len(b), K), expected)


class PrefixBlocks(unittest.TestCase):
    def test_renamed_shifted_content(self):
        base = random.Random(8821).randbytes(64312)
        other = b"new prefix" + base[:18003] + b"split" + base[18222:] + b"new end"

        class Item:
            name = "old.bin"

            def read(self, start, n):
                return base[start : start + n]

        ix = distant.Index(extended=True)
        ix.remember(Item(), 0, "g", base, [(2, 13, len(base))], 0)
        item = Item()
        item.name = "renamed.bin"
        self.assertIsNone(ix.predict(item, "g", other, 200 * BLOCK, {2: object()}))
        b = ix.predict(item, "g", other, 200 * BLOCK, {})
        self.assertEqual(b[:1], b"Y")
        self.assertEqual(ix.stats["changed_lengths"], 1)
        self.assertEqual(ix.stats["max_distance_bytes"], 200 * BLOCK)
        self.assertLess(len(b), 400)

        def read(raw, allow=True):
            packed = zstd.compress(raw)
            return list(
                solid._records(io.BytesIO(packed), [(0, len(packed), len(raw))], True, allow)
            )

        tag, (idx, at, n, m, width, h, data) = read(b)[0]
        self.assertEqual((tag, idx, at, n, m, width), (b"Y", 2, 13, len(base), len(other), 0))
        self.assertEqual(distant.restore_prefix(base, m, data, h), other)
        for raw in (b[:-1], b"Y", b"Y" + distant.PREFIX.pack(0, 0, 2048, 8192, 1, h) + b"x"):
            with self.assertRaises(ACAError):
                read(raw)
        with self.assertRaises(ACAError):
            read(b, False)
        for bad, out, digest in (
            (data[:-1], m, h),
            (data + b"x", m, h),
            (data, m - 1, h),
            (data, m + 1, h),
            (data, m, bytes(32)),
        ):
            with self.assertRaises(ACAError):
                distant.restore_prefix(base, out, bad, digest)
        with self.assertRaises(ACAError):
            distant.restore_prefix(bytes(n), m, data, h)

    @unittest.skipUnless(hasattr(K, "landmarks"), "Build AC11 kernels")
    def test_landmark_parity(self):
        rng = random.Random(8901)
        for n in (8, 16, 2048, 8192, 20480, 20481, 131075, BLOCK):
            for b in (bytes(n), rng.randbytes(n)):
                self.assertEqual(
                    tuple(distant._landmarks(b)), distant.LANDMARK.unpack(K.landmarks(b))
                )
        for b in (bytes(7), bytes(BLOCK + 1)):
            with self.assertRaises(ValueError):
                K.landmarks(b)

    def test_prefix_loads_literal_dictionary_magic(self):
        d = b"\x37\xa4\x30\xec" + random.Random(24).randbytes(2048)
        x = b"insert" + d
        frame = distant._prefix(d, x)
        self.assertEqual(distant.restore_prefix(d, len(x), frame, hashlib.sha256(x).digest()), x)


class OptimizedArchives(Fixtures):
    def versions(self):
        base = random.Random(20).randbytes(31123)
        other = base[:2508] + b"added information" + base[2508:]
        (self.src / "a.bin").write_bytes(base)
        (self.src / "z.bin").write_bytes(other)
        p = self.plan(
            optimize=True, file_frames=True, features=["predict"], cdc=False, sample_mib=1
        )
        result = pack([self.src], self.archive, p)
        self.assertEqual(self.archive.read_bytes()[:8], solid.MAGIC11)
        self.assertEqual(result["predictions"]["prefix_blocks"], 1)
        return other

    def test_one_file_and_both_files(self):
        other = self.versions()
        member = self.src.name + "/z.bin"
        result = self.restore(member=member, decoder="stream")
        self.assertTrue(result["verified"])
        self.assertEqual(result["prefix_blocks"], 1)
        self.assertEqual(result["predicted_bytes"], len(other))
        self.assertEqual((self.dest / member).read_bytes(), other)
        self.assertFalse((self.dest / self.src.name / "a.bin").exists())
        result = read_archive(self.archive, mode="restore", destination=self.home / "all")
        self.assertTrue(result["verified"])
        for f in self.src.iterdir():
            self.assertEqual(
                (self.home / "all" / self.src.name / f.name).read_bytes(), f.read_bytes()
            )

    def test_budget_with_prefix_prediction(self):
        self.versions()
        output = self.home / "scheduled.aca"
        result = fit.fit(
            [(self.archive, self.archive, output)],
            self.archive.stat().st_size,
            group_workers=2,
            memory_mib=4,
        )
        self.assertEqual(output.read_bytes(), self.archive.read_bytes())
        self.assertTrue(result["verified"])
        self.assertEqual(result["changed_groups"], 0)
        (row,) = result["choices"]
        self.assertTrue(row["identical"])
        self.assertGreater(min(row["workspace_bytes"]), 8 * BLOCK)
        self.assertGreater(result["scheduled_estimate_ns"], 0)

    def test_checks_unselected_and_limits(self):
        other = self.versions()
        with self.assertRaises(ACAError):
            self.restore(member=self.src.name + "/z.bin", max_bytes=len(other) - 1)
        with patch.object(distant, "restore_prefix", side_effect=ACAError("bad prefix")):
            with self.assertRaises(ACAError):
                self.restore(member=self.src.name + "/a.bin")
        self.assertFalse(self.dest.exists())
        with patch.object(distant, "MAX_PATCHES", 0), self.assertRaises(ACAError):
            read_archive(self.archive, mode="verify")
        data = self.archive.read_bytes()
        self.archive.write_bytes(solid.MAGIC10 + data[8:])
        with self.assertRaises(ACAError):
            read_archive(self.archive, mode="verify")

    def test_opt_in(self):
        (self.src / "a.sqlite").write_bytes(table())
        p = self.plan(optimize=True, sample_mib=1)
        self.assertEqual(p["features"], list(distant.FEATURES))
        self.assertTrue(parser().parse_args(["plan", "src", "--optimize"]).optimize)
        for field, value in (("features", []), ("optimize", None), ("optimize", False)):
            with self.assertRaises(ACAError):
                check_plan({**p, field: value})
        q = copy.deepcopy(p)
        q["routes"]["database"].pop("optimize")
        with self.assertRaises(ACAError):
            check_plan(q)
        with self.assertRaises(ACAError):
            self.plan(optimize=1)
        r = pack([self.src], self.archive, p)
        self.assertTrue(p["routes"]["database"]["indexes"])
        self.assertTrue(p["routes"]["database"]["integers"])
        self.assertTrue({"rows", "indexes", "integers"}.intersection(r["optimization_trials"]))
        self.assertTrue(self.restore()["verified"])
        self.assertMatches(self.src)
