"""Check word pipelines, strict frame validation and worker/memory admission."""

import hashlib
import unittest
from compression import zstd
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import patch

from aca import alphabets, archive, fit, lexicon, phrases, routing, rules, solid, tagged
from aca.core import BLOCK, ACAError
from tests.test_engine import Fixtures
from tests.test_notation import create, program
from tests.test_signal_text import articles

K = rules.kernels
AVAILABLE = hasattr(K, "pipeline_frame")


def make_tokens():
    # Many chunk boundaries. Shift the 255-byte literal across the end of a
    # publication window and force initial and all-capitals markers.
    header = lexicon.HEAD.pack(1) + b"elephant\0"
    word = lexicon.symbol(0)
    data = bytearray(header)
    plain = bytearray()
    for j, gap in enumerate((1, 8, 145, 256, 271)):
        n = (j + 1) * (128 << 10) - len(data) - gap
        data.extend(word * n)
        plain.extend(b"elephant " * n)
        plain.pop()
        data.extend(b"\0\xff" + bytes(range(255)))
        plain.extend(bytes(range(255)))
        data.extend(b"\x01" + word + b"\x02" + word + b".")
        plain.extend(b"Elephant ELEPHANT.")
    return bytes(data), bytes(plain)


class PipelineChoice(unittest.TestCase):
    def test_worker_and_memory_limits(self):
        group = (0, BLOCK, 32 * BLOCK, solid.WORD_ZSTD, b"")
        more = (0, 2 * BLOCK, 32 * BLOCK, solid.PHRASES, b"")
        groups = {7: group, 4: more}
        fake = SimpleNamespace(word_frame=1, phrase_frame=1, pipeline_frame=1)
        with patch.object(rules, "kernels", fake):
            choose = solid._pipeline_slots
            self.assertEqual(choose(groups, 2, 0, "auto"), {})
            self.assertEqual(choose(groups, 3, 0, "auto", preparing=True), {})
            self.assertEqual(choose(groups, 3, 0, "auto"), {4: 33 * BLOCK})
            self.assertEqual(choose(groups, 5, 0, "auto"), {4: 33 * BLOCK, 7: 33 * BLOCK})
            self.assertEqual(choose(groups, 5, 1, "native"), {})
            self.assertEqual(choose(groups, 6, 0, "stream"), {})
            self.assertEqual(choose({3: (0, 1, 4096, solid.WORD_ZSTD, b"")}, 4, 0, "auto"), {})
            self.assertEqual(choose({3: (0, 1, 32 * BLOCK, solid.XZ, b"")}, 4, 0, "auto"), {})
            direct, charge = solid._dispatch(32 * BLOCK, BLOCK, solid.WORD_ZSTD, True, 0, "auto")
            self.assertTrue(direct)
            threshold = charge + 33 * BLOCK
            self.assertEqual(choose({7: group}, 2, threshold - 1, "auto"), {})
            self.assertEqual(choose({7: group}, 2, threshold, "auto"), {7: 33 * BLOCK})
        with patch.object(rules, "kernels", None):
            self.assertEqual(solid._pipeline_slots(groups, 6, 0, "auto"), {})

    def test_size_cutoffs(self):
        fake = SimpleNamespace(
            pipeline_frame=1,
            word_frame=1,
            phrase_frame=1,
            notation_frame=1,
            utf8_frame=1,
            alphabet_frame=1,
            units16_frame=1,
        )
        with patch.object(rules, "kernels", fake):
            for kind, bound in (
                (solid.PHRASES, BLOCK // 2),
                (solid.WORD_ZSTD, BLOCK),
                (solid.NOTATION_ZSTD, BLOCK),
                (solid.WORD_LZMA, BLOCK // 2),
                (solid.UTF8_ZSTD, BLOCK),
                (solid.ALPHABET_ZSTD, BLOCK),
                (solid.UNITS16_ANS, BLOCK),
                (solid.ALPHABET_ANS, BLOCK),
            ):
                for n in (bound - 1, bound):
                    choice = solid._pipeline_slots({91: (0, n // 3, n, kind, b"")}, 2, 0, "auto")
                    self.assertEqual(choice, {} if n < bound else {91: n + BLOCK})

    def test_serial_fallback_and_checksum(self):
        data = program()
        kind, frame = create(data)
        calls = []

        def unavailable(*args):
            calls.append(args[:2])
            return None

        mock = SimpleNamespace(pipeline_frame=unavailable, notation_frame=lambda *a: data)
        digest = hashlib.sha256(data).digest()
        with patch.object(rules, "kernels", mock):
            counts = []
            result = solid.expand(
                kind, frame, len(data), digest, wide=True, telemetry=counts, pipeline=True
            )
            self.assertEqual(result, data)
            self.assertEqual(calls, [(4, 1)])
            self.assertEqual(counts, ["native_notation_zstd"])
            with self.assertRaises(ACAError):
                solid.expand(kind, frame, len(data), b"x" * 32, wide=True, pipeline=True)


@unittest.skipUnless(AVAILABLE, "Needs extended native word pipelines")
class TextPipeline(Fixtures):
    def compare(self, layout, codec, frame, plain):
        method = {
            1: K.word_frame,
            2: K.tagged_frame,
            4: K.notation_frame,
            5: K.phrase_frame,
            6: K.utf8_frame,
            7: K.units16_frame,
            8: K.alphabet_frame,
        }[layout]
        self.assertEqual(method(codec, frame, len(plain)), plain)
        self.assertEqual(K.pipeline_frame(layout, codec, frame, len(plain)), plain)
        for broken in (frame[:-1], frame + b"!", b""):
            with self.assertRaises(ValueError):
                K.pipeline_frame(layout, codec, broken, len(plain))

    def test_plain_and_entropy(self):
        tokens, plain = make_tokens()
        self.assertEqual(lexicon.inverse(tokens, len(plain)), plain)
        for name, tag in [("zstd-6", 1), ("lzma2-text", 2)]:
            self.compare(1, tag, routing.frame(tokens, name), plain)
        packed, _ = phrases.encode_tokens(tokens, "balanced", K.encode_phrases)
        self.compare(5, 3, bytes([phrases.WORDS]) + packed, plain)

    def test_rank_prefix_and_odd_unit_tails(self):
        # A scalar table can itself be larger than a publication window.
        wide = "".join(chr(0x10000 + i) for i in range(34000)).encode()
        dense = "압축하고 복원하는 과정에서 문자가 바뀌면 안 됩니다.\n".encode()
        short = b"".join(i.to_bytes(2, "little") for i in range(128))
        compact = (short * 2048)[: 2 * ((2 << 17) - 258)]
        codes = b"".join(i.to_bytes(2, "little") for i in range(1025))
        units = (short * 128 + codes) * 16
        for name, layout, raw in (
            ("utf8", 6, wide * 3 + dense * 9500),
            ("utf8", 6, dense * 13000),
            ("utf8", 6, dense * 4603),
            ("units16", 7, compact + b"\xa9"),
            ("units16", 7, units),
            ("units16", 7, units + b"\xff"),
        ):
            tokens = getattr(K, "encode_" + name)(raw)
            self.assertIsNotNone(tokens)
            header, stream, _ = alphabets.project(tokens, name, len(raw), K)
            for key, prefix, decoded in ((layout, b"", tokens), (8, header, stream)):
                with self.subTest(name=name, key=key, bytes=len(raw)):
                    checksum = zstd.CompressionParameter.checksum_flag
                    frame = prefix + zstd.compress(decoded, options={checksum: 1})
                    self.compare(key, 1, frame, raw)
                    bad = frame[:-1] + bytes([frame[-1] ^ 1])
                    with self.assertRaises(ValueError):
                        K.pipeline_frame(key, 1, bad, len(raw))
                    if len(raw) < 600000 and (layout == 6 or len(raw) % 2):
                        packed, _ = phrases.encode_tokens(decoded, "balanced", K.encode_phrases)
                        self.compare(key, 3, prefix + packed, raw)

    def test_public_dispatch_for_ranks(self):
        raw = "모든 글자와 0123 😀 ".encode() * 14000
        tokens = K.encode_utf8(raw)
        side, body, _ = alphabets.project(tokens, "utf8", len(raw), K)
        for kind, frame in (
            (solid.UTF8_ZSTD, zstd.compress(tokens)),
            (solid.ALPHABET_ZSTD, side + zstd.compress(body)),
        ):
            seen = []
            output = solid.expand(
                kind,
                frame,
                len(raw),
                hashlib.sha256(raw).digest(),
                wide=True,
                pipeline=True,
                telemetry=seen,
            )
            self.assertEqual(output, raw)
            self.assertEqual(seen, ["native_pipeline_" + solid.METHODS[kind]])
            with self.assertRaises(ACAError):
                solid.expand(kind, frame, len(raw), b"0" * 32, wide=True, pipeline=True)
            for direct in (False, True):
                seen.clear()
                self.assertEqual(
                    solid.expand(
                        kind,
                        frame,
                        len(raw),
                        hashlib.sha256(raw).digest(),
                        wide=True,
                        pipeline=False,
                        telemetry=seen,
                        direct=direct,
                    ),
                    raw,
                )
                self.assertFalse(seen[0].startswith("native_pipeline_"))

    def test_rank_table_validation(self):
        for index, tokens in ((6, b"\0" * 100), (7, b"\xff" * 20), (8, b"\0" * 50)):
            with self.assertRaises(ValueError):
                K.pipeline_frame(index, 1, zstd.compress(tokens), 2048)
        for key, codec in ((6, 2), (7, 2), (8, 2), (9, 1)):
            with self.assertRaises(ValueError):
                K.pipeline_frame(key, codec, b"frame", 2048)

    def test_dictionary_boundaries_and_final_checks(self):
        # The dictionary crosses more than two publication windows. Include
        # the smallest and largest IDs of all three word index widths.
        word = b"background"
        offsets = (0, 63, 64, 64 + lexicon.DOUBLE - 1, 64 + lexicon.DOUBLE, lexicon.LIMIT - 1)
        codes = [lexicon.symbol(i) for i in offsets]
        pattern = b"".join(codes) + b"!\r\n"
        phrase = b" ".join([word] * len(codes)) + b"!\r\n"
        dictionary = lexicon.HEAD.pack(lexicon.LIMIT) + (word + b"\0") * lexicon.LIMIT
        tokens = dictionary + pattern * 29000
        plain = phrase * 29000
        checksum = zstd.CompressionParameter.checksum_flag
        frame = zstd.compress(tokens, options={checksum: 1})
        self.compare(1, 1, frame, plain)
        # A final checksum can fail after the consumer has done real work.
        broken = frame[:-1] + bytes([frame[-1] ^ 1])
        for size in (len(plain), len(plain) - 1, len(plain) + 1):
            with self.assertRaises(ValueError):
                K.pipeline_frame(1, 1, broken, size)
        for size in (len(plain) - 1, len(plain) + 1):
            with self.assertRaises(ValueError):
                K.pipeline_frame(1, 1, frame, size)
        self.assertEqual(K.pipeline_frame(1, 1, frame, len(plain)), plain)

    def test_outer_layouts_and_concurrent_calls(self):
        xml = articles(3700)
        source = tagged.transform(xml)[0]
        tokens = lexicon.transform(source)
        cases = []
        for name, tag in [("zstd-6", 1), ("lzma2-text", 2)]:
            frame = tagged.LENGTH.pack(len(source)) + routing.frame(tokens, name)
            cases.append((2, tag, frame, xml))
            for raw, isxml in [(program(3000), False), (xml, True)]:
                _, frame = create(raw, xml=isxml, codec=name)
                cases.append((4, tag, frame, raw))
        for args in cases:
            self.compare(*args)
        with ThreadPoolExecutor(4) as pool:
            jobs = [
                pool.submit(K.pipeline_frame, layout, codec, data, len(expected))
                for layout, codec, data, expected in cases * 2
            ]
            for job, (_, _, _, expected) in zip(jobs, cases * 2, strict=True):
                self.assertEqual(job.result(timeout=30), expected)

    def test_early_and_late_failure(self):
        tokens, plain = make_tokens()
        for bad in (
            b"\0" * 6 + tokens[6:],
            tokens + b"\0",
            tokens + b"\x01",
            tokens[:200000] + b"\x03" + tokens[200001:],
        ):
            with self.assertRaises(ValueError):
                K.pipeline_frame(1, 1, routing.frame(bad, "zstd-3"), len(plain))
        valid = routing.frame(tokens, "zstd-6")
        for args in ((3, 1), (5, 1), (1, 3), (0, 1), (-1, 2), (8, 2)):
            with self.assertRaises(ValueError):
                K.pipeline_frame(*args, valid, len(plain))
        with self.assertRaises((ValueError, TypeError)):
            K.pipeline_frame(1, 1, bytearray(valid), len(plain))
        self.assertEqual(K.pipeline_frame(1, 1, valid, len(plain)), plain)

    def test_archive_scheduler_and_fit(self):
        raw = program()
        (self.src / "code.c").write_bytes(raw)
        policy = self.plan(optimize=True, deep=True, goal="smallest", sample_mib=1)
        report = archive.pack([self.src], self.archive, policy)
        self.assertEqual(report["optimization_trials"]["notation"]["selected_groups"], 1)
        with patch.object(solid, "_PIPE_MIN", 1):
            one = archive.read_archive(self.archive, group_workers=1)
            tiny = archive.read_archive(self.archive, group_workers=4, memory_mib=1)
            self.assertEqual(one["pipelined_groups"], 0)
            self.assertEqual(tiny["pipelined_groups"], 0)
            result = self.restore(group_workers=2, memory_mib=512, decoder="native")
            self.assertEqual(result["pipelined_groups"], 1)
            self.assertEqual(result["max_in_flight"], 1)
            self.assertGreater(
                result["peak_estimated_workspace_bytes"], one["peak_estimated_workspace_bytes"]
            )
            self.assertMatches(self.src)
            fresh = self.home / "paired.aca"
            session = fit.fit(
                [(self.archive, self.archive, fresh)], self.archive.stat().st_size, group_workers=2
            )
            self.assertEqual(fresh.read_bytes(), self.archive.read_bytes())
            self.assertEqual(
                session["choices"][0]["workspace_bytes"][0],
                result["peak_estimated_workspace_bytes"],
            )
