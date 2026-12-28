"""AC17 column arithmetic, row address bounds and archive compatibility."""

import copy
import hashlib
import random
import unittest
from unittest.mock import patch

from aca import decimals as D
from aca import fit, routing, rules, solid, values
from aca import grids as G
from aca import templates as T
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import ACAError
from aca.planner import check_plan
from tests.test_decimals import code, number
from tests.test_engine import Fixtures

READERS = (None, rules.kernels) if hasattr(rules.kernels, "ungrids") else (None,)


def fixed(values, scale, width=0, shift=0, extra=b""):
    tags = bytes(tag for tag, _, _ in values)
    x = b"".join(code(a) for tag, a, _ in values if tag < D.NULL)
    y = b"".join(code(b) for tag, _, b in values if tag < D.NULL)
    head = D.HEAD.pack(len(tags), scale, 1, 1, len(x), len(y))
    return values_lane(head + bytes([width, shift]) + tags + extra, x + y)


def values_lane(metadata, data=b""):
    return values._lane(142, metadata, data)


def wrap(column, seq=b"\1", refs=b"", *, count=None, mode=0, gap=None):
    if count is None:
        count = seq.count(255)
    return (
        T.HEAD.pack(b"G", 1, len(seq))
        + seq
        + G.REFERENCE.pack(count, mode, len(refs))
        + refs
        + (T.LANE.pack(0, 0, 0) if gap is None else gap)
        + b"\1\1\0["
        + column
        + b"\1\0]"
    )


def path_rows(n=1200, *, reverse=True, copies=1):
    rng = random.Random(7649)

    def coord():
        head = rng.randrange(-1_000_000, 1_000_000)
        v = (head * 10**6 + 10240) // 20480
        return number(v, 6).rstrip(b"0").rstrip(b".")

    points = [b"[" + coord() + b", " + coord() + b"]" for _ in range(n)]
    body = [*points]
    if reverse:
        for _ in range(copies):
            body.extend(reversed(points))
    return b'{"points":[\n ' + b",\n ".join(body) + b'],"version":7}\n'


class GridTests(unittest.TestCase):
    def verify(self, body, raw):
        for lib in READERS:
            self.assertEqual(G.inverse(body, len(raw), lib), raw)
            for other in (D.inverse, values.inverse, T.inverse):
                with self.assertRaises(ACAError):
                    other(body, len(raw), lib)

    def reject(self, body, n=32):
        for lib in READERS:
            with self.assertRaises(ACAError):
                G.inverse(body, n, lib)

    def test_exact_projection_and_ties(self):
        # Compute the reference directly from the rational grid, including
        # negative half cases and projections spanning more than 64 bits.
        for scale in (0, 1, 5, 9):
            for shift in (1, 7, 16, 23, 30):
                rows, raw = [], bytearray()
                unit = 10**scale << shift
                for d in range(18):
                    for pos in (0, 1, 2, 17, unit // 2, unit // 2 + 1, D.MAX):
                        for x in (pos, -pos):
                            for error in (-2, 0, 1):
                                v = (x * 10**d + unit // 2) // unit + error
                                if abs(v) <= D.MAX:
                                    rows.append((d, x, error))
                                    raw += b"[" + number(v, d) + b"]"
                self.verify(wrap(fixed(rows, scale, shift=shift), b"\1" * len(rows)), bytes(raw))

    def test_canonical_width_and_spelling(self):
        rows = [
            (0, 2175000, 0),
            (D.NEG_ZERO, 0, 0),
            (D.QUOTED, -500, 0),
            (7, 1000000, 0),
            (1, 7000000, 0),
            (D.NULL, 0, 0),
            (D.RAW, 0, 0),
            (D.SUFFIX | D.QUOTED, 123456, 0),
        ]
        body = wrap(fixed(rows, 6, 7, extra=b"\3\0bad\5E-006"), b"\1" * len(rows))
        raw = b'[2.175][-0]["-0.0005"][1.000000][7][null][bad]["0.123456E-006"]'
        self.verify(body, raw)
        self.reject(body, len(raw) - 1)
        self.reject(body, len(raw) + 1)
        self.verify(wrap(fixed([(18, 1, 0)], 17, 18)), b"[0.00000000000000001]")

    def test_invalid_grid_metadata(self):
        for p, precision, shift in [(0, 0, 0), (0, 19, 0), (10, 1, 1), (0, 0, 31), (32, 0, 2)]:
            self.reject(wrap(fixed([(0, 0, 0)], p, precision, shift)), 3)
        self.reject(wrap(fixed([(19, 1, 0)], 0, 1)), 3)
        self.reject(wrap(fixed([(D.NEG_ZERO, 1, 0)], 0, 1)), 3)
        self.reject(wrap(fixed([(17, D.MAX, -D.MAX)], 0, 0, 1)), 21)
        self.reject(wrap(fixed([(0, D.MAX, D.MAX)], 0, 0, 1)), 21)
        self.reject(wrap(values_lane(D.HEAD.pack(1, 0, 0, 0, 0, 0) + b"\1\1")), 3)
        self.reject(wrap(T.LANE.pack(1, 0, 1) + b"0"), 3)
        self.reject(wrap(fixed([(0, 1, 0)], 0, 1)) + b"\0", 3)
        self.reject(wrap(fixed([(0, 1, 0)], 0, 1), refs=b"\0"), 3)

    def test_row_references_and_gaps(self):
        lane = T.LANE.pack(1, 0, 3) + b"XYZ"
        blank = T.LANE.pack(1, 0, 2) + b",."
        seq = bytes([1, 0, 1, 1, 255, 255, 0, 255])
        body = wrap(lane, seq, code(2) + code(-1) + code(-1), mode=17, gap=blank)
        self.verify(body, b"[X],[Y][Z][Z][Y].[X]")
        first = T.LANE.pack(1, 0, 1) + b"A"
        self.verify(wrap(first, b"\1\xff\xff"), b"[A][A][A]")
        # The second copy cannot itself become a source.
        self.reject(wrap(first, b"\1\xff\xff", code(0) + code(1), mode=1), 9)
        self.reject(wrap(first, b"\xff\1"), 6)
        self.reject(wrap(first, b"\1\xff", code(-1), mode=1), 6)
        self.reject(wrap(first, b"\1\xff", code(1), mode=1), 6)
        self.reject(wrap(first, b"\1\xff", b"\x80\0", mode=1), 6)
        self.reject(wrap(first, b"\1\xff", b"\0\0", mode=1), 6)
        self.reject(wrap(first, b"\1\xff", count=2), 6)
        self.reject(wrap(first, b"\1\xff", mode=16), 6)
        self.reject(wrap(first, b"\1\xff"), 5)
        self.reject(wrap(first, b"\1\xff", count=0), 6)
        self.reject(wrap(first, b"\1", mode=1), 3)
        self.reject(body[:1] + b"\xff" + body[2:], 20)
        self.reject(b"J" + body[1:], 20)

    def test_reversed_runs_and_uneven_members(self):
        for repeats in (0, 2):
            raw = path_rows(850, copies=repeats)
            body, stats = G.transform(raw, dictionaries=False)
            self.assertGreater(stats["grid_columns"], 0)
            self.assertGreater(stats["dyadic_columns"], 0)
            if repeats:
                self.assertGreater(stats["row_references"], 1500)
                self.assertGreater(stats["copied_row_bytes"], len(raw) // 2)
            self.verify(body, raw)
        # A dictionary reaching either cap must leave unrecorded data intact.
        for name, cap in (("MAX_KEY_BYTES", 20), ("MAX_KEYS", 1)):
            with patch.object(G, name, cap):
                body, stats = G.transform(raw)
                self.assertNotIn("row_references", stats)
                self.verify(body, raw)
        self.assertIsNone(G.transform(b"[42.5]"))
        self.assertIsNone(G.transform(b"not a row\n" * 2000))

    def test_objects_with_mixed_spellings(self):
        rng = random.Random(7514)
        rows = []
        for i in range(810):
            s = number(rng.randrange(-8000, 8000), 1).rstrip(b"0").rstrip(b".")
            if i % 57 == 0:
                s = (b'"-0.0000"', b'"0.04E-02"', b"null", b'"Other"')[(i // 57) % 4]
            rows.append(b'{"key":"node-%d", "x":%s}' % (rng.randrange(25), s))
        raw = b"[\n " + b" ,\n ".join([*rows, *rows[::-1]]) + b"\n]"
        body, stats = G.transform(raw)
        self.assertGreater(stats["row_references"], 790)
        self.assertGreater(stats["value_columns"], 0)
        self.verify(body, raw)
        # Repeated string rows do not need a numeric lane.
        words = [b'{"name":"%09d","path":"%07d"}' % (k * 997, k**2) for k in range(330)]
        text = b"[" + b",".join(words + words[::-1]) + b"]"
        body, stats = G.transform(text)
        self.assertEqual(stats["row_references"], len(words))
        self.assertFalse(stats["grid_columns"])
        self.verify(body, text)

    def test_codecs_and_tile_limit(self):
        raw = path_rows(560)
        digest = hashlib.sha256(raw).digest()
        body, _ = G.transform(raw)
        for kind, codec in ((solid.GRID_ZSTD, "zstd-22"), (solid.GRID_LZMA, "lzma2-text")):
            frame = routing.frame(body, codec)
            self.assertEqual(solid.METHODS[kind], "grids_" + codec.split("-")[0])
            for direct in (True, False):
                result = solid.expand(kind, frame, len(raw), digest, wide=True, direct=direct)
                self.assertEqual(result, raw)
            with self.assertRaises(ACAError):
                solid.expand(kind, frame, len(raw), bytes(32), wide=True)
            with self.assertRaises(ACAError):
                solid.expand(kind, frame, len(raw), digest, wide=False)
            self.assertTrue(
                solid.METHOD_LIMIT[solid.MAGIC16] < kind <= solid.METHOD_LIMIT[solid.MAGIC17]
            )
            _, reserve = solid._dispatch(len(raw), len(frame), kind, True, 1, "stream")
            self.assertGreaterEqual(reserve, 24 * 1024 * 1024)

    def test_old_reader_does_not_accept_new_lanes(self):
        col = fixed([(1, 0, 0)], 1, 2)
        raw = wrap(col)
        n = T.HEAD.size + 1
        legacy = b"J" + raw[1:n] + raw[n + G.REFERENCE.size :]
        for lib in READERS:
            for inv in (T.inverse, D.inverse, values.inverse):
                with self.assertRaises(ACAError):
                    inv(legacy, 3, lib)


class ArchiveTests(Fixtures):
    def test_plan_and_archive_limit(self):
        raw = path_rows()
        (self.src / "trace.json").write_bytes(raw)
        plan = self.plan(features=["grids"], goal="fast", sample_mib=1)
        self.assertEqual(plan["features"], ["schema", "decimals", "grids"])
        self.assertEqual(
            parser().parse_args(["plan", "src", "--structure-feature", "grids"]).features,
            ["grids"],
        )
        self.assertTrue(next(iter(plan["routes"].values()))["grids"])
        for fields in (["decimals", "grids"], ["schema", "decimals"], ["schema", "grids"]):
            with self.assertRaises(ACAError):
                check_plan(dict(plan, features=fields))
        for key, flag in (("grids", 1), ("grids", False), ("decimals", None)):
            bad = copy.deepcopy(plan)
            next(iter(bad["routes"].values()))[key] = flag
            with self.assertRaises(ACAError):
                check_plan(bad)
        bad = copy.deepcopy(plan)
        del next(iter(bad["routes"].values()))["decimals"]
        with self.assertRaises(ACAError):
            check_plan(bad)
        result = pack([self.src], self.archive, plan)
        self.assertEqual(result["solid_methods"], {"grids_zstd": 1})
        detail = result["optimization_trials"]["grids"]
        self.assertGreater(detail["row_references"], 1000)
        self.assertGreater(detail["grid_columns"], 0)
        self.assertTrue(read_archive(self.archive, decoder="stream", memory_mib=1)["verified"])
        blob = self.archive.read_bytes()
        self.assertEqual(blob[:8], solid.MAGIC17)
        older = solid.MAGIC16 + blob[8:-32]
        self.archive.write_bytes(older + hashlib.sha256(older).digest())
        with self.assertRaises(ACAError):
            self.restore()
        self.assertFalse(self.dest.exists())
        old = self.home / "legacy.aca"
        policy = self.plan(features=["decimals"], goal="fast", sample_mib=1)
        pack([self.src], old, policy)
        self.assertNotIn("grids", next(iter(policy["routes"].values())))
        self.assertNotEqual(old.read_bytes()[:8], solid.MAGIC17)
        self.assertTrue(read_archive(old)["verified"])

    def test_fit_and_partial_restore(self):
        raw = path_rows(680)
        (self.src / "rows.json").write_bytes(raw)
        (self.src / "note.txt").write_bytes(b"daily" * 180)
        files = []
        for goal in ("fast", "smallest"):
            dest = self.home / goal
            policy = self.plan(by_extension=True, optimize=True, goal=goal, sample_mib=1)
            pack([self.src], dest, policy, workers=2, pack_memory_mib=4)
            self.assertEqual(dest.read_bytes()[:8], solid.MAGIC17)
            files.append(dest)
        limit = min(f.stat().st_size for f in files)
        result = fit.fit([(*files, self.archive)], limit, group_workers=2)
        self.assertLessEqual(result["archive_bytes"], limit)
        member = self.src.name + "/rows.json"
        self.assertTrue(self.restore(member=member, group_workers=2, memory_mib=1)["verified"])
        self.assertEqual((self.dest / member).read_bytes(), raw)
        self.assertFalse((self.dest / self.src.name / "note.txt").exists())

    def test_reversed_span_in_a_second_file(self):
        raw = path_rows(930, reverse=False)
        rows = raw.split(b"[\n ", 1)[1].split(b'],"version"', 1)[0].split(b",\n ")
        neighbor = b'{"neighbor":[\n ' + b",\n ".join(reversed(rows)) + b"]}\n"
        (self.src / "a.json").write_bytes(raw)
        (self.src / "b.json").write_bytes(neighbor)
        p = self.plan(by_extension=True, features=["grids"], sample_mib=1, goal="fast")
        info = pack([self.src], self.archive, p)
        self.assertEqual(info["solid_groups"], 1)
        self.assertGreater(info["optimization_trials"]["grids"]["row_references"], 900)
        member = self.src.name + "/b.json"
        self.assertTrue(self.restore(member=member, decoder="stream")["verified"])
        self.assertEqual((self.dest / member).read_bytes(), neighbor)
        self.assertFalse((self.dest / self.src.name / "a.json").exists())


class ColumnSelection(unittest.TestCase):
    def test_scope_of_reuse(self):
        rng = random.Random(7280)
        # Replaying the same physical columns must retain dictionary
        # statistics when a normalized numeric column wins.
        rows = [
            b'{"key":"sensor-%d","x":%s,"id":%d}'
            % (
                rng.randrange(20),
                number(rng.randrange(10**6), 2).rstrip(b"0").rstrip(b"."),
                i,
            )
            for i in range(4352)
        ]
        raw = b"[" + b",".join(rows) + b"]"
        for with_dict in (True, False):
            layout = T.collect(raw, "json")
            previous = D.EncodedColumns()
            numeric = D.prepare(raw, layout, with_dict, saved=previous)
            self.assertIsNotNone(numeric)
            self.assertIs(previous.layout, layout)
            self.assertTrue(all(v.obj is numeric[0] for v in previous.lanes.values()))
            direct = G.prepare(raw, layout, with_dict, numeric)
            reused = G.prepare(raw, layout, with_dict, numeric, saved=previous)
            self.assertIsNotNone(reused)
            self.assertEqual(reused, direct)
            if with_dict:
                self.assertEqual(reused[1]["dictionary_entries"], 20)
            for library in READERS:
                self.assertEqual(G.inverse(reused[0], len(raw), library), raw)
        with patch.object(G, "_shortlist", side_effect=AssertionError("Expected full search")):
            thorough = G.prepare(raw, layout, False, numeric, saved=previous, thorough=True)
            self.assertEqual(G.inverse(thorough[0], len(raw)), raw)
        self.assertIsNone(G.prepare(b"[]", None))

    def test_reference_budget_and_shortlist(self):
        data = b"ab" * 500
        copies = G._Copies(data)
        self.assertFalse(copies.record(0, 2, 0, 1, True))
        self.assertFalse(copies.record(0, 2, 0, 2, True))
        for j in range(1, 25):
            self.assertTrue(copies.record(2 * j, 2 * j + 2, j, 2, False))
        self.assertEqual(list(copies.ids), [0] * 24)
        self.assertFalse(G._worth_copying(copies, len(data), (data, {}), False))
        self.assertTrue(G._worth_copying(copies, len(data), (data, {}), True))
        self.assertIsNone(G._uniform((bytearray([1, 1]), b"\x01" * 2, [10, 20]), 1))
