"""AC20 format bounds, exact predictor arithmetic and archive routing."""

import copy
import hashlib
import random
import struct
import unittest
from array import array
from compression import zstd
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from aca import fit, routing, rules, solid, surfaces
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import ACAError
from aca.planner import check_plan
from tests.test_engine import Fixtures

K = rules.kernels
COEFF = (60, 19, 18, -13, -11, -4, -3, 6, 2, -10)
NATIVE = all(hasattr(K, name) for name in ("encode_surface", "unsurface"))


def zero_frame(width=17, flags=0, weights=COEFF, *, edges=b"", table=None, body=None):
    # Independent single-symbol model. Every residual is zero, even for
    # fewer than four samples, which leave some initial states untouched.
    if table is None:
        table = struct.pack("<H", 4096) + bytes(surfaces.TABLE_BYTES - 2)
    if body is None:
        body = surfaces.STATES.pack(0, *([65536] * 4))
    head = surfaces.HEADER.pack(width, flags, *weights, len(table := zstd.compress(table)))
    return head + edges + table + body


class Format(unittest.TestCase):
    def test_zero_plane_and_edges(self):
        for n in (4, 5, 16, 17, 421, 5002):
            for flags in range(8):
                start = int(bool(flags & 2))
                count, tail = divmod(n - start, 2)
                edges = b"!" * start + b"?" * tail
                pair = b"\0\x80" if flags & 4 else b"\0\0"
                if flags & 1:
                    pair = pair[::-1]
                raw = b"!" * start + pair * count + b"?" * tail
                frame = zero_frame(flags=flags, edges=edges)
                for kernels in (None, K):
                    self.assertEqual(surfaces.inverse(frame, len(raw), kernels), raw)

    def test_archive_checksum_and_mode(self):
        frame, data = zero_frame(), bytes(1000)
        kind = solid.SURFACE_ANS
        for direct in (True, False):
            log = []
            result = solid.expand(
                kind,
                frame,
                1000,
                hashlib.sha256(data).digest(),
                wide=True,
                direct=direct,
                telemetry=log,
            )
            self.assertEqual(result, data)
            self.assertEqual(
                log, [("native_" if direct and NATIVE else "stream_") + "surfaces_ans"]
            )
            with self.assertRaises(ACAError):
                solid.expand(kind, frame, len(data), b"x" * 32, wide=True, direct=direct)
        for size, wide in ((1000, False), (surfaces.MAX_GROUP + 1, True), (16, True)):
            with self.assertRaises(ACAError):
                solid.expand(kind, frame, size, b"x" * 32, wide=wide)
        self.assertFalse(solid._dispatch(1000, len(frame), kind, True, 0, "stream")[0])
        self.assertEqual(solid._dispatch(1000, len(frame), kind, True, 0, "auto")[0], NATIVE)

    def test_structural_errors(self):
        valid = zero_frame()
        zero = bytes(surfaces.TABLE_BYTES)
        states = surfaces.STATES.pack
        bad = [
            zero_frame(width=15),
            zero_frame(width=4097),
            zero_frame(flags=8),
            zero_frame(weights=(0,) * 10),
            zero_frame(table=zero),
            zero_frame(table=zero[:-1]),
            zero_frame(table=b"\x01\x10" + zero[2:]),
            zero_frame(table=b"\xff\x0f" + zero[2:]),
            zero_frame(table=b"\0\x10" + zero[2:-2] + b"\x01\x00"),
            zero_frame(table=zero[:256] + b"\0\x10" + zero[258:]),
            zero_frame(body=states(0, 0, 65536, 65536, 65536)),
            zero_frame(body=states(0, 65537, 65536, 65536, 65536)),
            zero_frame(body=states(3, *([65536] * 4))),
            zero_frame(body=states(1, *([65536] * 4)) + b"\x01"),
            valid + b"x",
            valid + b"xx",
            valid[:13] + b"\0\0" + valid[15:],
            valid[:13] + b"\xff\xff" + valid[15:],
            valid[:15] + b"BAD!" + valid[19:],
        ]
        bad.extend(valid[:n] for n in range(len(valid)))
        for i, frame in enumerate(bad):
            with self.subTest(number=i):
                for kernels in (None, K):
                    with self.assertRaises(ACAError):
                        surfaces.inverse(frame, 5432, kernels)
        for size in (0, -1, 3, surfaces.MAX_GROUP + 1):
            with self.assertRaises(ACAError):
                surfaces.inverse(valid, size)

    def test_end_bits_are_zero_and_exact(self):
        # Four repeated symbol-128 errors need 28 low bits, little endian.
        table = bytearray(surfaces.TABLE_BYTES)
        struct.pack_into("<H", table, 256, 4096)
        head = surfaces.STATES.pack(4, *([65536] * 4))
        frame = zero_frame(table=bytes(table), body=head + bytes(4))
        raw = struct.pack("<4H", 64, 128, 192, 256)
        for k in (None, K):
            self.assertEqual(surfaces.inverse(frame, 8, k), raw)
            with self.assertRaises(ACAError):
                surfaces.inverse(frame[:-1] + b"\x10", 8, k)

    def test_no_native_encoder_and_boundaries(self):
        self.assertIsNone(surfaces.hint(bytes(2400)))
        self.assertIsNone(surfaces.propose(bytes(65536), "smallest", None))
        self.assertIsNone(surfaces.propose(b"0" * 60000, "balanced", K))
        self.assertIsNone(surfaces._solve([]))
        self.assertIsNone(surfaces.hint(random.Random(291).randbytes(65536)))


@unittest.skipUnless(NATIVE, "Requires the optional AC20 kernels")
class Native(unittest.TestCase):
    def test_signed_parameters_and_clipped_boundaries(self):
        rng = random.Random(1212)
        for i in range(72):
            w = rng.choice((16, 17, 18, 19, 21, 22, 24, 31, 167, 513, 4096))
            size = rng.choice((4, 5, 37, 817, 4095, 4 * w + 1, 15 * w + 3))
            raw = rng.randbytes(size)
            coeff = (-128, 127, 65) + (0,) * 7 if i % 3 else COEFF
            params = surfaces.PARAMS.pack(w, i % 8, *coeff)
            encoded, _ = surfaces._encode(raw, params, K)
            self.assertEqual(surfaces.inverse(encoded, len(raw)), raw)
            self.assertEqual(surfaces.inverse(encoded, len(raw), K), raw)

    def test_eight_row_stripes_and_partial_tails(self):
        # Include the width gate, no full stripe, one or more stripes and
        # both sides of every residual byte alignment.
        rng = random.Random(2828)
        for i, w in enumerate((63, 64, 65, 67, 70, 71, 72, 81, 96, 271, 513, 1201, 4096)):
            flags = i % 8
            coeff = (-128, 127, 65) + (0,) * 7 if i % 2 else COEFF
            params = surfaces.PARAMS.pack(w, flags, *coeff)
            for n in (10 * w - 1, 10 * w, 18 * w + 3):
                raw = rng.randbytes(2 * n + int(bool(flags & 2)) + (n % 2))
                encoded, _ = surfaces._encode(raw, params, K)
                self.assertEqual(surfaces.inverse(encoded, len(raw), K), raw)
                if w <= 100 or n == 10 * w:
                    self.assertEqual(surfaces.inverse(encoded, len(raw)), raw)

    def test_stable_symbols_and_model(self):
        raw = random.Random(19135).randbytes(52003)
        opts = surfaces.PARAMS.pack(151, 7, *COEFF)
        coded = K.encode_surface(raw, opts)
        self.assertEqual(
            hashlib.sha256(coded).hexdigest(),
            "14d66b261010fb622b152d59080db74d6bbf90788a0fd06d53f57af403201980",
        )

    def test_parallel_fits_have_no_shared_model(self):
        def sample(i):
            rng = random.Random(i)
            x = rng.randrange(-63, 124)
            raw = rng.randbytes(21700 + i)
            p = surfaces.PARAMS.pack(16 + i, i % 8, x, 64 - x, *([0] * 8))
            encoded, _ = surfaces._encode(raw, p, K)
            self.assertEqual(surfaces.inverse(encoded, len(raw), K), raw)
            return encoded

        expected = [sample(i) for i in range(32)]
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(list(pool.map(sample, range(32))), expected)

    def test_native_api_rejects_unbounded_inputs(self):
        params = surfaces.PARAMS.pack(128, 0, *COEFF)
        raw = bytes(817)
        table = struct.pack("<H", 4096) + bytes(surfaces.TABLE_BYTES - 2)
        valid = zero_frame()
        for data, opts in (
            (raw, params[:-1]),
            (raw, params + b"\0"),
            (raw, bytes(13)),
            (raw[:3], params),
            (raw, surfaces.PARAMS.pack(16, 8, *COEFF)),
            (raw, surfaces.PARAMS.pack(5000, 0, *COEFF)),
            (bytearray(raw), params),
            (raw, bytearray(params)),
        ):
            with self.assertRaises((ValueError, TypeError)):
                K.encode_surface(data, opts)
        for f, t, n in (
            (valid, table[:-1], 817),
            (valid, table, -1),
            (valid, table, surfaces.MAX_GROUP + 1),
            (valid[:4], table, 817),
            (valid, table, 3),
            (valid[:-1], table, 817),
            (valid, table + table, 817),
            (valid, bytes(len(table)), 817),
            (zero_frame(flags=9), table, 817),
            (zero_frame(width=11), table, 817),
            (valid, bytearray(table), 817),
            (bytearray(valid), table, 817),
        ):
            with self.assertRaises((ValueError, TypeError)):
                K.unsurface(f, t, n)

    def test_fast_checked_reloads_and_raw_bits(self):
        raw = random.Random(9876).randbytes(17321)
        f, _ = surfaces._encode(raw, surfaces.PARAMS.pack(197, 5, *COEFF), K)
        *_, body = surfaces._unpack(f, len(raw))
        low = int.from_bytes(f[body : body + 4], "little")
        self.assertGreater(low, 100)
        self.assertGreater(len(f) - body - 20 - low, 30)
        for bad in (
            f[:-2],
            f + b"\x00\x00",
            f[:body] + b"\xff" * 4 + f[body + 4 :],
            f[:body] + bytes(4) + f[body + 4 :],
        ):
            for m in (None, K):
                with self.assertRaises(ACAError):
                    surfaces.inverse(bad, len(raw), m)


def hills(w=257, h=229):
    rng = random.Random(42)
    a = array("H")
    prev = [20000 + rng.randrange(370) for _ in range(w)]
    for _ in range(h):
        row = []
        for x in range(w):
            current = prev[x] + (row[x - 1] - prev[x - 1] if x else 0) + rng.randrange(-4, 5)
            row.append(current)
            a.append(current & 65535)
        prev = row
    import sys

    if sys.byteorder == "little":
        a.byteswap()
    return a.tobytes()


@unittest.skipUnless(NATIVE, "Requires the optional AC20 kernels")
class SurfaceArchive(Fixtures):
    def setUp(self):
        super().setUp()
        self.raw = hills()
        (self.src / "test.bin").write_bytes(self.raw)

    def test_phase_order_and_center(self):
        self.assertEqual(surfaces.hint(self.raw), (257, 1))
        rows, flags = surfaces._points(self.raw, 257, 1, 1100)
        self.assertGreater(len(rows), 999)
        self.assertEqual(flags, 1)
        coeff = surfaces._solve(rows)
        self.assertEqual(sum(coeff), 64)
        self.assertTrue(all(-128 <= v < 128 for v in coeff))
        for i in (0, 1):
            data = b"K" * i + self.raw + b"Z"
            trial = surfaces.propose(data, "smallest", K)
            self.assertIsNotNone(trial)
            payload, info = trial
            self.assertLess(len(payload), len(data) // 3)
            self.assertEqual(surfaces.inverse(payload, len(data)), data)
            self.assertEqual(surfaces.inverse(payload, len(data), K), data)

    def test_read_plan_verify_extract_and_downgrade(self):
        self.assertEqual(
            parser().parse_args(["plan", "src", "--structure-feature", "surfaces"]).features,
            ["surfaces"],
        )
        p = self.plan(features=["surfaces"], sample_mib=1, goal="smallest")
        route = next(iter(p["routes"].values()))
        self.assertTrue(p["optimize"] and route["surfaces"])
        for field, setting in (
            ("surfaces", 1),
            ("surfaces", False),
            ("kind", "sqlite"),
            ("utf8", True),
        ):
            bad = copy.deepcopy(p)
            next(iter(bad["routes"].values()))[field] = setting
            if field == "utf8":
                bad["features"].append("utf8")
            with self.assertRaises(ACAError):
                check_plan(bad)
        for bad in (dict(p, features=["units16"]), dict(p, optimize=False)):
            with self.assertRaises(ACAError):
                check_plan(bad)
        a = pack([self.src], self.archive, p, workers=2, pack_memory_mib=1)
        self.assertEqual(a["solid_methods"], {"surfaces_ans": 1})
        self.assertEqual(a["chosen_codecs"], {"surfaces-ans": 1})
        self.assertGreater(a["optimization_trials"]["surfaces"]["saved_vs_previous_bytes"], 0)
        raw = self.archive.read_bytes()
        self.assertEqual(raw[:8], solid.MAGIC20)
        self.assertTrue(read_archive(self.archive, decoder="stream", memory_mib=1)["verified"])
        with patch.object(rules, "kernels", None):
            self.assertTrue(self.restore(member=self.src.name + "/test.bin")["verified"])
        self.assertMatches(self.src)
        changed = solid.MAGIC19 + raw[8:-32]
        self.archive.write_bytes(changed + hashlib.sha256(changed).digest())
        with self.assertRaises(ACAError):
            read_archive(self.archive)

    def test_fit_both_orders_and_fast_guard(self):
        old = self.home / "old"
        for path, features in ((old, ["records"]), (self.archive, ["surfaces"])):
            p = self.plan(features=features, optimize=True, sample_mib=1, goal="smallest")
            pack([self.src], path, p, workers=2)
        self.assertEqual(old.read_bytes()[:8], solid.MAGIC11)
        self.assertLess(self.archive.stat().st_size, old.stat().st_size)
        for i, pair in enumerate(((old, self.archive), (self.archive, old))):
            out = self.home / f"result{i}"
            stats = fit.fit(
                [(*pair, out)], self.archive.stat().st_size, group_workers=2, memory_mib=1
            )
            self.assertTrue(stats["verified"])
            self.assertEqual(out.read_bytes(), self.archive.read_bytes())
        p = self.plan(features=["surfaces"], goal="fast", sample_mib=1)
        with patch.object(routing, "_fast_utf8", return_value=False) as gate:
            stats = pack([self.src], self.home / "fast", p)
            gate.assert_called()
        self.assertNotIn("surfaces_ans", stats["solid_methods"])

    def test_missing_encoder_skips_new_method(self):
        policy = self.plan(features=["surfaces"], sample_mib=1)
        with patch.object(rules, "kernels", None):
            stats = pack([self.src], self.archive, policy)
        self.assertNotIn("surfaces_ans", stats["solid_methods"])
        self.assertEqual(self.archive.read_bytes()[:8], solid.MAGIC11)
        self.assertTrue(read_archive(self.archive)["verified"])

    def test_plan_split_and_explicit_group(self):
        path = self.src / "test.bin"
        path.write_bytes((self.raw * 38)[: 4 * 1024**2 + 1])
        p = self.plan(features=["surfaces"], sample_mib=1, goal="balanced")
        route = next(iter(p["routes"].values()))
        self.assertEqual(route["group_mib"], 8)
        self.assertEqual(route["split_kib"], 1088)
        check_plan(p)
        for n in (True, 0, 960, 1040, 8192):
            bad = copy.deepcopy(p)
            next(iter(bad["routes"].values()))["split_kib"] = n
            with self.assertRaises(ACAError):
                check_plan(bad)
        for options in (dict(file_frames=True), dict(group_mib=16)):
            plan = self.plan(features=["surfaces"], sample_mib=1, goal="balanced", **options)
            self.assertNotIn("split_kib", next(iter(plan["routes"].values())))

    def test_both_screen_levels_and_all_controls(self):
        data = self.raw
        meta = dict(model_bytes=15, fitted_groups=1, surface_trials=1, transformed_bytes=len(data))
        route = dict(surfaces=True, units16=True, alphabets=True)
        payload = bytes(870)
        surface = payload, meta
        # Hold the actual inverse separate here so an exact decision boundary is testable.
        for sizes, chosen in (
            ([1000] * 8, True),
            ([1000] * 7 + [977], False),
            ([1000] * 4 + [999] * 4, False),
            ([999] * 4, False),
        ):
            result = {}
            with (
                patch.object(routing.signals, "transform", return_value=(b"s", {"grid_tiles": 1})),
                patch("aca.units16.transform", return_value=b"u"),
                patch("aca.alphabets.project", return_value=(bytes(22), b"v", 240)),
                patch.object(routing.zstd, "compress", side_effect=map(bytes, sizes)) as compress,
                patch.object(routing, "_verified_text", side_effect=lambda raw, winner: winner),
            ):
                trial = routing._screen_surface(data, route, surface, result)
                self.assertEqual(trial is not None, chosen)
                self.assertEqual(compress.call_count, len(sizes))
                if chosen:
                    self.assertEqual(trial, (solid.SURFACE_ANS, payload, 0))
                    self.assertNotIn("skipped_plain", result)
                    self.assertEqual(result["surface_trial"]["saved_vs_control_bytes"], 130)
                else:
                    self.assertFalse(result)

    def test_fit_with_unsigned_crossings(self):
        for center in (0, 32768):
            raw = b"".join(
                ((center + i % 22 - 11) & 65535).to_bytes(2, "little") for i in range(65536)
            )
            rows, flags = surfaces._points(raw, 177, 0, 2048)
            self.assertEqual(bool(flags & surfaces.CENTER), center == 32768)
            coeff = surfaces._solve(rows)
            self.assertIsNotNone(coeff)
            p = surfaces.PARAMS.pack(177, flags, *coeff)
            frame, _ = surfaces._encode(raw, p, K)
            self.assertEqual(surfaces.inverse(frame, len(raw), K), raw)
            self.assertEqual(surfaces.inverse(frame, len(raw)), raw)
