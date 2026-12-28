"""AC18 search alternatives, model prices and shortcut admission."""

import random
import unittest
from compression import zstd
from types import SimpleNamespace
from unittest.mock import patch

from aca import phrases, routing, rules, solid
from aca.core import BLOCK, ACAError, Monitor

K = rules.kernels


@unittest.skipUnless(hasattr(K, "phrase_candidates"), "Native AC18 search")
class RepricedPaths(unittest.TestCase):
    def compare(self, data, bits, active, *rank):
        args = data, bits, active, *rank
        baseline = K.encode_ranked(*args) if rank else K.encode_phrases(*args)
        paths = K.phrase_candidates(*args)
        self.assertEqual(paths[0], baseline)
        self.assertEqual(len(paths), 1 + int(len(data) >= 32768))
        self.assertEqual(paths, K.phrase_candidates(*args))
        for table, body in paths:
            with self.subTest(n=len(data), bits=bits, rank=rank):
                self.assertEqual(phrases._decode(table, body, len(data), bits), data)
                self.assertEqual(K.unphrases(table, body, len(data), bits), data)
                if len(data) >= 32768:
                    self.assertLess(max(table[:65536]), active)
        return paths

    def test_size_switch_and_tail_cases(self):
        for size in (5, 6, 257, 513, 1024, 32767, 32768, 32769):
            self.compare((b"ABCDBCAB" * ((size + 7) // 8))[:size], 9, 64)

    def test_shifted_saturated_matches_and_overlapping_repeats(self):
        rng = random.Random(742)
        for gap in (1, 31, 32, 33, 255, 256, 511, 512, 8191, 8192, 8193):
            unit = rng.randbytes(gap)
            data = bytearray((unit * (48000 // gap + 1))[:48000])
            for j in range(1025, len(data), 1031):
                data[j] ^= 51
            self.compare(bytes(data), 11, 96)

    def test_rank_paths_and_context_extremes(self):
        data = bytes((i * 157 + (i // 5) % 7) % 256 for i in range(56031))
        for cut, pooled, rows in ((1, 0, 16), (17, 1, 48), (230, 1, 96), (256, 0, 256)):
            self.compare(data, 10, rows, cut, pooled)

    def test_coder_arguments(self):
        for args in (
            (b"1234", 10, 96),
            (b"12345", 8, 128),
            (b"12345", 12, 128),
            (b"12345", 9, 63),
            (b"12345", 9, 257),
            (b"12345", 9, 16, 0, 0),
            (b"12345", 9, 16, 257, 1),
            (b"12345", 9, 16, 255, -1),
            (b"12345", 9, 15, 167, 1),
            (b"12345", 9, 16, 167, 2),
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                K.phrase_candidates(*args)
        for args in ((), (b"12345",), (b"12345", 9, 64, 3), (bytearray(9), 10, 96)):
            with self.assertRaises(TypeError):
                K.phrase_candidates(*args)

    def test_native_and_portable_consume_the_same_selected_path(self):
        rng = random.Random(940)
        seed = rng.randbytes(4000)
        pieces = []
        for i in range(40):
            offset = i * 17
            pieces.extend([seed[:offset], bytes([i]), seed[offset + 1 :]])
        data = b"".join(pieces)
        old = phrases.encode_tokens(data, "smallest", K.encode_phrases)
        got = phrases.encode_tokens(
            data, "smallest", K.encode_phrases, candidates=K.phrase_candidates
        )
        frame, stats = got
        self.assertLessEqual(len(frame), len(old[0]))
        self.assertEqual(stats["repriced_saved_bytes"], len(old[0]) - len(frame))
        self.assertEqual(stats["repriced_trials"], 1)
        for reader in (K, None):
            self.assertEqual(phrases.decode_tokens(frame, len(data) + 1, reader), data)


class ModelPrice(unittest.TestCase):
    def test_compressed_table_can_reverse_body_order(self):
        zero = bytes(phrases.MODEL_BYTES)
        noisy = random.Random(5).randbytes(phrases.MODEL_BYTES)

        def compete(*args):
            return (zero, bytes(412)), (noisy, bytes(40))

        result, stats = phrases.encode_tokens(
            bytes(100 * 1024), "smallest", None, candidates=compete
        )
        self.assertEqual(stats["repriced_saved_bytes"], 0)
        self.assertEqual(stats["repriced_groups"], 0)
        self.assertEqual(
            len(result), phrases.HEADER.size + len(zstd.compress(zero, level=17)) + 412
        )

    def test_tie_prefers_ordinary_even_if_an_earlier_reprice_won(self):
        table = bytes(phrases.MODEL_BYTES)

        def compete(data, bits, rows):
            if rows == 96:
                return (table, b"A" * 99), (table, b"B" * 84)
            return (table, b"C" * 84), (table, b"D" * 90)

        frame, stats = phrases.encode_tokens(bytes(BLOCK), "smallest", None, candidates=compete)
        self.assertTrue(frame.endswith(b"C" * 84))
        self.assertEqual(stats["repriced_groups"], 0)
        self.assertEqual(stats["repriced_trials"], 2)
        self.assertEqual(stats["repriced_saved_bytes"], 0)

    def test_ordinary_only_module(self):
        single = (bytes(phrases.MODEL_BYTES), bytes(51))
        data = bytes(98 << 10)
        old = phrases.encode_tokens(data, "balanced", lambda *_: single)
        one = phrases.encode_tokens(data, "balanced", None, candidates=lambda *_: (single,))
        self.assertEqual(old, one)
        self.assertNotIn("repriced_trials", one[1])


class TextScreen(unittest.TestCase):
    def setUp(self):
        self.data = bytes(16 * BLOCK)
        self.route = dict(
            kind="text",
            words=True,
            phrases=True,
            optimize=True,
            goal="smallest",
            codecs=["zstd-22", "lzma2-text"],
        )
        self.k = SimpleNamespace(encode_phrases=object(), phrase_candidates=object())

    def test_ineligible_layouts_never_probe(self):
        excluded = [
            {"words": False},
            {"goal": "balanced"},
            {"kind": "binary"},
            {"codecs": ["zstd-22"]},
        ]
        excluded.extend(
            {key: True} for key in ("units16", "surfaces", "utf8", "edits", "template", "precision")
        )
        with patch.object(routing, "_word_probe", side_effect=AssertionError):
            for updates in excluded:
                self.assertIsNone(phrases.screen(self.data, {**self.route, **updates}, self.k, {}))
            self.assertIsNone(phrases.screen(self.data, self.route, None, {}))
            self.assertIsNone(phrases.screen(b"sample", self.route, self.k, {}))

    def trial(self, second=2100000, selected=1600000, control=1900000, verify=True):
        decision = {}
        layouts = [(phrases.WORDS, b"", b"x"), (phrases.TAGGED, b"head", b"new")]
        with (
            patch.object(routing, "_word_probe", return_value=True),
            patch.object(phrases.lexicon, "transform", return_value=b"x"),
            patch.object(phrases.zstd, "compress", return_value=bytes(3 * BLOCK)),
            patch.object(phrases, "_word_streams", return_value=iter(layouts)),
            patch.object(phrases, "_screen_score", side_effect=(second, 2000000)),
            patch.object(phrases, "encode_tokens", return_value=(bytes(selected - 5), {})),
            patch.object(routing, "frame", return_value=bytes(control - 4)),
            patch.object(
                routing,
                "_verified_text",
                side_effect=(lambda raw, x: x) if verify else ACAError("bad inverse"),
            ) as check,
        ):
            result = phrases.screen(self.data, self.route, self.k, decision)
        return result, decision, check.call_count

    def test_early_exit_requires_a_verified_full_frame(self):
        winner, stats, checks = self.trial()
        self.assertEqual(checks, 1)
        self.assertEqual(winner[0], solid.PHRASES)
        self.assertEqual(winner[1][:5], bytes([phrases.TAGGED]) + b"head")
        self.assertEqual(len(winner[1]), 1600000)
        self.assertEqual(stats["phrase_trial"]["baseline_bytes"], 1900000)
        self.assertTrue(stats["skipped_plain"])
        with self.assertRaises(ACAError):
            self.trial(verify=False)

    def test_ambiguity_and_extreme_repetition_retain_the_full_search(self):
        for opts in (
            dict(second=2001000),
            dict(selected=1100000),
            dict(selected=1800000),
            dict(control=1610000),
        ):
            self.assertEqual(self.trial(**opts), (None, {}, 0))

    def test_mixed_fast_family_respects_explicit_boundaries(self):
        def group(total=128 * BLOCK, files=2, limit=None, file_frames=False):
            route, _ = routing.select(
                [(0, bytes(range(256)) * 20)],
                None,
                "fast",
                False,
                limit,
                Monitor(),
                compact=True,
                optimize=True,
                total=total,
                files=files,
                file_frames=file_frames,
            )
            return route["group_mib"]

        self.assertEqual(group(), 24)
        self.assertEqual(group(limit=32), 32)
        self.assertEqual(group(limit=8), 8)
        self.assertEqual(group(files=1), 64)
        self.assertEqual(group(file_frames=True), 64)
        self.assertEqual(group(total=128 * BLOCK - 1), 64)
