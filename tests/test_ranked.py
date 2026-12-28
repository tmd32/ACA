"""Complete-frame ranking, measured retry and stable metadata boundaries."""

import hashlib
import unittest
from compression import zstd
from unittest.mock import patch

from aca import ranked, routing, rules, solid, units16, utf8
from aca.archive import pack, read_archive
from tests.test_engine import Fixtures
from tests.test_notation import program
from tests.test_units16 import ids
from tests.test_utf8 import multilingual


class RankedChoice(unittest.TestCase):
    def test_compare_all_complete_frames_and_backoff(self):
        for feature, layout, data in (
            ("utf8", utf8, multilingual(74000)),
            ("units16", units16, ids(93000)),
        ):
            tokens = layout.transform(data, rules.kernels)
            digest = hashlib.sha256(data).digest()
            for goal in ("balanced", "fast", "smallest"):
                candidates = list(
                    ranked.trials(data, feature, goal, rules.kernels, allow_phrases=False)
                )
                self.assertTrue(candidates)
                first = candidates[0]
                self.assertEqual(
                    first, layout.propose(data, goal, rules.kernels, allow_phrases=False)
                )
                self.assertLessEqual(
                    len(first[1]), len(zstd.compress(tokens, level=19 if goal == "fast" else 22))
                )
                self.assertEqual(len({p[1] for p in candidates}), len(candidates))
                self.assertLessEqual(len(candidates), 3 if goal == "fast" else 1)
                for tag, frame, stats in candidates:
                    self.assertGreaterEqual(stats["zstd_trials"], 4)
                    self.assertEqual(solid.expand(tag, frame, len(data), digest, wide=True), data)

    def test_fast_retry_and_exact_size_priority(self):
        data = ids(50000)
        ref = solid.ZSTD, zstd.compress(data, level=1), 0
        tokens = units16.transform(data)
        left = zstd.compress(tokens, level=3)
        right = zstd.compress(tokens, level=17)
        self.assertLess(max(len(left), len(right)), len(ref[1]))

        def trial(*_args, **_kwargs):
            yield solid.UNITS16_ZSTD, left, {}
            yield solid.UNITS16_ZSTD, right, {"retry_groups": 1}

        route = {"goal": "fast", "units16": True}
        decision = {}
        with (
            patch.object(routing, "_ordinary", return_value=ref),
            patch.object(ranked, "trials", trial),
            patch.object(routing, "_fast_utf8", side_effect=(False, True)),
        ):
            result = routing.compress(data, None, False, None, route, decision)
        self.assertEqual(result, (solid.UNITS16_ZSTD, right, 0))
        self.assertEqual(decision["refinement"]["retry_groups"], 1)
        self.assertEqual(decision["codec"], "units16-zstd")
        with (
            patch.object(routing, "_ordinary", return_value=result),
            patch.object(routing, "_fast_utf8") as check,
        ):

            def tie(*_args, **_kwargs):
                yield solid.UNITS16_ZSTD, right, {}
                self.fail("A tie on the shortest frame must not trigger more search")

            with patch.object(ranked, "trials", tie):
                self.assertEqual(routing.compress(data, None, False, None, route), result)
            check.assert_not_called()

    def test_near_tie_requires_measured_gain(self):
        data = multilingual(83000)
        payload = zstd.compress(utf8.transform(data), level=6)

        def trial(*_args, **_kw):
            yield solid.UTF8_ZSTD, payload, {}

        ref = solid.XZ, bytes(len(payload) + 1), 0
        route = dict(goal="balanced", utf8=True)
        with (
            patch.object(routing, "_ordinary", return_value=ref),
            patch.object(ranked, "trials", trial),
            patch.object(routing, "_fast_utf8", side_effect=(False, True)) as gate,
        ):
            self.assertEqual(routing.compress(data, None, False, None, route), ref)
            self.assertEqual(
                routing.compress(data, None, False, None, route), (solid.UTF8_ZSTD, payload, 0)
            )
            self.assertEqual(gate.call_args.kwargs, {"ratio": 0.9})


class StableMetadata(Fixtures):
    def test_losing_pair_trial_preserves_winning_notation_metrics(self):
        raw = program()
        self.assertTrue(raw.isascii())
        (self.src / "numbers.c").write_bytes(raw)
        plan = self.plan(optimize=True)
        route = next(iter(plan["routes"].values()))
        self.assertNotIn("units16", route)
        # In a heterogeneous family the sample can still select this route.
        route["units16"] = True
        route["group_mib"] = 64
        info = pack([self.src], self.archive, plan)
        self.assertEqual(info["solid_methods"], {"notation_zstd": 1})
        self.assertEqual(info["optimization_trials"]["notation"]["selected_groups"], 1)
        self.assertEqual(info["optimization_trials"]["units16"], {"tried_groups": 1})
        self.assertTrue(self.restore()["verified"])
        self.assertMatches(self.src)

    def test_when_baseline_wins_contiguous_file_has_original_metadata(self):
        (self.src / "one.txt").write_bytes(multilingual(385000))
        (self.src / "two.txt").write_bytes(multilingual(35000))
        p = self.plan(features=["utf8"], sample_mib=1, cdc=False)
        self.assertTrue(next(iter(p["routes"].values()))["utf8"])
        other = self.home / "legacy"
        with patch.object(utf8, "transform", return_value=None):
            stats = pack([self.src], self.archive, p)
            with patch.object(utf8, "aligned", lambda blocks: blocks):
                ref = pack([self.src], other, p)
        self.assertEqual(stats["extents"], 3)
        self.assertEqual(stats["extents"], ref["extents"])
        self.assertEqual(self.archive.read_bytes(), other.read_bytes())
        self.assertTrue(read_archive(self.archive)["verified"])
        self.assertTrue(self.restore()["verified"])
        self.assertMatches(self.src)
