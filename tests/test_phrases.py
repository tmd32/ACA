"""Independent AC18 wire examples, dual-reader rejection and archive tests."""

import copy
import hashlib
import random
import struct
import unittest
from compression import zstd
from unittest.mock import patch

from aca import fit, lexicon, phrases, routing, rules, solid
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import ACAError
from aca.planner import check_plan
from tests.test_engine import Fixtures
from tests.test_notation import program
from tests.test_signal_text import articles

K = rules.kernels
ENCODE = hasattr(K, "encode_phrases")


def wire(events, width=10):
    """Build a one-context test stream without using the production encoder."""
    model = bytearray(phrases.MODEL_BYTES)
    codes = {}
    sequence = []
    extra = 0
    used = 0
    for event in events:
        if isinstance(event, int):
            sequence.append((event, None))
            continue
        length, distance = event
        low = (length + 2).bit_length() - 3
        group = low * 4 + ((length + 2) >> low) - 4
        off = distance.bit_length()
        sequence.append((256 + group, off))
        extra |= ((length + 2) % (1 << low)) << used
        used += low
        if off:
            extra |= (distance ^ (1 << (off - 1))) << used
            used += off - 1

    def row(offset, symbols, bits):
        symbols = sorted(set(symbols))
        total = 1 << bits
        for i, symbol in enumerate(symbols):
            start = total * i // len(symbols)
            freq = total * (i + 1) // len(symbols) - start
            struct.pack_into("<H", model, offset + 2 * symbol, freq)
            codes[offset, symbol] = freq, start, bits

    def offset(group):
        return 65536 + 2 * (256 * 285 + group * 27)

    row(65536, (x for x, _ in sequence), width)
    for group in range(29):
        row(offset(group), (d for x, d in sequence if x == 256 + group), 10)
    states = [1 << 32] * 3
    stacks = [bytearray() for _ in states]

    def write(lane, code):
        f, a, b = code
        x = states[lane]
        if x >= f * (1 << (64 - b)):
            stacks[lane] += struct.pack("<I", x & 0xFFFFFFFF)
            x >>= 32
        div, rem = divmod(x, f)
        states[lane] = (div << b) + rem + a

    for i in reversed(range(len(sequence))):
        x, d = sequence[i]
        write(i % 2, codes[65536, x])
        if d is not None:
            write(2, codes[offset(x - 256), d])
    data = (
        struct.pack("<4I", *(len(stack) // 4 for stack in stacks), used)
        + extra.to_bytes((used + 7) // 8, "little")
        + struct.pack("<3Q", *states)
        + b"".join(stacks)
    )
    return bytes(model), data


def fixed():
    prefix = b"\x01\x00\x00\x00alpha\x00\x05"
    events = [*prefix, (512, 1), (510, 0), (2, 0)]
    model, body = wire(events)
    text = b" ".join([b"alpha"] * 1025)
    return model, body, len(prefix) + 1024, text


def wrap(model, body, n, bits=10, layout=phrases.WORDS, head=b""):
    packed = zstd.compress(model, level=4)
    return bytes([layout]) + head + struct.pack("<IBI", n, bits, len(packed)) + packed + body


def stories(n=125000):
    rng = random.Random(283)
    letters = [bytes([c]) for c in range(97, 123)]
    words = [b"".join(rng.choices(letters, k=rng.randrange(3, 10))) for _ in range(2000)]
    weights = [1 / (1 + i) ** 0.82 for i in range(len(words))]
    return b" ".join(rng.choices(words, weights=weights, k=n))


class PhraseReader(unittest.TestCase):
    def check(self, model, body, n, bits, expected=None):
        if expected is None:
            with self.assertRaises(ACAError):
                phrases._decode(model, body, n, bits)
            if hasattr(K, "unphrases"):
                with self.assertRaises(ValueError):
                    K.unphrases(model, body, n, bits)
        else:
            self.assertEqual(phrases._decode(model, body, n, bits), expected)
            if hasattr(K, "unphrases"):
                self.assertEqual(K.unphrases(model, body, n, bits), expected)

    def test_states_and_length_boundaries(self):
        for bits in (9, 10, 11):
            literals = bytes(range(256)) * 3
            events = [*literals]
            original = bytearray(literals)
            for length in (3, 4, 5, 6, 9, 10, 13, 14, 29, 30, 63, 127, 254, 509, 510, 512, 2):
                distance = 515 if length > 2 else 0
                events.append((length, distance))
                original += original[-515:][:length]
            self.check(*wire(events, bits), len(original), bits, bytes(original))

    def test_reference_word_frame(self):
        model, body, n, text = fixed()
        frame = wrap(model, body, n)
        self.assertEqual(phrases.inverse(frame, len(text)), text)
        digest = hashlib.sha256(text).digest()
        for direct in (True, False):
            self.assertEqual(
                solid.expand(solid.PHRASES, frame, len(text), digest, wide=True, direct=direct),
                text,
            )
            with self.assertRaises(ACAError):
                solid.expand(solid.PHRASES, frame, len(text), bytes(32), wide=True, direct=direct)
        with self.assertRaises(ACAError):
            solid.expand(solid.PHRASES, frame, len(text), digest)
        self.assertLess(solid.METHOD_LIMIT[solid.MAGIC17], solid.PHRASES)
        self.assertGreaterEqual(solid.METHOD_LIMIT[solid.MAGIC18], solid.PHRASES)

    def test_invalid_events(self):
        for stream, n in (
            ([42, (4, 0)], 5),  # repeat before the first distance
            ([42, (4, 2)], 5),  # distance out of history
            ([42, (2, 1), (2, 0)], 5),  # two-byte copies require a repeat
            ([42, (5, 1)], 5),  # room for four
            ([42, (513, 1)], 514),
        ):
            with self.subTest(stream=stream):
                self.check(*wire(stream), n, 10)
        table, payload = wire([42, (5, 1)])
        self.check(table, payload, 6, 10, b"*" * 6)
        for bits in (8, 12):
            self.check(table, payload, 6, bits)
        for n in (0, 4, phrases.MAX_TOKENS + 1):
            self.check(table, payload, n, 10)

    def test_short_tables_and_unused_contexts(self):
        model, body, n, _ = fixed()
        for bad in (model[:-1], model + b"x", bytes(len(model)), b"\x01" + model[1:]):
            self.check(bad, body, n, 10)
        for pos, value in ((65536, 65535), (65536 + 570, 1), (len(model) - 2, 1025)):
            bad = bytearray(model)
            struct.pack_into("<H", bad, pos, value)
            self.check(bytes(bad), body, n, 10)

    def test_padding_lengths_and_termination(self):
        model, body = wire([65, (6, 1)])
        self.assertEqual(phrases.COUNTS.unpack_from(body)[-1], 1)
        self.check(model, body, 7, 10, b"A" * 7)
        for bad in (
            b"",
            body[:39],
            body[:-1],
            body + b"X",
            body[:16] + b"\x80" + body[17:],
            body[:12] + bytes(4) + body[16:],
            body[:12] + struct.pack("<I", 0xFFFFFFFF) + body[16:],
            body[:12] + struct.pack("<I", 2) + body[16:],
            body[:17] + bytes(8) + body[25:],
            body[:-1] + b"\xff",
            struct.pack("<I", 1) + body[4:] + bytes(4),
            struct.pack("<I", 0xFFFFFFFF) + body[4:],
        ):
            self.check(model, bad, 7, 10)
        table, payload = wire(list(range(256)) * 4)
        self.check(
            table,
            struct.pack("<I", 0)
            + payload[4:40]
            + payload[40 + 4 * phrases.U32.unpack_from(payload)[0] :],
            1024,
            10,
        )

    def test_body_model_and_wrapper_limits(self):
        model, body, n, text = fixed()
        frame = wrap(model, body, n)
        length = struct.unpack_from("<I", frame, 6)[0]
        start = 10 + length
        digest = hashlib.sha256(text).digest()
        for bad in (
            frame[:1],
            frame[:-1],
            frame + b"X",
            b"\x03" + frame[1:],
            frame[:5] + b"\x08" + frame[6:],
            frame[:5] + b"\x0c" + frame[6:],
            frame[:6] + struct.pack("<I", length + 1) + frame[10:start] + b"x" + body,
            frame[:6] + struct.pack("<I", 1 << 30) + frame[10:],
            frame[:1] + struct.pack("<I", len(text)) + frame[5:],
            wrap(model + b"x", body, n),
            wrap(model, body, n, layout=phrases.TAGGED, head=bytes(4)),
            wrap(model, body, n, layout=phrases.NOTATION, head=bytes(17)),
            wrap(bytes(len(model)), body, n),
        ):
            with self.subTest(size=len(bad), prefix=bad[:10]):
                with self.assertRaises(ACAError):
                    phrases.inverse(bad, len(text))
                for direct in (True, False):
                    with self.assertRaises(ACAError):
                        solid.expand(
                            solid.PHRASES, bad, len(text), digest, wide=True, direct=direct
                        )

    def test_valid_change_needs_outer_checksum(self):
        model, body, n, text = fixed()
        frame = wrap(model, body, n)
        changed = text.replace(b"alpha", b"omega")
        other = [*b"\x01\x00\x00\x00omega\x00\x05", (512, 1), (510, 0), (2, 0)]
        changed_frame = wrap(*wire(other), n)
        self.assertNotEqual(changed_frame, frame)
        self.assertEqual(phrases.inverse(changed_frame, len(text)), changed)
        with self.assertRaises(ACAError):
            solid.expand(
                solid.PHRASES, changed_frame, len(text), hashlib.sha256(text).digest(), wide=True
            )


@unittest.skipUnless(ENCODE, "AC18 native encoder")
class PhraseEncoder(unittest.TestCase):
    def test_coder_bounds(self):
        for data, bits, active in (
            (bytes(4), 10, 96),
            (bytes(8), 12, 96),
            (bytes(8), 8, 96),
            (bytes(8), 9, 63),
            (bytes(8), 11, 257),
        ):
            with self.assertRaises(ValueError):
                K.encode_phrases(data, bits, active)

    def test_lengths_and_models(self):
        rng = random.Random(234)
        for i, n in enumerate((5, 6, 64, 513, 1024, 8193, 32767, 32768, 67581)):
            bits, active = 9 + i % 3, (64, 96, 256)[i % 3]
            for raw in (b"t" * n, rng.randbytes(n), (b"abca" * n)[:n]):
                with self.subTest(n=n, bits=bits, head=raw[:4]):
                    table, body = K.encode_phrases(raw, bits, active)
                    self.assertEqual(phrases._decode(table, body, n, bits), raw)
                    self.assertEqual(K.unphrases(table, body, n, bits), raw)
                    if n >= 32768:
                        self.assertLess(max(table[:65536]), active)

    def test_deterministic_across_repeated_calls(self):
        data = stories(16000)
        first = K.encode_phrases(data, 10, 96)
        self.assertEqual(first, K.encode_phrases(data, 10, 96))

    def test_all_layouts(self):
        seen = set()
        for source in (articles(1050), program(1250)):
            inputs = [(phrases.WORDS, b"", source)]
            for kind, _, head, raw, _ in routing._text_layouts(source):
                layout = phrases.TAGGED if kind == solid.TAGGED_ZSTD else phrases.NOTATION
                inputs.append((layout, head, raw))
            for layout, head, raw in inputs:
                tokens = lexicon.transform(raw)
                self.assertIsNotNone(tokens)
                model, body = K.encode_phrases(tokens, 10, 96)
                frame = wrap(model, body, len(tokens), layout=layout, head=head)
                seen.add(layout)
                digest = hashlib.sha256(source).digest()
                self.assertEqual(phrases.inverse(frame, len(source)), source)
                for direct in (True, False):
                    self.assertEqual(
                        solid.expand(
                            solid.PHRASES, frame, len(source), digest, wide=True, direct=direct
                        ),
                        source,
                    )
                if layout == phrases.NOTATION:
                    self.assertEqual(
                        solid._extra_scratch(solid.PHRASES, frame, len(source)),
                        solid._numeric_reserve(head + b"x", len(source)),
                    )
        self.assertEqual(seen, {1, 2, 4})


class PhraseArchive(Fixtures):
    def setUp(self):
        super().setUp()
        self.source = stories()
        (self.src / "notes.txt").write_bytes(self.source)

    def test_plan_features_and_validation(self):
        self.assertEqual(
            parser().parse_args(["plan", "root", "--structure-feature", "phrases"]).features,
            ["phrases"],
        )
        for goal in ("fast", "balanced"):
            p = self.plan(optimize=True, goal=goal, sample_mib=1)
            self.assertNotIn("phrases", p["features"])
            self.assertNotIn("phrases", next(iter(p["routes"].values())))
        p = self.plan(features=["phrases"], goal="fast", sample_mib=1)
        self.assertNotIn("phrases", next(iter(p["routes"].values())))
        deep = self.plan(optimize=True, goal="smallest", sample_mib=1)
        self.assertIn("phrases", deep["features"])
        self.assertTrue(next(iter(deep["routes"].values()))["phrases"])
        for key, value in (("phrases", 1), ("phrases", False), ("goal", "fast"), ("kind", "json")):
            bad = copy.deepcopy(deep)
            next(iter(bad["routes"].values()))[key] = value
            with self.assertRaises(ACAError):
                check_plan(bad)
        with self.assertRaises(ACAError):
            check_plan(dict(deep, features=["records"]))

    def test_disabled_and_unavailable_encoder(self):
        p = self.plan(features=["phrases"], sample_mib=1)
        with patch.object(rules, "kernels", None):
            info = pack([self.src], self.archive, p)
            self.assertNotIn("phrases_ans", info["solid_methods"])
            self.assertEqual(self.archive.read_bytes()[:8], solid.MAGIC11)
            self.assertTrue(read_archive(self.archive)["verified"])

    @unittest.skipUnless(ENCODE, "AC18 native encoder")
    def test_full_archive_and_bad_header(self):
        p = self.plan(features=["phrases"], sample_mib=1)
        result = pack([self.src], self.archive, p, pack_memory_mib=4, workers=2)
        self.assertEqual(result["solid_methods"], {"phrases_ans": 1})
        stats = result["optimization_trials"]["phrases"]
        self.assertGreater(stats["saved_vs_previous_bytes"], 0)
        self.assertGreater(stats["model_bytes"], 0)
        self.assertEqual(stats["selected_groups"], 1)
        data = self.archive.read_bytes()
        self.assertEqual(data[:8], solid.MAGIC18)
        self.assertTrue(read_archive(self.archive, decoder="stream", memory_mib=1)["verified"])
        with patch.object(rules, "kernels", None):
            self.assertTrue(read_archive(self.archive)["verified"])
        self.assertTrue(
            self.restore(member=self.src.name + "/notes.txt", group_workers=2)["verified"]
        )
        self.assertMatches(self.src)
        prefix = solid.MAGIC17 + data[8:-32]
        self.archive.write_bytes(prefix + hashlib.sha256(prefix).digest())
        with self.assertRaises(ACAError):
            read_archive(self.archive)

    @unittest.skipUnless(ENCODE, "AC18 native encoder")
    def test_fit_combines_legacy_and_phrases(self):
        newer = self.home / "new"
        for target, features in ((self.archive, ["records"]), (newer, ["phrases"])):
            p = self.plan(features=features, optimize=True, sample_mib=1)
            pack([self.src], target, p)
        self.assertLess(newer.stat().st_size, self.archive.stat().st_size)
        for i, pair in enumerate(((self.archive, newer), (newer, self.archive))):
            out = self.home / f"fit-{i}"
            result = fit.fit([(*pair, out)], newer.stat().st_size, group_workers=2, memory_mib=1)
            self.assertTrue(result["verified"])
            self.assertEqual(out.read_bytes()[:8], solid.MAGIC18)

    @unittest.skipUnless(ENCODE, "AC18 native encoder")
    def test_decline_a_larger_candidate(self):
        route = dict(kind="text", words=True, optimize=True, goal="balanced", codecs=["zstd-22"])
        baseline = routing.compress(self.source, None, False, None, route)
        with patch.object(phrases, "propose", return_value=(bytes(len(baseline[1]) - 1), {})):
            trial = routing.compress(self.source, None, False, None, dict(route, phrases=True))
        self.assertEqual(trial, baseline)
        self.assertIsNone(phrases.propose((0, self.source, 0), len(self.source), "smallest", K))
        self.assertIsNone(phrases.propose(baseline, len(self.source), "fast", K))
