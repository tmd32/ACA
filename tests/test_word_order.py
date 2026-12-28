"""An optional writer remaps words inside existing layouts."""

import random
import unittest
from compression import zstd
from unittest.mock import patch

from aca import archive, lexicon, phrases, routing, rules, solid
from aca.core import BLOCK, ACAError
from tests.test_engine import Fixtures
from tests.test_notation import program
from tests.test_signal_text import articles

K = rules.kernels
AVAILABLE = hasattr(K, "word_order")
LIMIT = lexicon.SINGLE + lexicon.DOUBLE


def name(i):
    return b"collection" + bytes(97 + i // (26**k) % 26 for k in range(4))


def vocabulary(size):
    return lexicon.HEAD.pack(size) + b"".join(name(i) + b"\0" for i in range(size))


def sample():
    rng = random.Random(3837)
    anchors = [b"lead" + name(j) for j in range(24)]
    words = [name(j) for j in range(3072)]

    def pair():
        i = rng.randrange(len(words))
        return anchors[i % len(anchors)] + b" " + words[i]

    return b" ".join(pair() for _ in range(105000))


class OrderRules(unittest.TestCase):
    def test_identity_unsupported_and_cost_guard(self):
        old = (solid.WORD_ZSTD, b"x" * 12000, 0)
        self.assertIsNone(phrases.reorder(old, 2 * BLOCK, "smallest", None))
        self.assertIsNone(phrases.reorder(old, 2 * BLOCK, "fast", K))
        self.assertIsNone(phrases.reorder(old, 4096, "smallest", K))
        self.assertIsNone(phrases.reorder((solid.XZ, b"x" * 12000, 0), 2 * BLOCK, "smallest", K))
        decision = {"timed": 2}
        for size in (12000, 12001):
            with patch.object(phrases, "reorder", return_value=(b"y" * size, 700, None)):
                self.assertIs(routing._word_order(b"", old, {"goal": "smallest"}, decision), old)
        with patch.object(phrases, "reorder", return_value=(b"y" * 11400, 700, None)):
            with patch.object(routing, "_fast_utf8", return_value=False):
                self.assertIs(routing._word_order(b"", old, {"goal": "balanced"}, decision), old)
            self.assertTrue(decision["order_trial"]["speed_rejected"])
            self.assertEqual(decision["timed"], 2)
            with self.assertRaises(ACAError):
                routing._word_order(b"abc", old, {"goal": "smallest"}, decision)

    def test_locate_all_headers(self):
        kinds = set()
        for data in (articles(1050), program(1250)):
            for kind, _, head, body, _ in routing._text_layouts(data):
                kinds.add(kind)
                style = phrases.TAGGED if kind == solid.TAGGED_ZSTD else phrases.NOTATION
                target = (style, len(head), len(body))
                for tag in (kind, kind + 1):
                    self.assertEqual(phrases._locate(tag, head + b"x", len(data)), target)
                stream = bytes([style]) + head + b"x"
                self.assertEqual(
                    phrases._locate(solid.PHRASES, stream, len(data)),
                    (style, len(head) + 1, len(body)),
                )
        self.assertEqual(kinds, {solid.NOTATION_ZSTD, solid.TAGGED_ZSTD})
        with self.assertRaises(ACAError):
            phrases._locate(solid.PHRASES, b"\3x", 100)


@unittest.skipUnless(AVAILABLE, "native dictionary ordering")
class NewOrder(Fixtures):
    def test_remap_boundaries_escapes_and_case(self):
        raw = bytes(range(255)) + b"\x00\xff" + "한글".encode()
        literal = b"\x00\xff" + raw[:255] + b"\x00" + bytes([len(raw) - 255]) + raw[255:]
        for count in (65, 320, 321, 513, LIMIT - 1, LIMIT, LIMIT + 1, lexicon.LIMIT):
            with self.subTest(count=count):
                table = vocabulary(count)
                tokens = b"".join(lexicon.symbol(i) for i in reversed(range(count)))
                marks = b"\x01" + lexicon.symbol(64) + b"\x02" + lexicon.symbol(63)
                freq = lexicon.symbol(count - 1) * 9
                encoded = table + tokens * 3 + b"\n" + literal + marks + freq
                plain = b" ".join(name(i) for i in reversed(range(count)))
                wanted = (
                    (plain + b" ") * 2
                    + plain
                    + b"\n"
                    + raw
                    + name(64).title()
                    + b" "
                    + name(63).upper()
                    + (b" " + name(count - 1)) * 9
                )
                result = K.word_order(encoded)
                self.assertEqual(len(result), len(encoded))
                self.assertEqual(result, K.word_order(encoded))
                self.assertEqual(lexicon.inverse(result, len(wanted)), wanted)
                self.assertEqual(K.unwords(result, len(wanted)), wanted)
                self.assertTrue(result.startswith(lexicon.HEAD.pack(count) + vocabulary(64)[4:]))
                if 65 < count <= 320:
                    self.assertNotEqual(encoded, result)
                if count > LIMIT:
                    self.assertTrue(result.endswith(freq))

    def test_reject_corrupt_controls_and_extents(self):
        h = vocabulary(65)
        invalid = [
            b"",
            vocabulary(64),
            h[:-1],
            h[:4] + b"\0" + h[4:],
            h[:4] + b"1" + h[5:],
            h[:4] + b"a" * 49 + h[4:],
            lexicon.HEAD.pack(48001) + h[4:],
            b"\1\0\1\0" + h[4:],
        ]
        invalid.extend(
            h + s
            for s in (
                b"\0",
                b"\0\0",
                b"\0\3xy",
                b"\1",
                b"\2\1",
                b"\1!",
                b"\3",
                b"\4",
                b"\xa7",
                b"\xa7\1",
                b"\xff",
                b"\xff\0",
                b"\xff\0\0",
            )
        )
        for bad in invalid:
            with self.assertRaises(ValueError):
                K.word_order(bad)
        with self.assertRaises((ValueError, TypeError)):
            K.word_order(bytearray(h))

    def test_existing_word_and_phrase_layouts(self):
        data = sample()
        words = lexicon.transform(data)
        self.assertGreater(len(words), 256 << 10)
        old = solid.WORD_ZSTD, zstd.compress(words, level=6), 0
        decision = {"timed": 1, "_options": []}
        fresh = routing._word_order(data, old, {"goal": "smallest"}, decision)
        self.assertEqual(fresh[0], old[0])
        self.assertLess(len(fresh[1]), len(old[1]))
        self.assertTrue(decision["order_trial"]["selected"])
        self.assertNotIn("timed", decision)
        self.assertNotIn("_options", decision)
        self.assertEqual(lexicon.inverse(zstd.decompress(fresh[1]), len(data)), data)
        token_frame, info = phrases.encode_tokens(
            words, "smallest", K.encode_phrases, candidates=K.phrase_candidates
        )
        base = solid.PHRASES, bytes([phrases.WORDS]) + token_frame, 0
        decision = {"phrase_trial": dict(info, candidate_bytes=len(base[1]))}
        new = routing._word_order(data, base, {"goal": "smallest"}, decision)
        self.assertLess(len(new[1]), len(base[1]))
        self.assertEqual(new[0], solid.PHRASES)
        self.assertEqual(len(new[1]), decision["phrase_trial"]["candidate_bytes"])
        self.assertEqual(phrases.inverse(new[1], len(data)), data)

    def test_group_stats_and_portable_restore(self):
        data = sample()
        (self.src / "word-groups.txt").write_bytes(data)
        policy = self.plan(goal="smallest", sample_mib=1, optimize=True, features=["phrases"])
        report = archive.pack([self.src], self.archive, policy)
        item = report["optimization_trials"]["word_order"]
        self.assertEqual(item["tried_groups"], 1)
        self.assertEqual(item["selected_groups"], 1)
        self.assertGreater(item["saved_vs_original_order_bytes"], 0)
        with patch.object(rules, "kernels", None):
            self.assertTrue(self.restore()["verified"])
        self.assertMatches(self.src)
