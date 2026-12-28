"""Consider file boundaries without losing long-range references."""

import unittest
from unittest.mock import patch

from aca import archive, solid
from aca.core import BLOCK
from tests.test_engine import Fixtures


def sample(label, index=0):
    seed = (label + b" ") * 512
    return (seed * (BLOCK // len(seed) + 1))[: BLOCK - 4] + index.to_bytes(4, "little")


class Boundaries(unittest.TestCase):
    def setUp(self):
        self.groups = []
        self.writer = solid.Cluster(
            lambda i, g, b: self.groups.append((i, g, len(b))), False, wide=True, group_mib=8
        )

    def test_cut_keeps_exact_reference(self):
        w = self.writer
        original = sample(b"orchard")
        first = w.add("x", "", original)
        for i in range(1, 5):
            w.add("x", "", sample(b"orchard", i))
        other = sample(b"commits")
        w.start_file("x", 5 * BLOCK, other)
        self.assertEqual(self.groups, [(0, "x", 5 * BLOCK)])
        self.assertEqual(w.add("x", "", other)[0][0], 1)
        self.assertEqual(w.add("x", "", original), first)
        self.assertEqual(w.stats["exact_shared_bytes"], BLOCK)
        self.assertEqual(w.stats["boundary_splits"], 1)
        w.finish()
        self.assertEqual(self.groups[-1], (1, "x", BLOCK))

    def test_overflow_guard_and_similar_edges(self):
        w = self.writer
        x, y, z = (sample(label) for label in (b"orchard", b"commits", b"bracket"))
        w.start_file("x", 6 * BLOCK, y)
        for block in (x, sample(b"orchard", 1), sample(b"vineyard", 2), sample(b"vineyard", 3), z):
            w.add("x", "", block)
        for key, n, b in [
            ("x", 6, x),
            ("x", 5, z),
            ("x", 3, y),
            ("x", 10, y),
            ("x", 5, b""),
            ("y", 6, y),
        ]:
            w.start_file(key, n * BLOCK, b)
            self.assertFalse(self.groups)
        w.start_file("x", 5 * BLOCK, y)
        self.assertEqual(len(self.groups), 1)

    def test_no_tiny_model(self):
        w = self.writer
        a, b = sample(b"first"), sample(b"second")
        w.add("x", "", a)
        w.start_file("x", 8 * BLOCK, b)
        self.assertFalse(self.groups)
        w.wide = False
        w.start_file("x", 8 * BLOCK, b)
        self.assertFalse(self.groups)


class WordFiles(Fixtures):
    def test_full_restoration_and_group_checks(self):
        for name, word in [("a", b"orchard"), ("b", b"commits")]:
            with (self.src / f"{name}.txt").open("xb") as dst:
                for i in range(5):
                    dst.write(sample(word, i))
        policy = self.plan(
            goal="balanced",
            optimize=True,
            features=["records"],
            group_mib=8,
            sample_mib=1,
            cdc=False,
        )
        self.assertTrue(all(x.get("words") for x in policy["routes"].values()))

        def store(data, *args, **kwargs):
            plain = (0, data, 0)
            return (plain, None) if args[2] else plain

        with patch.object(solid.routing, "compress", store):
            stats = archive.pack([self.src], self.archive, policy)
        self.assertEqual(stats["boundary_splits"], 1)
        self.assertEqual(stats["solid_groups"], 2)
        self.assertTrue(archive.read_archive(self.archive)["verified"])
        result = self.restore(group_workers=2)
        self.assertTrue(result["verified"])
        self.assertMatches(self.src)
