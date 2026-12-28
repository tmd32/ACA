"""Heterogeneous families and parallel writes to a few split files."""

import hashlib
import unittest
from compression import zstd
from pathlib import Path
from unittest.mock import patch

from aca import distant, routing, solid
from aca.core import BLOCK, ACAError, Monitor
from tests.test_engine import Fixtures
from tests.test_solid import file


class Routing(unittest.TestCase):
    def test_large_binary_cut_is_conditional(self):
        raw = b"\x01\x11\xff\x03" * 4096

        def select(total=130 * BLOCK, files=12, explicit=None, goal="balanced"):
            return routing.select(
                [(0, raw)],
                None,
                goal,
                False,
                explicit,
                Monitor(),
                compact=True,
                optimize=True,
                features=list(distant.FEATURES),
                total=total,
                files=files,
            )[0]

        self.assertEqual(select()["kind"], "binary")
        self.assertEqual(select()["group_mib"], 16)
        self.assertEqual(select(files=1)["group_mib"], 24)
        self.assertEqual(select(total=80 * BLOCK)["group_mib"], 24)
        self.assertEqual(select(explicit=32)["group_mib"], 32)
        self.assertEqual(select(goal="fast")["group_mib"], 24)
        self.assertEqual(select(files=1, goal="fast")["group_mib"], 64)

    def test_refuse_ineligible_groups(self):
        best = (solid.ZSTD, b"abc", 0)
        normal = dict(kind="binary", goal="balanced", codecs=["zstd-22"])
        with patch.object(routing, "_word_probe", side_effect=AssertionError("unexpected")):
            for raw, opts in [
                (b"x" * BLOCK, normal),
                (bytes(4 * BLOCK), normal),
                (b"a" * (4 * BLOCK), dict(normal, goal="fast")),
                (b"a" * (4 * BLOCK), dict(normal, codecs=["zstd-19"])),
            ]:
                self.assertIs(routing._mixed_text(raw, opts, best, {}, {}), best)

    def test_exact_full_frame_threshold(self):
        data = b"words " * 700000
        best = (solid.ZSTD, bytes(100), 0)
        route = dict(kind="binary", goal="balanced", codecs=["zstd-22"])

        def simulate(size):
            def encode(x, codec):
                return bytes(size if codec == "zstd-22" else 60 if x == b"encoded" else 100)

            decision = {}
            names = {}
            with (
                patch.object(routing, "_word_probe", return_value=True),
                patch.object(routing.lexicon, "transform", return_value=b"encoded"),
                patch.object(routing, "_text_layouts", return_value=[]),
                patch.object(routing, "frame", side_effect=encode),
                patch.object(routing, "_verified_text", side_effect=lambda x, w: w) as verify,
            ):
                result = routing._mixed_text(data, route, best, decision, names)
                if size > 97:
                    self.assertIs(result, best)
                    verify.assert_not_called()
                else:
                    self.assertEqual(result[0], solid.WORD_ZSTD)
                    self.assertEqual(names[id(result[1])], "word-zstd-22")
                    self.assertEqual(decision["refinement"]["mixed_groups"], 1)
                    verify.assert_called_once_with(data, result)

        simulate(97)
        simulate(98)


class SplitFiles(Fixtures):
    def layout(self, broken=False):
        chunk = BLOCK // 2
        parts = [(bytes((65 + i,)) * chunk, bytes((80 + i,)) * chunk) for i in range(3)]
        page = b"D" + solid.U32.pack(1) + b"t"
        for off, name in enumerate((b"a", b"b")):
            page += file(b"t/" + name, 3 * chunk)
            for i in range(3):
                page += b"S" + solid.SPAN.pack(i, chunk * off, chunk)
        page += file(b"t/owned", 7) + b"S" + solid.SPAN.pack(0, 5, 7)
        page += file(b"t/empty", 0)
        packed = zstd.compress(page)
        buf = bytearray(
            solid.MAGIC11 + b"M" + solid.PAGE_HEAD.pack(len(page), len(packed)) + packed
        )
        for i in (1, 2, 0):
            raw = b"".join(parts[i])
            digest = bytes(32) if broken and not i else hashlib.sha256(raw).digest()
            buf += b"G" + solid.GHEAD.pack(i, len(raw), len(raw), 0, digest) + raw
        buf += b"E"
        self.archive.write_bytes(buf + hashlib.sha256(buf).digest())
        return [b"".join(p[j] for p in parts) for j in (0, 1)]

    def test_multiple_handles_and_owner(self):
        expected = self.layout()
        opened = []
        fopen = Path.open

        def watch(p, *args, **kwargs):
            handle = fopen(p, *args, **kwargs)
            if args and args[0] == "r+b":
                opened.append(handle)
            return handle

        with patch.object(Path, "open", watch):
            info = self.restore(group_workers=3)
        self.assertTrue(info["shared_output"])
        self.assertEqual(len(opened), 2)
        self.assertTrue(all(x.closed for x in opened))
        for j, name in enumerate(("a", "b")):
            self.assertEqual((self.dest / "t" / name).read_bytes(), expected[j])
        self.assertEqual((self.dest / "t/empty").stat().st_size, 0)
        self.assertEqual((self.dest / "t/owned").read_bytes(), b"A" * 7)

    def test_interrupted_multi_file_restore_closes_handles(self):
        self.layout(True)
        opened = []
        fopen = Path.open

        def watch(p, *args, **kwargs):
            h = fopen(p, *args, **kwargs)
            if args and args[0] == "r+b":
                opened.append(h)
            return h

        with patch.object(Path, "open", watch), self.assertRaises(ACAError):
            self.restore(group_workers=1)
        self.assertTrue(opened)
        self.assertTrue(all(h.closed for h in opened))
        self.assertFalse(self.dest.exists())

    def test_range_and_handle_caps(self):
        paths = [self.dest] * 96

        def run(width, groups, size=BLOCK):
            rows = {j: [(i, j * size, 0, size) for i in range(width)] for j in range(groups)}
            return solid._shared_files(rows, paths)

        self.assertIsNotNone(run(2, 2))
        self.assertIsNone(run(1, 4))
        self.assertIsNone(run(33, 2))
        self.assertIsNone(run(3, 175))
        self.assertIsNone(run(2, 257))
        self.assertIsNone(run(96, 2))
        self.assertIsNone(run(2, 3, 100))
