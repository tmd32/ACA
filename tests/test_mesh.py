"""AC25 byte preservation, malformed input checks and kernel differential tests."""

import copy
import hashlib
import json
import random
import struct
import unittest
from unittest.mock import patch

from aca import archive, fit, geometry, mesh, routing, rules, service, solid
from aca.cli import parser
from aca.core import ACAError
from aca.planner import check_plan
from tests.test_engine import Fixtures
from tests.test_shifts import shifted_runs

C = rules.kernels
NATIVE = hasattr(C, "unmesh")
ENCODE = hasattr(C, "mesh_filter")


def words(items, width=4):
    return b"".join(x.to_bytes(width, "little") for x in items)


def glb(doc, data):
    meta = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode()
    meta += b" " * (-len(meta) % 4)
    data += b"\0" * (-len(data) % 4)
    return (
        struct.pack("<4sIII4s", b"glTF", 2, len(meta) + len(data) + 28, len(meta), b"JSON")
        + meta
        + struct.pack("<I4s", len(data), b"BIN\0")
        + data
    )


def scene(count=12288, *, indexed=True, interleaved=False, modify=None):
    rng = random.Random(1361)
    raw = bytearray()
    doc = {
        "asset": {"version": "2.0", "generator": "도형"},
        "buffers": [{}],
        "bufferViews": [],
        "meshes": [{"primitives": []}],
        "accessors": [],
    }
    # Arbitrary IEEE payloads. Include signed zero, NaNs and subnormals.
    vertices = [0, 1, 0x80000000, 0x7FA01234, 0xFF800000, 0xFFFFFFFF, 0x007FFFFF]
    vertices.extend(rng.randrange(1 << 32) for _ in range(1500))
    offsets = [rng.randrange(len(vertices)) for _ in range(count)]
    for i in offsets:
        raw += words(
            [vertices[i], vertices[(i + 1) % len(vertices)], vertices[(i + 2) % len(vertices)]]
        )
        if interleaved:
            raw += b"\x01\xff\x00*"
    v = {"buffer": 0, "byteLength": len(raw)}
    if interleaved:
        v["byteStride"] = 16
    doc["bufferViews"].append(v)
    doc["accessors"].append(
        {"bufferView": 0, "componentType": 5126, "count": count, "type": "VEC3"}
    )
    p = {"attributes": {"POSITION": 0}}
    if indexed:
        doc["bufferViews"].append({"buffer": 0, "byteLength": count * 4, "byteOffset": len(raw)})
        raw += words(range(count))
        doc["accessors"].append(
            {"bufferView": 1, "componentType": 5125, "count": count, "type": "SCALAR"}
        )
        p["indices"] = 1
    doc["meshes"][0]["primitives"].append(p)
    doc["buffers"][0]["byteLength"] = len(raw)
    raw += rng.randbytes(513)
    if modify:
        modify(doc)
    return glb(doc, bytes(raw))


def pictured():
    from examples import archive_synthetic as images

    sample = scene()
    n = mesh.U32.unpack_from(sample, 12)[0]
    doc = json.loads(sample[20 : 20 + n])
    block = bytearray(sample[28 + n :])
    doc["images"] = []
    for i in range(3):
        png = images.wrap("pngset", *images.fixed(images.SEED, i), i)
        block.extend(bytes(-len(block) % 4))
        doc["images"].append(dict(bufferView=len(doc["bufferViews"]), mimeType="image/png"))
        doc["bufferViews"].append(dict(buffer=0, byteOffset=len(block), byteLength=len(png)))
        block.extend(png)
    doc["buffers"][0]["byteLength"] = len(block)
    return glb(doc, bytes(block))


def single(span, body):
    return mesh.U32.pack(1) + mesh.SPAN.pack(*span) + body


class PortableReading(unittest.TestCase):
    def test_exact_prediction_and_special_patterns(self):
        one, half_ulp = 0x3F800000, 0x33800000
        largest = 0x7F7FFFFF
        for a, b, c, want in (
            (one, half_ulp, 0, one),
            (one + 1, half_ulp, 0, one + 2),
            (one, one, one, one),
            (one, 0, one, 0),
            (0x80000000, 0, 0, 0),
            (1, 2, 6, 0x80000003),
            (0x00800000, 0, 0x007FFFFF, 1),
            (0x007FFFFF, 0x007FFFFF, 0, 0x00FFFFFE),
            (one, 1, one, one),
            (one, 0x7F800000, one, one),
            (0x7F800123, one, 0xFF800001, 0x7F800123),
            (largest, largest, 0, largest),
            (0xBF800000, 0x40000000, one, 0),
        ):
            self.assertEqual(mesh._predict32(a, b, c), want)
            if ENCODE and NATIVE:
                # Reuse the earlier edge (1, 0) with opposite vertex 2.
                indices = bytes([0, 1, 2, 3, 1, 0])
                data = words([b, a, c, want])
                stream = C.mesh_filter(data, 4, 1, mesh.ALIGNED, indices, 1)
                self.assertEqual(stream[3::4], bytes(4))
                self.assertEqual(mesh._vertices(stream, 4, 1, mesh.ALIGNED, indices, 1), data)
                self.assertEqual(C.unmesh(stream, 4, 4, 1, mesh.ALIGNED, indices, 1), data)

    def test_manual_rank_and_gaps(self):
        # next, next, previous-2, literal, previous +2, frontier + 1
        payload = bytes((0, 0, 2, 255, 25, 22, 0x34, 0x12))
        raw = words([0, 1, 0, 0x1234, 0x1236, 0x1238], 2)
        body = single((2, 6, 0, 0, len(payload), 2, 1, 6, 0), payload + b"HEY")
        for k in (None, C):
            self.assertEqual(mesh.inverse(body, len(raw) + 3, k), b"HE" + raw + b"Y")
        for mode, codec in ((solid.MESH_ZSTD, "zstd-19"), (solid.MESH_LZMA, "lzma2")):
            frame = routing.frame(body, codec)
            with self.assertRaises(ACAError):
                solid.expand(mode, frame, len(raw) + 3, bytes(32), wide=True)

    def test_manual_backward_and_forward_reference(self):
        # First triangle 0-1-2, then traverse 2-1-3. Predict the fourth
        # value as 14+13-10. Leave the fifth vertex unreferenced.
        codes = bytes([20, 6, 2, 6, 2]) + bytes(15)
        indices = bytes([0, 1, 2, 2, 1, 3])
        expected = words([10, 13, 14, 20, 21])
        for rev in (False, True):
            rows = [
                mesh.SPAN.pack(6 if rev else 0, 5, 0, 1 if rev else 2, 0, 4, 1, 10, 0),
                mesh.SPAN.pack(0 if rev else 20, 6, 0, 0, 0, 1, 1, 0, 0),
            ]
            if rev:
                rows.reverse()
            body = mesh.U32.pack(2) + b"".join(rows) + (indices + codes if rev else codes + indices)
            for k in (None, C):
                self.assertEqual(
                    mesh.inverse(body, 26, k), indices + expected if rev else expected + indices
                )

    def test_manual_triangle_endpoints(self):
        for flag, depth in ((0, 16), (1, 32)):
            raw = bytes((flag, 0, 0, 0, depth + 1, depth + 2, depth + 9))
            span = (0, 6, 0, 0, len(raw), 2, 1, mesh.ADJACENT, 0)
            for k in (None, C):
                expected = words([0, 1, 2, 0, 1, 2], 2)
                self.assertEqual(mesh.inverse(single(span, raw), 12, k), expected)
                for first in (1, depth + 1, depth + 9, 255):
                    with self.assertRaises(ACAError):
                        mesh.inverse(single(span, bytes((flag, first)) + raw[2:]), 12, k)
                with self.assertRaises(ACAError):
                    mesh.inverse(single(span, b"\x02" + raw[1:]), 12, k)

    def test_dictionary_many_repeats(self):
        raw = words([0xABCDEF01, 0xF00DBABE])
        indices = bytes([1, 0]) * 500
        body = single((0, 1000, 2, 0, 1000, 4, 1, 0, 0), indices + raw)
        for k in (None, C):
            self.assertEqual(mesh.inverse(body, 4000, k), (raw[4:] + raw[:4]) * 500)
            with self.assertRaises(ACAError):
                mesh.inverse(body[:-9] + b"\x02" + raw, 4000, k)

    def test_reject_bad_directory_and_truncation(self):
        rec = (0, 6, 0, 0, 6, 2, 1, 6, 0)
        correct = single(rec, bytes(6))
        invalid = [correct[:i] for i in range(len(correct))]
        invalid.extend([bytes(4), correct + b"!", mesh.U32.pack(mesh.MAX_SPANS + 1)])
        for idx, v in (
            (0, 1),
            (1, 0),
            (1, 7),
            (2, 1),
            (3, 1),
            (4, 5),
            (4, 7),
            (5, 3),
            (6, 0),
            (7, 7),
            (7, 13),
            (8, 1),
        ):
            s = list(rec)
            s[idx] = v
            invalid.append(single(s, bytes(6)))
        for stream in (b"\x01" + bytes(5), b"\xff" + bytes(5), bytes(8)):
            invalid.append(single((0, 6, 0, 0, len(stream), 2, 1, 6, 0), stream))
        for k in (None, C):
            self.assertEqual(mesh.inverse(correct, 12, k), words(range(6), 2))
            for raw in invalid:
                with self.assertRaises(ACAError):
                    mesh.inverse(raw, 12, k)
            for size in (0, -1, mesh.MAX_GROUP + 1):
                with self.assertRaises(ACAError):
                    mesh.inverse(correct, size, k)

    def test_no_cycles_overlaps_or_invalid_references(self):
        for first, second, q in (
            ((0, 6, 0, 1, 0, 4, 1, 9, 0), (24, 6, 0, 0, 0, 1, 1, 0, 0), bytes(30)),
            ((0, 6, 0, 2, 0, 4, 1, 9, 0), (23, 6, 0, 0, 0, 1, 1, 0, 0), bytes(30)),
            ((0, 6, 0, 2, 0, 4, 1, 9, 0), (24, 6, 0, 0, 0, 1, 1, 0, 0), bytes(29) + b"\x06"),
            ((0, 6, 0, 2, 0, 4, 1, 9, 0), (24, 6, 0, 1, 0, 4, 1, 9, 0), bytes(48)),
            ((0, 6, 0, 2, 0, 4, 1, 9, 0), (24, 5, 0, 0, 0, 1, 1, 0, 0), bytes(29)),
            ((0, 6, 0, 2, 0, 4, 1, 9, 0), (24, 6, 1, 0, 6, 2, 1, 0, 0), bytes(32)),
        ):
            body = mesh.U32.pack(2) + mesh.SPAN.pack(*first) + mesh.SPAN.pack(*second) + q
            for k in (None, C):
                with self.assertRaises(ACAError):
                    mesh.inverse(body, second[0] + second[1] * second[5] * second[6], k)

    def test_metadata_is_only_a_hint(self):
        for tweak in (
            lambda d: d["buffers"][0].update(uri="file:///unavailable"),
            lambda d: d["bufferViews"][0].update(byteLength=1),
            lambda d: d["bufferViews"][0].update(byteOffset=-1),
            lambda d: d["bufferViews"][0].update(byteStride=4096),
            lambda d: d["accessors"][0].update(count=2**60),
            lambda d: d["accessors"][0].update(bufferView=False),
            lambda d: d["accessors"][0].update(componentType=[]),
            lambda d: d["accessors"][0].update(sparse={}),
            lambda d: d.update(accessors=None),
            lambda d: d.update(buffers=[1]),
        ):
            data = scene(96, indexed=False, modify=tweak)
            self.assertFalse(geometry.fields(data))
        data = scene(384)
        for d in (
            data[:50],
            data[:-1],
            data.replace(b"JSON", b"BIN0"),
            data.replace(b"{", b"[", 1),
            data.replace(b"BIN\0", b"JSON"),
            glb([], bytes(1024)),
            bytes(180),
        ):
            self.assertFalse(geometry.fields(d))
        self.assertIsNone(geometry.transform(data, None))


@unittest.skipUnless(ENCODE and NATIVE, "Build AC25 kernels")
class NativeMesh(unittest.TestCase):
    def test_roundtrip_all_filters(self):
        rnd = random.Random(21564)
        for n in (1, 3, 16, 17, 193):
            for w in (1, 2, 4):
                for k in (1, 3, 4, 252 // 4):
                    data = rnd.randbytes(n * w * k)
                    for mode in range(8 if k == 1 else 6):
                        coded = C.mesh_filter(data, w, k, mode, b"", 0)
                        for backend in (C, None):
                            self.assertEqual(
                                mesh._restore(coded, n, w, k, mode, b"", 0, backend), data
                            )
                for mode in (8, 9, 10, 11, 12):
                    indices = words((rnd.randrange(n) for _ in range(9 * n)), w)
                    for k in (1, 2, 3, 4):
                        data = rnd.randbytes(n * 4 * k)
                        coded = C.mesh_filter(data, 4, k, mode, indices, w)
                        for backend in (C, None):
                            self.assertEqual(
                                mesh._restore(coded, n, 4, k, mode, indices, w, backend), data
                            )

    def test_collisions_and_adjacent_flags(self):
        # Raw words that alias in the prediction table must round-trip exactly.
        for w in (1, 2, 4):
            maximum = (1 << (8 * w)) - 1
            seq = [x & maximum for x in (0, 0x8000, 0, 0x18001, 0x10001, 0x7FFF, maximum, 2)]
            data = words(seq * 47, w)
            n = len(seq) * 47
            for flag in (0, 1):
                raw = C.mesh_filter(data, w, 1, mesh.ADJACENT, b"", 0, flag)
                self.assertEqual(raw[0], flag)
                for backend in (C, None):
                    self.assertEqual(
                        mesh._restore(raw, n, w, 1, mesh.ADJACENT, b"", 0, backend), data
                    )
            for flag in (-1, 2):
                with self.assertRaises(ValueError):
                    C.mesh_filter(data, w, 1, mesh.ADJACENT, b"", 0, flag)

    def test_dictionary_widths(self):
        for n in (1, 255, 256, 257, 65535, 65536, 65537):
            raw = words(range(n)) * 2
            table, indices = C.mesh_distinct(raw, 4)
            self.assertEqual(table, raw[: 4 * n])
            width = mesh.id_width(n)
            self.assertEqual(len(indices), width * 2 * n)
            self.assertEqual(C.mesh_expand(table, 4, indices, width), raw)
            self.assertIsNone(C.mesh_distinct(table, 4))

    def test_native_parameters(self):
        for a in (
            (bytes(4), 0, 1, 1, 0, b"", 0),
            (bytes(2), 2, 1, 1, 7, b"", 0),
            (bytes(1), 1, 1, 1, 6, b"x", 1),
            (bytes(1), 1, 1, 2, 6, b"", 0),
            (bytes(8), 2, 4, 1, 10, bytes(2), 1),
            (bytes(8), 2, 4, 1, 10, b"\0\0\x02", 1),
            (bytes(8), 2, 4, 1, 10, bytes(27), 1),
            (bytes(8), 2, 4, 1, 10, bytes(6), 0),
            (bytes(16), 2, 4, 2, 9, b"", 0),
            (bytes(16), 1, 1, 16, -1, b"", 0),
            (b"\xff", 1, 1, 1, 6, b"", 0),
            (b"\0\0", 1, 1, 1, 6, b"", 0),
            (b"\1", 1, 1, 1, 6, b"", 0),
            (bytes(4), 2**30, 4, 2, 1, b"", 0),
        ):
            with self.assertRaises(ValueError):
                C.unmesh(*a)
        for args in ((b"", 4, 1, 2, b"", 0), (b"abc", 2, 1, 2, b"", 0), (b"0", 1, -1, 1, b"", 0)):
            with self.assertRaises(ValueError):
                C.mesh_filter(*args)
        for args in (
            (b"a", 0, b"a", 1),
            (b"a", 1, b"\x01", 1),
            (b"abc", 2, b"\0", 1),
            (b"ab", 1, b"a", 2),
            (b"ab", 1, b"ab", 0),
        ):
            with self.assertRaises(ValueError):
                C.mesh_expand(*args)
        with self.assertRaises(ValueError):
            C.mesh_distinct(b"123", 2)

    def test_mixed_buffers_and_padding(self):
        data = (
            b"\xffprefix" + scene(3000) + b"\x80middle" + scene(384, interleaved=True) + b"suffix"
        )
        for quick in (False, True):
            body, stats = geometry.transform(data, C, quick=quick)
            self.assertGreaterEqual(stats["ranked_arrays"], 2)
            self.assertGreater(stats["dictionaries"], 0)
            for backend in (None, C):
                self.assertEqual(mesh.inverse(body, len(data), backend), data)
            digest = hashlib.sha256(data).digest()
            for kind, codec in ((solid.MESH_ZSTD, "zstd-19"), (solid.MESH_LZMA, "lzma2")):
                coded = routing.frame(body, codec)
                for direct in (True, False):
                    self.assertEqual(
                        solid.expand(kind, coded, len(data), digest, wide=True, direct=direct), data
                    )
                    for bad in (coded + b"\0", coded[:-2], b"\1"):
                        with self.assertRaises(ACAError):
                            solid.expand(kind, bad, len(data), digest, wide=True, direct=direct)
                    with self.assertRaises(ACAError):
                        solid.expand(kind, coded, len(data), bytes(32), wide=True, direct=direct)

    @unittest.skipUnless(hasattr(C, "mesh_group"), "Build the direct geometry reader")
    def test_inverse_timer_compares_identical_layouts(self):
        from examples import compare_mesh_readers as timer

        data = scene(384)
        for method in ("all", "records", "indices"):
            r = timer.compare(data, method, 3)
            self.assertEqual(r["input_sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(set(r["ns"]), {"group", "arrays"})
            self.assertTrue(all(len(v) == 3 and min(v) > 0 for v in r["ns"].values()))
        for args in ((data, "blend"), (data, "all", 0), (b"x",), (b"",)):
            with self.assertRaises(ACAError):
                timer.compare(*args)

    def test_shared_walk_and_independent_shapes(self):
        rng = random.Random(905353)
        ids = words([0, 1, 2, 2, 1, 3, 7, 1, 6, 0, 7, 1] * 4, 2)
        for index_position in (0, 1, 6):
            records = []
            for n, k, mode in (
                (8, 4, 8),
                (8, 3, 10),
                (8, 4, 11),
                (8, 3, 12),
                (9, 2, 11),
                (10, 1, 10),
                (8, 1, 9),
            ):
                raw = rng.randbytes(n * k * 4)
                body = C.mesh_filter(raw, 4, k, mode, ids, 2)
                records.append((raw, body, n, 4, k, mode, index_position + 1))
            coded = C.mesh_filter(ids, 2, 1, 7, b"", 0, 1)
            records.insert(index_position, (ids, coded, len(ids) // 2, 2, 1, 7, 0))
            directory = bytearray(mesh.U32.pack(len(records)))
            plain = bytearray()
            bodies = []
            gaps = bytearray()
            for data, code, n, w, k, mode, link in records:
                gap = rng.randbytes(15)
                plain += gap
                gaps += gap
                directory += mesh.SPAN.pack(
                    len(plain), n, 0, link, len(code) if not link else 0, w, k, mode, 0
                )
                bodies.append(code)
                plain += data
            payload = bytes(directory) + b"".join(bodies) + bytes(gaps)
            self.assertEqual(C.mesh_group(payload, len(plain)), plain)
            self.assertEqual(mesh.inverse(payload, len(plain)), plain)
            self.assertEqual(mesh.inverse(payload, len(plain), C), plain)
            for p in range(0, len(directory), 3):
                damaged = bytearray(payload)
                damaged[p] ^= 128
                outputs = []
                for impl in (None, C):
                    try:
                        outputs.append(mesh.inverse(bytes(damaged), len(plain), impl))
                    except ACAError:
                        outputs.append(None)
                self.assertEqual(outputs[0], outputs[1])

    @unittest.skipUnless(hasattr(C, "mesh_group"), "Build the direct geometry reader")
    def test_native_rejects_extreme_offsets(self):
        normal = (0, 8, 0, 0, 0, 4, 1, mesh.PLAIN, 0)
        for pos in range(9):
            desc = list(normal)
            desc[pos] = 0xFFFFFFFF if pos < 5 else 255
            with self.assertRaises(ValueError):
                C.mesh_group(single(desc, bytes(32)), 32)
        good = single(normal, bytes(32))
        for size in (-1, 0, 1, 31, 33, 1 << 29):
            with self.assertRaises(ValueError):
                C.mesh_group(good, size)
        for data in (bytes(4), mesh.U32.pack(0xFFFFFFFF), good[:-1], good + b"x", b""):
            with self.assertRaises(ValueError):
                C.mesh_group(data, 32)

    def test_inconsistent_hint_cannot_drop_bytes(self):
        data = scene(780)
        f = list(geometry.fields(data).values())
        self.assertEqual(len(f), 2)
        pos = f[1].offset
        data = data[:pos] + bytes([255]) * 4 + data[pos + 4 :]
        trial, _ = geometry.transform(data, C)
        self.assertEqual(mesh.inverse(trial, len(data), C), data)
        self.assertEqual(mesh.inverse(trial, len(data)), data)


@unittest.skipUnless(ENCODE and NATIVE, "Build AC25 kernels")
class MeshArchive(Fixtures):
    def setUp(self):
        super().setUp()
        self.model = self.src / "world.bin"
        self.data = scene()
        self.model.write_bytes(self.data)

    def policy(self, goal="smallest", **kw):
        return self.plan(features=["mesh"], sample_mib=1, goal=goal, **kw)

    def test_plan_flags_caps_and_validator(self):
        self.assertEqual(
            parser().parse_args(["plan", "x", "--structure-feature", "mesh"]).features, ["mesh"]
        )
        plan = self.policy()
        key, row = next(iter(plan["routes"].items()))
        self.assertTrue(row["mesh"])
        self.assertTrue(plan["optimize"])
        self.assertTrue(plan["groups"][key]["route_trial"]["mesh"]["glb_hint"])
        for goal in ("fast", "balanced", "smallest"):
            p = self.plan(optimize=True, goal=goal, sample_mib=1)
            self.assertIn("mesh", p["features"])
            self.assertTrue(p["routes"][key]["mesh"])
        check_plan(plan)
        for k, v in (("kind", "packed"), ("mesh", 1), ("mesh", False), ("group_mib", 128)):
            q = copy.deepcopy(plan)
            q["routes"][key][k] = v
            with self.assertRaises(ACAError):
                check_plan(q)
        for q in (dict(plan, features=["records"]), dict(plan, optimize=False)):
            with self.assertRaises(ACAError):
                check_plan(q)
        self.assertNotIn("mesh", self.policy(group_mib=128)["routes"][key])
        self.assertNotIn("mesh", self.policy(overrides={key: "store"})["routes"][key])
        self.dest.mkdir()
        ws = service.Workspace(self.src, self.dest)
        self.assertTrue(ws.status()["native_mesh_encoder"])
        self.assertTrue(ws.status()["native_mesh"])
        with patch.object(service, "kernels", None), patch.object(rules, "kernels", None):
            self.assertNotIn("mesh", self.policy()["routes"][key])
            self.assertFalse(ws.status()["native_mesh_encoder"])
            self.assertFalse(ws.status()["native_mesh"])

    def test_archive_restore_fit_and_floor(self):
        plan = self.policy()
        report = archive.pack([self.src], self.archive, plan, pack_memory_mib=1)
        trial = report["optimization_trials"]["mesh"]
        self.assertEqual(trial["selected_groups"], 1)
        self.assertGreater(trial["saved_vs_previous_bytes"], 0)
        self.assertGreaterEqual(trial["ranked_arrays"], 1)
        raw = self.archive.read_bytes()
        self.assertEqual(raw[:8], solid.MAGIC25)
        self.assertEqual(raw[-32:], hashlib.sha256(raw[:-32]).digest())
        self.assertEqual(raw[-32:].hex(), report["stream_sha256"])
        old = self.home / "baseline.aca"
        with patch.object(rules, "kernels", None):
            self.assertTrue(self.restore(memory_mib=1)["verified"])
            archive.pack([self.src], old, plan)
            self.assertEqual(old.read_bytes()[:8], solid.MAGIC11)
        self.assertEqual((self.dest / self.src.name / self.model.name).read_bytes(), self.data)
        self.assertTrue(archive.read_archive(self.archive, decoder="stream")["verified"])
        self.assertLess(len(raw), old.stat().st_size)
        for i, pair in enumerate(((old, self.archive), (self.archive, old))):
            target = self.home / f"fit{i}"
            fit.fit([(*pair, target)], len(raw), memory_mib=1)
            self.assertEqual(target.read_bytes(), raw)
        earlier = solid.MAGIC24 + raw[8:-32]
        self.archive.write_bytes(earlier + hashlib.sha256(earlier).digest())
        with self.assertRaises(ACAError):
            archive.read_archive(self.archive)

    @unittest.skipUnless(hasattr(C, "deflate_tokens"), "Build AC23 kernels as well")
    def test_image_and_mesh_in_one_group(self):
        from aca import mesh_wrap

        data = pictured()
        n = len(data)
        body, _ = geometry.transform(data, C)
        framed, stats = mesh_wrap.transform(body, n, C)
        self.assertGreater(stats["joins"], 0)
        self.assertLessEqual(len(framed), mesh_wrap.limit(n))
        for impl in (None, C):
            self.assertEqual(mesh_wrap.inverse(framed, n, impl), data)
            for bad in (
                framed[:4],
                framed[:-1],
                framed + b"0",
                bytes(4) + framed[4:],
                mesh.U32.pack(mesh_wrap.MAX_GROUP + 1) + framed[4:],
            ):
                with self.assertRaises(ACAError):
                    mesh_wrap.inverse(bad, n, impl)
        digest = hashlib.sha256(data).digest()
        for kind, codec in ((solid.MESH_WRAP_ZSTD, "zstd-19"), (solid.MESH_WRAP_LZMA, "lzma2")):
            payload = routing.frame(framed, codec)
            for direct in (False, True):
                self.assertEqual(
                    solid.expand(kind, payload, n, digest, wide=True, direct=direct), data
                )
                with self.assertRaises(ACAError):
                    solid.expand(kind, payload, n, bytes(32), wide=True, direct=direct)
        self.model.write_bytes(data)
        single = self.home / "mesh-only.aca"
        base = archive.pack([self.src], single, self.policy())
        self.assertFalse(any(k.startswith("mesh_wrap_") for k in base["solid_methods"]))
        policy = self.plan(features=["mesh", "deflate"], sample_mib=1, goal="smallest")
        stats = archive.pack([self.src], self.archive, policy, pack_memory_mib=1)
        self.assertEqual(stats["optimization_trials"]["mesh"]["wrapped_groups"], 1)
        self.assertLess(self.archive.stat().st_size, single.stat().st_size)
        self.assertEqual(self.archive.read_bytes()[:8], solid.MAGIC25)
        self.assertTrue(archive.read_archive(self.archive, decoder="stream")["verified"])
        with patch.object(rules, "kernels", None):
            self.assertTrue(self.restore(memory_mib=1)["verified"])
        self.assertEqual((self.dest / self.src.name / self.model.name).read_bytes(), data)

    def test_shared_cut_inside_packed_rows(self):
        # A repeated 4 KiB chunk removes a non-integral number of VEC3 rows.
        # The scalar reference follows it and must move by exactly 4096.
        data = scene(8192)
        start = next(iter(geometry.fields(data)))
        cut = start + 4096
        data = data[:cut] + data[start:cut] + data[cut + 4096 :]
        self.model.write_bytes(data)
        plan = self.policy()
        with patch.object(solid, "boundaries", return_value=(start, cut, cut + 4096, len(data))):
            report = archive.pack([self.src], self.archive, plan)
        self.assertEqual(report["chunk_shared_bytes"], 4096)
        self.assertEqual(report["optimization_trials"]["mesh"]["selected_groups"], 1)
        with patch.object(rules, "kernels", None):
            self.assertTrue(self.restore()["verified"])
        self.assertEqual((self.dest / self.src.name / self.model.name).read_bytes(), data)

    def test_project_multiple_files_and_split_blocks(self):
        data = scene(4098)
        s = geometry.Scene(data[:2048], len(data))
        other = geometry.Scene(data, len(data))
        first, last = s.fields.values()
        self.assertEqual(first.link, last.offset)
        runs = []
        s.remember(runs, 0, 0, 5001)
        s.remember(runs, 5001, 5001, len(data) - 5001)
        self.assertEqual(len(runs), 1)
        other.remember(runs, 0, len(data), len(data))
        arrays = geometry.project(runs)
        self.assertEqual(arrays[first.offset].link, last.offset)
        self.assertEqual(arrays[len(data) + first.offset].link, len(data) + last.offset)
        whole = data + data
        body, _ = geometry.transform(whole, C, projection=arrays)
        self.assertEqual(mesh.inverse(body, len(whole)), whole)
        # Clip after one byte of the second record. A parallel traversal
        # across the missing data is never legal.
        pos = first.offset + first.width * first.lanes + 1
        right = geometry.project([(s, pos, 0, len(data) - pos)])
        row = next(iter(right.values()))
        self.assertEqual(row.count, first.count - 2)
        self.assertIsNone(row.link)
        self.assertEqual(row.offset, first.width * first.lanes - 1)
        body, _ = geometry.transform(data[pos:], C, projection=right)
        self.assertEqual(mesh.inverse(body, len(data) - pos, C), data[pos:])

    def test_skip_failed_cost_or_speed_trial(self):
        for goal in ("balanced", "fast"):
            plan = self.policy(goal)
            path = self.home / (goal + ".aca")
            with patch.object(routing, "_fast_utf8", return_value=False) as gate:
                stats = archive.pack([self.src], path, plan)
            gate.assert_called()
            self.assertEqual(stats["optimization_trials"]["mesh"], {"tried_groups": 1})
            self.assertNotEqual(path.read_bytes()[:8], solid.MAGIC25)
            self.assertTrue(archive.read_archive(path)["verified"])
        with patch.object(
            geometry, "transform", return_value=(random.Random(64).randbytes(len(self.data)), {})
        ):
            stats = archive.pack([self.src], self.archive, self.policy())
        self.assertEqual(stats["optimization_trials"]["mesh"], {"tried_groups": 1})
        self.assertEqual(self.archive.read_bytes()[:8], solid.MAGIC11)

    def test_translated_and_mesh_in_either_order(self):
        other = self.src / "pattern.seq"
        other.write_bytes(shifted_runs(32))
        plan = self.plan(
            features=["mesh", "shifts"], goal="smallest", sample_mib=1, file_frames=True
        )
        for reverse in (False, True):
            path = self.home / f"mixed{reverse}.aca"

            def order(entries, *unused, rev=reverse):
                files = sorted(entries, key=lambda e: e.name, reverse=rev)
                return sorted(files, key=lambda e: e.kind != "D")

            with patch.object(solid, "_similar_files", side_effect=order):
                stats = archive.pack([self.src], path, plan, workers=1)
            self.assertEqual(stats["solid_methods"].get("shifts_ans"), 1)
            self.assertEqual(stats["optimization_trials"]["mesh"]["selected_groups"], 1)
            raw = path.read_bytes()
            self.assertEqual(raw[:8], solid.MAGIC25)
            self.assertEqual(raw[-32:], hashlib.sha256(raw[:-32]).digest())
            for decoder in ("auto", "stream"):
                self.assertTrue(
                    archive.read_archive(path, decoder=decoder, memory_mib=1)["verified"]
                )
