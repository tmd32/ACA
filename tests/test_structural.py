"""AC10 byte fidelity, bounds and integration. All fixtures are local and disposable."""

import copy
import hashlib
import random
import sqlite3
import unittest
from compression import zstd
from contextlib import closing
from unittest.mock import patch

from aca import distant, routing, rules, solid, templates
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.codecs import shuffle, xor
from aca.core import BLOCK, ACAError
from aca.fit import fit
from aca.planner import check_plan

from .test_engine import Fixtures

K = rules.kernels


def database(page=4096):
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute(f"PRAGMA page_size={page}")
        db.execute("CREATE TABLE t(id INTEGER PRIMARY KEY, a, b, c, d, e, f, g)")
        db.executemany(
            "INSERT INTO t VALUES (?,?,?,?,?,?,?,?)",
            (
                (i, -i, str(i) + "가", i * 1.625, None, bytes([i % 256]) * 5, 1, i << 30)
                for i in range(1, 801)
            ),
        )
        db.execute("INSERT INTO t VALUES (-1,0,'text',1.2,NULL,zeroblob(90000),0,42)")
        db.execute("CREATE INDEX ix ON t(b,a)")
        db.execute("DELETE FROM t WHERE id%9=1")
        db.commit()
        return db.serialize()


def documents():
    return (
        b"[\n"
        + b",\n".join(
            b'{"nested":{ "a" : '
            + str(i).encode()
            + rb', "a":-1.00e+02,"label":"a\"b{c}\u003c","nil":null,"other":false}}'
            for i in range(900)
        )
        + b"\n]"
    )


class ByteTemplates(unittest.TestCase):
    def check_both(self, raw, kind, width=4096):
        body, stats = templates.transform(raw, kind, width)
        self.assertGreater(stats["rows"], 2)
        self.assertGreater(stats["covered_bytes"], 0)
        for kernels in (None, K):
            self.assertEqual(templates.inverse(body, len(raw), kernels), raw)
        return body, stats

    def test_physical_sqlite(self):
        for width in (512, 1024, 4096, 65536):
            raw = database(width) + b"\x00unaligned tail"
            with self.subTest(width=width):
                _, stats = self.check_both(raw, "sqlite", width)
                self.assertGreater(stats["rows"], 650)
                self.assertGreaterEqual(stats["templates"], 2)

    def test_varint_and_nonlocal_cells(self):
        self.assertEqual(templates._varint(b"\xff" * 9, 0, 9), (2**64 - 1, 9))
        with self.assertRaises(ValueError):
            templates._varint(b"\x80", 0, 1)
        with self.assertRaises(ValueError):
            templates._cell(b"\x84\x00\x01", 0, 3, True, 512)
        for bad in (b"\x02\x02\x0a", b"\x04\x02\x01\x01\x02", b"\x02\xff\x01"):
            with self.assertRaises(ValueError):
                templates._cell(bad, 0, len(bad), False, 4096)
        self.assertIsNone(templates.transform(bytes(8192), "sqlite"))
        self.assertIsNone(templates.transform(database(), "sqlite", 3000))

    def test_nested_duplicate_keys_and_exact_format(self):
        data = documents() + b"\x00broken " + documents()
        _, stats = self.check_both(data, "json")
        self.assertEqual(stats["templates"], 1)
        self.assertEqual(stats["rows"], 1800)

    def test_spacing_orders_and_unrecognized_tokens(self):
        data = b'{"a":1, "b":"x"}{"b":"x","a": 1}{"a":1,"b":"x"}\r\n\x00' * 40
        _, stats = self.check_both(data, "json")
        self.assertEqual(stats["templates"], 3)
        self.assertIsNone(templates.transform(b"just text " * 512, "json"))

    def test_numeric_lane_and_lexical_fallback(self):
        numbers = [4294967295, 0, 5, 4, 1001, 7] * 120
        lane = templates._Lane()
        for number in numbers:
            lane.add(str(number).encode())
        # Exercise both directions of uint32 wrap.
        data = b"\n".join(b'{"v":' + str(x).encode() + b',"b":1}' for x in numbers)
        self.check_both(data, "json")
        ascending = templates._Lane()
        for i in range(2048):
            ascending.add(str(i).encode())
        self.assertEqual(ascending._decimal()[0], 137)
        for value in (b"01", b"1e2", b"-1", b"4294967296", b"1.0", b""):
            col = templates._Lane()
            for _ in range(20):
                col.add(value)
            self.assertIsNone(col._decimal())

    def test_filters_and_corruption(self):
        raw = documents()
        body, _ = self.check_both(raw, "json")
        dg = hashlib.sha256(raw).digest()
        for kind, codec in ((9, "zstd-22"), (10, "lzma2-text")):
            frame = routing.frame(body, codec)
            for direct in (True, False):
                opts = dict(wide=True, direct=direct)
                self.assertEqual(solid.expand(kind, frame, len(raw), dg, **opts), raw)
                for bad in (frame[:-1], frame + b"x"):
                    with self.assertRaises(ACAError):
                        solid.expand(kind, bad, len(raw), dg, **opts)
                with self.assertRaises(ACAError):
                    solid.expand(kind, frame, len(raw), bytes(32), **opts)
            with self.assertRaises(ACAError):
                solid.expand(kind, frame, len(raw), dg, wide=False)
        for broken in (
            body[:4],
            body[:-1],
            body + b"q",
            b"T" + body[1:],
            body[:6] + b"\xff" + body[7:],
        ):
            for kernels in (None, K):
                with self.assertRaises(ACAError):
                    templates.inverse(broken, len(raw), kernels)

    @unittest.skipUnless(hasattr(K, "untemplate"), "Build AC10 native module")
    def test_portable_and_c_agree_on_changed_tokens(self):
        data = documents()
        stream, _ = templates.transform(data, "json")
        rng = random.Random(455)
        for _ in range(90):
            mutated = bytearray(stream)
            mutated[rng.randrange(len(stream))] ^= 1 << rng.randrange(8)
            observations = []
            for kernel in (K, None):
                try:
                    observations.append(templates.inverse(bytes(mutated), len(data), kernel))
                except ACAError:
                    observations.append(None)
            self.assertEqual(observations[0], observations[1])


class Prediction(unittest.TestCase):
    def test_width_dispatch_and_bad_frames(self):
        base = random.Random(97).randbytes(17294)
        target = bytearray(base)
        target[::21] = bytes(len(target[::21]))
        digest = hashlib.sha256(target).digest()
        for width in distant.WIDTHS:
            frame = zstd.compress(shuffle(xor(base, target), width))
            self.assertEqual(distant.inverse(base, width, frame, digest), target)
            with patch.object(rules, "kernels", None):
                self.assertEqual(distant.inverse(base, width, frame, digest), target)
            for malformed in (frame[:-1], frame + b"x", b"broken"):
                with self.assertRaises(ACAError):
                    distant.inverse(base, width, malformed, digest)
        for width in (0, 65, 255):
            with self.assertRaises(ACAError):
                distant.inverse(base, width, frame, digest)
        with self.assertRaises(ACAError):
            distant.inverse(base, 64, frame, bytes(32))

    def test_eviction_and_local_reuse(self):
        data = random.Random(8).randbytes(16384)
        delta = data[:300] + b"new" + data[303:]
        entry = object()
        index = distant.Index()
        index.remember(entry, 0, "g", data, [(5, 0, len(data))], 0)
        self.assertIsNone(index.predict(entry, "g", delta, 3, {}))
        self.assertIsNone(index.predict(object(), "g", delta, 3, {5: True}))
        self.assertIsNone(index.predict(object(), "other", delta, 3, {}))
        self.assertIsNone(index.predict(object(), "g", data, 3, {}))
        with patch.object(distant, "MAX_BASES", 1):
            index.remember(object(), 0, "g", bytes(len(data)), [(6, 0, len(data))], len(data))
        self.assertEqual(len(index.bases), 1)
        self.assertIsNone(index.predict(object(), "g", delta, 3, {}))


class StructuralArchives(Fixtures):
    def versions(self):
        base = random.Random(771).randbytes(192 * 1024)
        target = bytearray(base)
        target[19::32] = bytes(len(target[19::32]))
        (self.src / "a.bin").write_bytes(base)
        (self.src / "z.bin").write_bytes(target)
        return base, target

    def test_plan_validation(self):
        (self.src / "x.db").write_bytes(database())
        plan = self.plan(structural=True, sample_mib=1)
        check_plan(plan)
        route = plan["routes"]["database"]
        self.assertEqual(route["template"], "records")
        self.assertEqual(route["page_bytes"], 4096)
        for change in (dict(page_bytes=55), dict(template="schema"), dict(template="run")):
            p = copy.deepcopy(plan)
            p["routes"]["database"].update(change)
            with self.assertRaises(ACAError):
                check_plan(p)
        for changed in (None, ["schema"], ["records"] * 2, ["other"], ["records", {}], True):
            with self.assertRaises(ACAError):
                check_plan({**plan, "features": changed})
        for args in (
            dict(structural=1),
            dict(features=["x"]),
            dict(features="schema"),
            dict(structural=True, features=[]),
        ):
            with self.assertRaises(ACAError):
                self.plan(**args)
        self.assertTrue(parser().parse_args(["plan", "src", "--structural"]).structural)
        self.assertEqual(
            parser()
            .parse_args(
                ["plan", "src", "--structure-feature", "records", "--structure-feature", "predict"]
            )
            .features,
            ["records", "predict"],
        )

    def test_selected_cross_file_without_basis(self):
        _, target = self.versions()
        p = self.plan(features=["predict"], file_frames=True, cdc=False, sample_mib=1)
        r = pack([self.src], self.archive, p)
        self.assertEqual(self.archive.read_bytes()[:8], solid.MAGIC10)
        self.assertEqual(r["predictions"]["blocks"], 1)
        self.assertEqual(r["solid_groups"], 1)
        self.assertEqual(read_archive(self.archive)["predicted_blocks"], 1)
        with patch.object(rules, "kernels", None):
            selected = self.restore(member=self.src.name + "/z.bin")
        self.assertEqual(selected["selected_bytes"], len(target))
        self.assertEqual((self.dest / self.src.name / "z.bin").read_bytes(), target)
        self.assertFalse((self.dest / self.src.name / "a.bin").exists())

    def test_local_and_exact_blocks_keep_existing_paths(self):
        base, _ = self.versions()
        a = pack([self.src], self.archive, self.plan(features=["predict"], cdc=False))
        self.assertEqual(a["predictions"], {})
        (self.src / "z.bin").write_bytes(base)
        p = self.plan(features=["predict"], file_frames=True, cdc=False)
        r = pack([self.src], self.home / "same.aca", p)
        self.assertEqual(r["exact_shared_bytes"], len(base))
        self.assertFalse(r["predictions"].get("blocks"))

    def test_multiple_blocks_and_unaligned_base(self):
        base = random.Random(1771).randbytes(BLOCK + 32768)
        target = bytearray(base)
        target[111::1000] = bytes(len(target[111::1000]))
        (self.src / "a.bin").write_bytes(base)
        (self.src / "b.bin").write_bytes(target)
        r = pack(
            [self.src],
            self.archive,
            self.plan(features=["predict"], file_frames=True, cdc=False, sample_mib=1),
        )
        self.assertEqual(r["predictions"]["blocks"], 2)
        self.assertTrue(self.restore()["verified"])
        self.assertMatches(self.src)

    def test_unused_patch_still_checked(self):
        self.versions()
        p = self.plan(features=["predict"], file_frames=True, cdc=False, sample_mib=1)
        pack([self.src], self.archive, p)
        original = solid._records

        def corrupt(*args, **kwargs):
            for tag, item in original(*args, **kwargs):
                if tag == b"X":
                    item = (*item[:4], bytes(32), item[5])
                yield tag, item

        with patch.object(solid, "_records", corrupt):
            with self.assertRaisesRegex(ACAError, "Prediction checksum"):
                self.restore(member=self.src.name + "/a.bin")
            with self.assertRaisesRegex(ACAError, "Prediction checksum"):
                read_archive(self.archive)
        self.assertFalse(self.dest.exists())

    def test_reject_invalid_prediction_metadata(self):
        import io

        for width, length in ((0, 4), (32, 0), (8, 65537), (8, 6)):
            page = b"X" + distant.PATCH.pack(0, 0, 8192, width, length, bytes(32)) + b"test"
            body = zstd.compress(page)
            with self.assertRaises(ACAError):
                list(solid._records(io.BytesIO(body), [(0, len(body), len(page))], True))
        valid = b"X" + distant.PATCH.pack(0, 0, 8192, 1, 4, bytes(32)) + b"test"
        body = zstd.compress(valid)
        with self.assertRaises(ACAError):
            list(solid._records(io.BytesIO(body), [(0, len(body), len(valid))]))

    def test_ac10_fit_and_legacy_guard(self):
        (self.src / "demo.json").write_bytes(documents())
        policy = self.plan(features=["schema"], sample_mib=1)
        pack([self.src], self.archive, policy)
        target = self.home / "chosen.aca"
        fit([(self.archive, self.archive, target)], self.archive.stat().st_size)
        self.assertEqual(target.read_bytes()[:8], solid.MAGIC10)
        self.assertTrue(read_archive(target)["verified"])
        legacy = self.home / "legacy.aca"
        pack([self.src], legacy, self.plan(compact=True, sample_mib=1))
        self.assertEqual(legacy.read_bytes()[:8], solid.MAGIC9)
        with self.assertRaises(ACAError):
            fit([(legacy, self.archive, self.home / "mixed.aca")], 10**7)
