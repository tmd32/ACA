"""Line-tile labels, tails, thresholds and portable/native agreement."""

import hashlib
import random
import unittest
from unittest.mock import patch

from aca import lines, routing, rules, signals, solid
from aca.core import ACAError

K = rules.kernels


def rows():
    rng = random.Random(195)
    return (
        b"".join(
            f"{i:08d} {i % 5:04d} {rng.randrange(10**5):05d} {i + 8:08d}\r\n".encode()
            + (b"\n" if i % 9 == 0 else b"")
            + (b"irregular " + bytes([97 + i % 24]) * (i % 19 + 1) + b"\n" if i % 53 == 0 else b"")
            for i in range(4100)
        )
        + b"last row does not have a line ending"
    )


class Lines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = rows()
        cls.cache = {}
        cls.n, cls.body = lines.transform(cls.data, cls.cache)

    def test_line_tiles(self):
        x = self.data
        self.assertEqual(lines.inverse(self.body, self.n), x)
        self.assertEqual(signals.apply(self.body, signals.LINES, self.n, True, K), x)
        self.assertEqual(lines.transform(self.data, self.cache), (self.n, self.body))
        self.assertEqual(self.n, x.count(10))
        y, stats = signals.transform(x)
        self.assertEqual(stats["line_tiles"], 1)
        self.assertEqual(signals.inverse(y, len(x), K), x)
        self.assertEqual(signals.inverse(y, len(x)), x)
        for codec, kind in (("zstd-6", solid.SIGNAL_ZSTD), ("lzma2", solid.SIGNAL_LZMA)):
            payload = y[:3] + routing.frame(y[3:], codec)
            for direct in (True, False):
                self.assertEqual(
                    solid.expand(
                        kind, payload, len(x), hashlib.sha256(x).digest(), wide=True, direct=direct
                    ),
                    x,
                )
                with self.assertRaises(ACAError):
                    solid.expand(
                        kind,
                        signals.ITEM.pack(signals.LINES, 0) + payload[3:],
                        len(x),
                        hashlib.sha256(x).digest(),
                        wide=True,
                        direct=direct,
                    )

    def test_mixed_layout_can_discard_only_the_line_trial(self):
        first = bytes(range(8)) * (signals.TILE // 8)
        source = first + self.data
        record = signals.RECORD + 1
        encoded = (
            signals.ITEM.pack(record, 8)
            + signals.ITEM.pack(signals.LINES, self.n)
            + signals.apply(first, record, 8)
            + self.body
        )
        stats = dict(record_tiles=1, line_tiles=1, covered_bytes=len(source))
        variants = list(signals.alternatives(source, encoded, stats))
        self.assertEqual(len(variants), 2)
        self.assertEqual(stats["line_tiles"], 1)
        for h, buf, metrics in variants:
            for kernels in (None, K):
                self.assertEqual(signals.inverse(h + bytes(buf), len(source), kernels), source)
            self.assertEqual(metrics["record_tiles"], 1)
        fallback = variants[1][2]
        self.assertNotIn("line_tiles", fallback)
        self.assertEqual(fallback["covered_bytes"], len(first))
        self.assertEqual(fallback["omitted_line_tiles"], 1)
        self.assertEqual(
            len(list(signals.alternatives(self.data, self.body, {"line_tiles": 1}))), 1
        )

    def test_short_tails_and_segments(self):
        rng = random.Random(3312)
        for n in (1, 2, 3, 17, 88):
            for width in (4, 7, 15, 21, 45, 112, 255):
                raw = rng.randbytes(width * n)
                for unit in (1, 3, 4, 8, width):
                    y = lines._transpose(raw, width, unit)
                    self.assertEqual(lines._transpose(y, width, unit, True), raw)
        self.assertIsNone(lines.transform(b"\n" * 65536, {}))
        self.assertIsNone(lines.transform(b"\x00\x01\xff\x80\n" * 4000, {}))
        self.assertIsNone(lines.transform(b"abc\n" * 4000, {}))
        with patch.object(lines, "MAX_TILES", 0):
            self.assertEqual(lines._select(b"abc" * 2, 3, {}), 3)

    def test_invalid_descriptors_order_and_padding(self):
        b = self.body
        broken = [
            b[:8],
            b[:-100],
            b"\x00" + b[1:],
            b[:1] + b"\x00" + b[2:],
            b[:2] + b"\xff\xff" + b[4:],
            b[:12] + b"\xff" * 100 + b[112:],
            b[:-1] + b"\1",
        ]
        for data, n in [(raw, self.n) for raw in broken] + [(b, 127), (b, 65536)]:
            for kernels in (None, K):
                with self.assertRaises(ACAError):
                    signals.apply(data, signals.LINES, n, True, kernels)

    @unittest.skipUnless(hasattr(K, "unlines"), "Native line streams")
    def test_perturb_class_references(self):
        rng = random.Random(590)
        for _ in range(35):
            data = bytearray(self.body)
            data[rng.randrange(12 + (self.n + 3) // 4)] ^= rng.randrange(1, 256)
            b = bytes(data)
            try:
                expected = lines.inverse(b, self.n)
            except ACAError:
                with self.assertRaises(ValueError):
                    K.unlines(b, self.n)
            else:
                self.assertEqual(K.unlines(b, self.n), expected)
