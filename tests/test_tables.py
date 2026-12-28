"""AC12 activation, integer models, mixed format boundaries and restore paths."""

import copy
import hashlib
import random
import unittest

from aca import distant, fit, routing, rules, solid
from aca import tabular as t
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import ACAError, Monitor
from aca.planner import check_plan
from tests.test_engine import Fixtures
from tests.test_notation import program
from tests.test_table_pure import sheet


def measurements(n=2000):
    rng = random.Random(981)
    return b"".join(
        f"{i * 5},{v * 20},{(-3 * v + 17) * 50},{(-v + 91) * 40}\n".encode()
        for i in range(n)
        for v in [rng.randrange(-900000, 900001)]
    )


def pair(a, b, params):
    n = len(a)
    raw = bytearray(t.HEAD.pack(44, 0, 2, 1, n, n) + bytes(n))
    first = t._numbers(a, (0, 0, 0, b"?"), 2)
    second = t._numbers(b, (0, 0, 0, b"_"), 1)
    for kind, arg, body in (first, (t.RELATED, 0, t.LINE.pack(*params) + second[2])):
        raw += t.COL.pack(kind, arg, len(body)) + body
    return bytes(raw)


class Models(unittest.TestCase):
    def both(self, frame, expected):
        self.assertEqual(t.inverse(frame, len(expected)), expected)
        if hasattr(rules.kernels, "untable"):
            self.assertEqual(rules.kernels.untable(frame, len(expected)), expected)

    def reject(self, frame, size=32):
        with self.assertRaises(ACAError):
            t.inverse(frame, size)
        if hasattr(rules.kernels, "untable"):
            with self.assertRaises(ValueError):
                rules.kernels.untable(frame, size)

    def test_correlated_columns_and_packing(self):
        data = measurements()
        frame, stats = next(t.propose(data))
        self.assertEqual(stats["related_columns"], 2)
        self.assertEqual(stats["numeric_columns"], 4)
        self.assertEqual(stats["scale_columns"], 2)
        self.both(frame, data)
        baseline, _ = next(t.propose(data, features=["number"]))
        self.assertLess(len(routing.frame(frame, "zstd-6")), len(routing.frame(baseline, "zstd-6")))
        for kind, codec in ((solid.TABLE_ZSTD, "zstd-22"), (solid.TABLE_LZMA, "lzma2-text")):
            packed = routing.frame(frame, codec)
            for direct in (True, False):
                self.assertEqual(
                    solid.expand(
                        kind,
                        packed,
                        len(data),
                        hashlib.sha256(data).digest(),
                        wide=True,
                        direct=direct,
                    ),
                    data,
                )

    def test_negative_floor_missing_and_chained_state(self):
        for slope in (-t.MAX_SLOPE, -21393, 0, 1701, t.MAX_SLOPE):
            a = [None, -t.MAX_SOURCE, -10, 0, 1, 2, 0, None, 19, t.MAX_SOURCE]
            b = [17, None, 500, 20, 39, 0, None, -89, -800, 22]
            unit, offset = 13, -10189
            frame = pair(a, b, (unit, 0, slope, offset))
            expected = b"".join(
                (b"?" if x is None else str(x).encode())
                + b","
                + (
                    b"_"
                    if y is None
                    else str(unit * (y + ((x or 0) * slope + offset) // t.PRED_SCALE)).encode()
                )
                + b"\n"
                for x, y in zip(a, b, strict=True)
            )
            self.both(frame, expected)

    def test_reject_overflow_and_bad_predictors(self):
        for params in (
            (0, 0, 1, 0),
            (1, 1, 1, 0),
            (1, 2, 1, 0),
            (t.MAX_FACTOR + 1, 0, 1, 0),
            (1, 0, t.MAX_SLOPE + 1, 0),
            (1, 0, -t.MAX_SLOPE - 1, 0),
            (1, 0, 1, t.MAX_OFFSET + 1),
            (1, 0, 1, -t.MAX_OFFSET - 1),
            (1, 0, -(2**31), -(2**63)),
        ):
            self.reject(pair([1, 2], [1, 2], params), 8)
        self.reject(pair([t.MAX_SOURCE + 1], [2], (1, 0, 0, 0)), 13)
        self.reject(pair([1], [t.MAX_INT], (2, 0, 0, 0)), 22)
        self.reject(pair([1], [t.MAX_INT], (1, 0, 0, t.PRED_SCALE)), 22)
        # A prior text column cannot supply a numeric reference.
        model = t.LINE.pack(1, 0, 1, 0) + t._numbers([1, 2], (0, 0, 0, b""), 0)[2]
        self.reject(
            t.HEAD.pack(44, 0, 2, 1, 2, 2)
            + bytes(2)
            + t.COL.pack(t.CONST, 0, 1)
            + b"0"
            + t.COL.pack(t.RELATED, 0, len(model))
            + model,
            8,
        )

    def test_sample_decision_and_feature_scope(self):
        enable = dict(compact=True, optimize=True, features=list(distant.FEATURES))

        def select(data, limit=None, **extra):
            return routing.select(
                [(0, data)],
                None,
                "balanced",
                False,
                limit,
                Monitor(),
                total=len(data),
                **dict(enable, **extra),
            )

        raw = measurements()
        route, probe = select(raw)
        self.assertEqual(route["kind"], "table")
        self.assertTrue(probe["table"]["selected"])
        self.assertEqual(route["group_mib"], 8)
        self.assertEqual(select(raw, 16)[0]["kind"], "text")
        self.assertEqual(select(raw, features=["predict"])[0]["kind"], "text")
        program_route, stats = select(program())
        self.assertEqual(program_route["kind"], "text")
        self.assertFalse(stats["table"]["selected"])
        self.assertTrue(program_route["words"])
        for bad in ({"group_mib": 16}, {"words": True}, {"template": "schema"}):
            with self.assertRaises(ACAError):
                routing.validate(dict(route, **bad), False, **enable)
        self.assertNotEqual(select(raw, store=True)[0]["kind"], "table")


class TableArchives(Fixtures):
    def test_table_fit_and_partial_restore(self):
        (self.src / "log.tsv").write_bytes(sheet(b"\t", 750))
        (self.src / "other.csv").write_bytes(measurements())
        (self.src / "empty").write_bytes(b"")
        files = []
        for deep in (False, True):
            opts = dict(
                optimize=True,
                by_extension=True,
                deep=deep,
                sample_mib=1,
                goal="smallest" if deep else "balanced",
            )
            plan = self.plan(**opts)
            dst = self.home / ("a" if deep else "b")
            r = pack([self.src], dst, plan, pack_memory_mib=4)
            self.assertEqual(r["max_group_concurrency"], 1)
            self.assertEqual(dst.read_bytes()[:8], solid.MAGIC12)
            self.assertGreaterEqual(r["optimization_trials"]["table"]["selected_groups"], 2)
            self.assertTrue(
                read_archive(dst, group_workers=1, memory_mib=1, decoder="stream")["verified"]
            )
            files.append(dst)
        limit = min(f.stat().st_size for f in files)
        result = fit.fit([(*files, self.archive)], limit, group_workers=4)
        self.assertLessEqual(result["archive_bytes"], limit)
        name = self.src.name + "/log.tsv"
        meta = self.restore(member=name, memory_mib=1)
        self.assertTrue(meta["verified"])
        self.assertEqual(meta["selected_bytes"], (self.src / "log.tsv").stat().st_size)
        self.assertEqual((self.dest / name).read_bytes(), (self.src / "log.tsv").read_bytes())
        self.assertFalse((self.dest / self.src.name / "other.csv").exists())

    def test_ac11_boundary_and_strict_plan(self):
        (self.src / "data.csv").write_bytes(measurements())
        p = self.plan(features=["tables"], sample_mib=1)
        self.assertTrue(p["optimize"])
        self.assertEqual(
            parser().parse_args(["plan", "src", "--structure-feature", "tables"]).features,
            ["tables"],
        )
        for change in (dict(features=["schema"]), dict(optimize=False)):
            with self.assertRaises(ACAError):
                check_plan(dict(p, **change))
        bad = copy.deepcopy(p)
        next(iter(bad["routes"].values()))["group_mib"] = 16
        with self.assertRaises(ACAError):
            check_plan(bad)
        pack([self.src], self.archive, p)
        original = self.archive.read_bytes()
        # Recompute the outer checksum to exercise the older method limit.
        modified = solid.MAGIC11 + original[8:-32]
        self.archive.write_bytes(modified + hashlib.sha256(modified).digest())
        with self.assertRaises(ACAError):
            self.restore()
        self.assertFalse(self.dest.exists())
        for name, options, magic in (
            ("new", {"optimize": True, "features": list(distant.STRUCTURAL)}, solid.MAGIC11),
            ("old", {"structural": True}, solid.MAGIC10),
        ):
            path = self.home / (name + ".aca")
            plan = self.plan(**options)
            self.assertNotIn("tables", plan["features"])
            pack([self.src], path, plan)
            self.assertEqual(path.read_bytes()[:8], magic)
            self.assertTrue(read_archive(path)["verified"])

    def test_pack_selects_quick_table_and_stream(self):
        (self.src / "sample.csv").write_bytes(measurements())
        plan = self.plan(optimize=True, goal="fast", sample_mib=1)
        summary = pack([self.src], self.archive, plan)
        self.assertEqual(summary["solid_methods"], {"table_zstd": 1})
        self.assertEqual(summary["optimization_trials"]["table"]["related_columns"], 2)
        if hasattr(rules.kernels, "frame_decode") and hasattr(rules.kernels, "untable"):
            self.assertEqual(
                read_archive(self.archive, decoder="native")["decoder_counts"],
                {"native_table_zstd": 1},
            )
        self.assertEqual(self.restore(decoder="stream")["decoder_counts"], {"stream_table_zstd": 1})
        self.assertMatches(self.src)
