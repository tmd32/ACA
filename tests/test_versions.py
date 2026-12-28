"""Keep the reader, fit and metadata gates synchronized for every public version."""

import hashlib
from compression import zstd

from aca import archive, fit, solid
from aca.core import ACAError, Monitor
from tests.test_engine import Fixtures

# Independent wire IDs. A signature cannot silently acquire later methods.
LAST = (4, 4, 6, 8, 10, 20, 22, 24, 26, 28, 30, 32, 35, 37, 40, 41, 44, 46, 47, 51, 53)


def signature(v):
    return f"AC{v:A>2}".encode() + b"\r\n\x1a\n"


def page(data):
    frame = zstd.compress(data)
    return b"M" + solid.PAGE_HEAD.pack(len(data), len(frame)) + frame


def group(kind=0):
    body = b"wire"
    meta = (
        b"F"
        + solid.U32.pack(1)
        + b"x"
        + solid.U64.pack(len(body))
        + b"S"
        + solid.SPAN.pack(0, 0, len(body))
    )
    return (
        page(meta)
        + b"G"
        + solid.GHEAD.pack(0, len(body), len(body), kind, hashlib.sha256(body).digest())
        + body
    )


class FormatLevels(Fixtures):
    def put(self, v, data):
        wire = signature(v) + data + b"E"
        self.archive.write_bytes(wire + hashlib.sha256(wire).digest())

    def test_all_reader_levels(self):
        self.assertEqual(len(solid.VERSION), len(LAST))
        self.assertEqual(set(solid.METHOD_LIMIT), set(solid.VERSION))
        self.assertEqual(len(solid.METHODS), 1 + LAST[-1])
        for v, last in enumerate(LAST, 6):
            with self.subTest(version=v):
                self.assertEqual(solid.VERSION[signature(v)], v)
                self.assertEqual(solid.METHOD_LIMIT[signature(v)], last)
                self.put(v, group())
                report = archive.read_archive(self.archive)
                self.assertTrue(report["verified"])
                self.assertEqual(report["logical_bytes"], 4)
                self.assertEqual(report["long_range"], v >= 7)
                if v >= 9:
                    rows, _, _, magic, _ = fit._index(self.archive, Monitor())
                    self.assertEqual((magic, rows[0].kind), (signature(v), 0))
                else:
                    with self.assertRaisesRegex(ACAError, "Fit needs"):
                        fit._index(self.archive, Monitor())
                self.put(v, group(last + 1))
                with self.assertRaisesRegex(ACAError, "Invalid solid header"):
                    archive.read_archive(self.archive, mode="list")

    def test_metadata_first_supported_in(self):
        for v in solid.VERSION.values():
            for tag, first, accepted in [
                (b"X", 10, "Short prediction"),
                (b"Y", 11, "Short prefix"),
                (b"Z", 21, "Short prefix"),
            ]:
                with self.subTest(version=v, tag=tag):
                    self.put(v, page(tag))
                    msg = accepted if v >= first else "Unknown solid entry"
                    with self.assertRaisesRegex(ACAError, msg):
                        archive.read_archive(self.archive, mode="list")
            with self.subTest(version=v, tag=b"K"):
                self.put(v, b"K" + bytes(solid.dictionaries.HEADER.size))
                with self.assertRaisesRegex(
                    ACAError, "Invalid dictionary header" if v >= 8 else "Unknown solid record"
                ):
                    archive.read_archive(self.archive, mode="list")

    def test_unknown_signature(self):
        for version in (0, 5 + len(LAST) + 1, 99):
            with self.subTest(version=version):
                self.put(version, group())
                with self.assertRaises(ACAError):
                    archive.read_archive(self.archive)
