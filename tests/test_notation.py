"""Decimal planes, exact source layout, budgeted packing and cross-version rejection."""

import hashlib
import random
import struct
import unittest
from compression import zstd
from unittest.mock import patch

from aca import fit, lexicon, notation, routing, rules, solid, tagged
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import BLOCK, ACAError
from tests.test_engine import Fixtures
from tests.test_signal_text import articles

K = rules.kernels


def program(n=900):
    rng = random.Random(123)
    return b"\n".join(
        b"    " * (i % 11 + 1)
        + b"".join(f"{rng.randrange(0, 65000)}, ".encode() for _ in range(20))
        + b"alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi sigma."
        for i in range(n)
    )


def create(data, *, xml=False, codec="zstd-6"):
    source = tagged.transform(data)[0] if xml else data
    body, columns, mark, stats = notation.transform(source, tagged_layout=xml)
    lane = zstd.compress(columns, level=3) if columns else b""
    prefix = notation.prefix(len(body), len(source), stats["numbers"], mark, lane)
    frame = prefix + routing.frame(lexicon.transform(body), codec)
    return (solid.NOTATION_ZSTD if codec.startswith("zstd") else solid.NOTATION_LZMA), frame


class Numbers(unittest.TestCase):
    def test_lexical_identity(self):
        data = (
            b"123.0000123 -1e-5 +900000000000000009.101 00002/3/4 0x0abcFFFF \x00\xff"
            b"\n                00000000001234\n    92\n       38\n\t01020"
        ) * 900
        for marker in [0, 13, 30]:
            buf, vals, moved = notation._scan(data, marker, True)
            with patch.object(rules, "kernels", None):
                raw = notation._planes(vals)
            self.assertEqual(
                notation.inverse(buf, len(data), len(data), len(vals) // 4, marker, raw), data
            )
            self.assertEqual(bool(moved), bool(marker))
            if hasattr(K, "number_scan"):
                self.assertEqual(K.number_scan(data, marker, True), (buf, vals, moved))
                self.assertEqual(raw, notation._planes(vals))
        self.assertIsNone(notation.transform(b"0" * 70000))
        self.assertIsNone(notation.transform(b"abc" * 25000))
        self.assertIsNone(notation.transform(b"x" * 12))

    def test_spaces_without_digits(self):
        raw = b"zero\n    one\n            two\n         odd\n" * 2500
        body, col, mark, meta = notation.transform(raw)
        self.assertNotEqual(mark, 0)
        self.assertEqual(meta["numbers"], 0)
        self.assertEqual(col, b"")
        self.assertEqual(notation.inverse(body, len(raw), len(raw), 0, mark, col), raw)
        self.assertIsNone(notation.transform(raw + bytes(notation.MARKS)))
        with patch.object(notation, "MAX_ITEMS", 5), patch.object(rules, "kernels", None):
            self.assertEqual(notation.transform(raw + b"123 " * 2048)[3]["numbers"], 0)

    @unittest.skipUnless(hasattr(K, "number_scan"), "AC11 native numeric scanner")
    def test_exact_scan_and_lane_boundaries(self):
        rng = random.Random(4343)
        for n in (1, 2, 4, 63, 1023, 1024, 1025):
            x = b"".join(rng.randrange(10**9).to_bytes(4, "little") for _ in range(n))
            if n <= 1024:
                self.assertEqual(K.number_lanes(x), notation._lanes(x))
            else:
                with self.assertRaises(ValueError):
                    K.number_lanes(x)
            raw = b"\n" + b" " * n + b"3003005" + x.replace(b"\r", b"?")
            self.assertEqual(K.number_scan(raw, 13, True), notation._scan(raw, 13, True))
        for invalid in (b"", b"x", b"xx", bytes(4095)):
            with self.assertRaises(ValueError):
                K.number_lanes(invalid)
        for m in (2, 48, -1, 200):
            with self.assertRaises(ValueError):
                K.number_scan(b"x", m, True)
        with self.assertRaises(ValueError):
            K.number_scan(b"raw\r", 13, True)

    @unittest.skipUnless(hasattr(K, "notation_frame"), "Extended numeric decoder")
    def test_short_number_boundaries_and_long_word_bursts(self):
        digits = b"/".join(str(n).encode() for n in range(10_000))
        words = (
            b"alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi "
            b"Cola ANTENNA gamma alpha Zeta eta Theta kappa, Lambda 0000, 0010. " + b"\0\xff"
        ) * 6900
        raw = digits + words + digits + b" 999999999 10000 9999 1000 999 100 99 10 9 1 0 999"
        self.assertGreater(len(raw), BLOCK)
        kind, frame = create(raw)
        self.assertEqual(kind, solid.NOTATION_ZSTD)
        self.assertEqual(K.notation_frame(1, frame, len(raw)), raw)
        with patch.object(rules, "kernels", None):
            result = solid.expand(
                kind, frame, len(raw), hashlib.sha256(raw).digest(), wide=True, direct=False
            )
        self.assertEqual(result, raw)
        for n in [len(raw) - 1, len(raw) + 1]:
            with self.assertRaises(ValueError):
                K.notation_frame(1, frame, n)

    def test_inverse_both_codecs_and_portable(self):
        for raw, xml in [(program(), False), (articles(1200), True)]:
            digest = hashlib.sha256(raw).digest()
            for codec in ("zstd-6", "lzma2-text"):
                kind, frame = create(raw, xml=xml, codec=codec)
                for direct in (False, True):
                    self.assertEqual(
                        solid.expand(kind, frame, len(raw), digest, wide=True, direct=direct), raw
                    )
                with patch.object(rules, "kernels", None):
                    self.assertEqual(solid.expand(kind, frame, len(raw), digest, wide=True), raw)

    def test_invalid_lengths_and_frames(self):
        raw = program()
        digest = hashlib.sha256(raw).digest()
        k, frame = create(raw)
        a, b, n, z, m = notation.header(frame, len(raw))
        p = notation.HEAD.size
        outside = [frame[:p], frame[:-1], frame + b"!", frame[:p] + bytes(z) + frame[p + z :]]
        for head in [
            (4, b, n, z, m),
            (b, b, n, z, m),
            (a, b + 1, n, z, m),
            (a, b, 0, z, m),
            (a, b, n + 1, z, m),
            (a, b, n, z + 1, m),
            (a, b, n, z, 42),
            (a, b, notation.MAX_ITEMS + 1, z, m),
        ]:
            outside.append(notation.HEAD.pack(*head) + frame[p:])
        planes = bytearray(notation.unpack(frame, len(raw))[2][-1])
        for v in (3, 9, 255):
            planes[0] = v
            outside.append(notation.prefix(a, b, n, m, zstd.compress(planes)) + frame[p + z :])
        for bad in outside:
            for direct in (False, True):
                with self.assertRaises(ACAError):
                    solid.expand(k, bad, len(raw), digest, wide=True, direct=direct)

    def test_indentation_and_predictor_overflow(self):
        for incorrect in (b"... \r-", b"....\r0", b"....\r" + bytes([255]), b".....\r"):
            with self.assertRaises(ACAError):
                notation.inverse(incorrect, 19, 19, 0, 13, b"")
        for code in (b"\x01" + struct.pack("<I", 1), b"\x00" + struct.pack("<I", 10**9)):
            with self.assertRaises(ACAError):
                notation.inverse(b"....0", 14, 14, 1, 0, code)
        with self.assertRaises(ACAError):
            notation.inverse(b"....0", 6, 6, 2, 0, b"")

    def test_screening_includes_column_costs(self):
        data = program()
        with patch.object(
            routing,
            "_text_layouts",
            return_value=[(solid.NOTATION_ZSTD, "notation", bytes(len(data)), data, {})],
        ):
            self.assertIsNone(routing._screen_text(data, lexicon.transform(data), {}))
        with patch.object(routing, "_text_layouts", return_value=[]):
            self.assertIsNone(routing._screen_text(data, lexicon.transform(data), {}))


class PendingBudget(Fixtures):
    def test_bounded_concurrency_and_cli(self):
        for i in range(4):
            (self.src / f"{i}.txt").write_bytes(program(42 + i))
        p = self.plan(
            optimize=True, features=["records"], file_frames=True, cdc=False, sample_mib=1
        )
        r = pack([self.src], self.archive, p, workers=4, pack_memory_mib=1)
        self.assertEqual(r["max_group_concurrency"], 1)
        self.assertGreater(r["peak_pending_estimate_bytes"], BLOCK)
        self.assertGreater(r["solid_groups"], 1)
        self.assertTrue(self.restore()["verified"])
        self.assertMatches(self.src)
        other = self.home / "other.aca"
        r = pack([self.src], other, p, workers=4, pack_memory_mib=0)
        self.assertGreater(r["max_group_concurrency"], 1)
        self.assertEqual(
            parser()
            .parse_args(["pack", "a", "b", "--plan", "p", "--pack-memory-mib", "700"])
            .pack_memory_mib,
            700,
        )
        self.assertTrue(read_archive(other)["verified"])

    def test_bad_budget_before_creation(self):
        (self.src / "x").write_bytes(b"input")
        for opts, bad in [
            ({}, 1),
            ({"solid": True}, -1),
            ({"optimize": True}, True),
            ({"compact": True}, 2**30),
        ]:
            with self.assertRaises(ACAError):
                pack([self.src], self.archive, self.plan(**opts), pack_memory_mib=bad)
            self.assertFalse(self.archive.exists())

    def test_optimized_selection_and_fit(self):
        raw = program()
        (self.src / "test.c").write_bytes(raw)
        left, right = self.home / "left.aca", self.home / "right.aca"
        for archive, deep in [(left, False), (right, True)]:
            p = self.plan(
                optimize=True, deep=deep, goal="smallest" if deep else "balanced", sample_mib=1
            )
            info = pack([self.src], archive, p)
            self.assertEqual(info["pack_memory_mib"], 2048)
            self.assertEqual(info["optimization_trials"]["notation"]["selected_groups"], 1)
            self.assertTrue(read_archive(archive)["verified"])
        limit = min(a.stat().st_size for a in (left, right))
        report = fit.fit([(left, right, self.archive)], limit)
        self.assertLessEqual(report["archive_bytes"], limit)
        self.assertEqual(self.archive.read_bytes()[:8], solid.MAGIC11)
        self.assertTrue(self.restore(decoder="stream")["verified"])
        self.assertMatches(self.src)
