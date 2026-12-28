"""AC18 exact multilingual text with and without the optional native modules."""

import copy
import hashlib
import random
import unittest
from compression import zstd
from unittest.mock import patch

from aca import fit, phrases, routing, rules, solid, utf8
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import BLOCK, ACAError
from aca.planner import check_plan
from tests.test_engine import Fixtures

K = rules.kernels
NATIVE = hasattr(K, "unutf8")


def multilingual(n=56_000):
    rng = random.Random(381)
    alphabet = "".join(chr(i) for i in range(0xAC00, 0xAC00 + 410))
    text = "".join(rng.choices(alphabet, weights=[1 / (i + 1) ** 0.61 for i in range(410)], k=n))
    return text.encode("utf-8")


class ScalarTests(unittest.TestCase):
    def test_utf8_probe(self):
        self.assertFalse(utf8.probe(b"abc" * 4900))
        self.assertFalse(utf8.probe(bytes(range(256)) * 50))
        self.assertFalse(utf8.probe(bytes(65536)))
        self.assertFalse(utf8.probe("작음".encode()))
        sample = "바이트".encode() * 10_000
        self.assertTrue(utf8.probe(sample[1:]))
        self.assertIsNone(utf8.transform(sample[:65535]))
        self.assertIsNone(utf8.transform(sample + b"\x80", K))
        self.assertIsNone(utf8.transform(sample + b"\x80"))
        self.assertIsNone(utf8._transform(b"a" * 100_000))

    def test_exact_round_trip_and_boundaries(self):
        chars = [
            "a",
            "\x00",
            "é",
            "e\u0301",
            "\ufeff",
            "한글",
            "한",
            "国",
            "😃\u200d🌏",
            "\U0010ffff",
            "\r\n",
        ]
        samples = [
            (" ".join(chars) * 7500).encode(),
            multilingual(100_000),
            b"".join(chr(0x10000 + i).encode() for i in range(6000)) + ("낱말" * 58_000).encode(),
        ]
        for raw in samples:
            with self.subTest(size=len(raw)):
                tokens = utf8._transform(raw)
                self.assertIsNotNone(tokens)
                self.assertEqual(utf8.inverse(tokens, len(raw)), raw)
                if NATIVE:
                    self.assertEqual(K.encode_utf8(raw), tokens)
                    self.assertEqual(K.unutf8(tokens, len(raw)), raw)
                frame = zstd.compress(tokens, level=3)
                for direct in (True, False):
                    data = solid.expand(
                        solid.UTF8_ZSTD,
                        frame,
                        len(raw),
                        hashlib.sha256(raw).digest(),
                        wide=True,
                        direct=direct,
                    )
                    self.assertEqual(data, raw)
                if hasattr(K, "encode_phrases"):
                    coded = phrases.encode_tokens(tokens, "smallest", K.encode_phrases)
                    if coded:
                        full = solid.expand(
                            solid.UTF8_ANS,
                            coded[0],
                            len(raw),
                            hashlib.sha256(raw).digest(),
                            wide=True,
                        )
                        self.assertEqual(full, raw)

    def test_slot_thresholds_and_reserved_short_symbols(self):
        for i, expected in (
            (0, b"\0"),
            (239, b"\xef"),
            (240, b"\xf0\0"),
            (495, b"\xf0\xff"),
            (4079, b"\xfe\xff"),
            (4080, b"\xff\0\0"),
            (4081, b"\xff\1\0"),
        ):
            self.assertEqual(utf8.code(i), expected)
        rare = "".join(chr(x) for x in range(2048))
        multi = "".join(chr(0x4000 + x) for x in range(4200))
        raw = (multi * 20 + rare + "이전" * 50_000).encode()
        tokens = utf8._transform(raw)
        self.assertIsNotNone(tokens)
        self.assertEqual(utf8.inverse(tokens, len(raw)), raw)
        if NATIVE:
            self.assertEqual(K.encode_utf8(raw), tokens)
            self.assertEqual(K.unutf8(tokens, len(raw)), raw)

    def test_excess_characters(self):
        chars = "".join(chr(0x10000 + i) for i in range(65536))
        self.assertIsNone(utf8._codes(chars))
        if NATIVE:
            self.assertIsNone(K.encode_utf8(chars.encode()))
            with self.assertRaises(ValueError):
                K.encode_utf8(b"abc")

    def bad(self, tokens, size=4096):
        with self.assertRaises(ACAError):
            utf8.inverse(tokens, size)
        if NATIVE:
            with self.assertRaises(ValueError):
                K.unutf8(tokens, size)
        if hasattr(K, "utf8_frame"):
            with self.assertRaises(ValueError):
                K.utf8_frame(1, zstd.compress(tokens), size)

    def test_bad_scalars_and_references(self):
        for char in (
            b"\xf0",
            b"\xe2\x80",
            b"\xa0",
            b"\xc1\xbf",
            b"\xe0\x80\x81",
            b"\xed\xa0\x80",
            b"\xf0\x80\x81\x80",
            b"\xf4\x90\x80\x80",
            b"\xc2 ",
        ):
            with self.subTest(char=char):
                alphabet = char + "끝".encode()
                # All output references are valid and fill the exact size if
                # an invalid, unused entry were mistakenly skipped.
                self.bad(utf8.HEAD.pack(2, len(alphabet)) + alphabet + b"\x01" * 100, 300)
                if NATIVE:
                    self.assertIsNone(K.encode_utf8("움직임".encode() * 8000 + char))
        for body in (b"\xff", b"\xff\0", b"\xf0", b"\x01", b"\xff\xff\xff", b""):
            self.bad(utf8.HEAD.pack(1, 1) + b"x" + body)
        self.bad(utf8.HEAD.pack(241, 241) + b"a" * 241 + b"\0" * 50)
        self.bad(utf8.HEAD.pack(0, 1) + b"\0\0")
        self.bad(utf8.HEAD.pack(1, 2) + b"xx\0")
        self.bad(utf8.HEAD.pack(2, 0xFFFFFFFF) + b"xx\0")
        tokens = utf8.HEAD.pack(1, 3) + "문".encode() + bytes(300)
        self.bad(tokens, 899)
        self.bad(tokens, 901)
        self.bad(tokens, utf8.MAX_GROUP + 1)


class ArchiveScalars(Fixtures):
    def setUp(self):
        super().setUp()
        self.raw = multilingual(120_000)
        (self.src / "letters.txt").write_bytes(self.raw)

    def test_plan_feature_and_guard(self):
        self.assertEqual(
            parser().parse_args(["plan", "root", "--structure-feature", "utf8"]).features,
            ["utf8"],
        )
        policy = self.plan(features=["utf8"], sample_mib=1, goal="smallest")
        self.assertTrue(policy["optimize"])
        self.assertTrue(next(iter(policy["routes"].values()))["utf8"])
        for key, value in (("utf8", 1), ("utf8", False), ("kind", "sqlite")):
            bad = copy.deepcopy(policy)
            next(iter(bad["routes"].values()))[key] = value
            with self.assertRaises(ACAError):
                check_plan(bad)
        with self.assertRaises(ACAError):
            check_plan(dict(policy, features=["tables"]))
        stats = pack([self.src], self.archive, policy)
        self.assertEqual(stats["solid_methods"], {"utf8_zstd": 1})
        self.assertGreater(stats["optimization_trials"]["utf8"]["saved_vs_previous_bytes"], 0)
        self.assertEqual(self.archive.read_bytes()[:8], solid.MAGIC18)
        self.assertTrue(read_archive(self.archive, memory_mib=1, decoder="stream")["verified"])
        with patch.object(rules, "kernels", None):
            self.assertTrue(self.restore()["verified"])
        self.assertMatches(self.src)

    def test_fit_older_header_when_no_new_method_is_needed(self):
        # Same manifest and identical old frames, with AC18 allowed in one input.
        p = self.plan(optimize=True, features=["records"], sample_mib=1)
        pack([self.src], self.archive, p)
        self.assertEqual(self.archive.read_bytes()[:8], solid.MAGIC11)
        other = self.home / "other"
        body = solid.MAGIC18 + self.archive.read_bytes()[8:-32]
        other.write_bytes(body + hashlib.sha256(body).digest())
        out = self.home / "fit"
        result = fit.fit([(other, self.archive, out)], self.archive.stat().st_size)
        self.assertTrue(result["verified"])
        self.assertEqual(out.read_bytes(), self.archive.read_bytes())

    def test_portable_and_fast_policies(self):
        with patch.object(rules, "kernels", None):
            policy = self.plan(optimize=True, goal="smallest", sample_mib=1)
            result = pack([self.src], self.archive, policy)
            self.assertEqual(result["solid_methods"], {"alphabets_zstd": 1})
            self.assertTrue(read_archive(self.archive)["verified"])
            legacy = self.plan(features=["utf8"], goal="smallest", sample_mib=1)
            old = self.home / "explicit-utf8"
            result = pack([self.src], old, legacy)
            self.assertEqual(result["solid_methods"], {"utf8_zstd": 1})
            self.assertTrue(read_archive(old)["verified"])
        self.assertTrue(read_archive(self.archive)["verified"])
        plan = self.plan(optimize=True, goal="fast", sample_mib=1)
        fast = self.home / "fast"
        with patch.object(routing, "_fast_utf8", return_value=False):
            result = pack([self.src], fast, plan)
        self.assertNotIn("utf8_zstd", result["solid_methods"])
        self.assertNotIn("utf8_ans", result["solid_methods"])
        self.assertNotIn("alphabets_zstd", result["solid_methods"])
        self.assertNotIn("alphabets_ans", result["solid_methods"])
        self.assertTrue(read_archive(fast)["verified"])

    def test_prefix_does_not_allow_invalid_bytes_later(self):
        text = self.raw + b"\x80"
        self.assertTrue(utf8.probe(text))
        self.assertIsNone(utf8.transform(text, K))
        self.assertIsNone(utf8.transform(text))
        route = dict(
            kind="binary",
            goal="smallest",
            group_mib=8,
            optimize=True,
            codecs=["zstd-22"],
            utf8=True,
        )
        tag, frame, _ = routing.compress(text, None, False, None, route)
        self.assertNotIn(tag, (solid.UTF8_ANS, solid.UTF8_ZSTD))
        self.assertEqual(
            solid.expand(tag, frame, len(text), hashlib.sha256(text).digest(), wide=True), text
        )

    def test_bounds_and_telemetry(self):
        tokens = utf8.transform(self.raw)
        frame = zstd.compress(tokens, level=3)
        for corrupt in (frame, frame[:-1], frame + b"x"):
            for direct in (True, False):
                with self.assertRaises(ACAError):
                    solid.expand(
                        solid.UTF8_ZSTD, corrupt, len(self.raw), bytes(32), wide=True, direct=direct
                    )
        log = []
        solid.expand(
            solid.UTF8_ZSTD,
            frame,
            len(self.raw),
            hashlib.sha256(self.raw).digest(),
            wide=True,
            telemetry=log,
        )
        self.assertIn(log[0], ("stream_utf8_zstd", "native_utf8_zstd"))
        if hasattr(K, "utf8_frame"):
            with self.assertRaises(ValueError):
                K.utf8_frame(2, frame, len(self.raw))
            direct, size = solid._dispatch(
                len(self.raw), len(frame), solid.UTF8_ANS, True, 0, "native"
            )
            self.assertTrue(direct)
            self.assertGreaterEqual(size, len(frame) + len(self.raw) + 4 * BLOCK)
