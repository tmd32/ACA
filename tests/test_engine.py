import hashlib
import os
import random
import tempfile
import unittest
from pathlib import Path

from aca.archive import MAGIC, META, REF, U32, U64, pack, read_archive
from aca.codecs import DELTA, RAW, RECIPES, decode, encode
from aca.core import BLOCK, MIB, ACAError, Cancelled, Monitor, parts
from aca.planner import plan


class Fixtures(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.src = self.home / "자료"
        self.src.mkdir()
        self.archive = self.home / "test.aca"
        self.dest = self.home / "extracted"

    def plan(self, **kwargs):
        return plan([self.src], **kwargs)

    def build(self):
        return pack([self.src], self.archive, self.plan())

    def restore(self, member=None, **kw):
        return read_archive(
            self.archive, mode="restore", destination=self.dest, member=member, **kw
        )

    def assertMatches(self, source):
        for path in source.rglob("*"):
            expected = self.dest / path.relative_to(self.home)
            if path.is_dir():
                self.assertTrue(expected.is_dir())
            else:
                self.assertEqual(expected.read_bytes(), path.read_bytes())


class CodecTests(unittest.TestCase):
    def test_roundtrips(self):
        rng = random.Random(8)
        for recipe in RECIPES:
            for data in (
                b"x",
                b"xyz" * 43,
                rng.randbytes(4099),
                b"z" * 65537,
                b"".join(i.to_bytes(8, "little") for i in range(6144)) + b"tail",
            ):
                base = bytes(len(data))
                code, payload = encode(data, recipe, base)
                self.assertLessEqual(len(payload), len(data))
                self.assertEqual(decode(code, payload, len(data), base), data)

    def test_delta(self):
        b = random.Random(6).randbytes(BLOCK)
        a = b[:-1] + bytes([b[-1] ^ 1])
        codec, payload = encode(b, "snapshot", a)
        self.assertEqual(codec, DELTA)
        self.assertEqual(decode(codec, payload, len(b), a), b)
        with self.assertRaises(ACAError):
            decode(codec, payload, len(b))

    def test_bounded_output(self):
        code, data = encode(bytes(BLOCK), "zstd-6")
        for payload, n in [(data, 8192), (data + b"trailing", BLOCK)]:
            with self.assertRaises(ACAError):
                decode(code, payload, n)


class PlannerTests(Fixtures):
    def test_split_tight_budget_across_roots(self):
        other = self.home / "other"
        other.mkdir()
        common = bytes(MIB)
        for root in [self.src, other]:
            (root / "copy.db").write_bytes(common)
        p = plan([self.src, other], sample_mib=1)
        self.assertEqual(p["sample_bytes"], MIB)
        g = p["groups"]["database"]
        self.assertEqual(g["sampled_roots"], 2)
        self.assertEqual(g["repeated_sample_bytes"], MIB // 2)
        self.assertTrue(any("Snapshot gains unknown" in w for w in p["warnings"]))
        pair = plan([self.src, other], sample_mib=2)
        self.assertEqual(max(t["snapshot_pairs"] for t in pair["groups"]["database"]["trials"]), 1)

    def test_bounded_no_content(self):
        for suffix in ("json", "zst", "bin", "sqlite", "dat"):
            (self.src / ("private-path." + suffix)).write_bytes(b"sensitive" * 150000)
        p = self.plan(sample_mib=1)
        self.assertTrue(0 < p["sample_bytes"] <= MIB)
        self.assertEqual(len(p["groups"]), 5)
        self.assertNotIn("private-path", str(p))
        self.assertNotIn("sensitive", str(p))
        for g in p["groups"].values():
            self.assertEqual(len(g["trials"]), len(RECIPES))
            self.assertTrue(all(t["round_trip"] for t in g["trials"]))

    def test_missing_targets(self):
        (self.src / "foo").write_text("hello")
        p = self.plan(min_decode_mib_s=1e15)
        self.assertFalse(p["targets_met"])
        with self.assertRaisesRegex(ACAError, "targets"):
            pack([self.src], self.archive, p)
        self.assertFalse(self.archive.exists())

    def test_analyze_and_benchmark_are_read_only(self):
        (self.src / "foo.json").write_text("{}")
        self.assertNotIn("trials", self.plan(mode="analyze")["groups"]["text"])
        self.assertNotIn("recipes", self.plan(mode="benchmark"))
        self.assertEqual(len(list(self.home.iterdir())), 1)

    def test_invalid_options(self):
        for bad in [
            dict(overrides={"text": "execute"}),
            dict(sample_mib=129),
            dict(sample_mib=0),
            dict(max_encode_seconds=float("nan")),
            dict(goal="missing"),
        ]:
            with self.assertRaises(ACAError):
                self.plan(**bad)

    def test_stale(self):
        original = self.src / "a"
        original.write_bytes(b"first")
        p = self.plan()
        original.write_bytes(b"new and larger")
        with self.assertRaisesRegex(ACAError, "Stale"):
            pack([self.src], self.archive, p)
        self.assertFalse(self.archive.exists())

    def test_cancel(self):
        mon = Monitor()
        mon.stop.set()
        with self.assertRaises(Cancelled):
            self.plan(monitor=mon)


class ArchiveTests(Fixtures):
    def test_tree_and_pagination(self):
        (self.src / "empty").mkdir()
        (self.src / "file").touch()
        (self.src / "empty.json").touch()
        self.build()
        a = read_archive(self.archive, mode="list", limit=2)
        self.assertEqual(a["next_offset"], 2)
        self.assertFalse(a["verified"])
        b = read_archive(self.archive, mode="list", offset=2)
        self.assertIsNone(b["next_offset"])
        self.assertTrue(self.restore()["verified"])
        self.assertMatches(self.src)

    def test_empty_tree(self):
        self.build()
        self.assertEqual(self.restore()["selected_bytes"], 0)
        self.assertTrue((self.dest / self.src.name).is_dir())

    def test_reuse_delta_and_restore_one(self):
        data = random.Random(9).randbytes(BLOCK)
        for i in range(4):
            (self.src / f"v{i}.db").write_bytes(bytes([i % 2]) + data[1:] + data + b"tail")
        result = pack([self.src], self.archive, self.plan(overrides={"database": "snapshot"}))
        self.assertGreaterEqual(result["delta_blocks"], 1)
        self.assertGreater(result["references"], 4)
        self.assertTrue(read_archive(self.archive)["verified"])
        report = self.restore(self.src.name + "/v3.db")
        self.assertEqual(report["selected_entries"], 1)
        self.assertEqual(
            (self.dest / self.src.name / "v3.db").read_bytes(), (self.src / "v3.db").read_bytes()
        )
        self.assertFalse((self.dest / self.src.name / "v2.db").exists())

    def test_multiple_roots_and_select_subtree(self):
        other = self.home / "other"
        other.mkdir()
        for root in [self.src, other]:
            (root / "nested").mkdir()
            (root / "nested" / "a").write_bytes(b"pattern" * 900)
        p = plan([self.src, other])
        report = pack([other, self.src], self.archive, p)
        self.assertEqual(report["references"], 1)
        self.restore("other/nested")
        self.assertMatches(other)
        self.assertFalse((self.dest / self.src.name).exists())

    def test_deterministic_with_fixed_plan(self):
        for i in range(8):
            (self.src / str(i)).write_bytes(bytes([i % 4]) * 32768)
        other = self.home / "b.aca"
        p = self.plan()
        pack([self.src], self.archive, p, workers=1)
        pack([self.src], other, p, workers=4)
        self.assertEqual(self.archive.read_bytes(), other.read_bytes())

    def test_no_overwriting(self):
        self.build()
        original = self.archive.read_bytes()
        with self.assertRaises(ACAError):
            self.build()
        self.assertEqual(self.archive.read_bytes(), original)
        self.dest.mkdir()
        with self.assertRaises(ACAError):
            self.restore()

    def test_overlapping_inputs_or_outputs(self):
        with self.assertRaises(ACAError):
            plan([self.home, self.src])
        with self.assertRaises(ACAError):
            pack([self.src], self.src / "inside", self.plan())

    def test_link_policy(self):
        link = self.src / "cycle"
        if os.name == "nt":
            import _winapi

            _winapi.CreateJunction(str(self.home), str(link))
            self.addCleanup(os.rmdir, link)
        else:
            link.symlink_to(self.home, target_is_directory=True)
        with self.assertRaisesRegex(ACAError, "Link"):
            self.plan()
        p = self.plan(skip_links=True)
        self.assertEqual(p["inventory"]["skipped_links"], 1)
        pack([self.src], self.archive, p)
        self.restore()
        self.assertFalse((self.dest / self.src.name / "cycle").exists())

    def test_limits_before_write(self):
        (self.src / "file").write_bytes(b"123")
        self.build()
        for kwargs in [dict(member="missing"), dict(max_bytes=2)]:
            with self.assertRaises(ACAError):
                self.restore(**kwargs)
            self.assertFalse(self.dest.exists())

    def test_corrupt_archive_never_creates_destination(self):
        (self.src / "file").write_bytes(b"123")
        self.build()
        b = self.archive.read_bytes()
        for bad in (b[:-2], b + b"x", b[:-32] + bytes(32), b.replace(b"123", b"abc")):
            self.archive.write_bytes(bad)
            with self.assertRaises(ACAError):
                self.restore()
            self.assertFalse(self.dest.exists())

    def test_malformed_archive_even_with_correct_footer(self):
        file = b"F" + U32.pack(1) + b"x" + U64.pack(1)
        for record in [
            file + b"R" + REF.pack(12),
            file + b"B" + META.pack(RAW, 1, 2, 0, bytes(32)) + b"ab",
            file + b"B" + META.pack(DELTA, 1, 1, 999, bytes(32)) + b"x",
            b"D" + U32.pack(4) + b"../x",
        ]:
            stream = MAGIC + record + b"E"
            self.archive.write_bytes(stream + hashlib.sha256(stream).digest())
            with self.assertRaises(ACAError):
                self.restore()
            self.assertFalse(self.dest.exists())

    def test_portable_paths(self):
        for name in [
            "",
            "//",
            "c:/test",
            "dir/../x",
            "bad\\x",
            "nul.txt",
            "COM1",
            "/etc",
            "x.",
            "a//b",
            "a:b",
            "a/.",
            "x\0y",
        ]:
            with self.assertRaises(ACAError, msg=name):
                parts(name)
