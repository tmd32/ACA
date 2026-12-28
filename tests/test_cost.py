"""Regression tests for ACA 0.12 planning, group balance and overlapped output."""

import copy
import random
import unittest
from unittest.mock import patch

from aca import cost, routing, solid
from aca.archive import pack, read_archive
from aca.core import BLOCK, ACAError, Cancelled, Monitor
from aca.planner import check_plan

from .test_engine import Fixtures


class Choice(unittest.TestCase):
    def test_file_charge_from_small_reads(self):
        self.assertEqual(cost.setup_cost(BLOCK, 16, [100] * 7), 0)
        self.assertEqual(cost.setup_cost(3 * BLOCK, 16, [100] * 9), 0)
        self.assertEqual(cost.setup_cost(BLOCK, 16, [100] * 8 + [10**12]), 1600)
        self.assertEqual(cost.setup_cost(BLOCK, 128, [100] * 8), 3200)
        self.assertEqual(cost.setup_cost(1, 1024, [10**12] * 8), cost.MAX_SETUP)

    def test_indifference_and_size_trade(self):
        rows = [dict(bytes=100, ns=500), dict(bytes=104, ns=100)]
        self.assertIs(cost.choose(rows, 0), rows[1])
        self.assertIs(cost.choose(rows, 50000), rows[0])
        cost.estimate(rows, BLOCK, 2 * BLOCK, 50000)
        self.assertEqual(rows[0]["estimated_bytes"], 200)
        self.assertEqual(rows[0]["estimated_ns"], 101000)
        self.assertIs(cost.choose(rows, 0, sample=True), rows[0])
        noise = [dict(bytes=1000, ns=200), dict(bytes=1001, ns=190)]
        self.assertIs(cost.choose(noise, 0), noise[0])

    def test_verified_alternatives_timed_in_both_orders(self):
        data = b"real frame and hash " * 1000
        z = routing.frame(data, "zstd-22")
        # Use a controlled clock and stub the inverse only for the tie-break test.
        alternatives = [
            (solid.XZ, b"a" * 100, 0),
            (solid.ZSTD, b"b" * 104, 0),
            (solid.MAPPED_XZ, b"c" * 113, 1),
        ]
        route = dict(kind="sqlite", setup_ns_mib=0)
        ticks = [0, 500, 500, 600, 600, 700, 700, 1200, 1200, 1700, 1700, 1800]
        decision = {}
        with (
            patch.object(solid, "expand") as expand,
            patch.object(routing.time, "perf_counter_ns", side_effect=ticks),
        ):
            self.assertEqual(
                routing._balanced(alternatives, data, route, decision), alternatives[1]
            )
        self.assertEqual([call.args[0] for call in expand.call_args_list], [2, 1, 1, 2, 2, 1])
        self.assertEqual(decision, dict(timed=2, extra_bytes=4, inverse_saved_ns=400))
        # A malformed alternative must fail even if the shortest frame is valid.
        with self.assertRaises(ACAError):
            routing._balanced([(1, z, 0), (2, b"x" * len(z), 0)], data, route, {})

    def test_portable_errors_are_reported_for_both_codecs(self):
        for kind in (solid.ZSTD, solid.XZ, solid.MAPPED_ZSTD, solid.MAPPED_XZ):
            with self.subTest(kind=kind), self.assertRaises(ACAError):
                solid.expand(kind, b"x" * 32, 4096, bytes(32), wide=True, direct=False)
            with self.subTest(narrow=kind), self.assertRaises(ACAError):
                solid.expand(kind, b"x" * 32, 4096, bytes(32))

    def test_split_policy_and_controls(self):
        self.assertIsNone(cost.sqlite_split(8 * BLOCK))
        self.assertIsNone(cost.sqlite_split(32 * BLOCK))
        self.assertIsNone(cost.sqlite_split(9 * BLOCK))
        for n in (14, 21, 25, 39, 48):
            split = cost.sqlite_split(n * BLOCK)
            self.assertEqual(split % 64, 0)
            self.assertTrue(3072 <= split <= 7168)
        data = b"SQLite format 3\0" + bytes(2048)

        def route(**kw):
            args = dict(
                compact=True,
                total=25 * BLOCK,
                files=1,
                deep=False,
                goal="balanced",
                limit=None,
                monitor=Monitor(),
            )
            return routing.select([(0, data)], None, **(args | kw))[0]

        regular = route()
        deep = route(deep=True, goal="smallest")
        self.assertEqual(deep["split_kib"], regular["split_kib"])
        self.assertIn("setup_ns_mib", regular)
        self.assertNotIn("setup_ns_mib", deep)
        for kw in (
            dict(limit=8),
            dict(limit=16),
            dict(goal="fast"),
            dict(file_frames=True),
            dict(store=True),
            dict(compact=False),
        ):
            self.assertNotIn("split_kib", route(**kw))
        for key, bad in [
            ("split_kib", True),
            ("split_kib", 3137),
            ("split_kib", 8192),
            ("kind", "text"),
            ("setup_ns_mib", -1),
            ("setup_ns_mib", True),
            ("setup_ns_mib", 10**13),
        ]:
            with self.assertRaises(ACAError):
                routing.validate({**regular, key: bad}, False, compact=True)

    def test_split_duplicate_and_reused_prefix(self):
        frames = {}

        def record(i, group, data):
            frames[i] = data

        for cdc in (True, False):
            frames.clear()
            cluster = solid.Cluster(record, cdc, wide=True)
            cluster.capacity = 3 * BLOCK + BLOCK // 2
            rng = random.Random(39)
            a, b, c, d = [rng.randbytes(BLOCK) for _ in range(4)]
            series = [a, b, c, d, d, a, b, d[: BLOCK // 2] + a[: BLOCK // 2], c]
            refs = [cluster.add("db", "", x, split=True) for x in series]
            cluster.finish()
            self.assertEqual(refs[3], refs[4])
            self.assertEqual(len(refs[3]), 2)
            self.assertTrue(all(len(x) <= cluster.capacity for x in frames.values()))
            for body, spans in zip(series, refs, strict=True):
                self.assertEqual(body, b"".join(frames[i][pos : pos + n] for i, pos, n in spans))


class CostIntegration(Fixtures):
    def test_reject_mutated_model_and_check_estimates(self):
        for i in range(25):
            (self.src / f"{i}.json").write_bytes(
                (b'{"label":"test","a":122}\n' * 90) + str(i).encode()
            )
        p = self.plan(compact=True, sample_mib=1)
        check_plan(p)
        route = p["routes"]["text"]
        self.assertGreater(route["setup_ns_mib"], 0)
        trial = p["groups"]["text"]["route_trial"]
        self.assertGreater(trial["winner"]["estimated_ns"], 0)
        self.assertLessEqual(trial["probe_bytes"], p["sample_bytes"])
        for field, value in (("setup_ns_mib", "x"), ("split_kib", 4096)):
            invalid = copy.deepcopy(p)
            invalid["routes"]["text"][field] = value
            with self.assertRaises(ACAError):
                check_plan(invalid)
        pack([self.src], self.archive, p)
        self.assertFalse(self.restore()["parallel_setup"])
        self.assertMatches(self.src)

    def tree(self):
        root = self.src / "nested" / "child"
        root.mkdir(parents=True)
        for n in range(47):
            folder = root / str(n)
            folder.mkdir()
            (folder / "empty").touch()
            (folder / "sub").mkdir()
            (folder / "test.txt").write_bytes(b"one" + bytes([n]))
        pack([self.src], self.archive, self.plan(compact=True, sample_mib=1))

    def test_scatter_waits_for_all_parents_and_empty_files(self):
        self.tree()
        self.assertTrue(self.restore()["parallel_setup"])
        self.assertMatches(self.src)
        self.assertFalse(read_archive(self.archive)["parallel_setup"])

    def test_select_deep_member_and_one_worker(self):
        self.tree()
        r = self.restore(member=self.src.name + "/nested/child", group_workers=1)
        self.assertFalse(r["parallel_setup"])
        self.assertMatches(self.src)

    def test_empty_tree_and_no_groups(self):
        for i in range(40):
            (self.src / str(i)).mkdir()
        pack([self.src], self.archive, self.plan(compact=True))
        self.assertFalse(self.restore()["parallel_setup"])
        self.assertMatches(self.src)

    def test_failed_setup_joins_io_and_discards_stage(self):
        self.tree()
        original = solid._create_batch

        def fail(paths, directory, monitor):
            if not directory:
                raise OSError("test stage failure")
            original(paths, directory, monitor)

        with patch.object(solid, "_create_batch", fail), self.assertRaises(OSError):
            self.restore()
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.home.glob(".aca-*")))

    def test_cancel_setup_prevents_publish(self):
        self.tree()
        original = solid._create_batch

        def cancel(paths, directory, monitor):
            monitor.stop.set()
            original(paths, directory, monitor)

        with patch.object(solid, "_create_batch", cancel), self.assertRaises(Cancelled):
            self.restore()
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.home.glob(".aca-*")))


class WorkerBatch(unittest.TestCase):
    def test_joint_tail_and_independent_choices(self):
        slim = dict(bytes=100, ns=190)
        quick = dict(bytes=104, ns=100)
        short = dict(bytes=100, ns=23)
        tiny = dict(bytes=104, ns=10)
        # Both prefer faster decoding in isolation. The tiny group can
        # shrink without delaying completion of the longer group.
        self.assertIs(cost.choose([short, tiny], 0), tiny)
        self.assertEqual(cost.batch([(slim, quick), (short, tiny)]), (quick, short))
        self.assertEqual(cost.batch([(slim, quick)]), (quick,))
        self.assertEqual(cost.batch([(slim, quick)] * 4), (quick,) * 4)
        for pairs in ([], [(slim,)], [(slim, quick)] * 5):
            with self.assertRaises(ValueError):
                cost.batch(pairs)

    def test_final_decisions_and_dictionary_exclusion(self):
        from collections import Counter

        def item(n, slow, fast, backup=None):
            options = [
                dict(
                    choice=(kind, b"x" * size, 0),
                    bytes=size,
                    ns=t,
                    codec=str(kind),
                    inverse_saved_ns=slow - t,
                    extra_bytes=size - 100,
                )
                for kind, size, t in ((solid.ROWS_LZMA, 100, slow), (solid.ROWS_ZSTD, 104, fast))
            ]
            chosen = options[1]["choice"]
            decision = dict(_batch_key="group", _options=options, codec=str(solid.ROWS_ZSTD))
            return ((n, 800, b"", decision), None, chosen, backup)

        stats = Counter()
        pieces = [item(1, 190, 100), item(2, 23, 10)]
        solid._balance_rows(pieces, stats)
        self.assertEqual([x[2][0] for x in pieces], [solid.ROWS_ZSTD, solid.ROWS_LZMA])
        self.assertEqual(stats["joint_changes"], 1)
        self.assertEqual(stats["joint_groups"], 2)
        self.assertEqual(
            pieces[1][0][3], dict(codec=str(solid.ROWS_LZMA), extra_bytes=0, inverse_saved_ns=0)
        )
        for backup in [(solid.DICT_ZSTD, b"y", 0), None]:
            pieces = [item(1, 190, 100), item(2, 23, 10, backup)]
            if backup is None:
                del pieces[0][0][3]["_options"]
            solid._balance_rows(pieces, stats)
            self.assertEqual(stats["joint_batches"], 1)
            self.assertEqual([x[2][0] for x in pieces], [solid.ROWS_ZSTD] * 2)
            for item0 in pieces:
                self.assertFalse(any(k.startswith("_") for k in item0[0][3]))

    def test_serial_recheck_removes_contended_time(self):
        from collections import Counter

        # The Zstd trial was interrupted under load. Keep the setup estimate
        # outside the stopwatch and recheck both alternatives with their digest.
        cases = [
            dict(
                choice=(kind, data, 0),
                bytes=len(data),
                ns=ns + 10,
                setup=10,
                codec=str(kind),
                extra_bytes=len(data) - 100,
                inverse_saved_ns=210 - ns,
            )
            for kind, data, ns in (
                (solid.INDEX_LZMA, b"a" * 100, 210),
                (solid.INDEX_ZSTD, b"b" * 104, 350),
            )
        ]
        digest = bytes(32)
        decision = dict(_batch_key="sample", _options=cases)
        batch = [((3, 800, digest, decision), None, cases[0]["choice"], None)]
        stats = Counter()
        ticks = [0, 200, 201, 303, 310, 410, 415, 625]
        with (
            patch.object(solid, "expand") as expand,
            patch.object(solid.time, "perf_counter_ns", side_effect=ticks),
        ):
            solid._replay_rows(batch, stats)
        self.assertEqual([c.args[0] for c in expand.call_args_list], [24, 23, 23, 24])
        self.assertTrue(all(c.args[2:] == (800, digest) for c in expand.call_args_list))
        self.assertEqual([x["ns"] for x in cases], [210, 110])
        solid._balance_rows(batch, stats)
        self.assertEqual(decision["inverse_saved_ns"], 100)
        self.assertEqual(batch[0][2][0], solid.INDEX_ZSTD)
        self.assertEqual(stats["rechecked_changes"], 1)
        self.assertEqual(stats["joint_batches"], 0)
        decision.update(_options=cases)
        with self.assertRaises(ACAError):
            solid._replay_rows(batch, stats)
