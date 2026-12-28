"""Regression tests for 0.11 encoder decisions and ACA9 compatibility."""

import hashlib
import random
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from aca import lexicon, routing, rules, solid
from aca.archive import pack
from aca.cli import parser
from aca.core import BLOCK, Monitor
from aca.planner import check_plan

from .test_engine import Fixtures

K = rules.kernels


@unittest.skipUnless(hasattr(K, "encode_words"), "Build optional 0.11 kernels")
class NativeWords(unittest.TestCase):
    def compare(self, data):
        encoded = K.encode_words(data, lexicon.LIMIT)
        self.assertEqual(encoded, lexicon._transform(data))
        if encoded:
            self.assertEqual(lexicon.inverse(encoded, len(data)), data)
            self.assertEqual(K.unwords(encoded, len(data)), data)
        return encoded

    def test_cases_spacing_escapes_and_ties(self):
        rng = random.Random(41)
        words = [b"key" + bytes((97 + j // 26, 97 + j % 26)) + b"term" for j in range(220)]
        variants = [
            form for x in words for form in (x, x.upper(), x.title(), x[:2].upper() + x[2:])
        ]
        for i in range(4):
            blob = b" ".join(rng.choices(variants, k=5200))
            data = (
                blob
                + b"\t\r\n"
                + b"A  a " * 1200
                + b"z" * 49
                + b"\xff" * (254 + i)
                + bytes(range(256)) * 12
            )
            self.assertIsNotNone(self.compare(data))
        for data in [b"x" * 4096, b"\0" * (1 << 16), rng.randbytes(1 << 16)]:
            self.assertIsNone(self.compare(data))

    def test_all_symbol_widths_and_concurrent_groups(self):
        def word(i):
            return b"word" + bytes(97 + i // 26**k % 26 for k in range(4))

        group = b" ".join(word(i) for i in range(26000)) + b" "
        data = group * 6 + group.title() + b"a " * 8201
        v = self.compare(data)
        self.assertGreater(lexicon.HEAD.unpack_from(v)[0], lexicon.SINGLE + lexicon.DOUBLE)
        with ThreadPoolExecutor(4) as pool:
            for result in pool.map(lexicon.transform, [data] * 4):
                self.assertEqual(v, result)

    def test_unsupported_and_fallback(self):
        for src, n in [(b"small", 64), (b"x" * 4096, 0), (b"x" * 4096, 48001)]:
            with self.assertRaises(ValueError):
                K.encode_words(src, n)
        data = (
            b"alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau "
            * 512
        )
        with patch.object(rules, "kernels") as stub:
            stub.encode_words.side_effect = OverflowError()
            self.assertEqual(lexicon.transform(data), lexicon._transform(data))

    def test_hot_lookup_and_exceptions(self):
        words = [b"prefix" + bytes([97 + j // 26, 97 + j % 26]) for j in range(500)]
        head = lexicon.HEAD.pack(len(words)) + b"\0".join(words) + b"\0"
        body = b"".join(lexicon.symbol(i) for i in range(len(words))) * 260
        out = b" ".join(words * 260)
        self.assertGreater(len(out), BLOCK)
        self.assertEqual(K.unwords(head + body, len(out)), out)
        for bad in (b"\x00\x00", b"\x01\x20", b"\xff\xff\xff", b"\xfe\xff"):
            with self.assertRaises(ValueError):
                K.unwords(head + body[:7000] + bad + body[7000:], len(out))


class Decisions(Fixtures):
    def test_routing_and_explicit_limits(self):
        data = b"SQLite format 3\0" + b"\x10\x00" + bytes(15000)
        for deep in (False, True):
            route, _ = routing.select(
                [(0, data)],
                None,
                "smallest" if deep else "balanced",
                deep,
                None,
                Monitor(),
                compact=True,
            )
            self.assertEqual(route["group_mib"], 8)
            self.assertIn("lzma2-page", route["codecs"])
            routing.validate(route, False, compact=True)
        route, _ = routing.select([(0, data)], None, "balanced", False, 32, Monitor(), compact=True)
        self.assertEqual(route["group_mib"], 32)
        route, _ = routing.select([(0, data)], None, "balanced", False, None, Monitor())
        self.assertEqual(route["group_mib"], 32)
        self.assertNotIn("lzma2-page", route["codecs"])

    def test_96_mib_and_compatible_magic(self):
        (self.src / "novel.txt").write_bytes(b"small text\n" * 500)
        policy = self.plan(compact=True, group_mib=96)
        check_plan(policy)
        self.assertEqual(policy["group_mib"], 96)
        self.assertEqual(
            parser().parse_args(["plan", "src", "--compact", "--group-mib", "96"]).group_mib, 96
        )
        result = pack([self.src], self.archive, policy)
        self.assertEqual(result["word_shortcuts"], 0)
        self.assertEqual(self.archive.read_bytes()[:8], solid.MAGIC9)
        self.assertTrue(self.restore()["verified"])
        self.assertMatches(self.src)

    def test_sqlite_size_threshold(self):
        route = dict(kind="sqlite", group_mib=8, goal="balanced", codecs=["zstd-22", "lzma2-page"])
        for size, choice in [(89, solid.ZSTD), (88, solid.XZ), (72, solid.XZ)]:
            with patch.object(routing, "frame", side_effect=[bytes(100), bytes(size)]):
                k, _, _ = routing.compress(b"x" * 200, None, False, None, route)
                self.assertEqual(k, choice)

    def test_misleading_probe_retries_full_trial(self):
        route = dict(kind="text", group_mib=128, goal="balanced", codecs=["zstd-22"], words=True)
        data = b"q" * (16 * BLOCK)
        decision = {}
        with (
            patch.object(routing, "_word_probe", return_value=True),
            patch.object(lexicon, "transform", return_value=b"tokens") as tokenize,
            patch.object(routing, "frame", side_effect=[b"w" * 8096, b"z" * 500]) as frame,
        ):
            k, out, _ = routing.compress(data, None, False, None, route, decision)
        self.assertEqual((k, len(out)), (solid.ZSTD, 500))
        self.assertNotIn("skipped_plain", decision)
        self.assertEqual(frame.call_count, 2)
        self.assertEqual(tokenize.call_count, 1)

    def test_successful_shortcut_and_portable_decode(self):
        words = b"alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau "
        src = (words * ((16 * BLOCK) // len(words) + 1))[: 16 * BLOCK]
        tokens = b"\x01\0\0\0a\0"
        route = dict(kind="text", group_mib=128, goal="balanced", codecs=["zstd-22"], words=True)
        decision = {}
        with (
            patch.object(routing, "_word_probe", return_value=True),
            patch.object(lexicon, "transform", return_value=tokens),
            patch.object(routing, "frame", return_value=b"compressed") as frame,
        ):
            result = routing.compress(src, None, False, None, route, decision)
        self.assertTrue(decision["skipped_plain"])
        self.assertEqual(result[0], solid.WORD_ZSTD)
        self.assertEqual(frame.call_count, 1)
        raw = src[:120000]
        coded = lexicon.transform(raw)
        with patch.object(rules, "kernels", None):
            self.assertEqual(
                solid.expand(
                    solid.WORD_ZSTD,
                    routing.frame(coded, "zstd-22"),
                    len(raw),
                    hashlib.sha256(raw).digest(),
                    wide=True,
                ),
                raw,
            )


class Publication(Fixtures):
    def setUp(self):
        super().setUp()
        (self.src / "file.txt").write_bytes(b"stable bytes" * 2000)
        pack([self.src], self.archive, self.plan(compact=True, sample_mib=1))

    @staticmethod
    def sharing_error():
        exc = PermissionError("temporary directory access error")
        exc.winerror = 5
        return exc

    def test_windows_retry_and_intact_tree(self):
        from pathlib import Path

        original = Path.rename
        calls = []

        def once(p, d):
            calls.append((p, d))
            if len(calls) == 1:
                raise self.sharing_error()
            return original(p, d)

        with patch.object(Path, "rename", once):
            result = self.restore()
        self.assertEqual(result["publish_retries"], 1)
        self.assertEqual(calls[0], calls[1])
        self.assertMatches(self.src)

    def test_retry_checks_new_destination(self):
        from pathlib import Path

        from aca.core import ACAError

        def collide(p, d):
            d.mkdir()
            (d / "other").write_text("keep", encoding="utf8")
            raise self.sharing_error()

        with patch.object(Path, "rename", collide), self.assertRaises(ACAError):
            self.restore()
        self.assertEqual((self.dest / "other").read_text(encoding="utf8"), "keep")
        self.assertFalse(list(self.home.glob(".aca-*")))

    def test_no_retry_for_other_errors(self):
        from pathlib import Path

        error = PermissionError("not a sharing error")
        with (
            patch.object(Path, "rename", side_effect=error) as rename,
            self.assertRaises(PermissionError),
        ):
            self.restore()
        self.assertEqual(rename.call_count, 1)
        self.assertFalse(self.dest.exists())

    def test_retry_limit_and_cancellation(self):
        from pathlib import Path

        from aca.core import Cancelled

        monitor = Monitor()
        with (
            patch.object(Path, "rename", side_effect=self.sharing_error()) as rename,
            patch.object(monitor.stop, "wait", return_value=False),
            self.assertRaises(PermissionError),
        ):
            self.restore(monitor=monitor)
        self.assertEqual(rename.call_count, 6)
        self.assertFalse(self.dest.exists())

        def fail(*args):
            monitor.stop.set()
            raise self.sharing_error()

        with patch.object(Path, "rename", fail), self.assertRaises(Cancelled):
            self.restore(monitor=monitor)
        self.assertFalse(self.dest.exists())

    def test_many_small_file_writers(self):
        for i in range(405):
            (self.src / f"{i}.txt").write_bytes(f"independent {i}".encode())
        target = self.home / "many.aca"
        pack([self.src], target, self.plan(compact=True, sample_mib=1))
        from aca.archive import read_archive

        record = read_archive(target, mode="restore", destination=self.dest)
        self.assertEqual(
            record["selected_bytes"], sum(p.stat().st_size for p in self.src.iterdir())
        )
        self.assertMatches(self.src)


class SharedOutput(Fixtures):
    def layout(self, bad=False):
        from compression import zstd

        from .test_solid import file

        bodies = [bytes([i]) * 12345 for i in range(7)]
        page = b"D" + solid.U32.pack(1) + b"t" + file(b"t/bytes", sum(map(len, bodies)))
        for i, body in enumerate(bodies):
            page += b"S" + solid.SPAN.pack(i, 0, len(body))
        encoded = zstd.compress(page)
        data = solid.MAGIC9 + b"M" + solid.PAGE_HEAD.pack(len(page), len(encoded)) + encoded
        for i in (1, 5, 2, 4, 3, 0, 6):
            src = bodies[i]
            digest = bytes(32) if bad and i == 6 else hashlib.sha256(src).digest()
            data += b"G" + solid.GHEAD.pack(i, len(src), len(src), 0, digest) + src
        data += b"E"
        self.archive.write_bytes(data + hashlib.sha256(data).digest())
        return b"".join(bodies)

    def test_out_of_order_only_one_handle(self):
        from pathlib import Path

        expected = self.layout()
        opened = []
        original = Path.open

        def watch(path, *args, **kwargs):
            f = original(path, *args, **kwargs)
            if args and args[0] == "r+b":
                opened.append(f)
            return f

        with patch.object(Path, "open", watch):
            info = self.restore(group_workers=2)
        self.assertTrue(info["shared_output"])
        self.assertEqual(len(opened), 1)
        self.assertTrue(opened[0].closed)
        self.assertEqual((self.dest / "t" / "bytes").read_bytes(), expected)

    def test_small_queue_uses_existing_path(self):
        expected = self.layout()
        self.assertFalse(self.restore(group_workers=8)["shared_output"])
        self.assertEqual((self.dest / "t" / "bytes").read_bytes(), expected)

    def test_shared_writer_bounded_by_budget(self):
        rows = {i: [(1, i * 100, 0, 100)] for i in range(2)}
        groups = {i: (0, 100, 100, 0, bytes(32)) for i in range(2)}

        def target(budget):
            return solid._output_for_batches(
                rows, [None, self.dest], groups, True, budget, "auto", 4
            )

        self.assertIsNone(target(0))
        self.assertIsNone(target(200))
        self.assertIsInstance(target(199), solid._SharedOutput)
        rows[1].append((1, 200, 0, 100))
        self.assertIsNone(target(199))
        rows[1] = [(0, 0, 0, 100)]
        self.assertIsNone(target(199))

    def test_shared_writer_late_error(self):
        from aca.core import ACAError

        self.layout(bad=True)
        with self.assertRaises(ACAError):
            self.restore(group_workers=2)
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.home.glob(".aca-*")))

    def test_shared_writer_early_error(self):
        self.layout()
        with (
            patch.object(solid._SharedOutput, "write", side_effect=OSError("short")),
            self.assertRaises(OSError),
        ):
            self.restore(group_workers=2)
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.home.glob(".aca-*")))
