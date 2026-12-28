"""AC23 bit-exact DEFLATE projections, input boundaries and archive routing."""

import copy
import gzip
import hashlib
import io
import random
import struct
import unittest
import zipfile
import zlib
from unittest.mock import patch

from aca import archive, fit, routing, rules, solid
from aca import deflate as D
from aca.cli import parser
from aca.core import ACAError
from aca.planner import check_plan

from .test_engine import Fixtures

K = rules.kernels
NATIVE = hasattr(K, "deflate_tokens") and hasattr(K, "undeflate")
FIXED = [8] * 144 + [9] * 112 + [7] * 24 + [8] * 8 + [5] * 32
TABLE = bytes(a | b << 4 for a, b in zip(FIXED[::2], FIXED[1::2], strict=True))
RAW = bytes.fromhex(
    "6360646266616563e7e0e4e2e6e1e5e317101412161115139790949296919593"
    "5750545256515553d7d0d4d2d6d1d5d30700"
)


def literal_layout(start=3, end=394, data=bytes(range(48)), table=TABLE):
    # Fixed codes in a raw DEFLATE block. Keep all six ignored high bits.
    pad = b"A" * 128
    head = D.ROW.pack(len(pad) * 8 + start, len(pad) * 8 + end, len(data), 0)
    return D.U32.pack(1) + head + table + pad + bytes((3, 252)) + data


def samples():
    rng = random.Random(9863822)
    base = bytes(rng.choices(range(48), k=24576))
    for i in range(4):
        changed = bytearray(base)
        for _ in range(4 + i):
            changed[rng.randrange(len(base))] = rng.randrange(256)
        yield bytes(changed)


def chunk(tag, b):
    return struct.pack(">I", len(b)) + tag + b + struct.pack(">I", zlib.crc32(tag + b))


def png(contents):
    filtered = b"".join(b"\0" + contents[j : j + 256] for j in range(0, len(contents), 256))
    data = zlib.compress(filtered, 9)
    parts = [data[:1], b""] + [data[j : j + 1023] for j in range(1, len(data), 1023)]
    return (
        D._PNG
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 256, len(contents) // 256, 8, 0, 0, 0, 0))
        + b"".join(chunk(b"IDAT", part) for part in parts)
        + chunk(b"IEND", b"")
    )


def zipped(data):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("folder/data.bin", data)
        z.writestr("opaque.txt", b"literal", compress_type=zipfile.ZIP_STORED)
    return stream.getvalue()


class DeflateFormat(unittest.TestCase):
    def both(self, body, size, expected=None):
        for kernel in (None, K) if NATIVE else (None,):
            if expected is None:
                with self.assertRaises(ACAError):
                    D.inverse(body, size, kernel)
            else:
                self.assertEqual(D.inverse(body, size, kernel), expected)

    def test_portable_fixed_codes_and_nonzero_padding(self):
        raw = RAW[:-1] + bytes([252])
        self.assertEqual(zlib.decompress(raw, -15), bytes(range(48)))
        expected = b"A" * 128 + raw
        body = literal_layout()
        self.both(body, len(expected), expected)
        for k, codec in ((solid.DEFLATE_ZSTD, "zstd-19"), (solid.DEFLATE_LZMA, "lzma2")):
            frame = routing.frame(body, codec)
            digest = hashlib.sha256(expected).digest()
            for direct in (False, True):
                self.assertEqual(
                    solid.expand(k, frame, len(expected), digest, wide=True, direct=direct),
                    expected,
                )
                for bad in (frame[:-1], frame + b"\0"):
                    with self.assertRaises(ACAError):
                        solid.expand(k, bad, len(expected), digest, wide=True, direct=direct)
                with self.assertRaises(ACAError):
                    solid.expand(k, frame, len(expected), b"0" * 32, wide=True, direct=direct)

    def test_body_edges_and_shared_partial_bytes(self):
        # Two bodies may share a boundary byte. Every possible alignment
        # must retain both neighbors even if the output writer uses wide stores.
        for shift in range(8):
            for high in range(8):
                prefix = b"Z" * 256
                first = len(prefix) * 8 + shift
                a = bytes([155]) * high + bytes([41]) * (45 - high)
                b = bytes(range(36))
                bits = ""
                rows = b""
                gaps = prefix + (bytes([(1 << shift) - 1]) if shift else b"")
                for index, chunk in enumerate((a, b)):
                    start = first + len(bits)
                    if index and start % 8:
                        gaps += b"\0"
                    bits += "".join(f"{48 + v:08b}" if v < 144 else f"{256 + v:09b}" for v in chunk)
                    bits += "0" * 7
                    rows += D.ROW.pack(start, first + len(bits), len(chunk), 0)
                tail = (-(first + len(bits))) % 8
                if tail:
                    gaps += bytes([256 - (1 << (8 - tail))])
                raw = "1" * shift + bits + "1" * tail
                expected = prefix + int(raw[::-1], 2).to_bytes(len(raw) // 8, "little")
                layout = D.U32.pack(2) + rows + TABLE * 2 + gaps + a + b
                self.both(layout, len(expected), expected)

    def test_longest_codes_and_multibyte_run(self):
        # An incomplete canonical tree is legal in the reconstruction layout.
        # Use 15-bit codes and the 284 variant of 258 (48 bits per pair).
        literals = b"\xff" * 513
        matches = 12
        first = 3
        run = bytes([255, 255, 3]) + bytes(matches - 1)
        alphabet = b"\xff" * 160
        token = f"{284:015b}" + "1" * 5 + f"{29:015b}" + "1" * 13
        bits = f"{255:015b}" * len(literals) + token * matches + f"{256:015b}"
        end = first + len(bits)
        tail = (-end) % 8
        raw = "110" + bits + "1" * tail
        gap = bytes([3, 256 - (1 << (8 - tail))]) if tail else b"\x03"
        expected = int(raw[::-1], 2).to_bytes(len(raw) // 8, "little")
        layout = (
            D.U32.pack(1)
            + D.ROW.pack(first, end, len(literals), matches)
            + alphabet
            + gap
            + literals
            + run
            + b"\xff" * (3 * matches)
        )
        self.both(layout, len(expected), expected)
        # A 258 flag with a shorter length must fail even with bits left over.
        bad = bytearray(layout)
        bad[-3 * matches] = 254
        self.both(bytes(bad), len(expected))

    def test_invalid_extent_and_trailing_data(self):
        p = literal_layout()
        n = 128 + len(RAW)
        for body in (
            p[:3],
            p[:-1],
            p + b"0",
            literal_layout(end=393),
            literal_layout(end=395),
            literal_layout(end=250),
            literal_layout(start=395),
            literal_layout(start=30),
            D.U32.pack(0) + p[4:],
            D.U32.pack(D.MAX_ROWS + 1) + p[4:],
        ):
            self.both(body, n)
        for size in (0, 1, n - 1, n + 1, D.MAX_GROUP + 1):
            self.both(p, size)

    def test_invalid_codes_and_noncanonical_gaps(self):
        n = 128 + len(RAW)
        for t in (b"\0" * 160, b"\x11" * 160, TABLE[:128] + b"\0" + TABLE[129:]):
            self.both(literal_layout(table=t), n)
        for pos, bit in ((-50, 8), (-49, 1)):
            bad = bytearray(literal_layout())
            bad[pos] ^= bit
            self.both(bytes(bad), n)

    def test_join_limits_and_overlap(self):
        n = 128 + len(RAW)
        p = literal_layout()
        for v in ((), (n,), (100, 101), (99, 80), (0xFFFFFFFF,)):
            b = struct.pack(f"<{2 + len(v)}I", D.JOINED | 1, len(v), *v) + p[4:]
            self.both(b, n)
        self.both(struct.pack("<II", D.JOINED | 1, 1), n)

    def test_each_length_and_distance_class(self):
        ll, dd = D._codes(FIXED[:288]), D._codes(FIXED[288:])
        for value in range(256):
            for d in (0, 1, 2, 3, *D.DIST_BASE, 32767):
                end = (
                    ll[257 + D.LENGTHS[value]][1]
                    + D.LEN_BITS[D.LENGTHS[value]]
                    + 5
                    + max(0, d.bit_length() - 2)
                )
                w = D._Writer(bytearray(8), 0, end)
                D._put_match(w, ll, dd, value, d)
                w.finish()
        w = D._Writer(bytearray(8), 0, 8 + 5 + 5)
        D._put_match(w, ll, dd, 255, 32768)
        w.finish()
        with self.assertRaises(ACAError):
            D._put_match(w, ll, dd, 1, 32768)


class Locators(unittest.TestCase):
    def test_headers_and_caps(self):
        self.assertFalse(D.probe(b"PK\x03\x04"))
        self.assertFalse(D.probe(b"\x1f\x8b\x08"))
        self.assertTrue(D.probe(b"\x78\x9c"))
        self.assertFalse(D.probe(b"\x78\x9d"))
        self.assertFalse(D._zlib(b"\x78\x20", 0))
        self.assertFalse(D.probe(b"\x1f\x8b\x08\xe0" + b"0" * 24))
        self.assertIsNone(D._gzip(b"\x1f\x8b\x08\x04" + b"0" * 6, 0))
        self.assertIsNone(D._gzip(b"\x1f\x8b\x08\x08" + b"0" * 70000, 0))
        h = b"\x1f\x8b\x08\x1e" + b"0" * 6 + b"\x03\0xyzname\0note\0ab"
        self.assertEqual(D._gzip(h, 0), len(h))
        self.assertEqual(D._locations(h + b"zzz"), D.U32.pack(len(h)))
        self.assertIsNone(D._zip(b"PK\x03\x04\0\0\x01\0\x08\0" + bytes(26), 0))
        self.assertIsNone(D.transform(bytes(12), K))
        self.assertIsNone(D.transform(gzip.compress(random.Random(5).randbytes(2048)), None))

    def test_chunk_reconnection(self):
        data = png(next(samples()))
        body, cuts = D._join(data)
        self.assertGreater(len(cuts), 5)
        self.assertEqual(cuts[1] - cuts[0], 12)
        self.assertEqual(len(body), len(data))
        self.assertEqual(D._unjoin(body, cuts), data)
        self.assertTrue(D._locations(body))


@unittest.skipUnless(NATIVE, "Build the AC23 encoder")
class NativeTokens(unittest.TestCase):
    def test_wrappers_and_disjoint_streams(self):
        for wrap in (zlib.compress, gzip.compress, zipped, png):
            data = b"".join(wrap(x) for x in samples())
            body, stats = D.transform(data, K)
            self.assertGreater(stats["matches"], 0)
            self.assertGreaterEqual(stats["blocks"], 4)
            self.assertEqual(bool(stats["joins"]), wrap is png)
            self.assertEqual(D.inverse(body, len(data)), data)
            self.assertEqual(D.inverse(body, len(data), K), data)

    def test_fixed_dynamic_stored_and_flush(self):
        for mode in (
            zlib.Z_FIXED,
            zlib.Z_DEFAULT_STRATEGY,
            zlib.Z_RLE,
            zlib.Z_HUFFMAN_ONLY,
            zlib.Z_FILTERED,
        ):
            data = next(samples())
            packer = zlib.compressobj(7, zlib.DEFLATED, -15, 8, mode)
            raw = (
                packer.compress(data)
                + packer.flush(zlib.Z_SYNC_FLUSH)
                + packer.compress(data)
                + packer.flush()
            )
            framed = b"x" * 64 + raw + b"z" * 18
            body = K.deflate_tokens(framed, D.U32.pack(64))
            self.assertIsNotNone(body)
            self.assertEqual(K.undeflate(body, len(framed)), framed)
            self.assertEqual(D.inverse(body, len(framed)), framed)
        c = zlib.compressobj(0, zlib.DEFLATED, -15)
        stored = c.compress(next(samples())) + c.flush()
        self.assertIsNone(K.deflate_tokens(stored, bytes(4)))

    def test_incomplete_stream_and_bad_offsets(self):
        data = gzip.compress(next(samples()))
        for n in range(1, 48):
            p = K.deflate_tokens(data[:n], bytes(4))
            if p:
                self.assertEqual(K.undeflate(p, n), data[:n])
        for raw in (
            b"",
            b"1",
            b"123",
            bytes(8),
            D.U32.pack(len(data)),
            struct.pack("<II", 2, 1),
            bytes(4 * D.MAX_ROWS + 4),
        ):
            with self.assertRaises(ValueError):
                K.deflate_tokens(data, raw)
        for body in (b"", b"1", bytes(8), D.U32.pack(1) + bytes(200)):
            with self.assertRaises(ValueError):
                K.undeflate(body, 1000)

    def test_mutations_have_the_same_contract(self):
        rng = random.Random(2341)
        body = literal_layout()
        n = len(RAW) + 128

        def run(data, k):
            try:
                return D.inverse(data, n, k)
            except ACAError:
                return None

        for _ in range(400):
            data = bytearray(body)
            data[rng.randrange(len(body))] ^= rng.randrange(1, 256)
            self.assertEqual(run(bytes(data), None), run(bytes(data), K))

    def test_code_at_unaligned_bit(self):
        expected = b"A" * 128 + RAW[:-1] + bytes([252])
        self.assertEqual(K.deflate_tokens(expected, D.U32.pack(128)), literal_layout())


@unittest.skipUnless(NATIVE, "Build the AC23 encoder")
class DeflateArchive(Fixtures):
    def setUp(self):
        super().setUp()
        for i, x in enumerate(samples()):
            (self.src / f"release-{i}.gz").write_bytes(gzip.compress(x, mtime=0))

    def policy(self, **kw):
        return self.plan(features=["deflate"], sample_mib=1, **kw)

    def test_plan_and_validation(self):
        p = self.policy()
        self.assertTrue(p["routes"]["packed"]["deflate"])
        self.assertTrue(p["optimize"])
        self.assertEqual(
            parser().parse_args(["plan", "x", "--structure-feature", "deflate"]).features,
            ["deflate"],
        )
        check_plan(p)
        for k, v in (("kind", "json"), ("deflate", 1), ("deflate", False), ("group_mib", 128)):
            q = copy.deepcopy(p)
            q["group_mib"] = 128
            q["routes"]["packed"][k] = v
            with self.assertRaises(ACAError):
                check_plan(q)
        for q in (dict(p, features=["records"]), dict(p, optimize=False)):
            with self.assertRaises(ACAError):
                check_plan(q)
        self.assertNotIn("deflate", self.policy(group_mib=128)["routes"]["packed"])
        store = self.policy(overrides={"packed": "store"})
        self.assertNotIn("deflate", store["routes"]["packed"])

    def test_selected_member_and_version_gate(self):
        p = self.policy()
        stats = archive.pack([self.src], self.archive, p, pack_memory_mib=1)
        self.assertEqual(stats["solid_methods"], {"deflate_zstd": 1})
        self.assertGreater(stats["optimization_trials"]["deflate"]["saved_vs_previous_bytes"], 0)
        b = self.archive.read_bytes()
        self.assertEqual(b[:8], solid.MAGIC23)
        self.assertTrue(archive.read_archive(self.archive, decoder="stream")["verified"])
        if hasattr(K, "frame_decode"):
            row = archive.read_archive(self.archive, decoder="native")
            self.assertEqual(row["decoder_counts"], {"native_deflate_zstd": 1})
        member = self.src.name + "/release-2.gz"
        with patch.object(rules, "kernels", None):
            self.assertTrue(self.restore(member=member)["verified"])
        self.assertEqual(
            (self.dest / member).read_bytes(), (self.src / "release-2.gz").read_bytes()
        )
        self.assertFalse((self.dest / self.src.name / "release-1.gz").exists())
        src = solid.MAGIC22 + b[8:-32]
        self.archive.write_bytes(src + hashlib.sha256(src).digest())
        with self.assertRaises(ACAError):
            archive.read_archive(self.archive)

    def test_fit_against_previous_layout(self):
        original = self.home / "regular.aca"
        archive.pack(
            [self.src], original, self.plan(optimize=True, features=["records"], sample_mib=1)
        )
        archive.pack([self.src], self.archive, self.policy(goal="smallest"))
        self.assertLess(self.archive.stat().st_size, original.stat().st_size)
        for i, order in enumerate(((original, self.archive), (self.archive, original))):
            target = self.home / f"fit-{i}"
            fit.fit([(*order, target)], self.archive.stat().st_size, memory_mib=1)
            self.assertEqual(target.read_bytes(), self.archive.read_bytes())

    def test_fallback_and_speed_guard(self):
        p = self.policy(goal="fast")
        with patch.object(routing, "_fast_utf8", return_value=False) as guard:
            a = archive.pack([self.src], self.archive, p)
        self.assertTrue(guard.called)
        self.assertFalse(set(a["solid_methods"]) & {"deflate_zstd", "deflate_lzma2"})
        with patch.object(rules, "kernels", None):
            new = self.home / "portable.aca"
            archive.pack([self.src], new, p)
            self.assertNotEqual(new.read_bytes()[:8], solid.MAGIC23)
            self.assertTrue(archive.read_archive(new)["verified"])
