"""Small synthetic equivalents of the public member experiment."""

import copy
import random
import unittest

from aca import archive
from aca.core import ACAError
from examples import member_study as study
from tests.test_engine import Fixtures


class SelectionTests(unittest.TestCase):
    def test_whole_small_inventory(self):
        files = {f"{i}.dat": [100 - i, str(i)] for i in range(12)}
        self.assertEqual(study.targets(files), {k: {k: v} for k, v in files.items()})
        with self.assertRaises(ACAError):
            study.targets({"../x": [1, "bad"]})

    def test_reproducible_file_and_subtree(self):
        files = {f"root/u/{i}": [i, str(i)] for i in range(1, 8)}
        files.update({f"root/v/{i}": [i, str(i)] for i in range(8, 16)})
        items = study.targets(files)
        self.assertEqual(set(items), {"root/u/1", "root/v/8", "root/v/15", "root/v"})
        self.assertEqual(len(items["root/v"]), 8)
        self.assertEqual(list(items), list(study.targets(dict(reversed(list(files.items()))))))

    def test_schedule(self):
        names = ("a", "b", "c")
        trials = list(study.schedule(names, 7))
        self.assertEqual(len(trials), 7 * (2 + 3 * 3))
        self.assertEqual(len(set(trials)), len(trials))
        for i in range(1, 8):
            batch = [item[1:] for item in trials if item[0] == i]
            self.assertEqual(set(batch[:2]), {("verify32", None), ("verify33", None)})
            self.assertEqual(set(batch[2:]), {(key, n) for key in study.READERS for n in names})
        for n in (0, -1, 26, False, 3.5):
            with self.assertRaises(ACAError):
                list(study.schedule(names, n))


class MemberExperiment(Fixtures):
    def test_full_and_selective_trials_against_source(self):
        # Use the installed reader to exercise both labels on synthetic content.
        # The CLI checks both package versions before running a public comparison.
        self.src = self.home / "silesia"
        self.src.mkdir()
        rng = random.Random(771)
        expected = {}
        for i in (0, 1):
            path = self.src / f"{i}.bin"
            path.write_bytes(rng.randbytes(8500 + i))
            expected[path.name] = [path.stat().st_size, study.bench.sha(path)]
        plan = self.plan(file_frames=True, cdc=False, long_range=True)
        archive.pack([self.src], self.archive, plan)
        seen = []
        result = study.measure(
            self.home,
            self.archive,
            "silesia",
            "deep31",
            expected,
            archive,
            rounds=1,
            emit=seen.append,
        )
        self.assertEqual(result["rows"], seen)
        self.assertEqual(len(seen), 8)
        self.assertFalse(list(self.home.glob("member-*")))
        summary = study.summarize(result)
        self.assertEqual(set(summary["members"]), set(expected))
        self.assertEqual(summary["members"]["1.bin"]["groups"], 1)
        self.assertEqual(result["groups"], 2)
        for field, wrong in (
            ("ns", 0),
            ("groups", 0),
            ("archive_verified", False),
            ("source_checked", True),
        ):
            corrupt = copy.deepcopy(result)
            corrupt["rows"][0][field] = wrong
            with self.assertRaises(ACAError):
                study.summarize(corrupt)
        corrupt = copy.deepcopy(result)
        corrupt["rows"].reverse()
        with self.assertRaises(ACAError):
            study.summarize(corrupt)

    def test_reject_mismatched_source(self):
        self.src = self.home / "library"
        self.src.mkdir()
        (self.src / "x").write_bytes(b"sample")
        archive.pack([self.src], self.archive, self.plan(long_range=True))
        with self.assertRaises(AssertionError):
            study.measure(
                self.home,
                self.archive,
                "library",
                "deep31",
                {"x": [6, "f" * 64]},
                archive,
                rounds=1,
            )
        self.assertFalse(list(self.home.glob("member-*")))
