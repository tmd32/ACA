"""AC11 text fields, image predictors and native frame parity."""

import hashlib
import random
import struct
import unittest
from array import array
from unittest.mock import patch

from aca import lexicon, routing, rules, signals, solid, tagged
from aca.core import BLOCK, ACAError

K = rules.kernels


def articles(n=3900):
    return b"".join(
        (
            f'  <record>\n    <id>{i}</id><message who="42">A {i % 117} byte Exact string. 오늘</message>\n'
            f"    <stamp>{20231008 + i}</stamp>\n   <user>{i % 5}</user>\n"
            "Here are enough different literal words to trigger matching and both branches of code. "
            "Even this text with English CAPITAL letters has punctuation.\n</record>\n"
        ).encode()
        for i in range(n)
    )


def grid(n=1 << 16, width=160):
    rng = random.Random(82)
    row = [rng.randrange(255, 3000) for _ in range(width)]
    data = array("H", ((row[i % width] + i // width + rng.randrange(4)) for i in range(n)))
    return data.tobytes()


class Tiles(unittest.TestCase):
    def test_edges_and_native_parity(self):
        rng = random.Random(7753)
        for size in (5, 7, 128, 8192):
            b = rng.randbytes(size)
            for model in range(2, 6):
                for flags in (0, 8, 16, 24):
                    method = flags + model
                    for lag in (0,) if model == 2 else (1, 5, 512, 4096):
                        ref = signals.apply(b, method, lag)
                        self.assertEqual(signals.apply(ref, method, lag, True), b)
                        self.assertEqual(signals.apply(b, method, lag, kernels=K), ref)
                        self.assertEqual(signals.apply(ref, method, lag, True, K), b)
        for code, gap in ((2, 1), (3, 0), (4, 4097), (9, 0), (6, 2), (17, 3), (32, 0)):
            with self.assertRaises(ACAError):
                signals.apply(b, code, gap, True, K)

    def test_record_strides_and_tails(self):
        rng = random.Random(307)
        for n in (129, 513, 65537):
            x = rng.randbytes(n)
            for i, unit in enumerate((1, 2, 4, 8)):
                for width in (12, 28, 64, 120):
                    if width % unit:
                        continue
                    for phase in range(unit):
                        d = signals.RECORD + i, width + (phase << 8)
                        y = signals.apply(x, *d)
                        self.assertEqual(signals.apply(y, *d, True), x)
                        self.assertEqual(signals.apply(x, *d, kernels=K), y)
                        self.assertEqual(signals.apply(y, *d, True, K), x)
        for d in (
            (32, 0),
            (35, 1),
            (33, 13),
            (34, 2),
            (34, 28 + (4 << 8)),
            (35, 128 + 65536),
            (36, 16),
        ):
            with self.assertRaises(ACAError):
                signals.apply(x, *d, True, K)
            if hasattr(K, "period"):
                with self.assertRaises(ValueError):
                    K.signal(x, *d, True)

    def test_period_and_signal_frame(self):
        rng = random.Random(9981)
        src = b"".join(
            struct.pack("<IIIIIIHH", i, i // 3, 42, 13, i % 7, rng.getrandbits(32), 25, 824)
            for i in range(17001)
        )
        sample = src[:65536]
        period = signals._period(sample)
        self.assertEqual(period, 28)
        if hasattr(K, "period"):
            self.assertEqual(K.period(sample), period)
            for n in (7, 1023, 65537):
                with self.assertRaises(ValueError):
                    K.period(bytes(n))
        header = signals.ITEM.pack(34, 28)
        raw = signals.apply(src, 34, 28)
        frame = header + routing.frame(raw, "zstd-6")
        for direct in (True, False):
            self.assertEqual(
                solid.expand(
                    solid.SIGNAL_ZSTD,
                    frame,
                    len(src),
                    hashlib.sha256(src).digest(),
                    wide=True,
                    direct=direct,
                ),
                src,
            )
            with self.assertRaises(ACAError):
                solid.expand(
                    solid.SIGNAL_ZSTD,
                    signals.ITEM.pack(34, 29) + frame[3:],
                    len(src),
                    hashlib.sha256(src).digest(),
                    wide=True,
                    direct=direct,
                )

    def test_relative_relocations(self):
        b = (
            b"\xff\xe8\xe9\x00\x00\x07\x00"
            + b"\xe8\xff\xff\xff\x00\xe9\x80\x00\x00\xff" * 400
            + b"\xe9\0"
        )
        mapped = signals.apply(b, signals.BRANCH, 0)
        self.assertNotEqual(mapped, b)
        self.assertEqual(signals.apply(mapped, 1, 0, True), b)
        self.assertEqual(signals.apply(b, 1, 0, False, K), mapped)
        self.assertEqual(signals.apply(mapped, 1, 0, True, K), b)

    def test_signal_tag_and_size_bound(self):
        b = grid() + b"!"
        body, stats = signals.transform(b)
        self.assertIn("grid_tiles", stats)
        self.assertEqual(signals.inverse(body, len(b)), b)
        self.assertEqual(signals.inverse(body, len(b), K), b)
        for damaged in (body + b"x", body[:-1], b"\x1f" + body[1:], b"\x04\x00\x00" + body[3:]):
            with self.assertRaises(ACAError):
                signals.inverse(damaged, len(b), K)
        with patch.object(rules, "kernels", None):
            self.assertEqual(signals.transform(b)[0], body)

    @unittest.skipUnless(hasattr(K, "pitch"), "AC11 tile encoder")
    def test_rejected_native_parameters(self):
        for n in (7, 1024, 65537):
            with self.assertRaises(ValueError):
                K.pitch(bytes(n), 1, 1)
        for x, c, g in (
            (b"", 1, 0),
            (bytes(2), 18, 0),
            (b"abc", 15, 4096),
            (bytes(signals.TILE + 1), 4, 4),
        ):
            with self.assertRaises(ValueError):
                K.signal(x, c, g, False)

    def test_binary_frames(self):
        # The last tile is short. Both an address and a numeric tile precede it.
        raw = (b"\xe9\x01\x02\x03\x00" * 110000)[: signals.TILE] + grid(signals.TILE // 2) + b"Z"
        pair = (1, 0), (signals.MEAN, 160), (signals.RAW, 0)
        desc = b"".join(signals.ITEM.pack(*arg) for arg in pair)
        body = b"".join(
            signals.apply(raw[i * signals.TILE : (i + 1) * signals.TILE], *arg, kernels=K)
            for i, arg in enumerate(pair)
        )
        h = hashlib.sha256(raw).digest()
        for i, codec in enumerate(("zstd-6", "lzma2")):
            kind = solid.SIGNAL_ZSTD + i
            data = desc + routing.frame(body, codec)
            for direct in (True, False):
                self.assertEqual(
                    solid.expand(kind, data, len(raw), h, wide=True, direct=direct), raw
                )
                for bad in (data[:8], b"\x05\0\0" + data[3:], data[:-1], data + b"!"):
                    with self.assertRaises(ACAError):
                        solid.expand(kind, bad, len(raw), h, wide=True, direct=direct)


class TextFields(unittest.TestCase):
    def test_grammar_and_literal_bytes(self):
        raw = b"Not markup\r\n" + articles() + b"\xff\0<incomplete>\\"
        x, stats = tagged.transform(raw)
        self.assertGreater(stats["fields"], 1000)
        self.assertLess(len(x), len(raw))
        self.assertEqual(tagged.inverse(x, len(raw)), raw)
        self.assertIsNone(tagged.transform(raw + b"\r\x1e\x1f\x00"))
        self.assertIsNone(tagged.transform(b"<tag>" + bytes(BLOCK)))
        for bad in (x[:3], x[:-1], x + b".", b"\r\0" + x[2:], x[:2] + b"\xff" * 8 + x[10:]):
            with self.assertRaises(ACAError):
                tagged.inverse(bad, len(raw))

    def test_text_frames(self):
        b = articles(1200)
        x, stats = tagged.transform(b)
        w = lexicon.transform(x)
        h = hashlib.sha256(b).digest()
        for codec, kind in (("zstd-6", solid.TAGGED_ZSTD), ("lzma2-text", solid.TAGGED_LZMA)):
            frame = struct.pack("<I", len(x)) + routing.frame(w, codec)
            for direct in (True, False):
                self.assertEqual(solid.expand(kind, frame, len(b), h, wide=True, direct=direct), b)
                for f in (
                    bytes(4) + frame[4:],
                    frame[:-1],
                    frame + b"!",
                    frame[:3],
                    struct.pack("<I", len(b)) + frame[4:],
                ):
                    with self.assertRaises(ACAError):
                        solid.expand(kind, f, len(b), h, wide=True, direct=direct)

    @unittest.skipUnless(hasattr(K, "tagged_frame"), "AC11 native text")
    def test_mutated_in_place_terms(self):
        raw = articles(1140)
        x, _ = tagged.transform(raw)
        rng = random.Random(321)
        for i in range(31):
            bad = bytearray(x)
            j = rng.randrange(160 if i % 2 else len(bad))
            bad[j] ^= rng.randrange(1, 256)
            b = bytes(bad)
            body = lexicon.transform(b)
            self.assertIsNotNone(body)
            frame = tagged.LENGTH.pack(len(b)) + routing.frame(body, "zstd-6")
            try:
                ref = tagged.inverse(b, len(raw))
            except ACAError:
                with self.assertRaises(ValueError):
                    K.tagged_frame(1, frame, len(raw))
            else:
                self.assertEqual(K.tagged_frame(1, frame, len(raw)), ref)
