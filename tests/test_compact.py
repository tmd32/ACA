"""Independent word transform, native, compatibility and archive budget tests."""

import hashlib
import itertools
import random
import unittest
from unittest.mock import patch

from aca import fit, lexicon, routing, rules, solid
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import ACAError, Cancelled, Monitor
from aca.planner import check_plan
from aca.service import Workspace

from .test_engine import Fixtures

K = rules.kernels


def text(seed=6):
    rng = random.Random(seed)
    words = [
        rng.randbytes(9).hex().translate(str.maketrans("0123456789", "abcdefghij")).encode()
        for _ in range(180)
    ]
    return b" ".join(rng.choices(words, k=3200))


class Lexical(unittest.TestCase):
    def test_all_ranks_and_case(self):
        def word(i):
            return bytes(97 + i // 26**k % 26 for k in range(4))

        n = lexicon.LIMIT
        table = [word(i) for i in range(n)]
        tokens = b"".join(lexicon.symbol(i) for i in range(n))
        data = lexicon.HEAD.pack(n) + b"\0".join(table) + b"\0" + tokens * 6
        expected = b" ".join(table * 6)
        self.assertEqual(lexicon.inverse(data, len(expected)), expected)
        if hasattr(K, "unwords"):
            self.assertEqual(K.unwords(data, len(expected)), expected)
        self.assertEqual(len({lexicon.symbol(i) for i in range(n)}), n)

    def test_mixed_text_and_literals(self):
        self.assertIsNone(lexicon.transform(b"too small"))
        data = (b"today TODAY Today today  today\tToday\r\nMixedCase, word1. " + text()) * 4
        data += "서울 東京 café 🌙".encode() * 200 + bytes(range(256)) * 40
        encoded = lexicon.transform(data)
        self.assertLess(len(encoded), len(data))
        self.assertEqual(lexicon.inverse(encoded, len(data)), data)
        if hasattr(K, "unwords"):
            self.assertEqual(K.unwords(encoded, len(data)), data)
        for i in (1, 2):
            with self.assertRaises(ACAError):
                lexicon.inverse(encoded, len(data) - i)

    @unittest.skipUnless(hasattr(K, "unwords"), "Build word kernels")
    def test_large_literal_pairs_and_exceptional_suffix(self):
        rng = random.Random(55)
        words = [b"one", b"MixedCase", b"common", b"x" * 48, b"hi", b"thin"]
        codes = [lexicon.symbol(i) for i in range(len(words))]
        head = lexicon.HEAD.pack(len(words)) + b"\0".join(words) + b"\0"
        tokens = b"".join(
            rng.choices(
                [
                    *codes,
                    b"XX",
                    b".",
                    b"\r\n",
                    b"\x01" + codes[2],
                    b"\x02" + codes[1],
                    b"\0\2\xa1\xa2",
                ],
                k=200000,
            )
        )
        data = head + tokens + b"\0\1\0" * 12000
        size = 1 << 20
        # Compute an independent reference using the tokenizing transform on mixed text.
        plain = (text(3) + b"  XX.\t\t abc MixedCase " + bytes(range(256))) * 19 + b"\0" * 20000
        self.assertGreater(len(plain), size)
        coded = lexicon.transform(plain)
        self.assertEqual(K.unwords(coded, len(plain)), plain)
        if hasattr(K, "word_frame"):
            frame = routing.frame(coded, "zstd-6")
            self.assertEqual(K.word_frame(1, frame, len(plain)), plain)
        with self.assertRaises(ValueError):
            K.unwords(data + b"\x03", 2 * size)
        with self.assertRaises(ValueError):
            K.unwords(head + lexicon.symbol(23) * 320000, 2 * size)

    def test_corruption_and_limits(self):
        header = lexicon.HEAD.pack(1) + b"archive\0"
        for part in (
            b"",
            b"\x00",
            b"\x00\x00",
            b"\x00\x03a",
            b"\x01!",
            b"\x02",
            b"\x03",
            b"\x06",
            b"\xa7",
            b"\xff\xff",
            b"\x00\xff",
        ):
            data = header + part
            with self.assertRaises(ACAError):
                lexicon.inverse(data, 100)
            if hasattr(K, "unwords"):
                with self.assertRaises(ValueError):
                    K.unwords(data, 100)
        for n, body in [
            (0, b"x\0"),
            (1, b"\0"),
            (1, b"a1\0"),
            (1, b"x" * 49 + b"\0"),
            (48001, b"a\0"),
        ]:
            data = lexicon.HEAD.pack(n) + body
            with self.assertRaises(ACAError):
                lexicon.inverse(data, 128)
            if hasattr(K, "unwords"):
                with self.assertRaises(ValueError):
                    K.unwords(data, 128)

    def test_frame_inverses_and_trailing_escapes(self):
        # The suffix expands in the encoded form. In-place decoding must preserve unread bytes.
        src = text() + b"\x00" * 4000
        coded = lexicon.transform(src)
        self.assertEqual(lexicon.inverse(coded, len(src)), src)
        sha = hashlib.sha256(src).digest()
        for k, codec in [(solid.WORD_ZSTD, "zstd-22"), (solid.WORD_LZMA, "lzma2-text")]:
            frame = routing.frame(coded, codec)
            for direct in (True, False):
                counter = []
                plain = solid.expand(
                    k, frame, len(src), sha, wide=True, direct=direct, telemetry=counter
                )
                self.assertEqual(plain, src)
                self.assertEqual(
                    counter[0].startswith("native_"), direct and hasattr(K, "word_frame")
                )
            with patch.object(rules, "kernels", None):
                self.assertEqual(solid.expand(k, frame, len(src), sha, wide=True), src)
            for bad in (frame[:-1], frame + b"\0", frame + frame):
                with self.assertRaises(ACAError):
                    solid.expand(k, bad, len(src), sha, wide=True)
            with self.assertRaises(ACAError):
                solid.expand(k, frame, len(src), bytes(32), wide=True)

    def test_planner_exact_tradeoffs(self):
        rng = random.Random(33)
        rows = [
            dict(
                sizes=[rng.randrange(15, 50), rng.randrange(10, 40)],
                ns=[rng.randrange(10, 80), rng.randrange(15, 120)],
            )
            for _ in range(9)
        ]
        limit = 220
        feasible = []
        for bits in itertools.product((0, 1), repeat=len(rows)):
            size = sum(r["sizes"][i] for r, i in zip(rows, bits, strict=True))
            if size <= limit:
                feasible.append(sum(r["ns"][i] for r, i in zip(rows, bits, strict=True)))
        self.assertFalse(fit._select(rows, limit))
        self.assertEqual(sum(r["ns"][r["picked"]] for r in rows), min(feasible))
        with patch.object(fit, "MAX_STATES", 2):
            self.assertTrue(fit._select(rows, limit))
            self.assertLessEqual(sum(r["sizes"][r["picked"]] for r in rows), limit)
        with self.assertRaises(ACAError):
            fit._select(rows, 1)


class Compact(Fixtures):
    def test_live_plan_and_stream(self):
        (self.src / "a.txt").write_bytes(text())
        p = self.plan(compact=True, sample_mib=1)
        self.assertTrue(p["compact"] and p["auto"] and p["routes"]["text"]["words"])
        with self.assertRaises(ACAError):
            check_plan(dict(p, compact=False))
        with self.assertRaises(ACAError):
            self.plan(compact=1)
        with self.assertRaises(ACAError):
            self.plan(compact=True, mode="analyze")
        result = pack([self.src], self.archive, p)
        self.assertEqual(self.archive.read_bytes()[:8], solid.MAGIC9)
        self.assertIn("word-zstd-22", result["chosen_codecs"])
        self.assertTrue(read_archive(self.archive)["verified"])
        self.restore(decoder="stream")
        self.assertMatches(self.src)
        self.assertTrue(parser().parse_args(["plan", "folder", "--compact"]).compact)

    def test_fit_same_source_and_budget(self):
        (self.src / "a.txt").write_bytes(text())
        (self.src / "b.txt").write_bytes(text(75))
        a, b = self.home / "left.aca", self.home / "right.aca"
        for deep, archive in [(False, a), (True, b)]:
            p = self.plan(
                compact=True,
                deep=deep,
                goal="smallest" if deep else "balanced",
                file_frames=True,
                sample_mib=1,
            )
            pack([self.src], archive, p)
        bound = min(a.stat().st_size, b.stat().st_size)
        with self.assertRaises(ACAError):
            fit.fit([(a, b, self.archive)], 1)
        self.assertFalse(self.archive.exists())
        r = fit.fit([(a, b, self.archive)], bound)
        self.assertLessEqual(r["archive_bytes"], bound)
        self.assertEqual(len(r["choices"]), 2)
        with self.assertRaises(ACAError):
            fit.fit([(a, b, self.archive)], bound)
        with patch.object(rules, "kernels", None):
            self.restore()
        self.assertMatches(self.src)
        with self.assertRaises(ACAError):
            fit.fit([(a, b, self.home / "x"), (a, b, self.home / "x")], 2 * bound)

    def test_mismatch_and_cancellation(self):
        a, b = self.home / "a.aca", self.home / "b.aca"
        for i, f in enumerate((a, b)):
            (self.src / "doc.txt").write_bytes(b"hello world" * 500 + bytes([i]))
            pack([self.src], f, self.plan(compact=True, sample_mib=1))
        with self.assertRaises(ACAError):
            fit.fit([(a, b, self.archive)], 65536)
        stop = Monitor()
        stop.stop.set()
        with self.assertRaises(Cancelled):
            fit.fit([(a, a, self.archive)], 65536, stop)
        b.write_bytes(a.read_bytes()[:-1] + bytes([a.read_bytes()[-1] ^ 1]))
        with self.assertRaises(ACAError):
            fit.fit([(a, b, self.archive)], 65536)
        self.assertFalse(self.archive.exists())

    def test_group_limits_on_shared_extents(self):
        from .test_long_range import multi

        body, expected = multi()
        self.archive.write_bytes(body)
        for count in (True, 0, -1, 9, 2.5):
            with self.assertRaises(ACAError):
                read_archive(self.archive, group_workers=count)
        self.assertEqual(read_archive(self.archive, group_workers=1)["max_in_flight"], 1)
        for cmd, args in (("restore", ["out"]), ("verify", [])):
            options = parser().parse_args([cmd, "in.aca", *args, "--group-workers", "8"])
            self.assertEqual(options.group_workers, 8)
        details = self.restore(group_workers=8, memory_mib=1280)
        self.assertEqual(details["group_workers"], 8)
        self.assertEqual(details["max_in_flight"], 7)
        self.assertEqual((self.dest / "t" / "target").read_bytes(), expected)
        self.assertEqual((self.dest / "t" / "other").read_bytes(), bytes([6, 6]))

    def test_workspace_fit_scope(self):
        self.dest.mkdir()
        (self.src / "a.txt").write_bytes(b"compact\n" * 1000)
        ws = Workspace(self.src, self.dest)
        with self.assertRaises(ACAError):
            ws.fit(Monitor(), "a.aca", "a.aca", "out.aca", 10000)
        ws = Workspace(self.src, self.dest, allow_write=True)
        self.assertTrue(ws.status()["fit"] and ws.status()["compact"])
        result = ws.measure(Monitor(), "plan", ["."], compact=True, sample_mib=1)
        ws.create(Monitor(), result["plan_id"], "a.aca", 1)
        with self.assertRaises(ACAError):
            ws.fit(Monitor(), "a.aca", "a.aca", "../out.aca", 10000)
        self.assertTrue(ws.fit(Monitor(), "a.aca", "a.aca", "out.aca", 10000)["verified"])
