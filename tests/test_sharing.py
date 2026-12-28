import hashlib
import io
import json
import random
import unittest
from compression import zstd
from unittest.mock import patch

from aca.archive import MAGIC4, MAGIC5, META, Reader, fetch, pack, read_archive
from aca.codecs import DELTA, RAW, STRUCTURE_RULE, decode, encode_block, make_parent
from aca.core import BLOCK, ACAError, Monitor
from aca.planner import check_plan
from aca.sharing import CROSS, SHARED, Index, _fill, _strip, signature
from aca.structures import JSON, U32, variants

from .test_engine import Fixtures

POLICY = {"level": 6, "ops": [{"op": "json", "values": "scalars", "min_count": 2}]}


def table(seed):
    rng = random.Random(seed)
    return b"".join(
        b'{"id":%d,"temp":%d,"word":"node-%d","reading":%d}\n'
        % (i, rng.randrange(1000000), i % 240, rng.randrange(10000))
        for i in range(1900)
    )


def column_blob(pieces):
    return b"".join(U32.pack(len(p)) for p in pieces) + b"".join(pieces)


def record(data):
    code, body = next(variants(data, POLICY["ops"][0]))
    return bytes([len(code)]) + code + zstd.compress(body, level=6)


class StreamTests(unittest.TestCase):
    def test_reordered_streams(self):
        a, b, c = b"A" * 151, b"B" * 161, b"C" * 66
        code = bytes([JSON, 2])
        parent = code, column_blob([a, b, c])
        full = column_blob([a, c, b"changed"])
        refs, body, n = _strip(code, full, parent)
        self.assertEqual(refs, bytes([0, 0, 1, 2]))
        self.assertEqual(n, len(a) + len(c))
        self.assertEqual(_fill(code, body, parent, refs, len(full)), full)
        for links in [
            bytes([0, 0, 1, 0]),
            bytes([1, 0, 1, 2]),
            bytes([3, 1]),
            bytes([0, 3]),
            bytes([1, 0]),
        ]:
            with self.assertRaises(ACAError):
                _fill(code, body, parent, links, len(full))
        with self.assertRaises(ACAError):
            _fill(code, body, parent, refs, len(full) - 1)

    def test_structure_restore_validates_map_and_tail(self):
        a, b = table(10), table(12)
        literal = record(a)
        parent = make_parent(a, STRUCTURE_RULE, literal)
        code, result = next(variants(b, POLICY["ops"][0]))
        links, body, n = _strip(code, result, parent.structure)
        self.assertGreater(n, 0)
        frame = zstd.compress(
            body, level=6, zstd_dict=zstd.ZstdDict(parent.structure[1], is_raw=True).as_prefix
        )
        prefix = bytes([len(code)]) + code + bytes([len(links) // 2])
        payload = prefix + links + frame
        for native in [True, False]:
            from aca import rules

            with patch.object(rules, "kernels", rules.kernels if native else None):
                self.assertEqual(decode(SHARED, payload, len(b), parent.structure), b)
        for bad in (
            payload + b"!",
            prefix + bytes([254]) + links[1:] + frame,
            prefix,
            b"\x02\x05\x01\xff",
        ):
            with self.assertRaises(ACAError):
                decode(SHARED, bad, len(b), parent.structure)
        with self.assertRaises(ACAError):
            decode(SHARED, payload, len(b), None)

    def test_prefix_and_aligned_xor(self):
        data = random.Random(3).randbytes(32768)
        parent = make_parent(data, RAW, data)
        for b, expected in [
            (b"1234" + data[:-1], CROSS),
            (bytes(v ^ 1 if i % 16 == 0 else v for i, v in enumerate(data)), DELTA),
        ]:
            codec, payload, saved, _ = encode_block(b, "zstd-6", None, None, parent)
            self.assertEqual(codec, expected)
            self.assertGreater(saved, len(b) // 2)
            self.assertEqual(decode(codec, payload, len(b), data), b)
            with self.assertRaises(ACAError):
                decode(codec, payload, len(b) + 1, data)

    def test_bounded_group_index(self):
        index = Index()
        s = signature(table(1))
        for i in range(150):
            index.add(i, "text", (i, "folder"), s)
        self.assertEqual(len(index.rows), 128)
        self.assertIsNone(index.find("numeric", (151, "folder"), s))
        self.assertEqual(index.find("text", (149, "folder"), s), 148)
        self.assertFalse(index.local("text", (150, "other")))
        self.assertTrue(index.local("text", (152, "folder")))


class CrossFiles(Fixtures):
    def setup_pair(self):
        a = random.Random(123).randbytes(82000)
        b = b"insert" + a
        for name, data in [("base", a), ("copy", b), ("other", b)]:
            (self.src / (name + ".bin")).write_bytes(data)
        p = self.plan(cross_file=True, overrides={"numeric": "zstd-6"})
        return a, b, p

    def test_mixed_lengths_exact_alias_and_selected_restore(self):
        a, b, p = self.setup_pair()
        self.assertNotIn("base.bin", json.dumps(p))
        self.assertTrue(p["groups"]["numeric"]["cross_file"]["round_trip"])
        before = pack([self.src], self.home / "old", dict(p, cross_file=False))
        r = pack([self.src], self.archive, p)
        self.assertEqual(self.archive.read_bytes()[:8], MAGIC5)
        self.assertEqual(r["cross_blocks"], 1)
        self.assertEqual(r["references"], 1)
        self.assertEqual(r["cross_saved_bytes"], before["archive_bytes"] - r["archive_bytes"])
        self.assertEqual(r["exact_shared_bytes"], len(b))
        self.assertEqual(read_archive(self.archive, mode="list")["files"], 3)
        self.assertTrue(read_archive(self.archive)["verified"])
        with self.archive.open("rb") as f:
            # Force the uncached alias path, including a parent with a different size.
            root = self.home / "manual"
            root.mkdir()
            Reader(f, Monitor(), 0).process(destination=root, member="자료/other.bin")
            self.assertEqual((root / "자료/other.bin").read_bytes(), b)
        self.restore(member="자료/copy.bin", max_bytes=len(b))
        self.assertEqual((self.dest / "자료/copy.bin").read_bytes(), b)
        self.assertFalse((self.dest / "자료/base.bin").exists())
        self.assertFalse((self.dest / "자료/other.bin").exists())

    def test_structured_archive_round_trip(self):
        for i in range(4):
            (self.src / f"row{i}.json").write_bytes(table(20 + i))
        p = self.plan(cross_file=True, rules={"text": [POLICY]}, overrides={"text": "rule-1"})
        r = pack([self.src], self.archive, p)
        self.assertGreater(r["cross_structures"], 0)
        self.assertGreater(r["cross_streams"], 0)
        self.assertGreater(r["cross_stream_bytes"], 0)
        self.assertTrue(read_archive(self.archive)["verified"])
        with patch("aca.rules.kernels", None):
            self.restore()
        self.assertMatches(self.src)

    def test_same_file_is_not_a_parent_and_invalid_option_fails(self):
        source = random.Random(33).randbytes(BLOCK)
        (self.src / "one.bin").write_bytes(source + b"move" + source[:1000])
        p = self.plan(cross_file=True, sample_mib=2, overrides={"numeric": "zstd-1"})
        self.assertEqual(p["groups"]["numeric"]["cross_file"]["cross_trials"], 0)
        self.assertEqual(pack([self.src], self.archive, p)["cross_trials"], 0)
        for v in (1, None, "yes"):
            with self.assertRaises(ACAError):
                check_plan(dict(p, cross_file=v))
            with self.assertRaises(ACAError):
                self.plan(cross_file=v)

    def test_folder_transition_and_workers(self):
        a = random.Random(123).randbytes(16000)
        for group in ("a", "b"):
            d = self.src / group
            d.mkdir()
            for i in range(5):
                data = bytes([i]) + a if group == "a" else random.Random(10 + i).randbytes(13000)
                (d / f"{i}.bin").write_bytes(data)
        p = self.plan(cross_file=True, overrides={"numeric": "zstd-6"})
        first = pack([self.src], self.archive, p, workers=1)
        self.assertGreaterEqual(first["cross_blocks"], 4)
        other = self.home / "other.aca"
        pack([self.src], other, p, workers=4)
        self.assertEqual(self.archive.read_bytes(), other.read_bytes())
        self.restore()
        self.assertMatches(self.src)

    def test_parent_chain_or_legacy_header_rejected_before_output(self):
        a, b, p = self.setup_pair()
        (self.src / "other.bin").write_bytes(b"prefix" + a)
        p = self.plan(cross_file=True, overrides={"numeric": "zstd-6"})
        r = pack([self.src], self.archive, p)
        self.assertEqual(r["cross_blocks"], 2)
        raw = self.archive.read_bytes()
        first = raw.index(hashlib.sha256(b).digest()) - META.size + 32 - 1
        second = raw.index(hashlib.sha256(b"prefix" + a).digest()) - META.size + 32 - 1
        self.assertEqual(fetch(io.BytesIO(raw), first, len(b)), b)
        for bad in [
            MAGIC4 + raw[8:],
            raw[: second + 10] + first.to_bytes(8, "little") + raw[second + 18 :],
        ]:
            self.archive.write_bytes(bad[:-32] + hashlib.sha256(bad[:-32]).digest())
            with self.assertRaises(ACAError):
                self.restore()
            self.assertFalse(self.dest.exists())
