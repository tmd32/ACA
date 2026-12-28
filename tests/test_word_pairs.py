"""Check native case-pair expansion against the portable byte grammar."""

import unittest

from aca import lexicon, rules
from aca.core import BLOCK, ACAError

K = rules.kernels


@unittest.skipUnless(hasattr(K, "unwords"), "AC9 word reader")
class WordPairTests(unittest.TestCase):
    def setUp(self):
        self.word = b"LongmixedABCdeF"
        items = [self.word, b"lower", b"a" * 16] + [b"z"] * 60 + [b"End", b"twoBYtes"]
        self.head = lexicon.HEAD.pack(len(items)) + b"\0".join(items) + b"\0"

    def test_title_and_caps_precede_every_width(self):
        part = b"".join(
            bytes([mode]) + lexicon.symbol(i) for mode in (1, 2) for i in (0, 1, 2, 63, 64)
        )
        raw = (
            b"LongmixedABCdeF Lower Aaaaaaaaaaaaaaaa End TwoBYtes "
            b"LONGMIXEDABCDEF LOWER AAAAAAAAAAAAAAAA END TWOBYTES"
        )
        burst = (part + b".") * 11_000
        ref = (raw + b".") * 11_000
        self.assertGreaterEqual(len(ref), BLOCK)
        self.assertEqual(lexicon.inverse(self.head + burst, len(ref)), ref)
        for pos in (0, 1, 15, 16, 17, 23, 24):
            with self.subTest(prefix=pos):
                data = self.head + b":" * pos + burst + part
                want = b":" * pos + ref + raw
                self.assertEqual(K.unwords(data, len(want)), want)
                with self.assertRaises(ValueError):
                    K.unwords(data, len(want) - 1)

    def test_no_nested_case_or_cased_literal(self):
        # Large enough for the pair table, including scalar fallback with a title prefix.
        tail = b"\x05" * 66_000
        for invalid in (b"\x01\x01\x05", b"\x01\x02\x05", b"\x02\x01\x05", b"\x01a", b"\x02 "):
            with self.subTest(invalid=invalid):
                text = self.head + invalid + tail
                size = (len(self.word) + 1) * (len(tail) + 1) - 1
                with self.assertRaises(ACAError):
                    lexicon.inverse(text, size)
                with self.assertRaises(ValueError):
                    K.unwords(text, size)
