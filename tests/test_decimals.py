"""Exact decimal predictor boundaries, archive policy and native parity."""

import copy
import hashlib
import random
import unittest
from unittest.mock import patch

from aca import cost, fit, routing, rules, solid, values
from aca import decimals as D
from aca import templates as T
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import BLOCK, ACAError
from aca.planner import check_plan
from aca.routing import frame
from tests.test_engine import Fixtures
from tests.test_values import wrap

READERS = (None, rules.kernels) if hasattr(rules.kernels, "undecimals") else (None,)


def number(m, d):
    text = str(abs(m)).zfill(d + 1)
    if d:
        text = text[:-d] + "." + text[-d:]
    return (("-" if m < 0 else "") + text).encode()


def tracks(n=1550, *, arrays=False):
    rng = random.Random(6147)
    rows = []
    for i in range(n):
        lon = number(-112_014_750_000_000_000 + i * 123_000_000_000 + rng.randrange(-80, 80), 15)
        lat = number(43_432_108_000_000_000 + i * 42_000_000_000 + rng.randrange(-90, 90), 15)
        if arrays:
            row = b"[ " + lat + b", " + lon + b"]"
        else:
            if i % 71 == 0:
                lon = [
                    b"-0.000",
                    b"-0",
                    b"null",
                    b"1.2300e-004",
                    b'"4.0000"',
                    b"99999999999999999999",
                ][(i // 71) % 6]
            row = (
                b'{"tag":"channel-%03d","lat":' % rng.randrange(31) + lat + b',"lon":' + lon + b"}"
            )
        rows.append(row)
    return b"[\n" + b",\r\n".join(rows) + b"]\n"


def code(x):
    out = bytearray()
    T._number(out, (x << 1) ^ (x >> 63))
    return bytes(out)


def lane(tags=b"\0", scale=0, a=0, b=0, x=b"", y=b"", extra=b"", count=None):
    h = D.HEAD.pack(len(tags) if count is None else count, scale, a, b, len(x), len(y))
    return values._lane(141, h + tags + extra, x + y)


class Predictor(unittest.TestCase):
    def verify(self, stream, raw):
        for lib in READERS:
            self.assertEqual(D.inverse(stream, len(raw), lib), raw)
            for inverse in (values.inverse, T.inverse):
                with self.assertRaises(ACAError):
                    inverse(stream, len(raw), lib)

    def reject(self, stream, size=64):
        for lib in READERS:
            with self.assertRaises(ACAError):
                D.inverse(stream, size, lib)

    def test_scales_signs_and_rounding(self):
        # Include values on both sides of ties, rollover into the next digit,
        # 18 significant digits, a missing fractional part and signed zero.
        rows = [
            (0, 0),
            (128, 0),
            (145, 0),
            (1, 5),
            (1, -5),
            (1, -15),
            (3, 9995),
            (3, -9995),
            (17, 1),
            (17, -1),
            (17, D.MAX),
            (17, -D.MAX),
            (16, 44_222_222_333_444_555),
        ]
        for scale in range(18):
            first, last = bytearray(), bytearray()
            raw = bytearray()
            for tag, x in rows:
                d = tag & 127
                unit = D.POW[abs(d - scale)]
                h = (x + unit // 2) // unit if d >= scale else x * unit
                r = x - h * unit if d >= scale else 0
                first += code(h)
                last += code(r)
                raw += b"-" if tag & 128 else b""
                raw += number(x, d) + b"\n"
            column = lane(bytes(d for d, _ in rows), scale, 1, 1, first, last)
            self.verify(wrap(column, len(rows), after=b"\n"), bytes(raw))

    def test_binary_predictors_against_integer_reference(self):
        rng = random.Random(6021)
        for mode in (32, *range(64, 74), *range(96, 106)):
            tags, first, last, raw = (bytearray() for _ in range(4))
            for i in range(328):
                d = i % 18
                x = rng.choice(
                    (0, 1, 5, 10 ** min(d, 16) - 1, rng.randrange(10 ** min(18, d + 3)), D.MAX)
                )
                if i & 2:
                    x = -x
                pair = D._binary(mode, x, d)
                if pair is None:
                    continue
                h, r = pair
                self.assertEqual(D._reconstruct(mode, d, h, r), x)
                first += code(h)
                last += code(r)
                tags.append(d)
                raw += b" " * 24 + number(x, d)
            self.assertGreater(len(tags), 128)
            self.verify(wrap(lane(tags, mode, 1, 1, first, last), len(tags), b" " * 24), bytes(raw))

    def test_vector_families_and_literals(self):
        for flag in (0, 16):
            for width in range(1, 9):
                limit = (1 << (8 * width)) - 1
                signed = min(D.MAX, limit // 2)
                first = [signed, -signed, 1, -1] if not flag else [signed, -signed, -1, 1]
                values_in = [sum(first[: i + 1]) for i in range(len(first))] if flag else first
                raw = b" ".join(number(x, 0) for x in values_in) + b" "
                codes = [(v << 1) ^ (v >> 63) for v in first]
                body = b"".join(x.to_bytes(width, "little") for x in codes)
                planes = b"".join(body[j::width] for j in range(width))
                self.verify(wrap(lane(bytes(4), a=flag + 1 + width, x=planes), 4, after=b" "), raw)
                if width <= 3:
                    for escape in (0, 1, 127, 128, 20000):
                        v = limit + escape
                        expected = (v >> 1) ^ -(v & 1)
                        extra = bytearray()
                        T._number(extra, escape)
                        buf = lane(a=flag + 9 + width, x=bytes([255]) * width + extra)
                        self.verify(wrap(buf), str(expected).encode())
        t = b"-42.5000e+003"
        column = lane(bytes([0, 254, 255, 128, 132]), extra=T.SHORT.pack(len(t)) + t)
        self.verify(wrap(column, 5, after=b","), b"0,null," + t + b",-0,-0.0000,")

    def test_invalid_metadata_codes_and_extremes(self):
        for mode in (13, 14, 15, 16, 29, 30, 31, 32, 64, 255):
            self.reject(wrap(lane(a=mode)), 1)
        for scale in (18, 31, 33, 63, 74, 95, 106, 255):
            self.reject(wrap(lane(scale=scale)), 1)
        for invalid in (
            lane(count=0),
            lane(count=T.MAX_ROWS + 1),
            lane(count=2),
            lane(tags=b"\xfe"),
            lane(tags=b"\xff"),
            lane(tags=b"\x12"),
            lane(tags=b"\x80", a=1, x=code(1)),
            lane(extra=b"0"),
            lane(a=0, x=b"\0"),
            lane(a=1, x=b""),
            lane(a=1, x=b"\x80\0"),
            lane(a=1, x=b"\x80" * 9),
            lane(a=1, x=b"\xff" * 8 + b"\x7f"),
            lane(a=2, x=b""),
            lane(a=2, x=b"\0\0"),
            lane(a=9, x=b"\xff" * 8),
            lane(a=10, x=b"\xff"),
            lane(a=10, x=b"\0\0"),
            lane(scale=1, a=1, x=code(1)),
            lane(b"\1", b=1, y=code(5)),
            lane(b"\1", b=1, y=code(-6)),
            lane(b"\x11", a=1, x=code(D.MAX)),
            lane(scale=32, a=1, x=code(35 << 23)),
            lane(scale=64, a=1, x=code(1 << 24)),
            lane(a=1, x=code(D.MAX + 1)),
        ):
            self.reject(wrap(invalid), 1)
        self.reject(wrap(lane(b"\x00\xff", extra=b"\x01\0"), 2), 2)
        self.reject(wrap(lane(b"\x00\xff", extra=b"\0\0"), 2), 1)
        self.reject(wrap(lane(b"\0\0", a=17, x=code(D.MAX) + code(1)), 2), 37)
        self.reject(wrap(lane(), gap=lane()), 1)
        self.reject(b"R" + wrap(lane())[1:], 1)
        self.reject(wrap(T.LANE.pack(1, 0, 1) + b"a"), 1)
        self.reject(wrap(lane(), after=b"ab"), 2)
        self.reject(wrap(lane()) + b"0", 1)

    def test_competition_shared_schema_and_sparse_values(self):
        for arrays in (False, True):
            raw = tracks(arrays=arrays)
            layout = T.collect(raw, "json")
            if layout:
                values.prepare(raw, layout)
            packed, stats = D.prepare(raw, layout)
            self.assertGreater(stats["decimal_columns"], 0)
            self.assertGreater(stats["decimal_tokens"], 1200)
            self.assertEqual(bool(stats.get("member_layout")), arrays)
            self.verify(packed, raw)
            if not arrays:
                self.assertIn("value_columns", stats)
            bare, details = D.transform(raw, dictionaries=False)
            self.assertNotIn("value_columns", details)
            self.verify(bare, raw)
        self.assertIsNone(D.transform(b'[{"amount":100}]' * 256))
        self.assertIsNone(D.probe(b'{"id":0}' * 500))

    def test_numeric_outlier_literal_order(self):
        col = T._Lane()
        items = [b"4.25"] * 180
        items[12:18] = [b"null", b"999999999999999999", b"2.50E+6", b"0.5000", b"-0", b"true"]
        for t in items:
            col.add(t)
        shape, digits, nums = D._parse(col)
        first, tail, skip = D._axes(2, digits, nums)
        self.assertEqual(list(skip), [12])
        meta = D._book(col, shape, skip)
        _, a, x = D._vector(first)
        _, b, y = D._vector(tail)
        field = lane(meta[: len(items)], 2, a, b, x, y, meta[len(items) :])
        self.verify(wrap(field, len(items), after=b" "), b" ".join(items) + b" ")

    def test_mixed_rows_and_long_vectors(self):
        rng = random.Random(11)
        points = [
            number(36_200_000_000_000_000 + j * 1_237_000_000_000 + rng.randrange(20), 15)
            for j in range(1480)
        ]
        rows = [
            b'["key]-%02d\\"[", ' % (j % 21) + p + b', false,null,"x, y"]'
            for j, p in enumerate(points)
        ]
        mixed = b'{"readings": [\r\n' + b",\r\n".join(rows) + b"\n]}"
        vector = b"[\n" + b", ".join(points) + b",-0.0000000000001]"
        for stream, layout in ((mixed, "array_layout"), (vector, "vector_layout")):
            content, info = D.transform(stream)
            self.verify(content, stream)
            self.assertEqual(info[layout], 1)
            self.assertTrue(D.probe(stream)["selected"])
            self.assertGreater(info["decimal_tokens"], 1000)
            # An incomplete probe can end between a sign and a decimal digit.
            for cut in (3, 17):
                partial = stream[:-cut]
                chunk, _ = D.transform(partial, dictionaries=False)
                self.verify(chunk, partial)
        self.assertIsNone(D.transform(b'[123.0,"unterminated]'))
        self.assertIsNone(D.transform(b"[1," + b"0" * 70000 + b".4]"))

    def test_quoted_fields_and_exponents(self):
        suffix = b"E+000000017"
        field = lane(
            bytes([D.QUOTED | D.NEG_ZERO | D.SUFFIX | 3, D.SUFFIX, D.QUOTED | 4]),
            extra=bytes([len(suffix)]) + suffix + b"\x03e-0",
        )
        self.verify(wrap(field, 3, after=b","), b'"-0.000E+000000017",0e-0,"0.0000",')
        for extra in (
            b"",
            b"\0",
            b"\x01e",
            b"\x02e",
            b"\x02e+",
            b"\x02eQ",
            b"\x02G1",
            b"\x0bE1234567890",
            b"\x0cE-1234567890",
            b"\x02e1Q",
        ):
            self.reject(wrap(lane(bytes([D.SUFFIX]), extra=extra)), 3)
        self.reject(wrap(lane(bytes([D.QUOTED]))), 2)
        self.reject(wrap(lane(bytes([D.QUOTED | D.NEG_ZERO]))), 3)
        rng = random.Random(3951)
        parts = []
        for i in range(1472):
            value = number(83_100_000_000_000_000 + i * 31_000_000_000 + rng.randrange(80), 15)
            value += (b"e-05", b"E+003", b"", b"e12")[i % 4]
            if i % 3:
                value = b'"' + value + b'"'
            parts.append(value)
        parts[1:7] = [b'"007.0"', b'"+2"', b"null", b'"-0.000"', b"1e-0000000001", b'".00"']
        raw = b"[" + b",".join(parts) + b"]"
        data, info = D.transform(raw, dictionaries=False)
        self.assertGreater(info["decimal_tokens"], 1450)
        self.verify(data, raw)
        scientific = b"[" + b", ".join(b"%dE+001" % (1000000 + i) for i in range(980)) + b"]"
        data, info = D.transform(scientific, dictionaries=False)
        self.verify(data, scientific)

    def test_screening_and_exhaustive_routes(self):
        raw = tracks(14200)
        self.assertGreater(len(raw), BLOCK)
        route = dict(
            kind="json",
            group_mib=32,
            codecs=["zstd-22"],
            goal="fast",
            template="schema",
            optimize=True,
            decimals=True,
            values=True,
        )
        d = {}
        a, b, n = routing.compress(raw, None, False, None, route, d)
        self.assertEqual((a, n), (solid.DECIMAL_ZSTD, 0))
        self.assertEqual(solid.expand(a, b, len(raw), hashlib.sha256(raw).digest(), wide=True), raw)
        result = d["refinement"]
        self.assertEqual(result["screened_groups"], 1)
        self.assertLessEqual(100 * len(b), 90 * result["control_zstd12_bytes"])
        self.assertNotIn("baseline_bytes", result)
        # Short, partial and dense proposals must retain the complete comparison.
        tiny = tracks(320)
        for control, body in ((b"a" * 100, b"b" * 100), (tiny, tiny)):
            trial = (body, dict(covered_bytes=len(control)))
            self.assertIsNone(
                routing._screen_fields(control, [(control, 0)], route, (None, None, trial), {})
            )
            trial = (b"x", dict(covered_bytes=1))
            self.assertIsNone(
                routing._screen_fields(control, [(control, 0)], route, (None, trial, None), {})
            )
        with patch.object(routing, "_screen_fields", side_effect=AssertionError("exhaustive path")):
            for subset in (dict(goal="smallest"), dict(goal="balanced")):
                d = {}
                routing.compress(raw, None, False, None, dict(route, **subset), d)
                self.assertNotIn("screened_groups", d["refinement"])

    def test_field_cost_requires_a_real_inverse_gain(self):
        short = {"bytes": 1000, "ns": 200}
        quick = {"bytes": 1090, "ns": 100}
        jitter = {"bytes": 1001, "ns": 191}
        self.assertIs(cost.choose([short, quick], 0), short)
        self.assertIs(cost.choose([short, quick], 0, weight=0.20), quick)
        self.assertIs(cost.choose([short, quick], 5000, weight=0.20), short)
        self.assertIs(cost.choose([short, jitter], 0, weight=0.20), short)

    def test_group_digest_and_memory_charge(self):
        raw = tracks(720)
        model, _ = D.transform(raw)
        digest = hashlib.sha256(raw).digest()
        for kind, codec in ((solid.DECIMAL_ZSTD, "zstd-22"), (solid.DECIMAL_LZMA, "lzma2-text")):
            frame_bytes = frame(model, codec)
            for direct in (False, True):
                self.assertEqual(
                    solid.expand(kind, frame_bytes, len(raw), digest, wide=True, direct=direct), raw
                )
                with self.assertRaises(ACAError):
                    solid.expand(kind, frame_bytes, len(raw), bytes(32), wide=True, direct=direct)
                # This modification preserves all lengths and the field grammar.
                changed = model.replace(b"channel-", b"channel_", 1)
                self.assertNotEqual(changed, model)
                self.assertNotEqual(raw, D.inverse(changed, len(raw)))
                with self.assertRaises(ACAError):
                    solid.expand(
                        kind, frame(changed, codec), len(raw), digest, wide=True, direct=direct
                    )
            with self.assertRaises(ACAError):
                solid.expand(kind, frame_bytes, len(raw), digest)
            direct, charge = solid._dispatch(len(raw), len(frame_bytes), kind, True, 0, "stream")
            self.assertFalse(direct)
            self.assertGreater(charge, 8 * BLOCK)
            self.assertGreater(kind, solid.METHOD_LIMIT[solid.MAGIC15])
            self.assertLessEqual(kind, solid.METHOD_LIMIT[solid.MAGIC16])


class Archives(Fixtures):
    def test_policy_and_old_readers(self):
        (self.src / "log.json").write_bytes(tracks())
        p = self.plan(features=["decimals"], goal="fast", sample_mib=1)
        self.assertEqual(p["features"], ["schema", "decimals"])
        self.assertTrue(p["optimize"])
        self.assertTrue(next(iter(p["routes"].values()))["decimals"])
        self.assertEqual(
            parser().parse_args(["plan", "src", "--structure-feature", "decimals"]).features,
            ["decimals"],
        )
        for changes in (
            dict(features=["decimals"]),
            dict(features=["schema"]),
            dict(optimize=False),
        ):
            with self.assertRaises(ACAError):
                check_plan(dict(p, **changes))
        for flag in (None, 1, False, "yes"):
            changed = copy.deepcopy(p)
            next(iter(changed["routes"].values()))["decimals"] = flag
            with self.assertRaises(ACAError):
                check_plan(changed)
        result = pack([self.src], self.archive, p)
        self.assertIn("decimals_zstd", result["solid_methods"])
        self.assertGreater(result["optimization_trials"]["decimals"]["decimal_columns"], 0)
        self.assertTrue(read_archive(self.archive, decoder="stream", memory_mib=1)["verified"])
        blob = self.archive.read_bytes()
        self.assertEqual(blob[:8], solid.MAGIC16)
        invalid = solid.MAGIC15 + blob[8:-32]
        self.archive.write_bytes(invalid + hashlib.sha256(invalid).digest())
        with self.assertRaises(ACAError):
            self.restore()
        self.assertFalse(self.dest.exists())
        legacy = self.plan(features=["schema"], optimize=True, goal="fast", sample_mib=1)
        old = self.home / "legacy.aca"
        result = pack([self.src], old, legacy)
        self.assertEqual(old.read_bytes()[:8], solid.MAGIC11)
        self.assertNotIn("decimals_zstd", result["solid_methods"])
        self.assertTrue(read_archive(old)["verified"])

    def test_fit_partial_and_memory(self):
        raw = tracks(1600)
        (self.src / "events.json").write_bytes(raw)
        (self.src / "filler.txt").write_text("test" * 75, encoding="ascii")
        files = []
        for goal in ("fast", "smallest"):
            dst = self.home / goal
            p = self.plan(optimize=True, by_extension=True, goal=goal, sample_mib=1)
            result = pack([self.src], dst, p, workers=2, pack_memory_mib=4)
            self.assertEqual(dst.read_bytes()[:8], solid.MAGIC16)
            self.assertIn("decimals", result["optimization_trials"])
            files.append(dst)
        cap = min(f.stat().st_size for f in files)
        fitted = fit.fit([(*files, self.archive)], cap, group_workers=2)
        self.assertLessEqual(fitted["archive_bytes"], cap)
        member = self.src.name + "/events.json"
        restored = self.restore(member=member, group_workers=2, memory_mib=1)
        self.assertTrue(restored["verified"])
        self.assertEqual((self.dest / member).read_bytes(), raw)
        self.assertFalse((self.dest / self.src.name / "filler.txt").exists())
