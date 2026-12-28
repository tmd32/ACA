"""Exact AC22 numeric behavior, native/portable interoperability and conservative routing."""

import copy
import hashlib
import math
import random
import struct
import unittest
from compression import zstd
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from aca import fit, precision, routing, rules, solid, surfaces
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import ACAError
from aca.planner import check_plan
from tests.test_engine import Fixtures

K = rules.kernels
NATIVE = all(
    hasattr(K, f) for f in ("precision_map", "precision_ans", "unprecision", "precision_lags")
)
PARAM = struct.Struct("<BBBBH")
STATES = struct.pack("<4I", *([65536] * 4))


def simple_model(symbol=8, frequency=8192, count=65, stream=None, table=None):
    # 8 and 9 share the same leading 3 bits and consume one low bit each.
    if table is None:
        weights = [0] * 252
        weights[symbol] = frequency
        table = struct.pack("<252H", *weights)
    if stream is None:
        bits = sum((i % 2) << i for i in range(count))
        stream = struct.pack("<I", count) + bits.to_bytes((count + 7) // 8, "little") + STATES
    compressed = zstd.compress(table)
    return PARAM.pack(4, 0, 0, 0, 1) + struct.pack("<H", len(compressed)) + compressed + stream


def reference_words(body, params):
    # Deliberately independent of native bit-twiddling. Python integers have no overflow.
    w, flags, op, shift, gap = PARAM.unpack(params)
    base = 1 << (8 * w)
    order = "big" if flags & 1 else "little"
    words = [int.from_bytes(body[i : i + w], order) for i in range(0, len(body), w)]
    words = [(v >> shift) + (v % (1 << shift)) * (base >> shift) for v in words]
    if op == 1:
        words = [v ^ (words[i - gap] if i >= gap else 0) for i, v in enumerate(words)]
    elif op >= 2:
        steps = {
            2: (gap,),
            3: (gap, gap),
            4: (gap, gap, gap),
            5: (1, gap),
            6: (1, 1, gap),
            7: (1, gap, gap),
            8: (1, 1, gap, gap),
            9: (1, 1, 1, gap),
        }
        for step in steps[op]:
            words = [
                (v - (words[i - step] if i >= step else 0)) % base for i, v in enumerate(words)
            ]
        words = [2 * v if v < base // 2 else 2 * (base - v) - 1 for v in words]
    return b"".join(v.to_bytes(w, "little") for v in words)


def lane_frame(raw, params):
    w, flags, *_ = PARAM.unpack(params)
    phase = flags // 2
    end = phase + (len(raw) - phase) // w * w
    mapped = reference_words(raw[phase:end], params)
    lanes = b"".join(mapped[i::w] for i in range(w))
    return params + raw[:phase] + raw[end:] + zstd.compress(lanes)


def trace(n=32768):
    # A synthetic, strided three-axis instrument. No floating arithmetic involved.
    rng = random.Random(6792)
    out = bytearray()
    for i in range(n):
        x, lane = divmod(i, 3)
        v = (0x4413AB00, 0xC3796F00, 0x41031220)[lane] + (19, 95, -7)[lane] * x + rng.randrange(7)
        out.extend(struct.pack("<I", v))
    return bytes(out)


class Portable(unittest.TestCase):
    def reject(self, frame, entropy=True, size=260):
        for k in (None, K):
            with self.assertRaises(ACAError):
                precision.inverse(frame, size, entropy, k)

    def test_independent_entropy_and_checksum(self):
        f = simple_model()
        raw = b"".join(struct.pack("<I", 8 + i % 2) for i in range(65))
        for direct in (False, True):
            with self.subTest(direct=direct):
                log = []
                self.assertEqual(
                    solid.expand(
                        43,
                        f,
                        len(raw),
                        hashlib.sha256(raw).digest(),
                        direct=direct,
                        wide=True,
                        telemetry=log,
                    ),
                    raw,
                )
                self.assertEqual(
                    log, [("native_" if direct and NATIVE else "stream_") + "precision_ans"]
                )
                for wide, digest in ((True, bytes(32)), (False, hashlib.sha256(raw).digest())):
                    with self.assertRaises(ACAError):
                        solid.expand(43, f, len(raw), digest, wide=wide, direct=direct)

    def test_tables_suffix_and_states_are_exact(self):
        body = struct.pack("<I", 65) + b"\xaa" * 8 + b"\0"
        for f in (
            simple_model(frequency=8191),
            simple_model(frequency=8193),
            simple_model(251),
            simple_model(table=bytes(503)),
            simple_model(table=bytes(505)),
            simple_model(stream=body[:-1] + b"\x02" + STATES),
            simple_model(stream=body + STATES + b"\x00\x00"),
            simple_model(stream=body + bytes(16)),
            simple_model(stream=body + b"\x01" + STATES[1:]),
            simple_model(stream=struct.pack("<I", 64) + body[4:-1] + STATES),
            simple_model(stream=struct.pack("<I", 66) + body[4:] + STATES),
            simple_model(stream=struct.pack("<I", 0xFFFFFFFF) + body[4:] + STATES),
            simple_model(stream=body + STATES + b"\xff"),
        ):
            self.reject(f)
        good = simple_model()
        for end in range(len(good)):
            self.reject(good[:end])

    def test_numeric_limits(self):
        good = simple_model()
        for p in (
            (0, 0, 0, 0, 1),
            (2, 0, 0, 0, 1),
            (4, 8, 0, 0, 1),
            (4, 0, 10, 0, 1),
            (4, 0, 0, 32, 1),
            (8, 0, 1, 64, 1),
            (4, 0, 0, 0, 2),
            (4, 0, 2, 0, 0),
            (4, 0, 5, 0, 1),
            (4, 0, 9, 0, 4097),
        ):
            self.reject(PARAM.pack(*p) + good[6:])
        for size in (0, len(good) - 1, precision.MAX_GROUP + 1):
            self.reject(good, size=size)
        for length in (0, 569, 0xFFFF):
            self.reject(good[:6] + struct.pack("<H", length) + good[8:])
        self.assertIsNone(precision.probe(b"", K))
        self.assertFalse(list(precision.trials(bytes(16383), "fast", K)))
        self.assertFalse(list(precision.trials(bytes(32768), "smallest", None)))

    def test_independent_heads_and_uneven_channels(self):
        for w in (4, 8):
            for lag in (2, 3, 7, 16):
                base = 1 << (w * 8)
                codes = (
                    [0, 1, 3, 4, 7, 8, 9, 18, 473, base - 1, base - 2] + [0, 5, 6] * 5
                ) * 11 + [17]
                words = []
                symbols = bytearray()
                bits = length = 0
                for i, x in enumerate(codes):
                    prev = words[i - lag] if i >= lag else 0
                    words.append((prev + (x // 2 if x % 2 == 0 else -1 - x // 2)) % base)
                    extra = max(0, x.bit_length() - 3)
                    symbols.append(4 * extra + (x >> extra))
                    bits |= (x % (1 << extra)) << length
                    length += extra
                raw = b"".join(x.to_bytes(w, "little") for x in words)
                params = PARAM.pack(w, 0, 32 | 2, 0, lag)
                columns = b"".join(symbols[i::lag] for i in range(lag))
                top = zstd.compress(columns)
                suffix = struct.pack("<I", length) + bits.to_bytes((length + 7) // 8, "little")
                frame = params + struct.pack("<I", len(top)) + top + suffix
                packed = b"".join(x.to_bytes(w, "little") for x in codes)
                lane = params + zstd.compress(
                    b"".join(packed[i :: lag * w] for i in range(lag * w))
                )
                for k in (None, K):
                    self.assertEqual(precision.inverse(frame, len(raw), 2, k), raw)
                    self.assertEqual(precision.inverse(lane, len(raw), 0, k), raw)
                if NATIVE:
                    self.assertEqual(K.precision_ans(packed, w, True), bytes(symbols) + suffix)
                digest = hashlib.sha256(raw).digest()
                self.assertEqual(solid.expand(44, frame, len(raw), digest, wide=True), raw)
                self.reject(frame, True, len(raw))
                self.reject(frame + b"\0", 2, len(raw))
                self.reject(frame[:-1], 2, len(raw))
                self.reject(PARAM.pack(w, 0, 32 | 2, 0, 17) + frame[6:], 2, len(raw))
                self.reject(PARAM.pack(w, 0, 32 | 2, 0, 1) + frame[6:], 2, len(raw))

    def test_bad_heads(self):
        p = PARAM.pack(4, 0, 0, 0, 1)

        def frame(symbols, bits, body):
            table = zstd.compress(symbols)
            return p + struct.pack("<I", len(table)) + table + struct.pack("<I", bits) + body

        for broken in (
            frame(bytes(64), 0, b""),
            frame(bytes([255]) + bytes(64), 0, b""),
            frame(bytes([8]) + bytes(64), 1, b"\x81"),
            frame(bytes(65), 1, b"\0"),
            frame(bytes([8]) * 65, 64, bytes(8)),
            frame(bytes(65), 0, b"\0"),
            frame(bytes(65), 0xFFFFFFFF, b"\0"),
            p + bytes(50),
        ):
            self.reject(broken, 2)
        for k in (None, K):
            self.assertEqual(precision.inverse(frame(bytes(65), 0, b""), 260, 2, k), bytes(260))

    def test_zstd_contract(self):
        p = PARAM.pack(4, 0, 0, 0, 1)
        frame = zstd.compress(bytes(260))
        self.assertEqual(precision.inverse(p + frame, 260, False), bytes(260))
        # Independent long-window frame with an explicit size. Only its window
        # descriptor exceeds the decoder's bound.
        windowed = b"\x28\xb5\x2f\xfd\x40\x08\x04\0" + (260 * 8 + 3).to_bytes(3, "little") + b"\0"
        self.assertEqual(zstd.decompress(windowed), bytes(260))
        absent = zstd.compress(bytes(260), options={zstd.CompressionParameter.content_size_flag: 0})
        for f in (
            frame[:-1],
            frame + b"\0",
            frame + frame,
            frame[1:],
            absent,
            windowed,
            zstd.compress(bytes(259)),
            zstd.compress(bytes(261)),
        ):
            self.reject(p + f, False)

    def test_independent_channel_model(self):
        for width in (4, 8):
            mod = 1 << (width * 8)
            for lag in (1, 3, 16):
                model = [(mod - 11 * i - 2, (-23 + 7 * i) % mod) for i in range(lag)]
                header = PARAM.pack(width, 0, 10, 0, lag) + b"".join(
                    v.to_bytes(width, "little") for pair in model for v in pair
                )
                count = lag * 48 + 3

                def stream(model=model, count=count, lag=lag, mod=mod, width=width):
                    for i in range(count):
                        row, channel = divmod(i, lag)
                        level, slope = model[channel]
                        yield ((level + row * slope) % mod).to_bytes(width, "little")

                raw = b"".join(stream())
                payload = zstd.compress(bytes(len(raw)))
                size = len(raw)
                for k in (None, K):
                    self.assertEqual(precision.inverse(header + payload, size, False, k), raw)
                if NATIVE:
                    self.assertEqual(K.precision_map(raw, header), bytes(len(raw)))
                    for wrong in (header[:-1], header + b"!", header[:6]):
                        with self.assertRaises(ValueError):
                            K.precision_map(raw, wrong)
                self.reject(header[:-1] + payload, False, size)
                self.reject(PARAM.pack(width, 0, 10, 0, 17) + header[6:] + payload, False, size)
                self.reject(PARAM.pack(width, 0, 10, 0, 0) + payload, False, size)

    def test_noncanonical_ieee_and_edges(self):
        for w, items in (
            (4, [0x7F800001, 0xFFC12345, 1, 0, 1 << 31, 0x7F800000, 0xFF800000, 0xFFFFFFFF]),
            (
                8,
                [
                    0x7FF0000000000001,
                    0xFFF8123456789ABC,
                    1,
                    0,
                    1 << 63,
                    0x7FF0000000000000,
                    0xFFF0000000000000,
                    0xFFFFFFFFFFFFFFFF,
                ],
            ),
        ):
            for op in range(10):
                for flags in range(2 * w):
                    phase = flags // 2
                    body = (
                        b"".join(i.to_bytes(w, "big" if flags & 1 else "little") for i in items)
                        * 20
                    )
                    data = b"L" * phase + body + b"R" * (w - 1 - phase)
                    params = PARAM.pack(
                        w, flags, op, (op * 7 + phase) % (8 * w), 1 if op < 5 else 7
                    )
                    frame = lane_frame(data, params)
                    for k in (None, K):
                        self.assertEqual(precision.inverse(frame, len(data), False, k), data)

    def test_exact_decimal_swaps_and_exception_words(self):
        rng = random.Random(61013)
        for width, m, fmt, maxplaces in ((4, 23, "<f", 9), (8, 52, "<d", 4)):
            mask = (1 << (8 * width)) - 1
            for places in range(maxplaces + 1):
                scale = places + 1

                def to_bits(n, fmt=fmt, places=places):
                    return int.from_bytes(struct.pack(fmt, n / (10**places)), "little")

                # An independent reference division is only used in the test.
                for n in [
                    1,
                    -1,
                    (1 << m) - 1,
                    1 - (1 << m),
                    *(rng.randint(1 - (1 << m), (1 << m) - 1) for _ in range(137)),
                ]:
                    bits = to_bits(n)
                    self.assertEqual(precision._exchange(n & mask, width, scale), bits)
                    self.assertEqual(precision._exchange(bits, width, scale), n & mask)
                for q in (
                    0,
                    mask,
                    1 << (8 * width - 1),
                    *(rng.getrandbits(width * 8) for _ in range(47)),
                ):
                    swapped = precision._exchange(q, width, scale)
                    self.assertEqual(precision._exchange(swapped, width, scale), q)
                signed = ([1, -1, 0, 3, -8, 117] + [0] * 9) * 20
                raw = b"".join(struct.pack(fmt, n / (10**places)) for n in signed)
                lanes = b"".join((x & mask).to_bytes(width, "little") for x in signed)
                p = PARAM.pack(width, scale << 4, 0, 0, 1)
                frame = p + zstd.compress(b"".join(lanes[i::width] for i in range(width)))
                for k in (None, K):
                    self.assertEqual(precision.inverse(frame, len(raw), False, k), raw)
        for w, flags in ((4, 176), (8, 96)):
            self.reject(PARAM.pack(w, flags, 0, 0, 1) + simple_model()[6:])

    def test_independent_binary_grids(self):
        rng = random.Random(681736)
        for w, m, bias, fmt in ((4, 23, 127, "<f"), (8, 52, 1023, "<d")):
            mask = (1 << (8 * w)) - 1
            upper = 2 * bias - m - 1
            limit = (2 << m) - 1
            head = PARAM.pack(w, 240, 0, 0, 1)
            for u in (2, 3, bias - m - 1, bias - 9, bias, bias + 10, upper - 1, upper):
                grid = head + struct.pack("<H", u)
                integers = [0, 1, -1, 7, -7, limit, -limit, 1 << m, -(1 << m)]
                integers.extend(rng.randint(-limit, limit) for _ in range(37))
                pairs = []
                for n in integers:
                    true = int.from_bytes(struct.pack(fmt, math.ldexp(n, u - bias)), "little")
                    self.assertEqual(precision._binary(n & mask, w, u), true)
                    self.assertEqual(precision._binary(true, w, u), n & mask)
                    pairs.append((true, n & mask))
                    pairs.append((n & mask, true))
                for x in [
                    mask,
                    1 << (w * 8 - 1),
                    mask >> 1,
                    *[rng.getrandbits(w * 8) for _ in range(35)],
                ]:
                    mapped = precision._binary(x, w, u)
                    self.assertEqual(precision._binary(mapped, w, u), x)
                    pairs.append((x, mapped))
                raw = b"".join(a.to_bytes(w, "little") for a, _ in pairs) * 3
                mapped = b"".join(a.to_bytes(w, "little") for _, a in pairs) * 3
                frame = grid + zstd.compress(b"".join(mapped[i::w] for i in range(w)))
                for kernels in (None, K):
                    self.assertEqual(precision.inverse(frame, len(raw), 0, kernels), raw)
                if NATIVE:
                    self.assertEqual(K.precision_map(raw, grid), mapped)
            for extra in (b"", b"\2", b"\0\0", b"\1\0", struct.pack("<H", upper + 1), b"\xff\xff"):
                self.reject(head + extra, False)
                if NATIVE:
                    with self.assertRaises(ValueError):
                        K.precision_map(bytes(128), head + extra)

    def test_sparse_bitmap_contract(self):
        n = 257
        pattern = bytes.fromhex("0000c07f")
        x = bytes.fromhex("00000080")
        p = PARAM.pack(4, 0, 128, 0, 1)
        mask = bytes([0xC3] * 32 + [1])
        active = x * 129
        payload = zstd.compress(b"".join(active[i::4] for i in range(4)))

        def make(bits):
            packed = zstd.compress(bits)
            return p + pattern + struct.pack("<I", len(packed)) + packed + payload

        expected = (x * 2 + pattern * 4 + x * 2) * 32 + x
        for k in (None, K):
            self.assertEqual(precision.inverse(make(mask), n * 4, False, k), expected)
        for bad in (
            mask[:-1],
            mask + b"\0",
            bytes(len(mask)),
            bytes([255] * 32 + [1]),
            mask[:-1] + b"\x02",
            mask[:-1] + b"\x00",
            mask[:-1] + b"\x03",
        ):
            self.reject(make(bad), False, n * 4)
        for length in (0, 0xFFFFFFFF):
            self.reject(p + pattern + struct.pack("<I", length) + payload, False, n * 4)


@unittest.skipUnless(NATIVE, "numeric kernels unavailable")
class Native(unittest.TestCase):
    def test_independent_arithmetic_and_thread_isolation(self):
        rng = random.Random(5199)
        jobs = []
        for w in (4, 8):
            for op in range(10):
                for i, n in enumerate((1, 2, 3, 4, 5, 15, 16, 17, 91, 4150)):
                    lag = (
                        1 if op == 0 else (1 if op < 5 and i % 2 == 0 else (2, 17, 37, 4096)[i % 4])
                    )
                    params = PARAM.pack(
                        w, rng.randrange(2 * w), op, (0, 8 * w - 1, 1, 9)[i % 4], lag
                    )
                    jobs.append((rng.randbytes(n * w), params))

        def check(job):
            raw, p = job
            w = p[0]
            codes = K.precision_map(raw, p)
            self.assertEqual(codes, reference_words(raw, p))
            lanes = b"".join(codes[j::w] for j in range(w))
            self.assertEqual(K.unprecision(lanes, p, b"", len(raw)), raw)
            ans = K.precision_ans(codes, w)
            self.assertEqual(K.unprecision(ans[504:], p, ans[:504], len(raw)), raw)
            if len(raw) >= 128:
                self.assertEqual(
                    precision._restore(precision._codes(ans[504:], w, len(raw) // w, ans[:504]), p),
                    raw,
                )

        with ThreadPoolExecutor(max_workers=3) as workers:
            list(workers.map(check, jobs))

    def test_entropy_estimates_match_exact_wire(self):
        if not hasattr(K, "precision_measure"):
            self.skipTest("numeric estimator unavailable")
        rng = random.Random(61333)
        for w in (4, 8):
            for n in (1, 4, 9, 256, 1299, 16383):
                for data in (
                    rng.randbytes(n * w),
                    bytes(n * w),
                    b"".join((i % 313).to_bytes(w, "little") for i in range(n)),
                ):
                    weights, heads, suffix, cost = K.precision_measure(data, w)
                    wire = K.precision_ans(data, w)
                    prefix = K.precision_ans(data, w, True)
                    self.assertEqual(weights, wire[:504])
                    self.assertEqual(heads, prefix[:n])
                    self.assertEqual(cost, len(wire) - 504)
                    self.assertEqual(suffix, len(prefix) - n)
        for data, w in ((bytes(17), 4), (b"", 8), (bytes(32), 7), (bytes(1048584), 8)):
            with self.assertRaises(ValueError):
                K.precision_measure(data, w)

    def test_column_boundaries_and_uneven_tails(self):
        rng = random.Random(2108)
        for w in (4, 8):
            for lag in (2, 3, 4, 5, 7, 8, 15, 16):
                for rows in (0, 1, 2, 15, 16, 17, 255, 256, 257, 511, 512, 513):
                    n = rows * lag + 1
                    raw = rng.randbytes(n * w)
                    for op in (1, 2, 4, 5, 8, 10):
                        # Keep the partial final row. Exercise both grid and normal headers.
                        flags = 240 if rows % 2 else 0
                        p = PARAM.pack(w, flags, 32 | op, (rows % 3) * (w - 2), lag)
                        if flags:
                            p += struct.pack("<H", 45)
                        if op == 10:
                            p += rng.randbytes(2 * w * lag)
                        codes = K.precision_map(raw, p)
                        stride = w * lag
                        wire = b"".join(codes[i::stride] for i in range(stride))
                        self.assertEqual(K.unprecision(wire, p, b"", len(raw)), raw)

    def test_auto_select_binary_grid(self):
        for w, fmt in ((4, "<f"), (8, "<d")):
            raw = b"".join(
                struct.pack(fmt, math.ldexp((i * 1171) % 91531, -13)) for i in range(19000)
            )
            row = precision.probe(raw, K)
            self.assertIsNotNone(row)
            self.assertEqual(row["width"], w)
            self.assertEqual(row["binary_exponent"], -13)
            self.assertIsNone(row["decimal_places"])
            for kind, frame, stats in precision.trials(raw, "smallest", K):
                self.assertEqual(
                    precision.inverse(frame, len(raw), kind - solid.PRECISION_ZSTD, K), raw
                )
                self.assertEqual(
                    precision.inverse(frame, len(raw), kind - solid.PRECISION_ZSTD), raw
                )
                self.assertIn(stats["binary_groups"], (0, 1))

    def test_model_and_word_boundary(self):
        for w in (4, 8):
            q = [0, 1, 2, 3, 4, 7, 8, 9] + [(1 << i) - 1 for i in range(1, w * 8 + 1)]
            body = b"".join(i.to_bytes(w, "little") for i in q) * 50
            wire = K.precision_ans(body, w)
            table = precision.FREQUENCIES.unpack(wire[:504])
            self.assertEqual(sum(table), 8192)
            self.assertEqual(list(precision._codes(wire[504:], w, len(q) * 50, wire[:504])), q * 50)
            self.assertEqual(K.precision_ans(body, w), wire)

    def test_api_rejects_bad_arguments(self):
        p = PARAM.pack(4, 0, 2, 0, 1)
        for f, args in (
            (K.precision_map, (bytes(17), p)),
            (K.precision_map, (b"", p)),
            (K.precision_map, (bytes(16), p[1:])),
            (K.precision_map, (bytes(16), p + b"\0")),
            (K.precision_map, (bytes(16), PARAM.pack(8, 96, 0, 0, 1))),
            (K.precision_ans, (bytes(8), 2)),
            (K.precision_ans, (bytes(12), 8)),
            (K.unprecision, (bytes(8), p, b"", 16)),
            (K.unprecision, (bytes(8), p, b"\0", 8)),
            (K.unprecision, (bytes(8), p, b"", precision.MAX_GROUP + 4)),
            (K.precision_lags, (bytes(252), p)),
            (K.precision_lags, (bytes(1048580), p)),
        ):
            with self.assertRaises(ValueError):
                f(*args)

    def test_recovers_stride_phase_and_shift(self):
        prefix = b"T"
        x = trace()
        p = PARAM.pack(4, 0, 0, 0, 1)
        self.assertEqual(K.precision_lags(x, p)[0], 3)
        widened = b"".join((i << 29).to_bytes(8, "little") for i in range(4097))
        self.assertEqual(K.precision_lags(widened, PARAM.pack(8, 0, 0, 0, 1))[-1], 29)
        for data in (x, prefix + x + b"\xa5\x01"):
            row = precision.probe(data, K)
            self.assertTrue(row["stable"])
            self.assertLess(row["trial_bytes"], len(data) // 3)
            tries = list(precision.trials(data, "smallest", K))
            self.assertTrue(tries)
            for kind, frame, metrics in tries:
                self.assertEqual(metrics["transformed_bytes"], len(data))
                for k in (None, K):
                    self.assertEqual(
                        precision.inverse(frame, len(data), kind - solid.PRECISION_ZSTD, k), data
                    )
        self.assertIsNone(precision.probe(random.Random(394).randbytes(65536), K))

    def test_mask_and_scale_combination(self):
        for w, fmt, scale in ((4, ">f", 10), (8, "<d", 5)):
            zero = struct.pack(fmt, -0.0)
            values = [
                zero if i % 7 else struct.pack(fmt, (i - 73) / 10 ** (scale - 1))
                for i in range(4023)
            ]
            rng = random.Random(887)
            values[0] = rng.randbytes(w)
            body = b"".join(values)
            mask, active = K.precision_split(body, zero)
            self.assertEqual(active, b"".join(v for v in values if v != zero))
            self.assertEqual(K.precision_fill(active, mask, zero, len(body)), body)
            for malformed in (mask[:-1], mask + b"\0", bytes(len(mask)), mask[:-1] + b"\xff"):
                with self.assertRaises(ValueError):
                    K.precision_fill(active, malformed, zero, len(body))
            for wrong in (active[:-1], active[:-w], active + zero):
                with self.assertRaises(ValueError):
                    K.precision_fill(wrong, mask, zero, len(body))
            p = PARAM.pack(w, (scale << 4) | 2 | int(fmt.startswith(">")), 128 | 3, 4, 3)
            raw = b"!" + body + b"\xff" * (w - 1)
            for entropy in (0, 1, 2):
                frame = precision._encode(raw, p, entropy, K)
                self.assertLess(len(frame), len(raw))
                for k in (None, K):
                    self.assertEqual(precision.inverse(frame, len(raw), entropy, k), raw)
            with self.assertRaises(ValueError):
                K.precision_split(body, b"\0")

    def test_detect_decimal_place_count(self):
        for fmt in (">d", "<f"):
            data = b"".join(struct.pack(fmt, (i * 5333 % 90851) / 100) for i in range(5941))
            row = precision.probe(data, K)
            self.assertIsNotNone(row)
            self.assertEqual(row["decimal_places"], 2)
            self.assertEqual(row["big_endian"], fmt.startswith(">"))

    def test_surface_screen_competes_with_numeric_candidate(self):
        raw = bytes(1 << 20)
        p = PARAM.pack(4, 0, 0, 0, 1)
        payload = precision._encode(raw, p, 0, K)
        screened = (solid.SURFACE_ANS, bytes(len(payload) * 3), 0)
        route = {"surfaces": True, "precision": True, "goal": "balanced"}
        decision = {}
        trials = [(solid.PRECISION_ZSTD, payload, dict(feature="precision"))]
        with (
            patch.object(surfaces, "propose", return_value=(screened[1], {})),
            patch.object(routing, "_screen_surface", return_value=screened),
            patch.object(precision, "trials", return_value=trials),
            patch.object(routing, "_ordinary", side_effect=AssertionError),
        ):
            self.assertEqual(
                routing.compress(raw, None, False, None, route, decision),
                (solid.PRECISION_ZSTD, payload, 0),
            )
            self.assertEqual(decision["precision_trial"]["baseline_bytes"], len(screened[1]))
            self.assertEqual(decision["codec"], "precision-zstd")
            route["precision"] = False
            self.assertEqual(routing.compress(raw, None, False, None, route), screened)

    def test_fallback_past_leading_zeros_and_refit(self):
        a = bytes(5 * 131072) + trace()
        match = precision.probe(a, K)
        self.assertEqual(match["windows"], 1)
        self.assertFalse(match["stable"])
        self.assertTrue(list(precision.trials(a, "balanced", K)))
        # Re-estimate three offsets when a sample starts in the second lane.
        raw = b"".join(struct.pack("<I", (i // 3) * 27 + (4, 7, 171)[i % 3]) for i in range(1500))
        base = PARAM.pack(4, 0, 10 | 32, 0, 3)
        sampled = precision._line(raw[4:], base, K)
        fitted = precision._refit(raw, sampled, K)
        self.assertNotEqual(sampled, fitted)
        self.assertEqual(fitted, base + struct.pack("<6I", 4, 27, 7, 27, 171, 27))
        self.assertEqual(K.precision_map(raw, fitted), bytes(len(raw)))

    def test_mixed_windows(self):
        raw = random.Random(9734).randbytes(196608) + trace(65536) + bytes(196608)
        evidence = precision.probe(raw, K)
        self.assertFalse(evidence["stable"])
        self.assertEqual(evidence["windows"], 1)
        self.assertTrue(list(precision.trials(raw, "balanced", K)))


@unittest.skipUnless(NATIVE, "numeric kernels unavailable")
class Archive(Fixtures):
    def setUp(self):
        super().setUp()
        self.file = self.src / "trace.raw"
        self.file.write_bytes(trace())

    def policy(self, **kw):
        return self.plan(features=["precision"], sample_mib=1, **kw)

    def test_validate(self):
        self.assertEqual(
            parser().parse_args(["plan", "src", "--structure-feature", "precision"]).features,
            ["precision"],
        )
        p = self.policy(goal="smallest")
        route = next(iter(p["routes"].values()))
        self.assertTrue(route["precision"] and p["optimize"])
        self.assertEqual(route["group_mib"], 8)
        check_plan(p)
        for key, value in (
            ("kind", "sqlite"),
            ("precision", 1),
            ("precision", False),
            ("group_mib", 128),
            ("utf8", True),
        ):
            bad = copy.deepcopy(p)
            bad["group_mib"] = 128
            next(iter(bad["routes"].values()))[key] = value
            with self.assertRaises(ACAError):
                check_plan(bad)
        for bad in (dict(p, features=["records"]), dict(p, optimize=False)):
            with self.assertRaises(ACAError):
                check_plan(bad)

    def test_restore_without_native_or_prior_magic(self):
        p = self.policy(goal="smallest")
        stats = pack([self.src], self.archive, p, workers=2, pack_memory_mib=1)
        self.assertLess(stats["archive_bytes"], self.file.stat().st_size // 3)
        methods = stats["solid_methods"]
        self.assertEqual(sum(methods.values()), 1)
        self.assertIn(next(iter(methods)), ("precision_ans", "precision_zstd", "precision_heads"))
        self.assertGreater(stats["optimization_trials"]["precision"]["saved_vs_previous_bytes"], 0)
        raw = self.archive.read_bytes()
        self.assertEqual(raw[:8], solid.MAGIC22)
        self.assertTrue(read_archive(self.archive, decoder="stream", memory_mib=1)["verified"])
        with patch.object(rules, "kernels", None):
            self.assertTrue(self.restore(member=self.src.name + "/trace.raw")["verified"])
        self.assertMatches(self.src)
        body = solid.MAGIC21 + raw[8:-32]
        self.archive.write_bytes(body + hashlib.sha256(body).digest())
        with self.assertRaises(ACAError):
            read_archive(self.archive)

    def test_smallest_fit_and_fast_guard(self):
        old = self.home / "old"
        legacy = self.home / "legacy"
        pack([self.src], legacy, self.plan(features=["records"], sample_mib=1, goal="smallest"))
        pack(
            [self.src],
            old,
            self.plan(features=["records"], optimize=True, sample_mib=1, goal="smallest"),
        )
        pack([self.src], self.archive, self.policy(goal="smallest"))
        self.assertEqual(legacy.read_bytes()[:8], solid.MAGIC10)
        self.assertEqual(old.read_bytes()[:8], solid.MAGIC11)
        self.assertEqual(self.archive.read_bytes()[:8], solid.MAGIC22)
        # AC10 and AC22 have incompatible metadata contracts. Both remain readable.
        with self.assertRaisesRegex(ACAError, "Fit formats differ"):
            fit.fit([(legacy, self.archive, self.home / "invalid")], self.archive.stat().st_size)
        self.assertFalse((self.home / "invalid").exists())
        self.assertLess(self.archive.stat().st_size, old.stat().st_size)
        for i, pair in enumerate(((old, self.archive), (self.archive, old))):
            target = self.home / f"fit{i}"
            verdict = fit.fit(
                [(*pair, target)], self.archive.stat().st_size, group_workers=2, memory_mib=1
            )
            self.assertTrue(verdict["verified"])
            self.assertEqual(target.read_bytes(), self.archive.read_bytes())
        fast = self.policy(goal="fast")
        with patch.object(routing, "_fast_utf8", return_value=False) as guard:
            stats = pack([self.src], self.home / "fast", fast)
            guard.assert_called()
        self.assertFalse(
            set(stats["solid_methods"]) & {"precision_ans", "precision_zstd", "precision_heads"}
        )
        with patch.object(rules, "kernels", None):
            stats = pack([self.src], self.home / "portable", fast)
        self.assertFalse(
            set(stats["solid_methods"]) & {"precision_ans", "precision_zstd", "precision_heads"}
        )

    def test_keep_compact_dictionary_window(self):
        self.file.write_bytes(trace() * 32)
        for coding, amount, keep in (
            ("heads", 7000, True),
            ("zstd", 65535, True),
            ("zstd", 65536, False),
            ("ans", 7000, False),
        ):
            evidence = dict(stable=True, coding=coding, trial_bytes=amount, sample_bytes=131072)
            with patch.object(precision, "probe", return_value=evidence):
                plan = self.policy(goal="smallest")
            route = next(iter(plan["routes"].values()))
            self.assertIs(evidence["retain_window"], keep)
            self.assertEqual(route.get("split_kib"), None if keep else 1024)
            check_plan(plan)

    def test_group_override_and_file_frames(self):
        self.file.write_bytes(trace() * 32 + b"$")
        for options, group, split in (
            ({}, 8, 1088),
            ({"group_mib": 16}, 16, None),
            ({"file_frames": True}, 8, None),
        ):
            plan = self.policy(goal="balanced", **options)
            route = next(iter(plan["routes"].values()))
            self.assertEqual(route["group_mib"], group)
            self.assertEqual(route.get("split_kib"), split)
            check_plan(plan)
        p = self.policy(goal="balanced", group_mib=128)
        self.assertNotIn("precision", next(iter(p["routes"].values())))

    @unittest.skipUnless(hasattr(K, "encode_surface"), "surface kernels unavailable")
    def test_evidence_for_shorter_surface_groups(self):
        self.file.write_bytes(trace() * 4)
        signals = surfaces.signals
        positive = (signals.GRADIENT, 101)
        different = (signals.GRADIENT | signals.BIG, 101)
        missing = (signals.RECORD, 0)
        for votes, stable in (
            ([positive, different, missing], False),
            ([positive, missing, missing], False),
            ([positive, positive, different], True),
        ):
            with patch.object(signals, "_pick", side_effect=votes):
                stats = surfaces.support(self.file.read_bytes(), quick=True)
                self.assertEqual(stats["agreeing"], 2 if stable else 1)
            with patch.object(surfaces, "support", return_value=stats):
                p = self.plan(features=["surfaces"], goal="smallest", sample_mib=1)
            route = next(iter(p["routes"].values()))
            details = next(iter(p["groups"].values()))["route_trial"]["surfaces"]
            self.assertTrue(route["surfaces"])
            self.assertIs(details["stable"], stable)
            self.assertEqual(route["group_mib"] == 8, stable)
