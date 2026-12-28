"""AC20 sorted band inverses and complete-frame choice."""

import copy
import hashlib
import random
import struct
import unittest
from compression import zstd
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from aca import alphabets as alpha
from aca import fit, phrases, ranked, routing, rules, solid, units16, utf8
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import BLOCK, ACAError
from aca.planner import check_plan
from tests.test_engine import Fixtures
from tests.test_units16 import ids
from tests.test_utf8 import multilingual

K = rules.kernels


def handmade(data=b"\xc1\x01\x00", count=2, flag=4, body=b"\x01\x00" * 256):
    return struct.pack("<BHI", flag, count, len(data)) + data + zstd.compress(body)


class AlphabetWire(unittest.TestCase):
    def check(self, frame, raw, ans=False):
        kind = solid.ALPHABET_ANS if ans else solid.ALPHABET_ZSTD
        digest = hashlib.sha256(raw).digest()
        for direct in (True, False):
            telemetry = []
            result = solid.expand(
                kind, frame, len(raw), digest, wide=True, direct=direct, telemetry=telemetry
            )
            self.assertEqual(result, raw)
            native = direct and hasattr(K, "alphabet_frame")
            self.assertEqual(
                telemetry, [("native_" if native else "stream_") + solid.METHODS[kind]]
            )
        with patch.object(rules, "kernels", None):
            result = solid.expand(kind, frame, len(raw), digest, wide=True)
            self.assertEqual(result, raw)
        return frame

    def reject(self, frame, size=1024, ans=False):
        for kernels in (None, K):
            with self.assertRaises((ACAError, ValueError)):
                alpha.inverse(frame, size, ans, kernels)
        if hasattr(K, "alphabet_frame"):
            with self.assertRaises(ValueError):
                K.alphabet_frame(3 if ans else 1, frame, size)

    def test_independent_wire_vectors(self):
        # Deltas from -1, resetting at each band. One extra byte for an odd unit group.
        self.check(handmade(), "ÂÁ".encode() * 256)
        self.check(handmade(b"A\0", flag=5), b"B\0A\0" * 256)
        self.check(handmade(b"A\0", flag=6, body=b"\x01\0" * 256 + b"!"), b"\0B\0A" * 256 + b"!")
        self.check(handmade(zstd.compress(b"\xc1\x01\0"), flag=0), "ÂÁ".encode() * 256)
        self.check(handmade(b"\x80\x80\x04", 1, 4, bytes(256)), chr(65536).encode() * 256)
        # U+10FFFF and the unit 65535 are both legal.
        self.check(handmade(b"\xff\xff\x43", 1, 4, bytes(256)), chr(0x10FFFF).encode() * 256)
        self.check(handmade(b"\xff\xff\x03", 1, 5, bytes(256)), b"\xff" * 512)

    def test_reject_invalid_header_gaps_and_extent(self):
        data = handmade()
        for flag in (3, 7, 8, 12, 255):
            self.reject(handmade(flag=flag))
        for end in range(10):
            self.reject(data[:end])
        for frame in (
            data + b"x",
            data[:-1],
            data + data,
            data[:3] + b"\xff" * 4 + data[7:],
            handmade(count=0),
            handmade(count=65535, flag=5),
            handmade(data=b""),
            handmade(data=b"\xc1\x00\x00"),
            handmade(data=b"\x80\x80\x80\x00"),
            handmade(data=b"A\x80"),
            handmade(data=b"AB\x00"),
            handmade(data=b"\x80\xb0\x03\x00"),  # U+D800
            handmade(data=b"\x80\x80\x44\x00"),  # U+110000
            handmade(data=b"\xff\xff\x03\x00", flag=5),
            handmade(data=b"\xff\xff\x7f\x00", flag=6),
            handmade(body=b"\x02" * 512),
            handmade(body=b"A"),
            handmade(body=bytes(511)),
            handmade(body=bytes(513)),
            handmade(flag=0),
            handmade(zstd.compress(b"A"), flag=0),
            handmade(
                zstd.compress(
                    b"\xc1\x01\0", options={zstd.CompressionParameter.content_size_flag: 0}
                ),
                flag=0,
            ),
            handmade(zstd.compress(bytes(7)), flag=0),
            handmade(zstd.compress(b"A\0") + b"x", flag=0),
            handmade(zstd.compress(b"A\0") * 2, flag=0),
        ):
            with self.subTest(header=frame[:12], n=len(frame)):
                self.reject(frame)
        self.reject(data, ans=True)
        self.reject(data, alpha.MAX_GROUP + 1)
        self.reject(data, len(data) - 1)
        with self.assertRaises(ACAError):
            solid.expand(solid.ALPHABET_ZSTD, data, 1024, bytes(32), wide=True)
        with self.assertRaises(ACAError):
            solid.expand(
                solid.ALPHABET_ZSTD, data, 1024, hashlib.sha256("ÂÁ".encode() * 256).digest()
            )

    def test_narrow_symbol_cannot_follow_a_wide_rank(self):
        for count in (241, 4081):
            gaps = b"\x80\x10" + bytes(239)
            if count > 241:
                for i in range(240, 4080, 512):
                    gaps += b"\x80\x10" + bytes(min(512, 4080 - i) - 1)
            gaps += b"\0"
            self.reject(handmade(gaps, count, 4, bytes(8192)), 24576)

    def test_band_boundaries_and_exact_suffix(self):
        for count in (1, 2, 128, 240, 241, 255, 256, 257, 751, 752, 753, 4079, 4080, 4081, 5681):
            chars = "".join(chr(0x4E00 + i) for i in range(count))
            raw = (chars + chars[-1] * 14000 + chars[::-1]).encode()
            tokens = utf8._transform(raw)
            self.assertIsNotNone(tokens)
            table, stream, _ = alpha.project(tokens, "utf8", len(raw))
            self.assertEqual((table, stream), alpha.project(tokens, "utf8", len(raw), K)[:2])
            self.check(table + zstd.compress(stream), raw)
        for count in (1, 128, 255, 256, 257, 740, 1024, 4242):
            raw = b"".join(i.to_bytes(2, "big") for i in range(count))
            raw = raw * 2 + bytes(25000) + b"\xff"
            tokens = units16._transform(raw)
            k = units16.single_count(count)
            with self.subTest(count=count):
                table, stream, actual = alpha.project(tokens, "units16", len(raw))
                self.assertEqual((table, stream, k), alpha.project(tokens, "units16", len(raw), K))
                self.assertEqual(actual, k)
                self.assertEqual(stream[-1], 255)
                self.check(table + zstd.compress(stream), raw)

    def test_portable_kernel_parity(self):
        rng = random.Random(482)
        for i in range(12):
            size = 4500 + rng.randrange(4000)
            feature = "utf8" if i % 3 == 2 else "units16"
            if feature == "utf8":
                raw = multilingual(size) + b"\xf0\x9f\x9a\x84"
                tokens = utf8._transform(raw)
            else:
                raw = ids(size, 50 + i * 55) + (b"\x81" if i % 2 else b"")
                tokens = units16._transform(raw)
            left = alpha.project(tokens, feature, len(raw))
            right = alpha.project(tokens, feature, len(raw), K)
            self.assertEqual(left, right)
            self.check(left[0] + zstd.compress(left[1]), raw)

    @unittest.skipUnless(hasattr(K, "remap_ranks"), "AC20 native rank permutation")
    def test_checked_remap_widths(self):
        # A byte may not be remapped to two bytes or vice versa.
        one = b"\0\0"
        swap = struct.pack("<241H", 240, *range(1, 240), 0)
        for args in (
            (b"", 0, 0, 0, one),
            (b"\0", 1, 0, 0, one),
            (b"\0", -1, 0, 0, one),
            (b"\0", 0, 1, 0, one),
            (b"\0", 0, 0, 4, one),
            (b"\0", 0, 0, 0, b""),
            (b"\0", 0, 0, 0, b"0"),
            (b"\1", 0, 0, 0, one),
            (b"\0", 0, 0, 0, swap),
            (b"\xf0\x00", 0, 0, 0, swap),
            (b"\xff", 0, 0, 0, one),
            (b"\xff\0", 0, 0, 0, one),
            (b"\xf0", 0, 0, 0, swap),
            (b"\xff\xff\xff", 0, 0, 0, swap),
        ):
            with self.subTest(prefix=args[0]):
                with self.assertRaises(ValueError):
                    K.remap_ranks(*args)

    @unittest.skipUnless(hasattr(K, "encode_ranked"), "AC20 ranked model encoder")
    def test_trained_contexts_need_no_encoder_to_read(self):
        raw = multilingual(76000)
        table, stream, k = alpha.project(utf8._transform(raw), "utf8", len(raw), K)
        frame, info = phrases.encode_ranks(stream, k, K.encode_ranked)
        self.assertLessEqual(info["contexts"], 48)
        self.check(table + frame, raw, True)
        self.reject(table + frame[:-1], len(raw), True)
        self.reject(table + frame + b"x", len(raw), True)
        self.reject(table + frame, len(raw), False)
        self.assertIsNone(phrases.encode_ranks(bytes(40000), 240, K.encode_ranked))

    @unittest.skipUnless(hasattr(K, "encode_ranked"), "AC20 ranked model encoder")
    def test_per_group_training_and_bounds(self):
        sample = bytes(range(255)) * 155
        for args in (
            (8, 64, 240, 0),
            (10, 15, 240, 0),
            (9, 257, 240, 1),
            (9, 16, 0, 1),
            (9, 64, 257, 0),
            (11, 256, 1, -1),
            (11, 256, 1, 2),
        ):
            with self.assertRaises(ValueError):
                K.encode_ranked(sample, *args)

        def one(args):
            bits, active, cut, pooled = args
            table, body = K.encode_ranked(sample, *args)
            self.assertLess(max(table[:65536]), active)
            self.assertEqual(K.unphrases(table, body, len(sample), bits), sample)
            return hashlib.sha256(table + body).digest()

        cases = [(9, 16, 1, 1), (9, 48, 256, 0), (10, 96, 240, 1), (11, 256, 16, 0)]
        with ThreadPoolExecutor(2) as exe:
            result = list(exe.map(one, cases + cases))
        self.assertEqual(result[:4], result[4:])


class SortedPlans(Fixtures):
    def setUp(self):
        super().setUp()
        self.raw = multilingual(9800)
        (self.src / "words.txt").write_bytes(self.raw)

    def test_new_default_and_explicit_legacy_short_limit(self):
        self.assertIsNone(utf8.transform(self.raw, K))
        self.assertEqual(utf8.transform(self.raw, K, allow_short=True), utf8._transform(self.raw))
        self.assertIsNone(utf8.transform(self.raw[:8190], K, allow_short=True))
        self.assertFalse(list(ranked.trials(self.raw, "utf8", "balanced", K)))
        self.assertEqual(
            parser().parse_args(["plan", "src", "--structure-feature", "alphabets"]).features,
            ["alphabets"],
        )
        p = self.plan(features=["alphabets"], goal="smallest")
        self.assertTrue(p["optimize"])
        self.assertEqual(set(p["features"]), {"alphabets", "utf8", "units16"})
        route = next(iter(p["routes"].values()))
        self.assertTrue(route["alphabets"] and route["utf8"])
        for key, value in (("alphabets", 1), ("alphabets", False), ("utf8", None)):
            bad = copy.deepcopy(p)
            part = next(iter(bad["routes"].values()))
            if value is None:
                del part[key]
            else:
                part[key] = value
            with self.assertRaises(ACAError):
                check_plan(bad)
        for bad in (
            dict(p, features=["alphabets"]),
            dict(p, features=["utf8"]),
            dict(p, optimize=False),
        ):
            with self.assertRaises(ACAError):
                check_plan(bad)
        stats = pack([self.src], self.archive, p, workers=2, pack_memory_mib=1)
        self.assertEqual(stats["solid_methods"], {"alphabets_zstd": 1})
        self.assertGreater(stats["optimization_trials"]["alphabets"]["alphabet_bytes"], 7)
        self.assertTrue(read_archive(self.archive, decoder="stream", memory_mib=1)["verified"])
        with patch.object(rules, "kernels", None):
            self.assertTrue(self.restore(member=self.src.name + "/words.txt")["verified"])
        self.assertMatches(self.src)
        archive = self.archive.read_bytes()
        self.assertEqual(archive[:8], solid.MAGIC20)
        changed = solid.MAGIC19 + archive[8:-32]
        self.archive.write_bytes(changed + hashlib.sha256(changed).digest())
        with self.assertRaises(ACAError):
            read_archive(self.archive)

    def test_fit_prefers_smaller_whole_archive(self):
        old = self.home / "legacy"
        for name, features in ((old, ["utf8"]), (self.archive, ["alphabets"])):
            plan = self.plan(features=features, sample_mib=1, goal="smallest")
            pack([self.src], name, plan)
        self.assertLess(self.archive.stat().st_size, old.stat().st_size)
        for i, pair in enumerate(((self.archive, old), (old, self.archive))):
            target = self.home / f"fitted{i}"
            result = fit.fit([(*pair, target)], self.archive.stat().st_size, memory_mib=1)
            self.assertTrue(result["verified"])
            self.assertEqual(target.read_bytes(), self.archive.read_bytes())

    def test_dispatch_and_fast_retry(self):
        direct, charge = solid._dispatch(20000, 3100, solid.ALPHABET_ZSTD, True, 0, "auto")
        self.assertEqual(direct, hasattr(K, "alphabet_frame"))
        self.assertGreater(charge, 4 * BLOCK)
        self.assertFalse(solid._dispatch(20000, 3100, solid.ALPHABET_ANS, True, 0, "stream")[0])
        raw = multilingual(56000)
        items = list(
            ranked.trials(raw, "utf8", "fast", K, allow_alphabets=True, allow_phrases=False)
        )
        self.assertEqual(items[0][0], solid.ALPHABET_ZSTD)
        self.assertEqual(items[1][0], solid.UTF8_ZSTD)
        self.assertLessEqual(len(items), 4)
        self.assertLess(len(items[0][1]), len(items[1][1]))
        for method, frame, _ in items:
            self.assertEqual(
                solid.expand(method, frame, len(raw), hashlib.sha256(raw).digest(), wide=True),
                raw,
            )
        route = dict(goal="fast", utf8=True, alphabets=True)
        with (
            patch.object(routing, "_ordinary", return_value=(0, raw, 0)),
            patch.object(routing, "_fast_utf8", side_effect=[False, True]) as gate,
        ):
            decision = {}
            result = routing.compress(raw, None, False, None, route, decision)
            self.assertEqual(gate.call_count, 2)
            self.assertEqual(result[:2], items[1][:2])
            self.assertEqual(decision["refinement"]["feature"], "utf8")

    def test_probe_prices_compressed_table_and_exact_rank_body(self):
        raw = ids(18000, count=230)
        tokens = units16._transform(raw)
        projected = alpha.project(tokens, "units16", len(raw))
        self.assertIsNotNone(projected)
        # Simulate an explicit table losing the sample probe by a narrow margin.
        for rank_bytes, accepted in ((130, True), (800, False)):
            with (
                patch.object(alpha, "project", return_value=(bytes(20), b"data", 243)) as project,
                patch.object(
                    units16.zstd,
                    "compress",
                    side_effect=(bytes(810), bytes(797), bytes(rank_bytes)),
                ),
            ):
                self.assertEqual(units16.probe(raw, K, allow_alphabets=True), accepted)
                project.assert_called_once()
        # The short path cannot activate when the caller pins the old feature.
        self.assertIsNone(units16.transform(raw, K))
