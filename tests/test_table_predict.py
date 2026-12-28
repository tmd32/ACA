"""AC12 history, sparse exceptions and invalid references."""

import random
import unittest

from aca import rules
from aca import tabular as t
from aca.core import ACAError


def two(n, first, second):
    data = bytearray(t.HEAD.pack(44, 0, 2, 1, n, n)) + bytes(n)
    for mode, arg, body in (first, second):
        data += t.COL.pack(mode, arg, len(body)) + body
    return bytes(data)


def keyed(tokens, deltas, *, bits=4, ref=0, factor=1, order=0):
    header = t.BY_KEY.pack(factor, ref, bits)
    residuals = t._numbers(deltas, (0, 0, 0, b"!"), order)[2]
    return two(len(tokens), t._literal(tokens), (t.KEYED, 0, header + residuals))


class History(unittest.TestCase):
    def check(self, frame, original):
        for k in (None, rules.kernels):
            self.assertEqual(t.inverse(frame, len(original), k), original)

    def reject(self, frame, n):
        for k in (None, rules.kernels):
            with self.assertRaises(ACAError):
                t.inverse(frame, n, k)

    def test_model_detects_interleaved_sensors(self):
        rng = random.Random(2298)
        readings = [rng.randrange(-5000000, 5000000) for _ in range(160)]
        lines = []
        for _ in range(9000):
            i = rng.randrange(160)
            readings[i] += rng.randint(-8, 9)
            lines.append(b"S%05d,%d\n" % (i, readings[i]))
        source = b"".join(lines)
        frame, meta = next(t.propose(source))
        self.assertEqual(meta["keyed_columns"], 1)
        self.check(frame, source)
        baseline, _ = next(t.propose(source, ("number", "scale", "lookup")))
        self.assertLess(len(t.zstd.compress(frame)), len(t.zstd.compress(baseline)))

    def test_quoted_and_padded_exact_decimal_fields(self):
        lines = [
            b'"%08d","%d,%03d","%018d","-0.00"\r\n' % (i, -i, (i * 9) % 1000, 10**18 - 1 - i)
            for i in range(1000)
        ]
        lines[384] = b'"00000384",?,"999999999999999615","-0.00"\r\n'
        raw = b"".join(lines)
        frame, stats = next(t.propose(raw))
        self.assertGreaterEqual(stats["numeric_columns"], 3)
        self.check(frame, raw)
        values = [t.MAX_INT, -t.MAX_INT, None, 0]
        col = t._numbers(values, (46, t.QUOTED | 1, 17, b"?"), 2)
        original = (
            b'x,"9.99999999999999999"\nx,"-9.99999999999999999"\nx,?\nx,"0.00000000000000000"\n'
        )
        self.check(two(4, (t.CONST, 0, b"x"), col), original)

    def test_collision_and_empty_token(self):
        a, b = b"north" + b"Z" * 16, b"south" + b"Z" * 16
        self.assertEqual(t._slot(a, 4), t._slot(b, 4))
        values = [a, b, b"", b"x", b"", a, b, b"x"] * 10
        items = [None, -1, -21, 2, None, 5, 98, 0] * 10
        states = [0] * 16
        expected = bytearray()
        for token, diff in zip(values, items, strict=True):
            ix = t._slot(token, 4)
            if diff is not None:
                states[ix] += diff
            expected += (
                token + b"," + (b"!" if diff is None else str(12 * states[ix]).encode()) + b"\n"
            )
        self.check(keyed(values, items, factor=12), expected)

    def test_bad_histories(self):
        keys = [b"x"] * 32
        deltas = [0] * 32
        for change in (
            dict(bits=3),
            dict(bits=5),
            dict(bits=17),
            dict(bits=255),
            dict(ref=1),
            dict(ref=127),
            dict(factor=0),
            dict(factor=t.MAX_FACTOR + 1),
            dict(order=1),
        ):
            self.reject(keyed(keys, deltas, **change), 128)
        self.reject(keyed(keys, [t.MAX_SOURCE, 1] + deltas[2:]), 1000)
        bad = t.BY_KEY.pack(1, 0, 4)
        numeric = t._numbers(deltas, (0, 0, 0, b""), 0)
        self.reject(two(32, numeric, (t.KEYED, 0, bad + numeric[2])), 128)
        for cut in range(t.BY_KEY.size):
            self.reject(two(32, t._literal(keys), (t.KEYED, 0, bad[:cut])), 128)

    def test_sparse_boundary(self):
        values = [None, -127, 126, 127, 128, -128, -32767, 32767] + [0] * 64
        num = t._numbers(values, (0, 0, 0, b"?"), 0)
        folded = t._sparse(*num)
        self.assertEqual(folded[2][3], t.SPARSE)
        self.assertLess(len(folded[2]), len(num[2]))
        expected = b"".join(
            b"x," + (b"?" if v is None else str(v).encode()) + b"\n" for v in values
        )
        first = (t.CONST, 0, b"x")
        self.check(two(len(values), first, folded), expected)
        overflow = bytearray(folded[2])
        # The fifth saturated code encodes 65535, with an excess of 0xff00.
        overflow[t.NUM.size + 1 + len(values) + 4] = 1
        for bad in (
            folded[2][:-1],
            folded[2] + b"\0\0",
            folded[2][:-2],
            folded[2][: t.NUM.size + 1 + len(values)],
            bytes(overflow),
        ):
            self.reject(two(len(values), first, (t.NUMBER, 0, bad)), len(expected))

    def test_sparse_reject_overflow_and_unused_codes(self):
        def frame(payload):
            header = t.NUM.pack(0, 0, 0, t.SPARSE, 0)
            return two(1, (t.CONST, 0, b"x"), (t.NUMBER, 0, header + payload))

        self.check(frame(b"\xff\0\xff"), b"x,32767\n")
        for payload in (
            b"\xff\x01\xff",
            b"\xff\xff\xff",
            b"\x01\0\0",
            b"\xff\0",
            b"\xff",
            b"\xff\0\0\0\0",
        ):
            self.reject(frame(payload), 8)
