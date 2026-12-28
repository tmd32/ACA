"""AC14 integer preservation, both readers, planner and archive policy."""

import copy
import hashlib
import random
import sqlite3
import unittest
from contextlib import closing

from aca import fit, integers, rules, solid
from aca import relational as rows
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import BLOCK, ACAError
from aca.planner import check_plan
from aca.routing import frame
from tests.test_engine import Fixtures
from tests.test_indexes import indexed, reordered

K = rules.kernels
MIN = -(1 << 31)
MAX = (1 << 31) - 1
EDGES = (
    None,
    MIN,
    MAX,
    MIN,
    -8388609,
    -8388608,
    -32769,
    -32768,
    -129,
    -128,
    -127,
    -2,
    -1,
    0,
    1,
    2,
    126,
    127,
    128,
    129,
    32767,
    32768,
    8388607,
    8388608,
    None,
    0,
    -1,
    MAX,
    None,
    MIN,
    0,
    MIN,
)


def signed(count=1800, page=1024):
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute(f"PRAGMA page_size={page}")
        db.execute("CREATE TABLE numbers(a,b,c,d,e,f,g)")
        db.executemany(
            "INSERT INTO numbers VALUES(?,?,?,?,?,?,?)",
            (
                (
                    i + 17983,
                    10 * i - 16750,
                    None if i % 3 else -i,
                    EDGES[i % len(EDGES)],
                    f"label-{i % 33}",
                    2**47 + i,
                    MAX if i % 2 else MIN,
                )
                for i in range(count)
            ),
        )
        return db.serialize()


def models(raw, page=1024, ranked=False):
    for body, stats in rows.variants(raw, page, ranked=ranked, integer_columns=True):
        if "integer_columns" in stats:
            yield body, stats


def slots(buf, length):
    """Offsets and sizes of both streams in every column, in wire order."""
    offset = 5 + (length >> (buf[0] & 127))

    def part():
        nonlocal offset
        size = rows.U32.unpack_from(buf, offset)[0]
        offset += size + 4
        return offset - size, size

    for _ in range(6):
        part()
    while offset < len(buf):
        yield part(), part()


def cell(n):
    if n is None:
        return 0, b""
    if n >= 0:
        return rows._int(n)
    for width in (1, 2, 3, 4):
        if n >= -(1 << (width * 8 - 1)):
            return width, n.to_bytes(width, "big", signed=True)
    raise AssertionError


class Prediction(unittest.TestCase):
    def test_both_modes_and_signed_wrap(self):
        rng = random.Random(709)
        values = EDGES + tuple(rng.randint(MIN, MAX) for _ in range(500)) + EDGES
        col = rows._Column()
        for value in values:
            col.add(*cell(value), -1)
        for mode in (integers.DIRECT, integers.DELTA):
            codes, extra = integers._encode(col.tags, col.values, None, mode)
            self.assertEqual(len(codes), len(values))
            self.assertEqual(codes.count(integers.NULL), values.count(None))
            fields = (bytes((mode,)) + codes, extra)
            f = rows._Reader(b"".join(rows.U32.pack(len(v)) + v for v in fields))
            decoder = rows._Decoder(f, True)
            f.done()
            for n in values:
                t, v, key = decoder.field(-1, True)
                self.assertEqual((t, v), cell(n))
                self.assertEqual(key, n if n is not None and 0 <= n < 128 else -1)
            decoder.tags.done()
            decoder.body.done()

    def test_long_value_history_and_context(self):
        previous = bytes([129, 130, 129, 129, 131, 130])
        values = (500, 900, 500, 500, None, 900)
        c = rows._Column()
        for n, key in zip(values, previous, strict=True):
            c.add(*cell(n), key - 128)
        self.assertEqual(c.tags, bytes([2, 2, 11, 10, 0, 11]))
        out = integers._encode(c.tags, c.values, previous, integers.DELTA)
        self.assertIsNotNone(out)
        self.assertIsNone(integers._encode(c.tags, c.values, None, integers.DELTA))
        self.assertIsNone(integers._encode(c.tags, c.values, bytes([9]) * 6, integers.DELTA))

    def test_decline_unsupported_or_nonminimal_sources(self):
        for tags, body in (
            ([10], b""),
            ([11], b""),
            ([9], b""),
            ([7], bytes(8)),
            ([1], b"\x01"),
            ([1], b"\x3f"),
            ([2], b"\x00\x7f"),
            ([2], b"\xff\x80"),
            ([3], b"\xff\x80\x00"),
            ([4], b"\x00\x00\x80\x00"),
            ([5], bytes(6)),
            ([128], b"extra"),
        ):
            self.assertIsNone(integers._encode(bytes(tags), body, b"\x80", integers.DELTA))
        self.assertIsNone(integers.candidate(bytes([2]) * 80, bytes(160), None))

    def test_signed_columns_and_overflow_pages(self):
        for page in (512, 1024, 4096, 8192, 16384):
            raw = signed(page=page) + b"unaligned"
            found = list(models(raw, page))
            self.assertEqual(len(found), 1)
            body, stats = found[0]
            self.assertGreaterEqual(stats["integer_columns"], 1)
            self.assertGreater(stats["integer_rows"], 100)
            self.assertLess(len(body), rows.limit(len(raw)))
            self.assertEqual(body[0], page.bit_length() - 1)
            for kernel in (None, K, object()):
                self.assertEqual(integers.inverse(body, len(raw), kernel), raw)

    def test_context_projection_with_integer_field(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("PRAGMA page_size=1024")
            db.execute("CREATE TABLE history(seq, code, amount, other)")
            rng = random.Random(420)
            for i in range(2700):
                key = rng.randrange(64)
                db.execute(
                    "INSERT INTO history VALUES(?,?,?,?)",
                    (50000 - i * 5, key, key % 29, key % 11 if i % 16 else key + 0.5),
                )
            raw = db.serialize()
        body, stats = list(models(raw, 1024, True))[-1]
        self.assertGreater(stats["context_predictions"], 0)
        self.assertGreater(stats["integer_columns"], 0)
        self.assertTrue(body[0] & 128)
        for lib in (None, K):
            self.assertEqual(integers.inverse(body, len(raw), lib), raw)

    def test_projection_and_plain_columns(self):
        for raw, page in ((indexed(), 1024), (reordered(), 2048)):
            pair = list(models(raw, page, True))
            self.assertEqual(len(pair), 2)
            for i, (body, stats) in enumerate(pair):
                self.assertEqual(bool(body[0] & 128), bool(i))
                self.assertEqual("ranked_pages" in stats, bool(i))
                for lib in (None, K):
                    self.assertEqual(integers.inverse(body, len(raw), lib), raw)

    def test_bounded_headers_and_streams(self):
        raw = signed()
        body, _ = next(models(raw))
        size = len(raw)
        offsets = list(slots(body, size))
        self.assertGreater(len(offsets), 2)

        def edit(blob, at, replace, width=1):
            return blob[:at] + replace + blob[at + width :]

        invalid = [
            body[:-1],
            body + b"x",
            b"\x08" + body[1:],
            b"\x91" + body[1:],
            b"\x8a" + body[1:],
        ]
        plain = bytearray(body)
        for (t, nt), (v, nv) in offsets:
            self.assertGreaterEqual(nt, 1)
            plain[t] = 0
            invalid.append(edit(body, t, b"\x03"))
            if body[t]:
                invalid.append(edit(body, t - 4, rows.U32.pack(1) + body[t : t + 1], 4 + nt))
                invalid.append(edit(body, t - 4, bytes(4), 4 + nt))
                invalid.append(
                    edit(body, v - 4, rows.U32.pack(nv + 1) + body[v : v + nv] + b"x", 4 + nv)
                )
                escape = edit(body, t + 1, b"\xff")
                for extra in (b"", b"\x80\x00", b"\xff\xff\xff\xff\x10", b"\xff\xff\xff\xff\x0f"):
                    invalid.append(edit(escape, v - 4, rows.U32.pack(len(extra)) + extra, 4 + nv))
        invalid.append(bytes(plain))
        for data in invalid:
            for kernel in (None, K):
                with self.assertRaises(ACAError):
                    integers.inverse(data, size, kernel)
        for n in (-1, 0, 1, size - 1, size + 1, rows.MAX_GROUP + 1):
            for kernel in (None, K):
                with self.assertRaises(ACAError):
                    integers.inverse(body, n, kernel)

    def test_frames_and_budget(self):
        raw = signed()
        body, _ = next(models(raw))
        digest = hashlib.sha256(raw).digest()
        for kind, codec in ((solid.INTEGER_ZSTD, "zstd-22"), (solid.INTEGER_LZMA, "lzma2-text")):
            packed = frame(body, codec)
            for direct in (False, True):
                self.assertEqual(
                    solid.expand(kind, packed, len(raw), digest, wide=True, direct=direct), raw
                )
            with self.assertRaises(ACAError):
                solid.expand(kind, packed, len(raw), bytes(32), wide=True)
            with self.assertRaises(ACAError):
                solid.expand(kind, packed, len(raw), digest)
            direct, charge = solid._dispatch(len(raw), len(packed), kind, True, 0, "stream")
            self.assertFalse(direct)
            self.assertGreater(charge, 88 * BLOCK)
            self.assertGreater(kind, solid.METHOD_LIMIT[solid.MAGIC13])
            self.assertLessEqual(kind, solid.METHOD_LIMIT[solid.MAGIC14])

    @unittest.skipUnless(hasattr(K, "unintegers"), "Build the AC14 kernels")
    def test_changed_models_match_native(self):
        rng = random.Random(65536)
        for raw in (indexed(count=550), signed(440)):
            for body, _ in models(raw, 1024, True):
                nbytes = len(raw)

                def run(test, kernel, n=nbytes):
                    try:
                        return integers.inverse(test, n, kernel)
                    except ACAError:
                        return None

                for _ in range(40):
                    altered = bytearray(body)
                    altered[rng.randrange(len(body))] ^= 1 << rng.randrange(8)
                    value = bytes(altered)
                    self.assertEqual(run(value, None), run(value, K))


class Archives(Fixtures):
    def test_plan_and_compatibility(self):
        raw = signed()
        (self.src / "events.sqlite").write_bytes(raw)
        p = self.plan(features=["integers"], goal="fast", sample_mib=1)
        self.assertEqual(p["features"], ["records", "integers"])
        self.assertTrue(p["optimize"])
        self.assertTrue(next(iter(p["routes"].values()))["integers"])
        self.assertNotIn("indexes", next(iter(p["routes"].values())))
        self.assertEqual(
            parser().parse_args(["plan", "src", "--structure-feature", "integers"]).features,
            ["integers"],
        )
        for changes in (
            dict(features=["integers"]),
            dict(features=["records"]),
            dict(optimize=False),
        ):
            with self.assertRaises(ACAError):
                check_plan(dict(p, **changes))
        for flag in (None, 1, False, "on"):
            broken = copy.deepcopy(p)
            next(iter(broken["routes"].values()))["integers"] = flag
            with self.assertRaises(ACAError):
                check_plan(broken)
        result = pack([self.src], self.archive, p)
        self.assertIn("integers_zstd", result["solid_methods"])
        self.assertGreater(result["optimization_trials"]["integers"]["integer_columns"], 0)
        self.assertTrue(read_archive(self.archive, decoder="stream", memory_mib=1)["verified"])
        blob = self.archive.read_bytes()
        self.assertEqual(blob[:8], solid.MAGIC14)
        invalid = solid.MAGIC13 + blob[8:-32]
        self.archive.write_bytes(invalid + hashlib.sha256(invalid).digest())
        with self.assertRaises(ACAError):
            self.restore()
        self.assertFalse(self.dest.exists())

    def test_partial_restore_and_byte_limit(self):
        raw = signed()
        (self.src / "measure.db").write_bytes(raw)
        (self.src / "index.sqlite").write_bytes(indexed())
        sources = []
        for goal in ("fast", "smallest"):
            dest = self.home / goal
            p = self.plan(optimize=True, by_extension=True, goal=goal, sample_mib=1)
            result = pack([self.src], dest, p, workers=2, pack_memory_mib=4)
            self.assertEqual(dest.read_bytes()[:8], solid.MAGIC14)
            self.assertIn("integers", result["optimization_trials"])
            sources.append(dest)
        cap = min(d.stat().st_size for d in sources)
        fitted = fit.fit([(*sources, self.archive)], cap, group_workers=2)
        self.assertLessEqual(fitted["archive_bytes"], cap)
        member = self.src.name + "/measure.db"
        restored = self.restore(member=member, group_workers=2)
        self.assertTrue(restored["verified"])
        self.assertEqual((self.dest / member).read_bytes(), raw)
        self.assertFalse((self.dest / self.src.name / "index.sqlite").exists())
