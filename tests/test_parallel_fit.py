"""Bounded dispatch modeling for AC11 fit. No byte cap depends on timing."""

import copy
import itertools
import random
import unittest
from unittest.mock import patch

from aca import fit
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import ACAError, Monitor
from aca.planner import plan
from tests.test_engine import Fixtures


def trial(ns, sizes=(1, 2), workspace=(1, 1), pair=0):
    return dict(ns=ns, sizes=sizes, workspace_bytes=workspace, pair=pair, identical=False)


def duration(rows, workers, budget):
    """Independent list scheduler using finish times and their memory charges."""
    begin = 0
    for _, batch in itertools.groupby(rows, lambda x: x["pair"]):
        running = []
        for row in batch:
            i = row["picked"]
            space = row["workspace_bytes"][i]
            while len(running) >= workers or (
                running and budget and space + sum(job[1] for job in running) > budget
            ):
                begin = min(job[0] for job in running)
                running = [job for job in running if job[0] > begin]
            running.append((begin + row["ns"][i], space))
        begin = max(job[0] for job in running)
    return begin


class Schedules(unittest.TestCase):
    def test_parallel_choices(self):
        rows = [trial((10, 4)), trial((7, 2)), trial((6, 2))]
        fit._select(rows, 4)
        self.assertEqual([r["picked"] for r in rows], [1, 0, 0])
        # Changing row zero alone makes the last job end at 10. Changing
        # row one alone lets the last job start sooner, also ending at 10.
        self.assertEqual(duration(rows, 2, 0), 10)
        rows[0]["ns"] = (10, 3)
        rows[2]["ns"] = (10, 4)
        fit._select(rows, 4)
        self.assertEqual(duration(rows, 2, 0), 13)
        info = fit._parallel(rows, 4, 2, 0, Monitor())
        self.assertEqual(info["scheduled_estimate_ns"], 11)
        self.assertEqual(info["changed_groups"], 2)
        self.assertEqual([r["picked"] for r in rows], [0, 0, 1])
        self.assertEqual(duration(rows, 2, 0), 11)

    def test_exhaustive_optimum(self):
        rng = random.Random(7734)
        for _ in range(70):
            rows = [
                trial(
                    [rng.randint(1, 90), rng.randint(1, 90)],
                    [rng.randint(1, 15), rng.randint(1, 15)],
                    [rng.randint(1, 12), rng.randint(1, 12)],
                    pair=j // 4,
                )
                for j in range(rng.randint(1, 8))
            ]
            budget = rng.randrange(30)
            workers = rng.randrange(2, 6)
            cap = sum(min(row["sizes"]) for row in rows) + rng.randrange(22)
            possible = []
            for bits in itertools.product([0, 1], repeat=len(rows)):
                n = sum(r["sizes"][b] for r, b in zip(rows, bits, strict=True))
                if n <= cap:
                    for r, b in zip(rows, bits, strict=True):
                        r["picked"] = b
                    possible.append((duration(rows, workers, budget), n))
            fit._select(rows, cap)
            estimate = fit._parallel(rows, cap, workers, budget, Monitor())
            self.assertFalse(estimate["schedule_thinned"])
            self.assertEqual(
                (
                    estimate["scheduled_estimate_ns"],
                    sum(r["sizes"][r["picked"]] for r in rows),
                ),
                min(possible),
            )

    def test_limited_frontier_and_single_larger_than_budget(self):
        rows = [trial((8 + i % 17, 5), workspace=(12, 9), pair=i // 17) for i in range(100)]
        with patch.object(fit, "MAX_STATES", 5):
            fit._select(rows, 140)
            original = copy.deepcopy(rows)
            for budget in [0, 1, 10, 28]:
                updated = copy.deepcopy(original)
                report = fit._parallel(updated, 140, 4, budget, Monitor())
                self.assertTrue(report["schedule_thinned"])
                self.assertEqual(duration(updated, 4, budget), report["scheduled_estimate_ns"])
                self.assertLessEqual(duration(updated, 4, budget), duration(original, 4, budget))
                self.assertLessEqual(sum(r["sizes"][r["picked"]] for r in updated), 140)
        stop = Monitor()
        stop.stop.set()
        with self.assertRaises(ACAError):
            fit._parallel(rows, 141, 4, 0, stop)

    def test_bad_settings(self):
        for key, value in [
            ("group_workers", 0),
            ("group_workers", 9),
            ("memory_mib", -1),
            ("group_workers", True),
            ("memory_mib", 65537),
        ]:
            with self.assertRaises(ACAError):
                fit.fit([("a", "b", "c")], 100, **{key: value})


class ParallelFit(Fixtures):
    def test_real_file_frames_and_cli(self):
        for j in range(4):
            (self.src / f"block-{j}.txt").write_bytes(
                (f"Some numbers {j} and a little bit of text. " * (200 + j)).encode()
            )
        settings = dict(optimize=True, file_frames=True, sample_mib=1)
        left = self.home / "l.aca"
        right = self.home / "r.aca"
        pack([self.src], left, plan([self.src], **settings))
        pack([self.src], right, plan([self.src], deep=True, goal="smallest", **settings))
        cap = left.stat().st_size
        args = parser().parse_args(
            [
                "fit",
                "--max-bytes",
                str(cap),
                "--group-workers",
                "4",
                "--memory-mib",
                "1",
                "--pair",
                str(left),
                str(right),
                str(self.archive),
            ]
        )
        report = fit.fit(
            args.pair, args.max_bytes, group_workers=args.group_workers, memory_mib=args.memory_mib
        )
        self.assertTrue(report["verified"] and read_archive(self.archive)["verified"])
        self.assertLessEqual(report["archive_bytes"], cap)
        self.assertEqual(report["memory_mib"], 1)
        self.assertEqual(report["group_workers"], 4)
        self.assertLessEqual(report["scheduled_estimate_ns"], report["serial_choice_estimate_ns"])
        self.assertTrue(all(min(r["workspace_bytes"]) > 0 for r in report["choices"]))
