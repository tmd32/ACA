"""Byte-exact group cuts, reuse and distant reads across unaligned blocks."""

import itertools
import random
import unittest
from unittest.mock import patch

from aca import solid, utf8
from aca.archive import pack
from aca.core import BLOCK
from tests.test_engine import Fixtures
from tests.test_utf8 import multilingual


class CutTests(unittest.TestCase):
    def test_all_positions_and_incomplete_eof(self):
        text = "\0é한😀\u0301\U0010ffff\x7f" * 29
        raw = text.encode()
        positions = [len(text[:i].encode()) for i in range(len(text) + 1)]
        for end in range(len(raw) + 1):
            self.assertEqual(utf8.safe_cut(raw, end), max(i for i in positions if i <= end))
        self.assertEqual(list(utf8.aligned_stops(raw, range(1, len(raw) + 1))), positions[1:])
        rng = random.Random(91)
        for suffix in (b"", b"\xf1", b"\xe3\x88", b"\xf0\x80\x80", b"\xff", rng.randbytes(83)):
            data = raw + suffix
            for width in (8, 9, 63, 104):
                chunks = enumerate(data[i : i + width] for i in range(0, len(data), width))
                with patch.object(utf8, "BLOCK", width):
                    blocks = list(utf8.aligned(chunks))
                self.assertEqual([i for i, _ in blocks], list(range(len(blocks))))
                self.assertEqual(b"".join(b for _, b in blocks), data)
                for _, part in blocks:
                    self.assertTrue(0 < len(part) <= width)
                    if not suffix:
                        part.decode("utf-8")

    def test_scalar_and_pair_cut_before_chunk_reuse(self):
        for word, mode, tail in (
            ("각".encode(), {"align_utf8": True}, b"x"),
            (b"\xab\xcd", {"align_units": True}, b""),
        ):
            raw = word * (160000 // len(word)) + tail
            step = 60001
            cut = step - (step % len(word))
            seen = {}
            c = solid.Cluster(
                lambda i, group, data, seen=seen: seen.update({i: data}), True, wide=True
            )
            with patch.object(solid, "boundaries", lambda b, step=step: (step, len(b))):
                a = c.add("g", "", raw, **mode)
                b = c.add("g", "", raw + b"!", **mode)
            c.finish()
            self.assertEqual(c.stats["chunk_shared_bytes"], cut)
            for spans, data in ((a, raw), (b, raw + b"!")):
                self.assertEqual(b"".join(seen[i][p : p + n] for i, p, n in spans), data)
            if "align_utf8" in mode:
                for group in seen.values():
                    group.decode("utf-8")


class ShiftedVersions(Fixtures):
    def test_prediction_reads_actual_offset_after_utf8_cut(self):
        first = "한".encode() * (BLOCK // 3)
        self.assertEqual(len(first), BLOCK - 1)
        part = multilingual(46000)
        after = part[:90000] + "新".encode() + part[90003:]
        if after == part:
            self.fail("Expected a changed target")
        (self.src / "a.txt").write_bytes(first + part)
        (self.src / "b.txt").write_bytes(first + after)
        p = self.plan(features=["predict", "utf8"], file_frames=True, sample_mib=1, cdc=False)
        route = next(iter(p["routes"].values()))
        self.assertTrue(route["utf8"])
        self.assertLessEqual(route["group_mib"], utf8.MAX_GROUP // BLOCK)
        stats = pack([self.src], self.archive, p, workers=2)
        self.assertEqual(stats["exact_shared_bytes"], len(first))
        self.assertEqual(stats["predictions"]["logical_bytes"], len(after))
        self.assertEqual(stats["predictions"]["blocks"], 1)
        self.assertTrue(self.restore(member=self.src.name + "/b.txt", group_workers=2)["verified"])
        self.assertFalse((self.dest / self.src.name / "a.txt").exists())
        self.assertEqual((self.dest / self.src.name / "b.txt").read_bytes(), first + after)

    def test_ordinary_fallback_keeps_metadata_and_file_boundaries(self):
        # The second scalar straddles a legacy read. No data repeats
        # across whole blocks. Both archives must get the same extents.
        first = "가".encode() * (BLOCK // 3) + "😀".encode() + b"-" * 10485
        second = "나".encode() * (BLOCK // 3) + b"\xf0\xa0"
        (self.src / "a.txt").write_bytes(first)
        (self.src / "b.txt").write_bytes(second)
        (self.src / "c.txt").touch()
        p = self.plan(features=["utf8"], goal="fast", cdc=False)
        route = next(iter(p["routes"].values()))
        self.assertTrue(route["utf8"])
        ordinary = self.home / "ordinary.aca"
        # Equalize inverse timings so Fast makes the same choice on near ties.
        # Both runs still decode real frames and must emit identical archives.
        with patch("aca.routing.time") as clock, patch.object(utf8, "transform", return_value=None):
            clock.perf_counter_ns.side_effect = itertools.count(step=1000)
            with patch.object(utf8, "aligned", side_effect=lambda blocks: blocks):
                prior = pack([self.src], ordinary, p, workers=1)
            actual = pack([self.src], self.archive, p, workers=1)
        self.assertEqual(prior["solid_methods"], actual["solid_methods"])
        self.assertEqual(ordinary.read_bytes(), self.archive.read_bytes())
        self.assertTrue(self.restore()["verified"])
        self.assertMatches(self.src)

    def test_aligned_cdc_does_not_lose_truncated_suffix(self):
        # Repeated prefix and suffix both cross original byte boundaries.
        prefix = ("한글🌍•é" * 70003).encode()
        (self.src / "first.txt").write_bytes(prefix + b"\xf4\x82")
        (self.src / "last.txt").write_bytes(prefix + b"\xcc")
        p = self.plan(features=["predict", "utf8"], cdc=True, goal="fast")
        self.assertTrue(next(iter(p["routes"].values()))["utf8"])
        stats = pack([self.src], self.archive, p, workers=2)
        self.assertGreater(stats["exact_shared_bytes"], 0)
        self.assertTrue(self.restore(group_workers=2)["verified"])
        self.assertMatches(self.src)
