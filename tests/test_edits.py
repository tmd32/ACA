"""AC21. Cross-file edits, canonical scripts and bounded native inverses."""

import copy
import hashlib
import io
import random
import struct
import unittest
from compression import zstd
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from aca import distant, fit, routing, rules, solid
from aca import edit_search as search
from aca import edits as E
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.codecs import shuffle
from aca.core import BLOCK, ACAError
from aca.planner import check_plan
from tests.test_engine import Fixtures

K = rules.kernels
N = 4096
BASE = random.Random(344).randbytes(N)
NO_CHANGE = E.PATCH.pack(0, 1, E.GAPS, 0) + bytes(4)


def sha(data):
    return hashlib.sha256(data).digest()


def side(script=NO_CHANGE, n=N, m=N, at=N, ref=0):
    return E.COUNT.pack(1) + E.ROW.pack(at, ref, n, m, len(script)) + script


def build(body=None, *, kind=0, base=BASE):
    data = base if not kind else zstd.compress(base)
    prefix = E.HEADER.pack(kind, len(base), len(data))
    if kind:
        prefix += sha(base)
    return prefix + data + zstd.compress(side() if body is None else body)


def operation(code, body, *, word=1, method=0, table=b""):
    return E.PATCH.pack(method, word, code, len(table)) + table + body


class EditFormat(unittest.TestCase):
    def reject(self, script):
        with self.assertRaises(ACAError):
            E.assemble(BASE, side(script), 2 * N)
        if hasattr(K, "assemble_edits"):
            with self.assertRaises(ValueError):
                K.assemble_edits(BASE, side(script), 2 * N)
            with self.assertRaises(ValueError):
                K.apply_edit(BASE, N, script)

    def check(self, script, expected=BASE):
        self.assertEqual(E.assemble(BASE, side(script), 2 * N), BASE + expected)
        if hasattr(K, "assemble_edits"):
            self.assertEqual(K.assemble_edits(BASE, side(script), 2 * N), BASE + expected)
            self.assertEqual(K.apply_edit(BASE, N, script), expected)
        for direct in (False, True):
            self.assertEqual(
                distant.restore_edit(BASE, N, zstd.compress(script), sha(expected), direct=direct),
                expected,
            )

    def test_byte_exact_outer_and_inner_checks(self):
        for kind in (0, solid.ZSTD):
            data = b"ABCD" * (N // 4) if kind else BASE
            frame = build(kind=kind, base=data)
            with patch.object(rules, "kernels", None):
                self.assertEqual(
                    solid.expand(solid.EDITS, frame, 2 * N, sha(2 * data), wide=True), data * 2
                )
            for direct in (False, True):
                log = []
                self.assertEqual(
                    solid.expand(
                        solid.EDITS,
                        memoryview(frame),
                        2 * N,
                        sha(2 * data),
                        wide=True,
                        direct=direct,
                        telemetry=log,
                    ),
                    2 * data,
                )
                native = (
                    direct
                    and hasattr(K, "assemble_edits")
                    and (not kind or hasattr(K, "frame_decode"))
                )
                self.assertEqual(log, [("native_" if native else "stream_") + "edits_group"])
                for bad in (
                    b"",
                    frame[:8],
                    frame[:-1],
                    frame + b"\0",
                    frame + zstd.compress(b"x"),
                    frame[:9] + bytes([frame[9] ^ 1]) + frame[10:],
                    frame[:9] + bytes(N) + zstd.compress(b"\0\0"),
                    E.HEADER.pack(kind, N, N + 1) + frame[9:],
                    E.HEADER.pack(kind, 1, N) + frame[9:],
                    E.HEADER.pack(kind, N, 0) + frame[9:],
                ):
                    with self.assertRaises(ACAError):
                        solid.expand(
                            solid.EDITS, bad, 2 * N, sha(2 * data), wide=True, direct=direct
                        )
                with self.assertRaises(ACAError):
                    solid.expand(solid.EDITS, frame, 2 * N, bytes(32), wide=True, direct=direct)
                with self.assertRaises(ACAError):
                    solid.expand(solid.EDITS, frame, 2 * N, sha(2 * data))
        for k in (solid.EDITS, solid.DICT_ZSTD, solid.DICT_MAPPED, 255):
            with self.assertRaises(ACAError):
                E.layout(bytes([k]) + build()[1:], 2 * N)
        with self.assertRaises(ACAError):
            E.layout(build(), E.MAX_GROUP + 1)
        with self.assertRaises(ACAError):
            E._inflate(zstd.compress(b"a" * 65), 64)

    def test_no_cycles_and_no_overlap(self):
        valid = E.COUNT.pack(2) + side()[2:] + side(at=N * 2)[2:]
        self.assertEqual(E.assemble(BASE, valid, N * 3), BASE * 3)
        for raw, m in (
            (b"", 2 * N),
            (b"\0\0", 2 * N),
            (b"\xff\xff", 2 * N),
            (b"\1\0", 2 * N),
            (side() + b"!", 2 * N),
            (side()[:-1], 2 * N),
            (side(ref=1), 2 * N),
            (side(at=N - 1), 2 * N),
            (side(at=N + 1), 2 * N),
            (side(n=2047), 2 * N),
            (side(m=2047), 2 * N),
            (side(ref=0xFFFFFFFF), 2 * N),
            (side(m=BLOCK + 1), 2 * N),
            (side(at=0xFFFFFFFF), 2 * N),
            (side(), 2 * N + 1),
            (valid[: len(side())] + side(at=N * 2 - 1)[2:], 3 * N),
            (valid[: len(side())] + side(at=N * 2, ref=N)[2:], 3 * N),
        ):
            with self.assertRaises(ACAError):
                E.assemble(BASE, raw, m)
            if hasattr(K, "assemble_edits"):
                with self.assertRaises(ValueError):
                    K.assemble_edits(BASE, raw, m)

    def test_signed_jumps_fixed_rows_and_columns(self):
        # Copy with two opposite diagonal shifts. The join crosses a four-byte word.
        q = search._varint
        table = q(2047) + q(search._code(1)) + q(N - 2047) + q(search._code(-2))
        self.check(
            operation(E.GAPS, bytes(4), method=E.JUMPS, table=table), BASE[1:2048] + BASE[2046:-1]
        )
        table = E.ORDER.pack(1024, 4) + b"\x1b"
        self.check(
            operation(E.GAPS, bytes(4), method=E.ROWS, table=table),
            b"".join(BASE[i : i + 1024] for i in range(3072, -1, -1024)),
        )
        for width in E.STRIDES:
            mask = 1 << (width - 1)
            length = N // width
            col = mask.to_bytes(8, "little") + b"\1" * length + E.U32.pack(1) + b"\0\2"
            target = bytearray(BASE)
            target[0] = (target[0] + 2) & 255
            for i in range(width - 1, N, width):
                target[i] = (target[i] + 1) & 255
            self.check(operation(96 + width, col), target)
            self.reject(operation(96 + width, col[:-2] + bytes([width - 1, 2])))
        self.check(
            operation(E.BANDS, bytes([12, 1, 2, 3, 0, 1, 1])),
            BASE[:3] + bytes([(BASE[3] + 1) & 255, (BASE[4] + 1) & 255]) + BASE[5:],
        )

    def test_invalid_scripts(self):
        empty = bytes(4)
        for script in (
            b"",
            NO_CHANGE[:6],
            operation(E.RAW, bytes(N - 1)),
            operation(87, bytes(N)),
            operation(17, bytes(N)),
            operation(E.RAW, bytes(N), word=8),
            operation(E.GAPS, empty, method=3),
            operation(E.GAPS, empty, table=b"a"),
            operation(E.GAPS, empty, method=1, table=b"\x80\x00\x01"),
            operation(E.GAPS, empty, method=1, table=b"\x80" * 5),
            operation(E.GAPS, empty, method=1, table=b"\x01\x00"),
            operation(E.GAPS, empty, method=1, table=b"\x01\xff\xff\xff\x7f"),
            operation(E.GAPS, empty, method=2, table=E.ORDER.pack(1024, 4)),
            operation(E.GAPS, empty, method=2, table=E.ORDER.pack(2048, 2) + b"\x81"),
            operation(E.GAPS, empty, method=2, table=E.ORDER.pack(2, 0)),
            operation(E.GAPS, b"\1\0\0\0\0\0"),
            operation(E.GAPS, b"\1\0\0\0\x80\x20\1"),
            operation(E.BUCKETS, b"\2" + bytes(15) + b"\2\1\1\1"),
            operation(E.RUNS, E.U32.pack(1) + b"\0\1\0"),
            operation(E.SPLIT, E.U32.pack(1) + b"\xff\xff\x7f\0\1\1"),
            operation(E.BANDS, b"\0"),
            operation(E.BANDS, b"\x11\0"),
            operation(E.BANDS, bytes([12, 1, 2, 3, 16, 1, 1])),
            operation(E.BANDS, bytes([12, 1, 2, 255, 15, 1, 1])),
            operation(E.BANDS, bytes([12, 2, 2, 2, 0, 16, 0, 1, 1, 1, 1])),
            operation(96 + 8, bytes(12)),
            operation(96 + 8, struct.pack("<Q", 256) + bytes(4)),
            operation(96 + 16, struct.pack("<Q", 4) + bytes(8)),
        ):
            self.reject(script)

    def test_metadata_version_bounds_and_payload_checks(self):
        def entries(raw, permitted):
            frame = zstd.compress(raw)
            return list(
                solid._records(
                    io.BytesIO(frame),
                    [(0, len(frame), len(raw))],
                    True,
                    True,
                    edits_allowed=permitted,
                )
            )

        def row(payload, n=N, limit=None):
            count = len(payload) if limit is None else limit
            return b"Z" + distant.PREFIX.pack(2, 0, N, n, count, sha(BASE)) + payload

        payload = zstd.compress(NO_CHANGE)
        self.assertEqual(
            entries(row(payload), True), [(b"Z", (2, 0, N, N, distant.EDIT, sha(BASE), payload))]
        )
        with self.assertRaises(ACAError):
            entries(row(payload), False)
        for data in (
            b"Z",
            row(payload, 1),
            row(payload, 3 * N),
            row(b""),
            row(payload, limit=len(payload) + 1),
            row(bytes(distant.MAX_EDIT + 1)),
        ):
            with self.assertRaises(ACAError):
                entries(data, True)
        for bad in (
            b"",
            payload[:-1],
            payload + b"x",
            bytes(distant.MAX_EDIT + 1),
            zstd.compress(b"X" * (2 * N + 65)),
            zstd.compress(operation(E.GAPS, b"\0")),
        ):
            for direct in (True, False):
                with self.assertRaises(ACAError):
                    distant.restore_edit(BASE, N, bad, sha(BASE), direct=direct)
        with self.assertRaises(ACAError):
            distant.restore_edit(BASE, N, payload, b"X" * 32)
        direct, cost = solid._dispatch(N * 2, N + 40, solid.EDITS, True, 1, "auto")
        self.assertEqual(direct, hasattr(K, "assemble_edits"))
        self.assertGreater(cost, 8 * BLOCK)
        self.assertEqual(0, solid._frame_extra(solid.EDITS, build(), N * 2, direct))
        self.assertFalse(solid._dispatch(N * 2, N + 40, solid.EDITS, True, 1, "stream")[0])

    def test_selection_guards(self):
        goal = "balanced"
        p = copy.deepcopy(BASE)
        self.assertFalse(search.propose(p, (), goal, 100, None, K))
        self.assertFalse(search.propose(p, [(0, 1, ())], goal, 100, None, None))
        self.assertEqual(list(search.maps(p, p[:42], K)), [])
        with self.assertRaises(ACAError):
            search._candidate(p, [(N, 1, ())], K, goal)
        hashes = (p, bytes([p[0] ^ 1]) + p[1:], p[:-1] + bytes([p[-1] ^ 1]))
        self.assertEqual(search._pivot(hashes), 0)

    @unittest.skipUnless(hasattr(K, "apply_edit"), "native edit kernels")
    def test_bounds_and_incomplete_words(self):
        for f, args in (
            (K.edit_anchors, (b"", BASE, 8, 16, 0)),
            (K.edit_anchors, (BASE, BASE, 0, 16, 0)),
            (K.edit_anchors, (BASE, BASE, 1, 0, 0)),
            (K.edit_anchors, (BASE, BASE, 8, 16, -1)),
            (K.edit_sparse, (BASE, 0)),
            (K.edit_sparse, (BASE, 5, 17)),
            (K.edit_sparse, (BASE, 4, 16)),
            (K.edit_bytes, (BASE, BASE, 9, b"", 2)),
            (K.edit_bytes, (BASE, BASE, 0, b"", 3)),
            (K.edit_bytes, (BASE, BASE, 1, b"\1\0", 1)),
            (K.edit_bytes, (BASE, BASE, 0, b"x", 1)),
            (K.assemble_edits, (BASE, b"", N * 2)),
            (K.assemble_edits, (BASE, side(), -1)),
            (K.assemble_edits, (BASE, side(), E.MAX_GROUP + 1)),
            (K.apply_edit, (BASE, 1, b"x")),
        ):
            with self.assertRaises(ValueError):
                f(*args)
        self.assertEqual(K.edit_sparse(b"\1" * 256, E.BUCKETS), b"")

        def roundtrip(n):
            rng = random.Random(87 * n)
            original = rng.randbytes(n)
            target = bytearray(original)
            for j in range(2, n, 71):
                target[j] = rng.randrange(256)
            target = bytes(target)
            for word in (1, 2, 4):
                delta = K.edit_bytes(original, target, 0, b"", word)
                for k, v in [
                    (0, delta),
                    (19, shuffle(delta, 3)),
                    (80, shuffle(delta, 64)),
                    *((i, K.edit_sparse(delta, i)) for i in (E.GAPS, E.RUNS, E.SPLIT, E.BUCKETS)),
                    *((E.BANDS, K.edit_sparse(delta, E.BANDS, s)) for s in (1, 4, 8, 16)),
                ]:
                    if not v or 7 + len(v) > 2 * n + 64:
                        continue
                    script = operation(k, v, word=word)
                    self.assertEqual(K.apply_edit(original, n, script), target)
                    self.assertEqual(E._restore(original, n, script), target)
            return sha(target)

        with ThreadPoolExecutor(3) as pool:
            outcomes = list(pool.map(roundtrip, [2048, 2049, 2050, 2051, 4095] * 2))
        self.assertEqual(outcomes[:5], outcomes[5:])

    @unittest.skipUnless(hasattr(K, "apply_edit"), "native edit kernels")
    def test_center_and_chain_redirection(self):
        one = BASE[:7] + b"\xfe\xfa" + BASE[9:]
        two = BASE[:11] + b"\xef\xfc" + BASE[13:]
        sample = BASE + one + two
        hints = [(N, N, ((0, N),)), (N * 2, N, ((N, N),))]
        literals, changes, metrics = search._candidate(sample, hints, K, "smallest")
        self.assertEqual(literals, BASE)
        self.assertEqual(metrics["blocks"], 2)
        self.assertEqual(E.assemble(literals, changes, len(sample)), sample)
        self.assertEqual(K.assemble_edits(literals, bytes(changes), len(sample)), sample)
        self.assertIsNone(search.propose(sample, hints, "balanced", 4, None, K))
        proposal = search.propose(sample, hints, "balanced", len(sample), lambda b: (0, b, 0), K)
        self.assertEqual(
            solid.expand(solid.EDITS, proposal[0], len(sample), sha(sample), wide=True), sample
        )
        # A timing veto must leave the original archive intact.
        with (
            patch.object(routing, "_regular", return_value=(0, sample, 0)),
            patch.object(routing, "_fast_utf8", return_value=False),
        ):
            self.assertEqual(
                routing.compress(
                    sample, None, False, None, dict(edits=True, goal="fast"), {}, hints
                ),
                (0, sample, 0),
            )


def packed_fixture(digest=None, magic=solid.MAGIC21, inner=True, reference=0):
    if digest is None:
        digest = sha(BASE)

    # The footer is regenerated even when a nested digest is deliberately incorrect.
    def file(name, n):
        return b"F" + solid.U32.pack(len(name)) + name + solid.U64.pack(n)

    group = BASE * 2 if inner else BASE
    meta = file(b"base.bin", len(group)) + b"S" + solid.SPAN.pack(0, 0, len(group))
    meta += file(b"result.bin", N)
    frame = zstd.compress(NO_CHANGE)
    meta += b"Z" + distant.PREFIX.pack(0, reference, N, N, len(frame), digest) + frame
    page = zstd.compress(meta)
    encoded = build() if inner else BASE
    body = magic + b"M" + solid.PAGE_HEAD.pack(len(meta), len(page)) + page
    body += (
        b"G"
        + solid.GHEAD.pack(0, len(group), len(encoded), solid.EDITS if inner else 0, sha(group))
        + encoded
        + b"E"
    )
    return body + sha(body)


class GroupArchive(Fixtures):
    def test_cross_group_integrity_before_publication(self):
        for inner in (False, True):
            name = self.home / str(inner)
            self.archive.write_bytes(packed_fixture(inner=inner))
            self.assertEqual(read_archive(self.archive, mode="list")["edit_blocks"], 1)
            report = read_archive(
                self.archive,
                mode="restore",
                member="result.bin",
                destination=name,
                decoder="stream",
                memory_mib=1,
            )
            self.assertTrue(report["verified"])
            self.assertEqual((name / "result.bin").read_bytes(), BASE)
            self.assertFalse((name / "base.bin").exists())
            self.archive.write_bytes(packed_fixture(inner=inner, digest=bytes(32)))
            for decoder in ("auto", "stream"):
                with self.assertRaises(ACAError):
                    self.restore(member="base.bin", decoder=decoder)
                self.assertFalse(self.dest.exists())
            for bad in (
                packed_fixture(inner=inner, magic=solid.MAGIC20),
                packed_fixture(inner=inner, reference=2 * N),
            ):
                self.archive.write_bytes(bad)
                with self.assertRaises(ACAError):
                    read_archive(self.archive)
        with patch.object(rules, "kernels", None):
            self.archive.write_bytes(packed_fixture(reference=N))
            self.assertTrue(read_archive(self.archive)["verified"])
            self.restore()
            self.assertEqual((self.dest / "result.bin").read_bytes(), BASE)
            self.assertEqual((self.dest / "base.bin").read_bytes(), BASE * 2)

    def snapshots(self):
        rng = random.Random(766)
        labels = [rng.randbytes(22).hex().encode() for _ in range(768)]
        for j in range(3):
            sub = self.src / str(j)
            sub.mkdir()
            indices = list(range(len(labels)))
            if j:
                rng.shuffle(indices)
            sample = b"".join(
                b'{"id":%d,"text":"%s","value":%d}\n'
                % (i, labels[i], i + (j if i % 13 == 0 else 0))
                for i in indices
            )
            (sub / "items.jsonl").write_bytes(sample)

    def test_route_dependencies(self):
        self.snapshots()
        self.assertEqual(
            parser().parse_args(["plan", "src", "--structure-feature", "edits"]).features, ["edits"]
        )
        p = self.plan(features=["edits"], by_extension=True)
        self.assertEqual(p["features"], ["predict", "edits"])
        self.assertTrue(p["optimize"])
        self.assertEqual(
            next(iter(p["routes"].values())).get("edits", False), hasattr(K, "edit_anchors")
        )
        for bad in (dict(p, features=["edits"]), dict(p, optimize=False)):
            with self.assertRaises(ACAError):
                check_plan(bad)
        for flag in (1, False, None):
            altered = copy.deepcopy(p)
            next(iter(altered["routes"].values()))["edits"] = flag
            with self.assertRaises(ACAError):
                check_plan(altered)
        if hasattr(K, "edit_anchors"):
            with self.assertRaises(ACAError):
                check_plan(dict(p, features=["predict"]))
        one = self.home / "one"
        one.mkdir()
        (one / "only.bin").write_bytes(BASE)
        from aca.planner import plan

        alone = plan([one], features=["edits"])
        self.assertNotIn("edits", next(iter(alone["routes"].values())))

    @unittest.skipUnless(hasattr(K, "apply_edit"), "native edit search")
    def test_admission_fit_and_portable_restore(self):
        self.snapshots()
        options = dict(features=["edits"], by_extension=True, goal="smallest")
        policy = self.plan(**options)
        stats = pack([self.src], self.archive, policy, workers=2, pack_memory_mib=1)
        self.assertEqual(stats["solid_methods"], {"edits_group": 1})
        self.assertEqual(stats["optimization_trials"]["edits"]["reordered_blocks"], 2)
        self.assertEqual(self.archive.read_bytes()[:8], solid.MAGIC21)
        for decoder in ("auto", "stream"):
            self.assertTrue(read_archive(self.archive, decoder=decoder, memory_mib=1)["verified"])
        if hasattr(K, "frame_decode"):
            self.assertTrue(read_archive(self.archive, decoder="native", memory_mib=1)["verified"])
        other = self.home / "pair.aca"
        alt = self.home / "old.aca"
        pack([self.src], alt, self.plan(**dict(options, features=["predict"], optimize=True)))
        self.assertGreater(alt.stat().st_size, self.archive.stat().st_size)
        # Metadata depends on file order. Fit may combine only identical manifests.
        self.assertTrue(
            fit.fit(
                [(self.archive, self.archive, other)], self.archive.stat().st_size, memory_mib=1
            )["verified"]
        )
        self.assertEqual(other.read_bytes(), self.archive.read_bytes())
        with patch.object(rules, "kernels", None):
            self.assertTrue(self.restore(memory_mib=1)["verified"])
        self.assertMatches(self.src)
        data = self.archive.read_bytes()
        old = solid.MAGIC20 + data[8:-32]
        self.archive.write_bytes(old + sha(old))
        with self.assertRaises(ACAError):
            read_archive(self.archive)

    @unittest.skipUnless(hasattr(K, "apply_edit"), "native edit search")
    def test_edits_while_file_frames_are_closed(self):
        self.snapshots()
        policy = self.plan(features=["edits"], by_extension=True, file_frames=True)
        stats = pack([self.src], self.archive, policy, workers=2, pack_memory_mib=1)
        self.assertEqual(stats["predictions"]["edit_blocks"], 2)
        self.assertNotIn("edits_group", stats["solid_methods"])
        report = read_archive(self.archive, decoder="stream", memory_mib=1)
        self.assertEqual(report["edit_blocks"], 2)
        self.assertEqual(report["predicted_blocks"], 2)
        self.assertEqual(
            report["prediction_metadata_bytes"], stats["predictions"]["metadata_bytes"]
        )
        with patch.object(rules, "kernels", None):
            self.restore(memory_mib=1)
        self.assertMatches(self.src)
