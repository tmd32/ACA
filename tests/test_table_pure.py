"""Independent checks of lossless record columns and the bounded AC12 reader."""

import random
import unittest

from aca import rules
from aca import tabular as t
from aca.core import ACAError


def sheet(separator=b",", n=600, crlf=True):
    line = b"\r\n" if crlf else b"\n"
    rows = [separator.join((b"key", b"label", b"n", b"amount", b"note", b"raw")) + line]
    for i in range(n):
        row = (
            b"%09d" % (i // 4),
            (b"red", b"blue", b"green", b"black")[i % 4],
            str(i - 200).encode(),
            b"%d.%04d" % (i // 100, i % 17),
            b'"column' + separator + b'with ""a quote"""',
            (b"", b"\xea\xb0\x80", b"\xff", b"100%")[i % 4],
        )
        rows.append(separator.join(row) + line)
    return b"prefix\n" + b"".join(rows) + b"partial"


class Columns(unittest.TestCase):
    def check(self, frame, raw):
        self.assertEqual(t.inverse(frame, len(raw)), raw)
        if hasattr(rules.kernels, "untable"):
            self.assertEqual(rules.kernels.untable(frame, len(raw)), raw)

    def reject(self, frame, size):
        with self.assertRaises(ACAError):
            t.inverse(frame, size)
        if hasattr(rules.kernels, "untable"):
            with self.assertRaises(ValueError):
                rules.kernels.untable(frame, size)
            with self.assertRaises(ACAError):
                t.inverse(frame, size, rules.kernels)

    def test_round_trip_all_separators(self):
        for separator in t.DELIMS:
            for crlf in (False, True):
                with self.subTest(delimiter=separator, crlf=crlf):
                    raw = sheet(separator, crlf=crlf)
                    self.assertEqual(t.detect(raw), (separator, 6, crlf))
                    frames = list(t.propose(raw))
                    self.assertEqual(len(frames), 2)
                    self.assertEqual(frames[0][1]["partitions"], 1)
                    self.assertGreater(frames[1][1]["partitions"], 1)
                    for frame, meta in frames:
                        self.assertGreaterEqual(meta["rows"], 599)
                        self.assertLessEqual(len(frame), t.limit(len(raw)))
                        self.check(frame, raw)

    def test_irregular_and_quotes(self):
        data = sheet().replace(b"\r\n", b"\n", 5).replace(b"100%", b'"a,b\nc"', 6)
        data = b"\xef\xbb\xbf" + data + b"\r\n" + b"\xff" * 3000
        trials = list(t.propose(data))
        self.assertTrue(trials)
        for frame, meta in trials:
            self.assertLess(meta["covered_bytes"], len(data))
            self.check(frame, data)
        for invalid in (
            b"",
            b"\n" * 10000,
            b"plain english\n" * 1000,
            b"\0" + sheet(),
            b"1,2\n" * 3,
            (b"x," * 80 + b"y\n") * 140,
        ):
            self.assertFalse(list(t.propose(invalid)))

    def test_decimal_extremes(self):
        rng = random.Random(40617)
        for digits in (0, 1, 6, 17):
            for pad in (0, 18 - digits):
                for dot in (0,) if not digits else (44, 46):
                    for order in range(3):
                        values = [-t.MAX_INT, t.MAX_INT, -t.MAX_INT, None, 0, -1, 1, None]
                        values += [rng.randint(-t.MAX_INT, t.MAX_INT) for _ in range(90)]
                        expected = []
                        for i in values:
                            if i is None:
                                expected.append(b"?\tx\n")
                                continue
                            scale = 10**digits
                            whole, part = divmod(abs(i), scale)
                            s = (b"-" if i < 0 else b"") + str(whole).encode().zfill(pad)
                            if digits:
                                s += bytes((dot,)) + str(part).encode().zfill(digits)
                            expected.append(s + b"\tx\n")
                        mode, arg, b = t._numbers(values, (dot, pad, digits, b"?"), order)
                        frame = self.one_column(len(values), mode, arg, b)
                        self.check(frame, b"".join(expected))

    @staticmethod
    def one_column(n, mode, arg, b):
        return (
            t.HEAD.pack(9, 0, 2, 1, n, n)
            + bytes(n)
            + t.COL.pack(mode, arg, len(b))
            + b
            + t.COL.pack(t.CONST, 0, 1)
            + b"x"
        )

    def test_spelling_exceptions_and_padding(self):
        for values in (
            [b"2", b"0", b"-5", b"?", b"-309"],
            [b"013", b"009", b"", b"000"],
            [b"-1,10", b"0,20", b"?"],
        ):
            cells = values * 60
            items, props = t._numeric(cells)
            for order in range(3):
                mode, arg, b = t._numbers(items, props, order)
                self.check(
                    self.one_column(len(cells), mode, arg, b), b"".join(c + b"\tx\n" for c in cells)
                )
        for cells in (
            [b"001", b"13"],
            [b"1", b"?", b"NA"],
            [b"2.01", b"7.1", b"-0.00", b"?"],
            [b"+1", b"-0"],
        ):
            self.assertIsNone(t._numeric(cells * 60))

    def test_all_column_types_and_bad_payloads(self):
        for k, x, v, expected in (
            (t.RAW, 0, b"y\0\0", b"y\tx\n\tx\n"),
            (t.FIXED, 0, b"aa11", b"aa\tx\n11\tx\n"),
            (t.CONST, 0, b"", b"\tx\n\tx\n"),
            (t.LOOKUP, 1, b"q\0ab\0\1\0", b"ab\tx\nq\tx\n"),
        ):
            frame = self.one_column(2, k, x, v)
            self.check(frame, expected)
            for i in range(len(frame)):
                self.reject(frame[:i], len(expected))
            self.reject(frame + b"\0", len(expected))
            self.reject(frame, len(expected) + 1)
            self.reject(frame, len(expected) - 1)
        for k, x, v in (
            (t.RAW, 0, b"y\0x"),
            (t.RAW, 0, b"y\0x\0e"),
            (t.RAW, 1, b"\0\0"),
            (t.FIXED, 0, b"a"),
            (t.CONST, 1, b"a"),
            (t.LOOKUP, 0, b"a\0\x01\0"),
            (t.LOOKUP, 0, b"v\0a\0\0"),
            (t.NUMBER, 46, t.NUM.pack(0, 0, 1, 1, 0) + b"\x01\x01"),
            (t.NUMBER, 0, t.NUM.pack(0, 0, 2, 8, 0) + b"\xff" * 16),
            (t.NUMBER, 0, t.NUM.pack(0, 0, 4, 1, 0) + b"\1\1"),
            (t.NUMBER, 0, t.NUM.pack(0, 0, 0, 1, 12) + b"\1\1"),
            (99, 0, b"xx"),
        ):
            self.reject(self.one_column(2, k, x, v), 8)

    def test_invalid_record_layout(self):
        frame = self.one_column(2, t.CONST, 0, b"Y")
        for pos, value in (
            (0, 0),
            (1, 3),
            (2, 1),
            (2, 65),
            (3, 0),
            (3, 33),
            (3, 2),
            (4, 0),
            (6, 255),
            (8, 1),
            (10, 1),
            (12, 1),
            (12, 255),
            (13, 254),
        ):
            bad = bytearray(frame)
            bad[pos] = value
            self.reject(bytes(bad), 8)
        self.reject(frame, 0)
        self.reject(frame, t.MAX_GROUP + 1)
        for raw in (b"\xff", b"\xff" + t.U32.pack(0), b"\xff" + t.U32.pack(20) + b"a"):
            self.reject(t.HEAD.pack(9, 0, 2, 1, 2, len(raw) + 2) + b"\0\0" + raw + frame[14:], 8)
