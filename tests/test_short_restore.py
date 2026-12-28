"""Single-group restoration and the short file path."""

import os
import random
from unittest.mock import patch

from aca import archive, solid
from aca.core import BLOCK, ACAError, Cancelled, Monitor

from .test_engine import Fixtures


class ShortRestore(Fixtures):
    def make(self, size, count=1):
        rng = random.Random(3854)
        for i in range(count):
            (self.src / f"saved{i}.raw").write_bytes(rng.randbytes(size))
        p = self.plan(auto=True, sample_mib=1, overrides={"numeric": "store"})
        return archive.pack([self.src], self.archive, p, workers=1)

    def pristine(self):
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.home.glob(".aca-*")))

    def test_small_group_stays_in_caller(self):
        s = self.make(10125)
        self.assertEqual(s["solid_groups"], 1)
        with patch.object(archive.ThreadPoolExecutor, "submit", side_effect=AssertionError):
            checked = archive.read_archive(self.archive, memory_mib=1)
            restored = self.restore(memory_mib=1)
        self.assertEqual(checked["stream_sha256"], restored["stream_sha256"])
        for result in checked, restored:
            self.assertTrue(result["verified"])
            self.assertEqual(result["max_in_flight"], 1)
            self.assertEqual(result["decoded_groups"], 1)
            self.assertGreater(result["peak_estimated_workspace_bytes"], 0)
            self.assertEqual(result["decoder_counts"], {"raw": 1})
        self.assertMatches(self.src)

    def test_contiguous_records_open_only_once(self):
        self.make(BLOCK + 333)
        old = solid._prepare_targets
        owners = []

        def capture(paths, targets, single, *rest):
            owners.extend(targets[i][0] for i in single)
            old(paths, targets, single, *rest)

        with patch.object(solid, "_prepare_targets", capture):
            result = self.restore()
        self.assertEqual(owners, [self.src.name + "/saved0.raw"])
        self.assertEqual(result["selected_bytes"], BLOCK + 333)
        self.assertMatches(self.src)

    def test_repeated_range_still_uses_multiple_writes(self):
        data = random.Random(525).randbytes(BLOCK)
        (self.src / "both.raw").write_bytes(data + data)
        archive.pack([self.src], self.archive, self.plan(auto=True, sample_mib=1))
        old = solid._prepare_targets

        def inspect(paths, targets, single, *rest):
            self.assertFalse(single)
            old(paths, targets, single, *rest)

        with patch.object(solid, "_prepare_targets", inspect):
            self.restore()
        self.assertMatches(self.src)

    def test_bad_footer_rejects_after_staging(self):
        self.make(8192)
        b = bytearray(self.archive.read_bytes())
        b[-1] ^= 128
        self.archive.write_bytes(b)
        with self.assertRaises(ACAError):
            self.restore()
        self.pristine()

    def test_post_scatter_cancel_and_partial_io(self):
        self.make(16384, 11)
        monitor = Monitor()
        old = solid._scatter

        def cancel(*a, **kw):
            result = old(*a, **kw)
            monitor.stop.set()
            return result

        with patch.object(solid, "_scatter", cancel), self.assertRaises(Cancelled):
            self.restore(monitor=monitor)
        self.pristine()
        with patch.object(solid, "_write_ranges", side_effect=OSError), self.assertRaises(OSError):
            self.restore()
        self.pristine()

    def test_boundaries_and_parallel_files(self):
        self.assertEqual(solid._writer_count(7), 1)
        self.assertEqual(solid._writer_count(8), 3 if os.name == "nt" else 1)
        self.assertEqual(solid._writer_count(95), 3 if os.name == "nt" else 1)
        self.assertEqual(solid._writer_count(96), 4)
        self.assertEqual(solid._writer_count(384), 16)
        self.make(1024, 30)
        self.restore()
        self.assertMatches(self.src)

    def test_stage_identity_checked_after_progress(self):
        self.make(16384)
        monitor = Monitor()
        tick = monitor.tick
        saved = self.home / "saved-progress"
        changed = []

        def progress(phase, **counts):
            tick(phase, **counts)
            if phase == "publish" and not changed:
                (root,) = self.home.glob(".aca-*")
                stage = root if os.name == "nt" else root / "tree"
                stage.rename(saved)
                stage.mkdir()
                (stage / "other").write_bytes(b"unrelated")
                changed.append(stage)

        with (
            patch.object(monitor, "tick", progress),
            self.assertRaisesRegex(ACAError, "Staging directory changed"),
        ):
            self.restore(monitor=monitor)
        self.assertFalse(self.dest.exists())
        self.assertTrue((saved / self.src.name / "saved0.raw").is_file())
        if os.name == "nt":
            self.assertEqual((changed[0] / "other").read_bytes(), b"unrelated")

    def test_different_stage_cannot_be_published(self):
        self.make(16384)
        original = solid._publish
        saved = self.home / "prior-stage"
        switched = []

        def collide(stage, *a):
            stage.rename(saved)
            stage.mkdir()
            (stage / "other").write_bytes(b"someone else")
            switched.append(stage)
            return original(stage, *a)

        with patch.object(solid, "_publish", collide), self.assertRaises(ACAError):
            self.restore()
        self.assertFalse(self.dest.exists())
        self.assertTrue((saved / self.src.name / "saved0.raw").is_file())
        if os.name == "nt":
            self.assertEqual((switched[0] / "other").read_bytes(), b"someone else")
