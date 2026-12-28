"""Independent boundary cases for portable token and dictionary readers."""

import unittest

from aca import lexicon as words
from aca import phrases, rules
from aca.core import ACAError
from tests.test_phrases import wire


class PortableDictionary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        names = [b"a"] * words.LIMIT
        names[0] = b"reFerence"
        names[63] = b"one"
        names[64] = b"two"
        names[words.SINGLE + words.DOUBLE - 1] = b"end"
        names[words.SINGLE + words.DOUBLE] = b"start"
        names[-1] = b"x" * words.WIDTH
        cls.head = words.HEAD.pack(len(names)) + b"\0".join(names) + b"\0"
        cls.pad = b"\x05" * 12000
        cls.expanded = b" ".join([names[0]] * len(cls.pad))

    def check(self, body, expected):
        data = self.head + self.pad + body
        target = self.expanded + expected
        self.assertEqual(words.inverse(data, len(target)), target)
        if hasattr(rules.kernels, "unwords"):
            self.assertEqual(rules.kernels.unwords(data, len(target)), target)
        for n in (len(target) - 1, len(target) + 1):
            with self.assertRaises(ACAError):
                words.inverse(data, n)

    def test_case_after_whitespace_escape_or_word(self):
        long_word = words.symbol(words.LIMIT - 1)
        self.check(
            b"\x01\x05.\x01\x05\x00\x03\xff\x00\x01\x02\x05"
            b"\r\n  \t\x01" + long_word + b"\x02" + long_word + b"!",
            b" ReFerence.ReFerence\xff\x00\x01REFERENCE\r\n  \tX"
            + b"x" * 47
            + b" "
            + b"X" * 48
            + b"!",
        )

    def test_all_index_width_transitions(self):
        start = words.SINGLE + words.DOUBLE
        body = b"".join(words.symbol(i) for i in (63, 64, start - 1, start))
        self.check(body + b",", b" one two end start,")
        self.check(b" ! " + body + b"\x00\x01\xfe", b" ! one two end start\xfe")

    def test_malformed_suffixes(self):
        for suffix in (
            b"\x00",
            b"\x00\x00",
            b"\x00\x03ab",
            b"\x01",
            b"\x02\x00",
            b"\x02\x02\x05",
            b"\x01A",
            b"\x03",
            b"\x04",
            words.symbol(64)[:1],
            b"\xff\x00",
            words.symbol(words.LIMIT),
        ):
            with self.subTest(suffix=suffix), self.assertRaises(ACAError):
                words.inverse(self.head + self.pad + suffix, len(self.expanded))


class PortablePhrases(unittest.TestCase):
    def test_uneven_stacks_and_odd_event(self):
        # A power-of-two alphabet gives predictable refill counts. Moving one
        # word between stacks must fail even when the total length is right.
        src = bytes(range(256)) * 3 + b"1234567"
        for bits in (9, 10, 11):
            model, frame = wire(src, bits)
            a, b, c, extra = phrases.COUNTS.unpack_from(frame)
            self.assertEqual((a, b, c, extra), (97, 96, 0, 0))
            self.assertEqual(phrases._decode(model, memoryview(frame), len(src), bits), src)
            for move in ((-1, 1, 0), (0, -1, 1), (1, -1, 0)):
                i, j, k = move
                other = phrases.COUNTS.pack(a + i, b + j, c + k, extra) + frame[16:]
                with self.assertRaises(ACAError):
                    phrases._decode(model, other, len(src), bits)

    def test_repeated_distance_with_cross_byte_remainders(self):
        # Authentic small AC18 runs exercise all three stack refills.
        raw = bytearray(range(251))
        events = list(raw)
        for _ in range(45):
            for shift in range(8):
                distance = 1 << shift
                events.extend(((47, distance), (3, 0), (2, 0)))
                for _ in range(52):
                    raw.append(raw[-distance])
        for bits in (9, 10, 11):
            model, frame = wire(events, bits)
            a, b, c, limit = phrases.COUNTS.unpack_from(frame)
            self.assertGreater(min(a, b, c), 0)
            self.assertGreater(limit, 256)
            self.assertEqual(phrases._decode(model, frame, len(raw), bits), bytes(raw))
            for wrong in (limit - 1, limit + 1):
                changed = phrases.COUNTS.pack(a, b, c, wrong) + frame[16:]
                with self.assertRaises(ACAError):
                    phrases._decode(model, changed, len(raw), bits)
