"""Audit the public comparison protocol without downloading corpora."""

import itertools
import unittest
from unittest.mock import patch

from aca import routing, solid
from aca.core import Monitor
from examples import compare_optimized as comparison
from tests.test_engine import Fixtures


class Schedule(unittest.TestCase):
    def test_case_and_slot_balance(self):
        for keys in (
            comparison.PRIMARY,
            comparison.PRIMARY + comparison.PROFILES,
            ("aca13", "aca14"),
        ):
            cases = comparison.CASES
            n = len(keys)
            by_method = {(c, k): [] for c in cases for k in keys}
            for i in range(1, n + 1):
                run = list(comparison.schedule(i, cases, keys))
                self.assertEqual(sorted(run), sorted(itertools.product(cases, keys)))
                for j, task in enumerate(run):
                    by_method[task].append(j // len(cases))
            for positions in by_method.values():
                self.assertEqual(sorted(positions), list(range(n)))
        with self.assertRaises(ValueError):
            list(comparison.schedule(1, ("a", "a"), ("k",)))

    def test_aggregate_medians_and_rounds(self):
        cases = ("a", "b")
        rows = [
            dict(
                case=c,
                key="m",
                iteration=i,
                bytes_in=2**20,
                archive_bytes=11,
                restore_s=t,
                verified=True,
            )
            for c, values in zip(cases, [(2, 4, 2), (7, 1, 3)], strict=True)
            for i, t in enumerate(values, 1)
        ]
        r = comparison.combine(rows, cases, ("m",), 3)["m"]
        self.assertEqual(r["sum_medians_s"], 5)
        self.assertEqual(r["mib_s"], 0.4)
        self.assertEqual(r["round_totals_s"], [9, 5, 5])
        for corrupt in (
            rows[:-1],
            rows + [rows[0]],
            rows[:-1] + [{**rows[-1], "verified": False}],
            rows[:-1] + [{**rows[-1], "archive_bytes": 7}],
        ):
            with self.assertRaises(ValueError):
                comparison.combine(corrupt, cases, ("m",), 3)

    def test_profile_cuts_and_codec_gate(self):
        fast = (solid.SIGNAL_ZSTD, b"x" * 160, 0)
        self.assertIs(routing._binary_choice([fast, (solid.XZ, b"x" * 151, 0)]), fast)
        slow = (solid.SIGNAL_LZMA, b"x" * 150, 0)
        self.assertIs(routing._binary_choice([fast, slow]), slow)
        for goal, deep, text, binary in (
            ("fast", False, 80, 64),
            ("balanced", False, 96, 24),
            ("smallest", True, 96, 24),
        ):
            for kind, width in (("text", text), ("binary", binary)):
                with patch.object(routing, "classify", return_value=kind):
                    for override in (None, 16):
                        route, probe = routing.select(
                            [(0, b"input " * 750)],
                            None,
                            goal,
                            deep,
                            override,
                            Monitor(),
                            compact=True,
                            features=["predict"],
                            optimize=True,
                            total=4500,
                        )
                        self.assertEqual(route["group_mib"], override or width)
                        if goal == "fast":
                            self.assertTrue(all(c.startswith("zstd") for c in route["codecs"]))
                            self.assertEqual(
                                {t["codec"] for t in probe["trials"]}, set(route["codecs"])
                            )
                        routing.validate(
                            route, False, compact=True, features=["predict"], optimize=True
                        )

    def test_fast_sqlite_keeps_row_layout_and_respects_override(self):
        with patch.object(routing, "classify", return_value="sqlite"):
            for explicit, expected in ((None, 8), (32, 32)):
                route, trials = routing.select(
                    [(0, b"SQLite format 3\0\x10\0" + bytes(4078))],
                    None,
                    "fast",
                    False,
                    explicit,
                    Monitor(),
                    compact=True,
                    features=["records"],
                    optimize=True,
                    total=25 << 20,
                )
                self.assertEqual(route["template"], "records")
                self.assertEqual(route["codecs"], ["zstd-22"])
                self.assertEqual(route["group_mib"], expected)
                self.assertEqual(bool(route.get("split_kib")), not explicit)
                self.assertTrue(trials["round_trip"])

    def test_pinned_snapshots_and_options(self):
        self.assertEqual(len(comparison.SNAPSHOTS), 3)
        for key in ("aca13", "aca14"):
            p = comparison.plan_options("snapshots", key)
            self.assertEqual(p["features"], ["predict"])
            self.assertEqual(p.get("optimize", False), key == "aca14")
            self.assertEqual(p["group_mib"], 8)
        no_predict = comparison.plan_options("snapshots", "no_predict14")
        self.assertNotIn("predict", no_predict["features"])
        self.assertEqual(dict(no_predict, features=["predict"]), p)
        for j in ("13", "14"):
            direct = comparison.plan_options("snapshots", "default" + j)
            self.assertIsNone(direct["group_mib"])
            self.assertEqual(
                dict(direct, group_mib=8), comparison.plan_options("snapshots", "aca" + j)
            )
        self.assertEqual(comparison.plan_options("cldr", "fast14")["goal"], "fast")
        self.assertTrue(comparison.plan_options("cpython", "deep14")["deep"])


class Driver(Fixtures):
    def test_byte_budget_compares_same_timings(self):
        f = self.src / "source.txt"
        f.write_bytes(b"one two three four five six seven eight nine ten 222\n" * 240)
        manifest = {"source.txt": [f.stat().st_size, comparison.bench.sha(f)]}
        case = self.src.name
        inputs = [
            comparison.pack_case(self.home, case, k, manifest, None) for k in ("aca14", "deep14")
        ]
        cap = min(r["archive_bytes"] for r in inputs)
        report = comparison.budget_archives(self.home, (case,), cap)
        self.assertEqual(report["archive_bytes"], cap)
        for key in ("serial14", "parallel14"):
            self.assertEqual(report["outputs"][case][key]["archive_bytes"], cap)
            self.assertTrue(
                comparison.once(self.home, case, key, 1, manifest, None, None)["verified"]
            )

    def test_create_verify_and_cleanup(self):
        f = self.src / "source.txt"
        f.write_bytes(b"This example checks the output against its source.\n" * 200)
        manifest = {"source.txt": [f.stat().st_size, comparison.bench.sha(f)]}
        result = comparison.pack_case(self.home, self.src.name, "aca14", manifest, None)
        self.assertGreater(result["archive_bytes"], 0)
        row = comparison.once(self.home, self.src.name, "aca14", 1, manifest, None, None, workers=1)
        self.assertTrue(row["verified"])
        self.assertEqual(row["reader"], "aca14")
        self.assertEqual(row["workers"], 1)
        self.assertEqual(row["archive_bytes"], result["archive_bytes"])
        kernel = comparison.rules.kernels
        portable = comparison.once(
            self.home, self.src.name, "aca14", 0, manifest, None, None, portable=True
        )
        self.assertEqual(portable["reader"], "portable14")
        self.assertEqual(portable["archive_sha256"], result["archive_sha256"])
        self.assertFalse(any(k.startswith("native_") for k in portable["decoder_counts"]))
        self.assertIs(comparison.rules.kernels, kernel)
        with self.assertRaises(ValueError):
            comparison.once(
                self.home, self.src.name, "aca13", 0, manifest, None, None, portable=True
            )
        self.assertFalse(list(self.home.glob("restore-*")))
        with self.assertRaises(AssertionError):
            comparison.once(self.home, self.src.name, "aca14", 2, {}, None, None)
        self.assertFalse(list(self.home.glob("restore-*")))
