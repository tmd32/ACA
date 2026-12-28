import hashlib
import json
import lzma
import random
import unittest
from compression import zstd
from unittest.mock import patch

from aca import rules
from aca import solid as s
from aca.archive import pack, read_archive
from aca.core import BLOCK, ACAError, Cancelled, Monitor
from aca.planner import check_plan

from .test_engine import Fixtures


def fixture(n):
    return b"".join(b'{"name":"node-%02d","value":%d,"k":0}\n' % (i % 17, i) for i in range(n))


def archive(items, data=b"ok"):
    name = b"d"
    page = b"D" + s.U32.pack(len(name)) + name + items
    payload = zstd.compress(page)
    b = s.MAGIC6 + b"M" + s.PAGE_HEAD.pack(len(page), len(payload)) + payload
    b += (
        b"G" + s.GHEAD.pack(0, len(data), len(data), 0, hashlib.sha256(data).digest()) + data + b"E"
    )
    return b + hashlib.sha256(b).digest()


def file(name, size):
    return b"F" + s.U32.pack(len(name)) + name + s.U64.pack(size)


class GroupCodecs(unittest.TestCase):
    def test_cuts_match_kernel(self):
        for n in (1, 16384, 32769, 262150, BLOCK):
            for b in [random.Random(n).randbytes(n), bytes(n)]:
                actual = list(s.boundaries(b))
                with patch.object(rules, "kernels", None):
                    self.assertEqual(actual, list(s.boundaries(b)))
                self.assertEqual(actual[-1], n)
                sizes = [end - begin for begin, end in zip([0, *actual[:-1]], actual, strict=True)]
                self.assertTrue(all(0 < i <= 262144 for i in sizes))
                self.assertTrue(all(i >= 16384 for i in sizes[:-1]))

    def test_adaptive_frame_codecs(self):
        data = fixture(850)
        tile = s.TILE.pack(0, 0, len(data)) + data
        h = hashlib.sha256(data).digest()
        for codec in range(5):
            body = tile if codec >= 3 else data
            if codec in (1, 3):
                frame = zstd.compress(body)
            elif codec in (2, 4):
                frame = lzma.compress(body, format=lzma.FORMAT_RAW, filters=s.FILTERS)
            else:
                frame = data
            self.assertEqual(s.expand(codec, frame, len(data), h), data)
            for wrong, size, digest in [
                (frame + b"!", len(data), h),
                (frame, 10, h),
                (frame, len(data), bytes(32)),
            ]:
                with self.assertRaises(ACAError):
                    s.expand(codec, wrong, size, digest)

    def test_mapped_inverse_and_portable_columns(self):
        data = fixture(31000)
        p = dict(level=12, ops=[dict(op="json", values="scalars")])
        encoded, count = s._map(data, p)
        self.assertGreaterEqual(count, 2)
        with patch.object(rules, "kernels", None):
            self.assertEqual(s._unmap(encoded, len(data)), data)
        with self.assertRaises(ACAError):
            s._unmap(encoded + b"!", len(data))
        with self.assertRaises(ACAError):
            s._unmap(bytes([255]) + encoded[1:], len(data))

    def test_no_recursive_or_unbounded_tiles(self):
        a = s.TILE.pack(0, 0, BLOCK) + bytes(BLOCK)
        for data, n in [
            (a + a, 2 * BLOCK),
            (s.TILE.pack(0, 0, BLOCK + 1) + bytes(BLOCK + 1), BLOCK),
            (s.TILE.pack(0, 1, 4) + b"\x03data", 4),
            (b"", 4),
        ]:
            with self.assertRaises(ACAError):
                s._unmap(data, n)
        with self.assertRaises(ACAError):
            s.expand(1, zstd.compress(b"a" * 8000), 1024, bytes(32))


class SolidArchive(Fixtures):
    def test_shifted_unique_and_exact(self):
        data = random.Random(112).randbytes(BLOCK - 100)
        for name, b in [("base", data), ("shifted", b"inserted" + data), ("copy", data)]:
            (self.src / f"{name}.bin").write_bytes(b)
        p = self.plan(solid=True, sample_mib=3, overrides={"numeric": "store"})
        checks = p["groups"]["numeric"]["solid"]
        self.assertTrue(checks["round_trip"])
        self.assertGreater(checks["chunk_shared_bytes"], BLOCK // 2)
        r = pack([self.src], self.archive, p)
        self.assertEqual(r["references"], 1)
        self.assertEqual(r["exact_shared_bytes"], len(data))
        self.assertGreater(r["chunk_shared_bytes"], BLOCK // 2)
        c = pack([self.src], self.home / "fixed.aca", dict(p, cdc=False))
        self.assertLess(r["archive_bytes"], c["archive_bytes"] - BLOCK // 2)
        self.assertFalse(read_archive(self.archive, mode="list")["verified"])
        self.assertTrue(read_archive(self.archive)["verified"])
        self.restore()
        self.assertMatches(self.src)

    def test_multiple_groups_pages_and_selective_restore(self):
        root = self.src / "nested"
        root.mkdir()
        for i, ext in enumerate(("txt", "f32", "db", "png", "thing", "jsonl")):
            (root / f"f{i}.{ext}").write_bytes(bytes([i + 1]) * 4096)
        (root / "empty").mkdir()
        (root / "zero").touch()
        p = self.plan(solid=True, by_extension=True)
        with patch.object(s, "PAGE", 96):
            r = pack([self.src], self.archive, p)
        self.assertGreater(r["solid_groups"], 4)
        listing = read_archive(self.archive, mode="list", offset=2, limit=2)
        self.assertEqual(listing["next_offset"], 4)
        self.assertEqual(len(listing["members"]), 2)
        with self.assertRaises(ACAError):
            self.restore(member="자료/nested", max_bytes=1)
        self.assertFalse(self.dest.exists())
        self.restore(member="자료/nested")
        self.assertMatches(self.src)
        read_archive(
            self.archive,
            mode="restore",
            member="자료/nested/f0.txt",
            destination=self.home / "one",
        )
        self.assertEqual((self.home / "one/자료/nested/f0.txt").read_bytes(), b"\1" * 4096)

    def test_fields_and_partial_tiles(self):
        p = {
            "level": 6,
            "ops": [
                {
                    "op": "fields",
                    "fields": [{"width": 1, "mode": "delta"}, {"width": 1, "mode": "raw"}],
                }
            ],
        }
        b = bytes(range(256)) * 13 + b"end"
        code, body = rules.transform(b, p, None)
        record = s.TILE.pack(0, len(code), len(body)) + code + body
        self.assertEqual(s._unmap(record, len(b)), b)

    def test_corruption_prevents_output(self):
        valid = file(b"d/a", 2)
        span = b"S" + s.SPAN.pack(0, 0, 2)
        for items in [
            file(b"d/../x", 2) + span,
            valid + b"S" + s.SPAN.pack(8, 0, 2),
            valid + b"S" + s.SPAN.pack(0, 1, 2),
            valid + b"S" + s.SPAN.pack(0, 0, 0),
            valid + span + span,
            valid,
            span,
            valid + span + file(b"d/A", 0),
            file(b"d/x/no", 2) + span,
        ]:
            self.archive.write_bytes(archive(items))
            with self.assertRaises(ACAError):
                self.restore()
            self.assertFalse(self.dest.exists())
        raw = archive(valid + span)
        for bad in [raw[:-1], raw + b"extra", raw[:-33] + b"E" + bytes(32)]:
            self.archive.write_bytes(bad)
            with self.assertRaises(ACAError):
                self.restore()
            self.assertFalse(self.dest.exists())

    def test_big_file_and_replay(self):
        # Exercise multiple groups without keeping a large random fixture on disk.
        data = random.Random(190).randbytes(60000)
        cluster = s.Cluster(lambda *args: None, False)
        for i in range(9):
            spans = cluster.add("g", "folder", data.ljust(BLOCK - 1, b"0") + bytes([i]))
            self.assertEqual(spans[0][0], i // 8)
        self.assertEqual(cluster.next_id, 2)
        cluster.finish()

    def test_solid_mixed_plan_options_and_empty(self):
        p = self.plan(solid=True, deep=True, cdc=False)
        for name in ("deep", "cdc", "solid"):
            with self.assertRaises(ACAError):
                check_plan(dict(p, **{name: 1}))
        pack([self.src], self.archive, p)
        self.assertTrue(self.restore()["verified"])
        self.assertMatches(self.src)

    def test_multigroup_file_and_common_tail(self):
        first = self.src / "a.bin"
        with first.open("wb") as f:
            for i in range(10):
                f.write(bytes([i]) * BLOCK)
            f.write(b"last")
        (self.src / "b.bin").write_bytes(bytes([1]) * BLOCK + b"last")
        plan = self.plan(solid=True, cdc=False, sample_mib=1, overrides={"numeric": "store"})
        stats = pack([self.src], self.archive, plan)
        self.assertEqual(stats["solid_groups"], 2)
        self.assertEqual(stats["references"], 2)
        with patch.object(s, "expand", wraps=s.expand) as decode:
            self.restore()
            self.assertEqual(decode.call_count, 2)
        self.assertMatches(self.src)

    def test_incorrect_group_digest(self):
        page = file(b"d/a", 2) + b"S" + s.SPAN.pack(0, 0, 2)
        b = archive(page)
        bad = b[:-35] + b"xxE"
        self.archive.write_bytes(bad + hashlib.sha256(bad).digest())
        with self.assertRaisesRegex(ACAError, "Solid group checksum"):
            self.restore()
        self.assertFalse(self.dest.exists())

    def test_verified_program_and_interrupt(self):
        (self.src / "cols.json").write_bytes(fixture(1200))
        p = self.plan(solid=True, deep=True, infer_structures=True, goal="smallest")
        self.assertTrue(p["groups"]["text"]["solid"]["round_trip"])
        self.assertNotIn("node-", json.dumps(p))
        m = Monitor()
        m.stop.set()
        with self.assertRaises(Cancelled):
            pack([self.src], self.archive, p, monitor=m)
        self.assertFalse(self.archive.exists())
        pack([self.src], self.archive, p)
        self.assertEqual(self.archive.read_bytes()[:8], s.MAGIC6)
        self.restore()
        self.assertMatches(self.src)
