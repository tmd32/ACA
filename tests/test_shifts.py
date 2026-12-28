"""Independent AC24 bitstreams and cross-reader checks."""

import copy
import hashlib
import random
import struct
import unittest
from collections import defaultdict
from compression import zstd
from unittest.mock import patch

from aca import archive, fit, routing, rules, shifts, solid
from aca.cli import parser
from aca.core import ACAError
from aca.planner import check_plan
from tests.test_engine import Fixtures

K = rules.kernels
ENCODE = hasattr(K, "shift_candidates")
NATIVE = hasattr(K, "unshifts")


def wire(tokens, history=0):
    """Independent writer using sets and actual lists for the recent values.

    Integers are original literal bytes. Triples contain length, distance
    (zero reuses the last one) and a modulo-256 shift. Use 256 for a
    deliberately encoded zero shift. Invalid references fill placeholders.
    """
    scale = 2048
    palette = bytes((17 * i + 29) % 256 for i in range(64))
    unused = bytes(x for x in range(256) if x not in palette)
    order = [bytes((11 * j + r) % 64 for j in range(64)) for r in range(256)]
    rows = (8 if history else 2) * 29
    dist = 65536 + 256 * 285 * 2
    deltas = dist + rows * 54 * 2
    model = bytearray(deltas + 4 * 256 * 2)
    model[:65536] = bytes(range(4)) * 16384
    model += palette + b"".join(order)
    values = bytearray()
    last = flag = low = bits = 0
    sequence = []
    symbols = defaultdict(set)

    def post(lane, table, code):
        sequence.append((lane, table, code))
        symbols[table].add(code)

    for i, token in enumerate(tokens):
        r = values[-1] % 4 if values else 0
        row = 65536 + 2 * r * 285
        if isinstance(token, int):
            boundary = len(values) // 32 * 32
            recent = set(values[max(0, boundary - 32) :])
            letters = [palette[j] for j in order[r]]
            alphabet = bytes(sorted(letters, key=lambda x: x not in recent)) + unused
            post(i % 2, row, alphabet.index(token))
            values.append(token)
            flag = 0
            continue
        n, d, change = token
        lb = (n + 2).bit_length() - 3
        g = (n + 2 >> lb) - 4 + 4 * lb
        post(i % 2, row, 256 + g)
        bucket = sum(last > bound for bound in (16, 256, 4096))
        dr = (8 * g + 2 * bucket if history else 2 * g) + flag
        off = d.bit_length()
        post(2, dist + 2 * 54 * dr, off + (27 if change else 0))
        if change:
            band = sum(off > bound for bound in (0, 8, 14))
            post(2, deltas + 512 * band, change % 256)
        low |= (n + 2) % (1 << lb) << bits
        bits += lb
        if d:
            low |= (d ^ (1 << (off - 1))) << bits
            bits += off - 1
        last = d or last
        for _ in range(n):
            values.append((values[-last] + change) % 256 if 0 < last <= len(values) else 0)
        flag = 1

    codes = {}
    for table, group in symbols.items():
        for j, symbol in enumerate(sorted(group)):
            start = j * scale // len(group)
            freq = (j + 1) * scale // len(group) - start
            struct.pack_into("<H", model, table + 2 * symbol, freq)
            codes[table, symbol] = start, freq
    states = [1 << 32] * 3
    stacks = [bytearray() for _ in states]
    for lane, table, symbol in reversed(sequence):
        start, freq = codes[table, symbol]
        v = states[lane]
        if v >= freq << 53:
            stacks[lane] += struct.pack("<I", v & 0xFFFFFFFF)
            v >>= 32
        q, rest = divmod(v, freq)
        states[lane] = q * scale + start + rest
    body = (
        struct.pack("<4I", *(len(p) // 4 for p in stacks), bits)
        + low.to_bytes((bits + 7) // 8, "little")
        + struct.pack("<3Q", *states)
        + b"".join(stacks)
    )
    return bytes(model), body, bytes(values)


def frame(model, body, history):
    table = zstd.compress(model, level=6)
    return struct.pack("<BI", history, len(table)) + table + body


def span():
    """Cross 32-byte intervals, change distance bins and exercise every byte."""
    items = [*range(256), (512, 1, 255), (2, 0, 1), (33, 5, 241)]
    for boundary in (16, 17, 256, 257, 4096, 4097, 16384, 16385):
        items.extend([(512, 1, 1)] * 5)
        items.extend([42, (18, boundary, 17), (19, 0, 0), (512, 0, 250)])
    items += [(18, 1 << (j % 13), 1 + j % 255) for j in range(700)]
    return items


class ShiftReader(unittest.TestCase):
    def valid(self, stream, history):
        model, body, raw = wire(stream, history)
        self.assertEqual(shifts.model_size(history), len(model))
        self.assertEqual(shifts._decode(model, memoryview(body), len(raw), history), raw)
        if NATIVE:
            self.assertEqual(K.unshifts(model, body, len(raw), history), raw)
        return model, body, raw

    def invalid(self, model, body, n, history=0):
        with self.assertRaises(ACAError):
            shifts._decode(model, body, n, history)
        if NATIVE:
            with self.assertRaises(ValueError):
                K.unshifts(model, body, n, history)

    def test_each_literal_rank_with_complementary_masks(self):
        order = list(reversed(range(64)))
        masks = tuple(sum(1 << i for i in order[:j]) for j in range(64))
        for mask in (0, 1, 1 << 63, 0xAA553311FF005588, (1 << 64) - 1):
            expected = sorted(order, key=lambda j: not (mask & (1 << j)))
            got = [shifts._literal((order, masks), mask, k) for k in range(64)]
            self.assertEqual(got, expected)

    def test_every_byte_and_three_stack_refills(self):
        for history in (0, 1):
            model, body, raw = self.valid(span(), history)
            counts = struct.unpack_from("<3I", body)
            self.assertGreater(min(counts), 0)
            coded = frame(model, body, history)
            self.assertLess(len(coded), len(raw))
            digest = hashlib.sha256(raw).digest()
            for direct in (True, False):
                log = []
                restored = solid.expand(
                    solid.SHIFTS_ANS,
                    coded,
                    len(raw),
                    digest,
                    wide=True,
                    direct=direct,
                    telemetry=log,
                )
                self.assertEqual(raw, restored)
                self.assertEqual(
                    log, [("native_" if direct and NATIVE else "stream_") + "shifts_ans"]
                )
                with self.assertRaises(ACAError):
                    solid.expand(
                        solid.SHIFTS_ANS, coded, len(raw), bytes(32), wide=True, direct=direct
                    )
            with self.assertRaises(ACAError):
                solid.expand(solid.SHIFTS_ANS, coded, len(raw), digest)

    def test_translated_overlaps_and_interval_ends(self):
        for n in (31, 32, 33, 63, 64, 65, 127, 128, 129, 511, 512):
            with self.subTest(n=n):
                _, _, raw = self.valid([253, (n, 1, 3), 29, (2, 0, 255), 46, 63, 253], n % 2)
                self.assertEqual(raw[: n + 1], bytes((253 + 3 * i) & 255 for i in range(n + 1)))
                self.assertEqual(raw[-6:], bytes((29, 28, 27, 46, 63, 253)))

    def test_lazy_membership_over_copy_boundaries(self):
        # A literal exactly at a boundary followed by several copies must
        # rotate its 32-byte interval before the next literal is selected.
        values = [(17 * j + 29) % 256 for j in range(64)]
        for start in (31, 32, 33, 63, 64):
            tokens = values[:start]
            for i, length in enumerate((8, 9, 15, 16, 17, 32, 33, 254, 512)):
                tokens.extend([(length, 8, i), (19, 0, 119), (8, 16, 235)])
                tokens.extend(values[10:19] + values[:12])
            self.valid(tokens, start % 2)

    def test_bad_references_and_zero_shift(self):
        for seq in (
            [1, (4, 1, 256)],
            [1, (4, 0, 15)],
            [1, (4, 2, 3)],
            [1, (2, 1, 1), (2, 0, 1)],
            [1, (513, 1, 128)],
        ):
            model, body, raw = wire(seq)
            self.invalid(model, body, len(raw))

    def test_unused_or_malformed_tables(self):
        for h in (0, 1):
            model, body, raw = wire(span(), h)
            n = len(raw)
            border = len(model) - 257 * 64
            for bad in (
                model[:border] + b"x" * 64 + model[border + 64 :],
                model[:-1] + b"\x40",
                model[:-1] + model[-2:-1],
                model[:-1],
                model + b"x",
                b"\xff" + model[1:],
                model[:65536] + bytes(border - 65536) + model[border:],
                model[:65536] + b"\xff\xff" + model[65538:],
                model[: border - 2] + b"\x01\x20" + model[border:],
            ):
                self.invalid(bad, body, n, h)
            for wrong in (1 - h, -1, 2):
                self.invalid(model, body, n, wrong)
            for wrong in (4, n - 1, n + 1, shifts.MAX_GROUP + 1):
                self.invalid(model, body, wrong, h)

    def test_stack_underflow_and_bits(self):
        model, body, raw = wire(span())
        a, b, c, bits = struct.unpack_from("<4I", body)
        for counts in (
            (0, b, c, bits),
            (a - 1, b + 1, c, bits),
            (a + 1, b, c - 1, bits),
            (a, b, c, bits - 1),
            (a, b, c, bits + 1),
            (a, b, c, 0xFFFFFFFF),
        ):
            self.invalid(model, struct.pack("<4I", *counts) + body[16:], len(raw))
        head = 16 + (bits + 7) // 8
        for bad in (
            body[:39],
            body[:-1],
            body + b"\x00",
            body[:head] + bytes(8) + body[head + 8 :],
        ):
            self.invalid(model, bad, len(raw))
        model, body, raw = self.valid([0, (6, 1, 99)], 0)
        self.invalid(model, body[:16] + bytes([body[16] | 128]) + body[17:], len(raw))

    def test_compressed_model_framing(self):
        model, body, raw = wire(span())
        packet = frame(model, body, 0)
        header = int.from_bytes(packet[1:5], "little")
        for bad in (
            b"",
            packet[:5],
            packet[:-1],
            packet + b"\x00",
            b"\x02" + packet[1:],
            b"\x01" + packet[1:],
            struct.pack("<BI", 0, 0) + packet[5:],
            struct.pack("<BI", 0, 1 << 30) + packet[5:],
            struct.pack("<BI", 0, header + 1) + packet[5 : 5 + header] + b"X" + body,
            frame(model + b"X", body, 0),
            frame(model, bytes(len(body)), 0),
        ):
            for kernel in (None, K):
                with self.assertRaises(ACAError):
                    shifts.inverse(bad, len(raw), kernel)


def shifted_runs(count=64):
    """Different byte offsets on the same 64-byte templates, in changing order."""
    rng = random.Random(5719)
    block = [rng.randbytes(64) for _ in range(128)]
    out = bytearray()
    for step in range(count):
        rng.shuffle(block)
        table = bytes((i + 137 * step) % 256 for i in range(256))
        out.extend(b"".join(piece.translate(table) for piece in block))
    return bytes(out)


class ShiftProbe(unittest.TestCase):
    @unittest.skipUnless(hasattr(K, "shift_hits"), "Build the native window counter")
    def test_exact_window_counter(self):
        rng = random.Random(35813)
        for n in (0, 1, 5, 6, 7, 256, 4096, shifts.WINDOW):
            for sample in (
                bytes(n),
                rng.randbytes(n),
                (bytes(range(256)) * 64)[:n],
                shifted_runs(2)[:n],
                bytes(rng.randrange(3) for _ in range(n)),
            ):
                with self.subTest(n=n):
                    self.assertEqual(K.shift_hits(sample), shifts._translated(sample))
                    self.assertEqual(shifts.probe(sample, kernels=K), shifts.probe(sample))
        with self.assertRaises(ValueError):
            K.shift_hits(bytes(shifts.WINDOW + 1))
        with self.assertRaises(TypeError):
            K.shift_hits(bytearray(4096))

    def test_windows_and_declines(self):
        self.assertIsNone(shifts.probe(bytes(65536)))
        self.assertIsNone(shifts.probe(random.Random(284).randbytes(65536)))
        src = shifted_runs()
        self.assertTrue(shifts.isolate(src))
        self.assertIsNone(shifts.propose(src, None))
        self.assertIsNone(shifts.propose(src[:8192], K))

    def test_interleaved_constant_lanes(self):
        # A constant byte lane can mimic translated data in 16-bit measurements.
        for values, hits in (
            ([3, 7, 3, 8, 3, 9], 0),
            ([7, 3, 8, 3, 9, 3], 0),
            ([3, 7, 3, 8, 4, 9], 1),
        ):
            data = bytes(values + [x + 7 for x in values])
            self.assertEqual(shifts._translated(data), hits)
            if hasattr(K, "shift_hits"):
                self.assertEqual(K.shift_hits(data), hits)

    def test_larger_candidate_and_speed_guard(self):
        control = (solid.ZSTD, b"x" * 100, 0)
        route = dict(goal="balanced")
        with patch.object(shifts, "propose", return_value=(b"A" * 100, {})):
            self.assertIs(routing._shifted(b"", control, route, {}), control)
        with patch.object(shifts, "propose", return_value=(b"A" * 99, {})):
            with patch.object(routing, "_fast_utf8", return_value=False) as verify:
                self.assertIs(routing._shifted(b"", control, route, {}), control)
                verify.assert_called_once()


@unittest.skipUnless(ENCODE, "Build the translated-copy encoder")
class ShiftEncoder(unittest.TestCase):
    def test_both_models_and_paths(self):
        rng = random.Random(907)
        for data in (
            b"abcde",
            bytes(59),
            bytes(range(256)) * 8,
            rng.randbytes(997),
            shifted_runs(4),
            shifted_runs(6)[:-1],
        ):
            with self.subTest(n=len(data)):
                for h in (0, 1):
                    options = K.shift_candidates(data, h)
                    self.assertEqual(len(options), 1 + (len(data) >= 32768))
                    for model, body in options:
                        self.assertEqual(shifts._decode(model, body, len(data), h), data)
                        if NATIVE:
                            self.assertEqual(K.unshifts(model, body, len(data), h), data)
        self.assertEqual(K.shift_candidates(data, h), options)

    def test_reduced_models_and_boundaries(self):
        data = shifted_runs(4)
        for h in range(2):
            for cap in (4, 16, 48, 63, 64, 128, 256):
                for model, body in K.shift_candidates(data, h, cap):
                    self.assertLess(max(model[:65536]), cap)
                    self.assertEqual(shifts._decode(model, body, len(data), h), data)
                    if NATIVE:
                        self.assertEqual(K.unshifts(model, body, len(data), h), data)
        for boundary in (2, 8, 16):
            start = boundary << 20
            self.assertNotEqual(shifts._context_limits(start - 1), shifts._context_limits(start))

    def test_native_argument_bounds(self):
        for data, h in ((b"", 0), (b"abcd", 1), (b"abcdef", 2), (b"abcde", -1)):
            with self.assertRaises(ValueError):
                K.shift_candidates(data, h)
        with self.assertRaises(TypeError):
            K.shift_candidates(bytearray(128), 0)
        for limit in (-1, 0, 3, 257):
            with self.assertRaises(ValueError):
                K.shift_candidates(b"abcde", 0, limit)
        if NATIVE:
            model, body, raw = wire(span(), 1)
            for t, p in ((model, bytearray(body)), (bytearray(model), body)):
                with self.assertRaises(TypeError):
                    K.unshifts(t, p, len(raw), 1)

    def test_header_price_changes_choice(self):
        data = shifted_runs(32)
        a = b"a" * shifts.model_size(0)
        b = random.Random(501).randbytes(len(a))
        c = b"b" * 500
        # Count the compressed models and the data, including the five-byte header.
        with patch.object(shifts, "LONG_MODEL", len(data) + 1):

            class Mock:
                @staticmethod
                def shift_candidates(x, h, active):
                    self.assertEqual((x, h), (data, 0))
                    if active == 4:
                        return ((b, b"b"), (a, c))
                    self.assertEqual(active, 16)
                    return ((a, c + b"1"), (b, c))

            payload, info = shifts.propose(data, Mock)
            self.assertEqual(
                payload,
                shifts.HEADER.pack(0, info["model_bytes"])
                + min((zstd.compress(a, level=level) for level in (17, 22)), key=len)
                + c,
            )
            self.assertEqual(info["candidate_bytes"], len(payload))
            self.assertEqual(info["repriced_groups"], 1)
            self.assertEqual(info["repriced_saved_bytes"], 1)
            self.assertEqual(info["context_limit"], 4)
        with patch.object(shifts, "LONG_MODEL", len(data)):
            payload, info = shifts.propose(data, K)
            self.assertEqual(payload[0], 1)
            self.assertEqual(info["history_groups"], 1)
            self.assertEqual(info["repriced_trials"], 2)
            self.assertEqual(info["model_trials"], 2)
            self.assertEqual(shifts.inverse(payload, len(data)), data)


@unittest.skipUnless(ENCODE and NATIVE, "Build both AC24 kernels")
class ShiftArchive(Fixtures):
    def setUp(self):
        super().setUp()
        self.src_file = self.src / "samples.bin"
        self.data = shifted_runs(32)
        self.src_file.write_bytes(self.data)

    def policy(self, **kwargs):
        return self.plan(features=["shifts"], sample_mib=1, **kwargs)

    def test_plan_defaults_and_validation(self):
        self.assertEqual(
            parser().parse_args(["plan", "x", "--structure-feature", "shifts"]).features,
            ["shifts"],
        )
        for goal in ("balanced", "fast"):
            p = self.plan(optimize=True, goal=goal, sample_mib=1)
            self.assertNotIn("shifts", p["features"])
        self.assertNotIn("shifts", next(iter(self.policy(goal="fast")["routes"].values())))
        deep = self.plan(optimize=True, goal="smallest", sample_mib=1)
        self.assertIn("shifts", deep["features"])
        self.assertTrue(next(iter(deep["routes"].values()))["shifts"])
        p = self.policy()
        key, route = next(iter(p["routes"].items()))
        self.assertTrue(route["shifts"])
        self.assertTrue(p["optimize"])
        check_plan(p)
        for name, value in (
            ("kind", "packed"),
            ("shifts", 1),
            ("shifts", False),
            ("goal", "fast"),
        ):
            bad = copy.deepcopy(p)
            bad["routes"][key][name] = value
            with self.assertRaises(ACAError):
                check_plan(bad)
        for q in (dict(p, features=["records"]), dict(p, optimize=False)):
            with self.assertRaises(ACAError):
                check_plan(q)
        self.assertNotIn("shifts", self.policy(overrides={key: "store"})["routes"][key])
        with patch.object(rules, "kernels", None):
            self.assertNotIn("shifts", self.policy()["routes"][key])

    def test_header_guard_portability_and_fallback(self):
        p = self.policy(goal="smallest")
        stats = archive.pack([self.src], self.archive, p, pack_memory_mib=1)
        self.assertEqual(stats["solid_methods"], {"shifts_ans": 1})
        trial = stats["optimization_trials"]["shifts"]
        self.assertEqual(trial["selected_groups"], 1)
        self.assertGreater(trial["saved_vs_previous_bytes"], 0)
        data = self.archive.read_bytes()
        self.assertEqual(data[:8], solid.MAGIC24)
        row = archive.read_archive(self.archive, decoder="stream", memory_mib=1)
        self.assertEqual(row["decoder_counts"], {"stream_shifts_ans": 1})
        row = archive.read_archive(self.archive)
        self.assertEqual(row["decoder_counts"], {"native_shifts_ans": 1})
        with patch.object(rules, "kernels", None):
            self.assertTrue(self.restore(memory_mib=1)["verified"])
            portable = self.home / "without.aca"
            archive.pack([self.src], portable, p)
            self.assertNotEqual(portable.read_bytes()[:8], solid.MAGIC24)
            self.assertTrue(archive.read_archive(portable)["verified"])
        self.assertEqual((self.dest / self.src.name / self.src_file.name).read_bytes(), self.data)
        prefix = solid.MAGIC23 + data[8:-32]
        self.archive.write_bytes(prefix + hashlib.sha256(prefix).digest())
        with self.assertRaises(ACAError):
            archive.read_archive(self.archive)

    def test_large_member_isolation_and_selective_restore(self):
        self.data = shifted_runs(128)
        self.src_file.write_bytes(self.data)
        other = self.src / "trailer.bin"
        other.write_bytes(random.Random(1122).randbytes(31000))
        p = self.policy(goal="smallest", group_mib=128)
        stats = archive.pack([self.src], self.archive, p, workers=2)
        self.assertEqual(stats["shift_files"], 1)
        self.assertEqual(stats["solid_methods"]["shifts_ans"], 1)
        self.assertGreaterEqual(sum(stats["solid_methods"].values()), 2)
        self.assertTrue(archive.read_archive(self.archive, group_workers=2)["verified"])
        member = self.src.name + "/" + self.src_file.name
        self.assertTrue(self.restore(member=member, memory_mib=1)["verified"])
        self.assertEqual((self.dest / member).read_bytes(), self.data)
        self.assertFalse((self.dest / self.src.name / other.name).exists())

    def test_rejected_proposal_retains_previous_reader(self):
        p = self.policy(goal="smallest")
        with patch.object(
            shifts, "propose", return_value=(bytes(len(self.data) + 1), {"feature": "shifts"})
        ):
            stats = archive.pack([self.src], self.archive, p)
        self.assertEqual(stats["optimization_trials"]["shifts"]["tried_groups"], 1)
        content = self.archive.read_bytes()
        self.assertEqual(content[:8], solid.MAGIC11)
        self.assertEqual(content[-32:], hashlib.sha256(content[:-32]).digest())
        self.assertEqual(stats["stream_sha256"], content[-32:].hex())
        self.assertTrue(archive.read_archive(self.archive)["verified"])

    def test_deferred_selection_with_zero_sample_hits(self):
        (self.src / "0.bin").write_bytes(random.Random(497).randbytes(4096))
        self.src_file.write_bytes(shifted_runs(128))
        with patch.object(shifts, "probe", return_value=None):
            p = self.policy(goal="smallest", file_frames=True)
        key, rule = next(iter(p["routes"].items()))
        self.assertTrue(rule["shifts"])
        self.assertTrue(p["groups"][key]["route_trial"]["shifts"]["deferred"])
        with patch.object(
            solid,
            "_similar_files",
            side_effect=lambda entries, *a: sorted(entries, key=lambda e: e.name),
        ):
            stats = archive.pack([self.src], self.archive, p, workers=2)
        content = self.archive.read_bytes()
        self.assertEqual(content[:8], solid.MAGIC24)
        self.assertEqual(content[-32:], hashlib.sha256(content[:-32]).digest())
        self.assertEqual(stats["stream_sha256"], content[-32:].hex())
        self.assertEqual(stats["solid_methods"]["shifts_ans"], 1)
        self.assertEqual(stats["solid_groups"], 2)
        self.assertTrue(archive.read_archive(self.archive, decoder="stream")["verified"])

    def test_fit_both_orders(self):
        old = self.home / "regular.aca"
        archive.pack([self.src], old, self.plan(optimize=True, features=["records"], sample_mib=1))
        archive.pack([self.src], self.archive, self.policy(goal="smallest"))
        self.assertLess(self.archive.stat().st_size, old.stat().st_size)
        for i, order in enumerate(((old, self.archive), (self.archive, old))):
            target = self.home / f"fit-{i}"
            fit.fit([(*order, target)], self.archive.stat().st_size, memory_mib=1)
            self.assertEqual(target.read_bytes(), self.archive.read_bytes())
