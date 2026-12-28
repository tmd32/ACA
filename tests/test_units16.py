"""AC19 ranked pairs with dense and sparse alphabets and arbitrary suffixes."""

import copy
import hashlib
import random
import unittest
from compression import zstd
from unittest.mock import patch

from aca import fit, phrases, routing, rules, solid, units16
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import BLOCK, ACAError
from aca.planner import check_plan
from tests.test_engine import Fixtures

K = rules.kernels


def ids(n=140_000, count=1234):
    rng = random.Random(522)
    codes = rng.sample(range(65536), count)
    entries = rng.choices(codes, weights=[(i + 1) ** -0.87 for i in range(count)], k=n)
    return b"".join(item.to_bytes(2, "little") for item in entries)


class CodeTests(unittest.TestCase):
    def check(self, raw, tokens=None, *, hashed=False):
        encoded = units16._transform(raw)
        self.assertIsNotNone(encoded)
        self.assertLess(len(encoded), len(raw))
        if tokens is not None:
            self.assertEqual(encoded, tokens)
        n = len(raw)
        self.assertEqual(units16.inverse(encoded, n), raw)
        if hasattr(K, "encode_units16"):
            self.assertEqual(K.encode_units16(raw), encoded)
            self.assertEqual(K.ununits16(encoded, n), raw)
        if hashed:
            digest = hashlib.sha256(raw).digest()
            frame = zstd.compress(encoded, level=2)
            for direct in (True, False):
                got = solid.expand(solid.UNITS16_ZSTD, frame, n, digest, direct=direct, wide=True)
                self.assertEqual(got, raw)
            with patch.object(rules, "kernels", None):
                self.assertEqual(solid.expand(solid.UNITS16_ZSTD, frame, n, digest, wide=True), raw)

    def test_known_vectors_and_byte_order(self):
        self.check(b"\xdd\x0f" * 6, b"\x01\0\xdd\x0f" + bytes(6))
        # Equal frequency. Unsigned little-endian order differs from byte order.
        self.check(
            b"\x00\x01\xff\x00" * 7 + b"!",
            b"\x02\0\xff\0\0\x01" + b"\1\0" * 7 + b"!",
        )
        for codec in ("utf-16-le", "utf-16-be"):
            raw = ("\ufeffé 가 각 령 🎲\r\n\0\udc17" * 4500).encode(codec, "surrogatepass")
            for tail in (b"", b"\xff"):
                self.check(raw + tail, hashed=True)

    def test_all_rank_transitions_and_maximum_alphabet(self):
        for count, k in (
            (1, 256),
            (256, 256),
            (257, 255),
            (511, 255),
            (512, 254),
            (32896, 128),
            (32897, 127),
            (65026, 2),
            (65027, 1),
            (65281, 1),
        ):
            self.assertEqual(units16.single_count(count), k)
        all_units = b"".join(i.to_bytes(2, "little") for i in range(65536))
        for count in (255, 256, 257, 511, 512, 65281):
            with self.subTest(count=count):
                raw = all_units[: count * 2] + bytes(max(200, count * 4 + 64)) + b"\xf1"
                self.check(raw, hashed=True)
        for raw in (all_units, all_units[: 65282 * 2] + bytes(300000), all_units[:200]):
            self.assertIsNone(units16._transform(raw))
            if hasattr(K, "encode_units16"):
                self.assertIsNone(K.encode_units16(raw))

    def test_short_and_long_native_paths(self):
        for count, n in ((257, 130_000), (1530, 135_000), (151, 140_000)):
            raw = ids(n, count)
            self.check(raw, hashed=True)
            self.check(raw + b"\0", hashed=True)
        self.assertFalse(units16.probe(bytes(100000)))
        self.assertFalse(units16.probe(b"\0\x01" * 300))
        self.assertIsNone(units16.transform(ids()[:65535]))
        self.assertFalse(units16.probe(random.Random(1).randbytes(65536), K))
        self.assertEqual(units16.transform(raw), units16.transform(raw, K))
        if hasattr(K, "encode_units16"):
            with self.assertRaises(ValueError):
                K.encode_units16(b"\0")

    def bad(self, tokens, n):
        with self.assertRaises(ACAError):
            units16.inverse(tokens, n)
        if hasattr(K, "ununits16"):
            with self.assertRaises(ValueError):
                K.ununits16(tokens, n)
        if hasattr(K, "units16_frame"):
            with self.assertRaises(ValueError):
                K.units16_frame(1, zstd.compress(tokens, level=1), n)

    def test_bad_lengths_codes_and_tails(self):
        self.bad(b"", 20)
        self.bad(b"\0\0" + bytes(400), 800)
        self.bad(b"\xff\xff" + bytes(401), 801)
        self.bad(b"\1\0xx" + bytes(300), 602)
        self.bad(b"\1\0xx" + bytes(300), 598)
        self.bad(b"\1\0xx" + bytes(300), units16.MAX_GROUP + 1)
        self.bad(b"\1\0xx" + b"\1" * 300, 600)
        # Count 257 has k=255 and only the long ranks 255 and 256.
        header = b"\x01\x01" + b"ab" * 257
        body = bytes(160_000)
        for invalid in (
            b"\xff",
            b"\xff\xff",
            b"\xff\x02",
            b"\xff\x11\0",
        ):
            self.bad(header + body + invalid, 320002)
            self.bad(header + body + invalid + b"\x00", 320003)
        self.bad(header + b"\xff\x02" + body, 320002)
        self.bad(header + b"\xff\x00" + body, 320000)

    def test_group_bounds_hash_and_telemetry(self):
        data = ids(65000)
        digest = hashlib.sha256(data).digest()
        frame = zstd.compress(units16.transform(data, K))
        for direct in (False, True):
            for corrupt, expected in (
                (frame, bytes(32)),
                (frame[:-1], digest),
                (frame + b"x", digest),
            ):
                with self.assertRaises(ACAError):
                    solid.expand(
                        solid.UNITS16_ZSTD, corrupt, len(data), expected, wide=True, direct=direct
                    )
        seen = []
        got = solid.expand(solid.UNITS16_ZSTD, frame, len(data), digest, wide=True, telemetry=seen)
        self.assertEqual(got, data)
        self.assertIn(seen[0], ("stream_units16_zstd", "native_units16_zstd"))
        if hasattr(K, "units16_frame"):
            with self.assertRaises(ValueError):
                K.units16_frame(2, frame, len(data))
            active, charge = solid._dispatch(
                len(data), len(frame), solid.UNITS16_ANS, True, 0, "native"
            )
            self.assertTrue(active)
            self.assertGreaterEqual(charge, len(data) + len(frame) + 4 * BLOCK)

    @unittest.skipUnless(hasattr(K, "encode_phrases"), "Optional phrase encoder")
    def test_ans_frame_with_portable_read(self):
        raw = ids(240000) + b"\xda"
        tokens = units16.transform(raw, K)
        packed = phrases.encode_tokens(tokens, "smallest", K.encode_phrases)
        self.assertIsNotNone(packed)
        for kernel in (K, None):
            with patch.object(rules, "kernels", kernel):
                self.assertEqual(
                    solid.expand(
                        solid.UNITS16_ANS,
                        packed[0],
                        len(raw),
                        hashlib.sha256(raw).digest(),
                        wide=True,
                    ),
                    raw,
                )
                with self.assertRaises(ACAError):
                    solid.expand(
                        solid.UNITS16_ANS,
                        packed[0][:-1],
                        len(raw),
                        hashlib.sha256(raw).digest(),
                        wide=True,
                    )


class ArchiveUnits(Fixtures):
    def setUp(self):
        super().setUp()
        self.raw = ids() + b"\xfd"
        (self.src / "column.bin").write_bytes(self.raw)

    def test_plan_schema_and_archive(self):
        self.assertEqual(
            parser().parse_args(["plan", "root", "--structure-feature", "units16"]).features,
            ["units16"],
        )
        p = self.plan(features=["units16"], sample_mib=1, goal="smallest")
        self.assertTrue(p["optimize"])
        self.assertTrue(next(iter(p["routes"].values()))["units16"])
        for key, value in (("units16", 1), ("units16", False), ("kind", "sqlite"), ("utf8", True)):
            bad = copy.deepcopy(p)
            next(iter(bad["routes"].values()))[key] = value
            if key == "utf8":
                bad["features"].append("utf8")
            with self.assertRaises(ACAError):
                check_plan(bad)
        for bad in (dict(p, features=["records"]), dict(p, optimize=False)):
            with self.assertRaises(ACAError):
                check_plan(bad)
        result = pack([self.src], self.archive, p, workers=2, pack_memory_mib=1)
        self.assertEqual(result["solid_methods"], {"units16_zstd": 1})
        self.assertEqual(result["chosen_codecs"], {"units16-zstd": 1})
        self.assertGreater(result["optimization_trials"]["units16"]["saved_vs_previous_bytes"], 0)
        archive = self.archive.read_bytes()
        self.assertEqual(archive[:8], solid.MAGIC19)
        self.assertTrue(read_archive(self.archive, memory_mib=1, decoder="stream")["verified"])
        with patch.object(rules, "kernels", None):
            self.assertTrue(self.restore(member=self.src.name + "/column.bin")["verified"])
        self.assertMatches(self.src)
        changed = solid.MAGIC18 + archive[8:-32]
        self.archive.write_bytes(changed + hashlib.sha256(changed).digest())
        for decoder in ("stream", "auto"):
            with self.assertRaises(ACAError):
                read_archive(self.archive, decoder=decoder)

    def test_default_portable_and_fast_guard(self):
        with patch.object(rules, "kernels", None):
            p = self.plan(optimize=True, sample_mib=1)
            self.assertIn("units16", p["features"])
            stats = pack([self.src], self.archive, p)
            self.assertEqual(stats["solid_methods"], {"alphabets_zstd": 1})
            self.assertTrue(read_archive(self.archive)["verified"])
            legacy = self.plan(features=["units16"], sample_mib=1, goal="smallest")
            old = self.home / "explicit-units"
            stats = pack([self.src], old, legacy)
            self.assertEqual(stats["solid_methods"], {"units16_zstd": 1})
            self.assertTrue(read_archive(old)["verified"])
        self.assertTrue(read_archive(self.archive)["verified"])
        p = self.plan(optimize=True, goal="fast", sample_mib=1)
        with patch.object(routing, "_fast_utf8", return_value=False) as gate:
            result = pack([self.src], self.home / "fast", p)
        gate.assert_called()
        self.assertNotIn("units16_zstd", result["solid_methods"])
        self.assertNotIn("units16_ans", result["solid_methods"])
        self.assertNotIn("alphabets_zstd", result["solid_methods"])
        self.assertNotIn("alphabets_ans", result["solid_methods"])

    def test_fit_chooses_minimum_compatible_header(self):
        old = self.home / "legacy"
        for path, features in ((self.archive, ["units16"]), (old, ["records"])):
            pack([self.src], path, self.plan(optimize=True, features=features, sample_mib=1))
        self.assertEqual(old.read_bytes()[:8], solid.MAGIC11)
        self.assertLess(self.archive.stat().st_size, old.stat().st_size)
        for i, pair in enumerate(((self.archive, old), (old, self.archive))):
            target = self.home / f"result-{i}"
            r = fit.fit(
                [(*pair, target)], self.archive.stat().st_size, group_workers=2, memory_mib=1
            )
            self.assertTrue(r["verified"])
            self.assertEqual(target.read_bytes(), self.archive.read_bytes())
        upgraded = self.home / "other"
        body = solid.MAGIC19 + old.read_bytes()[8:-32]
        upgraded.write_bytes(body + hashlib.sha256(body).digest())
        fit.fit([(upgraded, old, self.home / "fallback")], old.stat().st_size)
        self.assertEqual((self.home / "fallback").read_bytes(), old.read_bytes())

    def test_duplicate_extents_and_file_frames(self):
        (self.src / "second.bin").write_bytes(self.raw)
        p = self.plan(features=["units16"], file_frames=True, cdc=True, sample_mib=1)
        result = pack([self.src], self.archive, p)
        self.assertEqual(result["exact_shared_bytes"], len(self.raw))
        self.assertTrue(self.restore(group_workers=2, memory_mib=1)["verified"])
        self.assertMatches(self.src)
