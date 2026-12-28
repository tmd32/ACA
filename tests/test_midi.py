"""Byte-faithful event columns, parser boundaries and reader controls."""

import copy
import hashlib
import random
import struct
import unittest
from unittest.mock import patch

from aca import archive, fit, midi, routing, rules, service, solid
from aca.cli import parser
from aca.core import ACAError
from aca.planner import check_plan
from tests.test_engine import Fixtures
from tests.test_mesh import scene

C = rules.kernels
KERNEL = hasattr(C, "midi_split") and hasattr(C, "unmidi")


def group(
    mode,
    tags,
    times,
    keys=b"",
    ends=b"",
    misc=b"",
    speed=b"",
    release=b"",
    values=b"",
    prefix=b"",
    suffix=b"",
):
    cols = tags, times, keys, ends, misc, speed, release, values
    return (
        midi.HEADER.pack(mode, *map(len, cols))
        + b"".join(cols)
        + midi.RUN.pack(len(tags), len(prefix))
        + prefix
        + suffix
    )


def track(body):
    return b"MTrk" + len(body).to_bytes(4, "big") + body


def header(n):
    return b"MThd" + struct.pack(">IHHH", 6, 1 if n > 1 else 0, n, 480)


def fixtures(n=2600, seed=721):
    # independent pitch and velocity sequences interleaved with variable times
    rng = random.Random(seed)
    event = bytearray()
    for i in range(n):
        ch = rng.randrange(6)
        length = (0, 24, 96, 7, 32, 1)[i % 6]
        a = 35 + rng.randrange(41)
        b = 62 + rng.randrange(56)
        event.extend((0, 144 + ch, a, b, length, 128 + ch, a, 0))
    return header(1) + track(bytes(event) + b"\x00\xff\x2f\x00")


class PortableEvents(unittest.TestCase):
    def cross(self, body, source):
        for impl in (None, C):
            self.assertEqual(midi.inverse(body, len(source), impl), source)

    def reject(self, body, n):
        with self.assertRaises(ACAError):
            midi.inverse(body, n)
        if KERNEL:
            with self.assertRaises(ValueError):
                C.unmidi(body, n)
            with self.assertRaises(ACAError):
                midi.inverse(body, n, C)

    def test_format_example(self):
        hx = bytes.fromhex
        # AC26 example in docs/FORMAT.md. Write all counts explicitly.
        body = hx(
            "07 04000000 05000000 02000000 02000000 00000000 02000000 01000000 00000000 "
            "90 10 70 80 00 81 00 18 00 3c 01 80 80 40 10 20 04000000 00000000"
        )
        self.cross(body, hx("00 90 3c 40 81 00 3d 50 18 3c 00 00 80 3d 20"))

    def test_original_time_width_status_and_silent_onset(self):
        data = bytes.fromhex("00 91 3c 40 80 00 3d 41 81 80 00 3c 00 00 81 3d 21")
        # The first status is explicit, the next two are omitted. The third
        # message is a silent onset with its own dedicated method tag.
        body = group(
            7,
            bytes([145, 17, 113, 129]),
            b"\0\x80\0\x81\x80\0\0",
            keys=bytes([60, 1]),
            ends=b"\x80\x80",
            speed=b"\x40\1",
            release=b"\x21",
            prefix=b"pre",
            suffix=b"\xffend",
        )
        self.cross(body, b"pre" + data + b"\xffend")

    def test_controllers_and_unmatched_key(self):
        data = bytes([0, 177, 19, 27, 1, 193, 6, 2, 209, 7, 0, 224, 0, 64, 1, 128, 72, 0])
        body = group(
            1,
            bytes([177, 193, 209, 224, 128]),
            bytes([0, 1, 2, 0, 1]),
            ends=bytes([72]),
            misc=bytes([19, 6, 7, 0]),
            values=bytes([27, 64]),
            release=b"\0",
        )
        self.cross(body, data)

    def test_reject_invalid_sizes_lengths_and_values(self):
        valid = group(
            3, b"\x90\x80", b"\0\1", keys=b"1", speed=b"\x40", ends=b"\x80", release=b"\0"
        )
        self.cross(valid, bytes([0, 144, 49, 64, 1, 128, 49, 0]))
        for p in range(len(valid)):
            self.reject(valid[:p], 8)
        for n in (-1, 0, 1, 7, 9, midi.MAX_GROUP + 1):
            self.reject(valid, n)
        self.reject(valid + b"a", 8)
        for i in range(8):
            for value in (0xFFFFFFFF, 0x80000000, 1 << 22, 65535):
                body = bytearray(valid)
                struct.pack_into("<I", body, 1 + 4 * i, value)
                self.reject(bytes(body), 8)
        for off in (-4, -8):
            z = bytearray(valid)
            struct.pack_into("<I", z, len(z) + off, 0xFFFFFFFF)
            self.reject(bytes(z), 8)
        self.reject(valid[:-8] + bytes(8), 8)
        for b in (
            bytes([8]) + valid[1:],
            group(0, b"\x90", b"\xff" * 4, keys=b"a", speed=b"b"),
            group(0, b"\x90", b"\0", keys=b"\x80", speed=b"1"),
            group(0, b"\x90", b"\0", keys=b"1", speed=b"\0"),
            group(1, b"\xf0", b"\0", ends=b"\x80"),
            group(0, b"\x80", b"\0", ends=b"\x80", release=b"\0"),
            group(0, b"\xd0", b"\0", misc=b"\x80"),
            group(0, b"\xb0", b"\0", misc=b"a", values=b"\xff"),
        ):
            self.reject(
                b, 7 if b[midi.HEADER.size] == 144 and b[midi.HEADER.size + 1] == 255 else 8
            )

    def test_unavailable_data_and_features(self):
        self.assertIsNone(midi.transform(b"\0" * 2048, None, 0))
        self.assertIsNone(midi.transform(b"MThd", C, 3))
        self.assertFalse(midi.probe(b"not music"))
        self.assertTrue(midi.probe(b"xxxMTrk"))
        self.assertEqual(midi.limit(midi.MAX_GROUP), 96 << 20)
        self.assertEqual(
            parser().parse_args(["plan", "x", "--structure-feature", "midi"]).features, ["midi"]
        )


@unittest.skipUnless(KERNEL, "Build the AC26 kernels")
class NativeEvents(unittest.TestCase):
    def check(self, s, all_modes=True):
        for mode in range(8) if all_modes else (3, 7):
            raw = C.midi_split(s, mode)
            self.assertTrue(raw)
            self.assertEqual(raw[0], mode)
            self.assertLessEqual(len(raw), midi.limit(len(s)))
            self.assertEqual(C.unmidi(raw, len(s)), s)
            self.assertEqual(midi.inverse(raw, len(s)), s)

    def test_same_columns_benchmark(self):
        from examples.compare_groove_readers import compare

        data = fixtures(200)
        trial = compare(data, 7, 3)
        self.assertEqual(trial["input_bytes"], len(data))
        self.assertEqual(trial["selection"]["events"], 400)
        for reader in ("native", "portable"):
            self.assertEqual(len(trial["ns"][reader]), 3)
            self.assertGreater(trial["mib_s"][reader], 0)
        for mode, rounds in [(8, 3), (False, 4), (0, 2)]:
            with self.assertRaises(ACAError):
                compare(data, mode, rounds)
        with self.assertRaises(ACAError):
            compare(bytes(8192))

    def test_running_status_and_unknown_regions(self):
        first = bytes.fromhex("00 90 40 61 00 42 60 00 42 00 00 80 40 40")
        filler = bytes.fromhex("00 ff 01 05 4d 54 72 6b ff 00 f0 03 01 02 f7 00 f7 01 00")
        second = bytes.fromhex(
            "80 00 91 40 62 01 81 40 00 00 a0 41 17 00 b2 0a 06 00 c9 01 00 d4 72 00 e0 00 40"
        )
        song = (
            header(2)
            + track((first + filler + second) * 32)
            + track(first * 19 + b"\x00\xff\x2f\0")
        )
        self.check(song)
        self.check(struct.pack("<I", len(song)) + song + song + b"\x00\xff")

    def test_active_keys_wrap_and_duplicate_pitches(self):
        # More than 128 live keys, repeated pitches, out-of-order releases.
        code = bytearray()
        for _ in range(6):
            for i in range(160):
                code.extend((0, 144, i % 128, 1 + i % 127))
            for i in tuple(range(0, 160, 2)) + tuple(range(1, 160, 2)):
                code.extend((0, 144, i % 128, 0))
        self.check(header(1) + track(bytes(code)))

    def test_partial_or_bad_track_hints(self):
        segment = bytes.fromhex("00 90 40 63 00 40 00") * 66
        for tail in (
            b"\0",
            b"\xff" * 5,
            b"\x00\xfc",
            b"\x00\xf0\x81",
            b"\x00\xff",
            b"\x00\x90\xff",
            b"\x00\xff\x02\xff\xff\xff\x7f",
        ):
            self.check(b"MTrk" + b"\xff" * 4 + track(segment + tail) + tail, False)
            self.assertIsNone(C.midi_split(track(tail), 0))
        self.assertIsNone(C.midi_split(bytes(1152), 7))
        self.assertIsNone(C.midi_split(track(b"\0\x01\2" * 80), 3))
        for mode in (-1, 8, 128, 0xFFFF):
            with self.assertRaises(ValueError):
                C.midi_split(segment, mode)
        with self.assertRaises(ValueError):
            C.midi_split(bytearray(segment), 0)

    def test_mutations_are_consistent(self):
        rng = random.Random(52)
        data = fixtures(39)

        def decode(z, kernels):
            try:
                return midi.inverse(z, len(data), kernels)
            except ACAError:
                return None

        for mode in (0, 1, 2, 3, 4, 5, 6, 7):
            packed = C.midi_split(data, mode)
            for _ in range(55):
                raw = bytearray(packed)
                raw[rng.randrange(len(raw))] ^= 1 << rng.randrange(8)
                z = bytes(raw)
                self.assertEqual(decode(z, C), decode(z, None))


@unittest.skipUnless(KERNEL, "Build the AC26 kernels")
class Archiving(Fixtures):
    def setUp(self):
        super().setUp()
        self.file = self.src / "take.bin"
        self.data = fixtures(4200)
        self.file.write_bytes(self.data)

    def policy(self, goal="smallest", **kw):
        return self.plan(features=["midi"], goal=goal, sample_mib=1, **kw)

    def test_feature_detection_and_validation(self):
        plan = self.policy()
        self.assertTrue(plan["optimize"])
        key = next(iter(plan["routes"]))
        check_plan(plan)
        self.assertTrue(plan["routes"][key]["midi"])
        self.assertTrue(plan["groups"][key]["route_trial"]["midi"]["track_hint"])
        for goal in ("fast", "balanced", "smallest"):
            cfg = self.plan(optimize=True, goal=goal, sample_mib=1)
            self.assertIn("midi", cfg["features"])
            self.assertTrue(cfg["routes"][key]["midi"])
        for k, v in (("midi", 1), ("midi", False), ("group_mib", 128), ("kind", "json")):
            m = copy.deepcopy(plan)
            m["routes"][key][k] = v
            with self.assertRaises(ACAError):
                check_plan(m)
        for q in (dict(plan, features=["records"]), dict(plan, optimize=False)):
            with self.assertRaises(ACAError):
                check_plan(q)
        self.assertNotIn("midi", self.policy(group_mib=128)["routes"][key])
        self.assertNotIn("midi", self.policy(overrides={key: "store"})["routes"][key])
        self.dest.mkdir()
        ws = service.Workspace(self.src, self.dest)
        self.assertTrue(ws.status()["native_midi"])
        self.assertTrue(ws.status()["native_midi_encoder"])
        with patch.object(rules, "kernels", None), patch.object(service, "kernels", None):
            self.assertNotIn("midi", self.policy()["routes"][key])
            self.assertFalse(ws.status()["native_midi"])
            self.assertFalse(ws.status()["native_midi_encoder"])

    def test_both_frame_types_and_checksum(self):
        data = self.data
        digest = hashlib.sha256(data).digest()
        body = C.midi_split(data, 3)
        for k, codec in ((solid.MIDI_ZSTD, "zstd-19"), (solid.MIDI_LZMA, "lzma2")):
            packed = routing.frame(body, codec)
            for direct in (True, False):
                self.assertEqual(
                    solid.expand(k, packed, len(data), digest, wide=True, direct=direct), data
                )
                for payload, n, h in (
                    (packed[:-1], len(data), digest),
                    (packed, len(data) - 1, digest),
                    (packed, len(data), bytes(32)),
                    (packed, midi.MAX_GROUP + 1, digest),
                ):
                    with self.assertRaises(ACAError):
                        solid.expand(k, payload, n, h, wide=True, direct=direct)

    def test_archive_verify_stream_fit_and_fallback(self):
        policy = self.policy()
        report = archive.pack([self.src], self.archive, policy, pack_memory_mib=1)
        record = report["optimization_trials"]["midi"]
        self.assertEqual(record["selected_groups"], 1)
        self.assertEqual(record["notes"], 4200)
        self.assertEqual(record["events"], 8400)
        self.assertGreater(record["saved_vs_previous_bytes"], 0)
        source = self.archive.read_bytes()
        self.assertEqual(source[:8], solid.MAGIC26)
        self.assertEqual(hashlib.sha256(source[:-32]).digest(), source[-32:])
        self.assertEqual(source[-32:].hex(), report["stream_sha256"])
        other = self.home / "no-encoder.aca"
        with patch.object(rules, "kernels", None):
            self.assertTrue(self.restore(memory_mib=1)["verified"])
            archive.pack([self.src], other, policy)
        self.assertEqual((self.dest / self.src.name / self.file.name).read_bytes(), self.data)
        self.assertEqual(other.read_bytes()[:8], solid.MAGIC11)
        self.assertTrue(archive.read_archive(self.archive, decoder="stream")["verified"])
        self.assertGreater(other.stat().st_size, len(source))
        for i, pair in enumerate(((self.archive, other), (other, self.archive))):
            path = self.home / f"fit{i}.aca"
            fit.fit([(*pair, path)], len(source), memory_mib=1)
            self.assertEqual(path.read_bytes(), source)
        earlier = solid.MAGIC25 + source[8:-32]
        self.archive.write_bytes(earlier + hashlib.sha256(earlier).digest())
        with self.assertRaises(ACAError):
            archive.read_archive(self.archive)

    def test_fail_timing_or_size_gate(self):
        for goal in ("fast", "balanced"):
            path = self.home / (goal + ".aca")
            policy = self.policy(goal)
            with patch.object(routing, "_fast_utf8", return_value=False) as guard:
                # Supply a larger valid baseline to exercise the speed gate
                # even when the regular encoder already won the size gate.
                base = (solid.METHODS.index("raw"), self.data, 0)
                route = next(iter(policy["routes"].values()))
                self.assertIs(routing._events(self.data, base, route, {}), base)
                guard.assert_called()
                self.assertTrue(
                    all(
                        call.kwargs["ratio"] == (1.02 if goal == "fast" else 1.08)
                        for call in guard.call_args_list
                    )
                )
                stats = archive.pack([self.src], path, policy)
            self.assertEqual(stats["optimization_trials"]["midi"], {"tried_groups": 1})
            self.assertNotEqual(path.read_bytes()[:8], solid.MAGIC26)
            self.assertTrue(archive.read_archive(path)["verified"])
        with patch.object(
            midi,
            "transform",
            return_value=(random.Random(41).randbytes(len(self.data)), {"feature": "midi"}),
        ):
            stats = archive.pack([self.src], self.archive, self.policy())
        self.assertEqual(stats["optimization_trials"]["midi"], {"tried_groups": 1})
        self.assertEqual(self.archive.read_bytes()[:8], solid.MAGIC11)

    def test_plain_replay_when_queue_exceeds_speed_budget(self):
        # Force the shorter queue variant to lose only on restore cost.
        # The ordinary control must also beat both candidates in a size tie.
        base = (solid.METHODS.index("raw"), self.data, 0)

        def price(body, codec):
            return bytes(40 if body[0] == 3 else 55)

        decision = {}
        with (
            patch.object(routing, "frame", side_effect=price),
            patch.object(routing, "_fast_utf8", side_effect=[False, True]) as gate,
        ):
            best = routing._events(self.data, base, {"goal": "fast"}, decision)
            self.assertEqual(len(best[1]), 55)
            self.assertEqual(gate.call_count, 2)
            self.assertEqual(decision["midi_trial"]["queued_groups"], 0)
            self.assertEqual(decision["midi_trial"]["simpler_groups"], 1)
        tie = (solid.ZSTD, bytes(40), 0)
        with (
            patch.object(routing, "frame", side_effect=price),
            patch.object(routing, "_fast_utf8") as gate,
        ):
            self.assertIs(routing._events(self.data, tie, {"goal": "fast"}, {}), tie)
            gate.assert_not_called()

    def test_geometry_deep_checks_quick_layout(self):
        from aca import geometry

        raw = scene(2400)
        base = (solid.METHODS.index("raw"), raw, 0)
        trials = []

        def layouts(data, kernel, *, quick, strategy, projection):
            tag = (strategy, quick)
            trials.append(tag)
            return bytes([len(trials)]), {"arrays": 1}

        def price(body, codec):
            return bytes(20 if body == bytes([2]) else 30)

        decision = {}
        with (
            patch.object(geometry, "transform", side_effect=layouts),
            patch.object(routing, "frame", side_effect=price),
            patch.object(routing, "_verified_text") as validate,
        ):
            job = routing._geometry(raw, base, {"goal": "smallest"}, decision)
            self.assertEqual(len(job[1]), 20)
            self.assertEqual(
                trials, [("all", False), ("all", True), ("records", True), ("indices", True)]
            )
            self.assertEqual(decision["mesh_trial"]["quick_only"], 1)
            validate.assert_called_once_with(raw, job)

    def test_mixed_old_new_groups_in_either_order(self):
        other = self.src / "vertices.bin"
        other.write_bytes(scene())
        plan = self.plan(features=["mesh", "midi"], goal="smallest", sample_mib=1, file_frames=True)
        for reverse in (False, True):

            def order(entries, *unused, rev=reverse):
                files = sorted(entries, key=lambda e: e.name, reverse=rev)
                return sorted(files, key=lambda e: e.kind != "D")

            path = self.home / f"mixed{reverse}.aca"
            with patch.object(solid, "_similar_files", side_effect=order):
                stats = archive.pack([self.src], path, plan, workers=1)
            for feature in ("mesh", "midi"):
                self.assertEqual(stats["optimization_trials"][feature]["selected_groups"], 1)
            raw = path.read_bytes()
            self.assertEqual(raw[:8], solid.MAGIC26)
            self.assertEqual(raw[-32:], hashlib.sha256(raw[:-32]).digest())
            for decoder in ("auto", "stream"):
                self.assertTrue(
                    archive.read_archive(path, decoder=decoder, memory_mib=1)["verified"]
                )
