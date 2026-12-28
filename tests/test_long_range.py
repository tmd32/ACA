"""Synthetic coverage for scattered writes, atomic publication and long distances."""

import hashlib
import lzma
import random
from compression import zstd
from unittest.mock import patch

from aca import solid as s
from aca.archive import pack, read_archive
from aca.core import BLOCK, ACAError, Cancelled, Monitor
from aca.planner import check_plan

from .test_engine import Fixtures
from .test_solid import file, fixture


def multi(bad_last=False):
    page = b"D" + s.U32.pack(1) + b"t"
    seq = [3, 5, 0, 1, 3, 2, 0, 4] * 60
    page += file(b"t/target", len(seq) * 2)
    page += b"".join(b"S" + s.SPAN.pack(i, 0, 2) for i in seq)
    page += file(b"t/other", 2) + b"S" + s.SPAN.pack(6, 0, 2)
    encoded = zstd.compress(page)
    archive = s.MAGIC7 + b"M" + s.PAGE_HEAD.pack(len(page), len(encoded)) + encoded
    for i in (5, 3, 2, 0, 1, 4, 6):
        data = bytes([i]) * 2
        digest = bytes(32) if bad_last and i == 6 else hashlib.sha256(data).digest()
        archive += b"G" + s.GHEAD.pack(i, 2, 2, 0, digest) + data
    archive += b"E"
    return archive + hashlib.sha256(archive).digest(), b"".join(bytes([i]) * 2 for i in seq)


class LongRange(Fixtures):
    def test_tile_boundaries_and_stream_ends(self):
        raw = (b"test" * (BLOCK // 4)) + b"tail"
        mapped = s.TILE.pack(1, 0, 4) + raw[-4:] + s.TILE.pack(0, 0, BLOCK) + raw[:-4]
        digest = hashlib.sha256(raw).digest()
        for kind in (1, 2, 3, 4):

            def encode(b, kind=kind):
                if kind in (1, 3):
                    return zstd.compress(b)
                return lzma.compress(b, format=lzma.FORMAT_RAW, filters=s.FILTERS)

            body = raw if kind < 3 else mapped
            good = encode(body)
            self.assertEqual(s.expand(kind, good, len(raw), digest, wide=True), raw)
            for bad in (
                good + b"xx",
                good + good,
                good[:-1],
                encode(body + b"x"),
                encode(body[:-1]),
            ):
                with self.assertRaises((ACAError, zstd.ZstdError, lzma.LZMAError)):
                    s.expand(kind, bad, len(raw), digest, wide=True)

    def test_shared_shifted_span_crosses_tile_boundary(self):
        blob = random.Random(22).randbytes(130000)
        text = b"q" * (BLOCK - 41000) + blob + b"z" * 1501
        original = hashlib.sha256(text).digest()
        data = s.expand(1, zstd.compress(text), len(text), original, wide=True, sliced=True)
        import io

        out = io.BytesIO()
        data.write(out, BLOCK - 41000, len(blob))
        self.assertEqual(out.getvalue(), blob)

    def test_no_replay_for_interleaved_selective_restore(self):
        raw, expected = multi()
        self.archive.write_bytes(raw)
        with patch.object(s, "expand", wraps=s.expand) as decode:
            item = read_archive(self.archive, mode="list", offset=1, limit=1)
            self.assertEqual(item["members"][0]["name"], "t/target")
            self.assertEqual(decode.call_count, 0)
            stats = self.restore(member="t/target")
            self.assertEqual(decode.call_count, 7)
        self.assertEqual(stats["decoded_bytes"], 14)
        self.assertEqual(stats["selected_bytes"], len(expected))
        self.assertFalse((self.dest / "t/other").exists())
        self.assertEqual((self.dest / "t/target").read_bytes(), expected)
        self.assertFalse(list(self.home.glob(".aca-*")))

    def test_unselected_damage_quota_and_checksum_never_publish(self):
        raw, _ = multi()
        self.archive.write_bytes(raw)
        with patch.object(s, "expand", wraps=s.expand) as decode:
            with self.assertRaisesRegex(ACAError, "byte limit"):
                self.restore(max_bytes=1)
            self.assertFalse(decode.called)
        for damaged in (multi(True)[0], raw[:-32] + bytes(32), raw[:-34]):
            self.archive.write_bytes(damaged)
            with self.assertRaises(ACAError):
                self.restore(member="t/target")
            self.assertFalse(self.dest.exists())
            self.assertFalse(list(self.home.glob(".aca-*")))

    def test_cancellation_and_destination_collision(self):
        self.archive.write_bytes(multi()[0])
        outer = self

        class Inspect(Monitor):
            def __init__(self, collision):
                super().__init__()
                self.collision = collision

            def tick(self, phase, **kw):
                if phase == "publish":
                    outer.assertFalse(outer.dest.exists())
                    if self.collision:
                        outer.dest.mkdir()
                        (outer.dest / "existing").write_bytes(b"keep")
                    else:
                        self.stop.set()
                super().tick(phase, **kw)

        with self.assertRaises(Cancelled):
            self.restore(monitor=Inspect(False))
        self.assertFalse(self.dest.exists())
        with self.assertRaises(ACAError):
            self.restore(monitor=Inspect(True))
        self.assertEqual((self.dest / "existing").read_bytes(), b"keep")
        self.assertFalse(list(self.home.glob(".aca-*")))

    def test_real_distance_legacy_bounds_and_empty_files(self):
        for parent in ("z", "x", "a"):
            (self.src / parent).mkdir()
        (self.src / "z" / "zero").touch()
        same = random.Random(22).randbytes(BLOCK)
        with (self.src / "a" / "one.bin").open("wb") as out:
            out.write(same)
            for i in range(10):
                out.write(bytes([i]) * BLOCK)
        (self.src / "x" / "other.bin").write_bytes(same)
        policy = self.plan(long_range=True, cdc=False, sample_mib=1)
        self.assertTrue(policy["solid"] and policy["long_range"])
        for bad in (dict(solid=False), dict(long_range=1)):
            with self.assertRaises(ACAError):
                check_plan(dict(policy, **bad))
        stat = pack([self.src], self.archive, policy)
        self.assertEqual(stat["solid_groups"], 1)
        self.assertEqual(stat["exact_shared_bytes"], BLOCK)
        self.assertEqual(stat["unique_bytes"], 11 * BLOCK)
        self.assertEqual(self.restore()["decoded_groups"], 1)
        self.assertMatches(self.src)
        raw = self.archive.read_bytes()
        self.assertTrue(raw.startswith(s.MAGIC7))
        self.archive.write_bytes(s.MAGIC6 + raw[8:])
        with self.assertRaisesRegex(ACAError, "Invalid solid header"):
            read_archive(self.archive, mode="list")

    def test_mapped_and_deep_roundtrip(self):
        src = fixture(5000)
        p = dict(level=12, ops=[dict(op="json", values="scalars")])
        body, n = s._map(src, p, wide=True)
        self.assertGreater(n, 0)
        digest = hashlib.sha256(src).digest()
        self.assertEqual(s.expand(3, zstd.compress(body), len(src), digest, wide=True), src)
        k, f, _ = s.long_compress(src, p, True)
        self.assertEqual(s.expand(k, f, len(src), digest, wide=True), src)
        with self.assertRaises(ACAError):
            s.expand(k, f, s.LONG_GROUP + 1, digest, wide=True)
        (self.src / "v.jsonl").write_bytes(src)
        plan = self.plan(long_range=True, deep=True, sample_mib=1, infer_structures=True)
        a = pack([self.src], self.archive, plan, workers=1)
        self.assertTrue(a["long_range"])
        self.restore()
        self.assertMatches(self.src)

    def test_cancel_during_scatter_closes_files(self):
        self.archive.write_bytes(multi()[0])
        monitor = Monitor()
        original = s.expand

        def interrupt(*a, **kw):
            result = original(*a, **kw)
            monitor.stop.set()
            return result

        with patch.object(s, "expand", side_effect=interrupt), self.assertRaises(Cancelled):
            self.restore(monitor=monitor)
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.home.glob(".aca-*")))
