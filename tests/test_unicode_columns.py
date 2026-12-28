"""UTF-8 windows stay reversible across keys and scalar boundaries."""

import random
import unittest

from aca import markup as m
from aca import rules
from aca.core import ACAError


def layout(stream):
    return (
        m.HEAD.pack(1, 1, 2)
        + m.RULE.pack(0, 1, 1)
        + b'"'
        + b"\0\1"
        + m.U32.pack(m.WINDOW + len(stream))
        + stream
    )


class UnicodeColumns(unittest.TestCase):
    def test_mixed_columns(self):
        # Repeated stems share a window. A different stem must keep its own page.
        src = (
            '{"name":"가각각 각","tag":"🌿🌱","name-en":"강강강강","tag":"🌱","x":4,'.encode()
            + b'"bad":"\xfc","ctrl":"\\\x03"}\n'
        ) * 128
        raw, stats = m.transform(src)
        choices = list(m.alternatives(raw, stats))
        self.assertEqual(choices[0], (b"", raw, stats))
        self.assertEqual(len(choices), 2)
        _, enc, report = choices[-1]
        self.assertEqual(report["window_columns"], 2)
        self.assertEqual(report["narrowed_bytes"], len(raw) - len(enc))
        for _, data, _ in choices:
            for kernel in (None, rules.kernels):
                self.assertEqual(m.inverse(data, len(src), kernel), src)
                for n in (len(src) - 1, len(src) + 1):
                    with self.assertRaises(ACAError):
                        m.inverse(data, n, kernel)

    def test_unicode_boundaries(self):
        codepoints = [
            128,
            255,
            256,
            (30 << 7) - 1,
            30 << 7,
            32767,
            32768,
            0xD7FF,
            0xE000,
            0xFFFF,
            0x10000,
            0x10FFFF,
        ]
        text = "A" * 65535 + "".join(chr(i) * 137 for i in codepoints) + "\u007f" * 9
        stream = m._narrow(text.encode() + b"\0")
        out = b'"' + text.encode() + b'"'
        for kernel in (None, rules.kernels):
            self.assertEqual(m.inverse(layout(stream), len(out), kernel), out)
        for tail in (b"\xc0", b"\xff", b"\xed\xa0\x80", b"\x01", b"\x1f"):
            self.assertIsNone(m._narrow(text.encode() + tail))
        self.assertIsNone(m._narrow(b"A\0" * 512))
        self.assertIsNone(m._narrow("가😀".encode()))

    def test_no_invalid_window(self):
        # Each case would produce a known output size with a permissive decoder.
        bad = [
            (b"\x80", 1),
            (b"\x01", 0),
            (b"\x01a", 1),
            (b"\x1e\x1d\x80", 3),
            (b"\x1e\x1e", 0),
            (b"\x1f\x02\x01\x80", 3),
            (b"\x1f\x02\x03", 0),
            (b"\x1f\x02\xb2\x80", 3),  # U+D800
            (b"\x1f\x23\x23\x80", 4),  # U+110000
            (b"\x01\x80\x01\x81", 4),
        ]
        for s, n in bad:
            for kernel in (None, rules.kernels):
                with self.subTest(s=s), self.assertRaises(ACAError):
                    m.inverse(layout(s + b"\0"), n + 2, kernel)

    @unittest.skipUnless(hasattr(rules.kernels, "unkeys"), "optional native decoder")
    def test_random_residuals(self):
        rng = random.Random(457)
        for _ in range(1200):
            data = layout(rng.randbytes(rng.randrange(1, 12)) + b"\0")
            size = rng.randrange(2, 22)
            try:
                reference = m.inverse(data, size)
            except ACAError:
                with self.assertRaises(ACAError):
                    m.inverse(data, size, rules.kernels)
            else:
                self.assertEqual(m.inverse(data, size, rules.kernels), reference)
