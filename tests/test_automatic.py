"""Independent codec, fallback, routing and parallel publication checks."""

import copy
import hashlib
import random
import unittest
from compression import zstd
from unittest.mock import patch

from aca import routing, rules, solid, structures
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.codecs import shuffle
from aca.core import BLOCK, ACAError, Cancelled, Monitor
from aca.planner import check_plan
from aca.service import Workspace

from .test_engine import Fixtures

native = hasattr(rules.kernels, "frame_decode")


class Automatic(Fixtures):
    def test_classifier_and_selection(self):
        self.assertEqual(routing.classify(b"SQLite format 3\x00" + bytes(4096)), "sqlite")
        self.assertEqual(routing.classify(b'  [{"k":"Hello"}]'), "json")
        self.assertEqual(routing.classify(b"simple text\n" * 40), "text")
        self.assertEqual(routing.classify(random.Random(18).randbytes(16000)), "dense")
        self.assertEqual(routing.classify(bytes(16000)), "binary")
        rows = [dict(bytes=b, ns=t) for b, t in ((100, 500), (106, 50), (120, 10))]
        self.assertEqual(routing._choose(rows, "smallest"), rows[0])
        self.assertEqual(routing._choose(rows, "fast"), rows[1])
        self.assertEqual(routing._choose(rows, "balanced"), rows[2])

        def plan_args():
            return parser().parse_args(["plan", "src", "--auto", "--evolve", "2", "--goal", "fast"])

        self.assertTrue(plan_args().auto)
        self.assertEqual(
            parser().parse_args(["verify", "a", "--decoder", "stream"]).decoder, "stream"
        )

    def test_auto_plan_and_legacy_stream(self):
        (self.src / "misc.json").write_bytes(b'{"value":"alpha","b":112}\n' * 120)
        (self.src / "pages.db").write_bytes(b"SQLite format 3\0" + b"\x10\x00" + bytes(16384))
        (self.src / "readme.txt").write_bytes(b"reports " * 600)
        p = self.plan(auto=True, sample_mib=1, by_extension=True)
        self.assertEqual(p["routes"]["ext.db"]["kind"], "sqlite")
        self.assertEqual(p["routes"]["ext.json"]["kind"], "json")
        self.assertEqual(p["routes"]["ext.txt"]["kind"], "text")
        self.assertEqual(p["routes"]["ext.txt"]["group_mib"], 128)
        for s in p["groups"].values():
            self.assertTrue(s["route_trial"]["round_trip"])
            self.assertTrue(s["route_trial"]["trials"])
            self.assertLessEqual(s["route_trial"]["probe_bytes"], s["sample_bytes"])
        r = pack([self.src], self.archive, p)
        self.assertEqual(sum(r["chosen_codecs"].values()), r["solid_groups"])
        self.assertEqual(self.archive.read_bytes()[:8], solid.MAGIC8)
        with patch.object(rules, "kernels", None):
            portable = read_archive(self.archive)
            self.assertFalse(any(s.startswith("native") for s in portable["decoder_counts"]))
            with self.assertRaises(ACAError):
                read_archive(self.archive, decoder="native")
        s = self.restore(decoder="stream")
        self.assertEqual(s["decoded_groups"], sum(s["decoder_counts"].values()))
        self.assertMatches(self.src)
        with self.assertRaises(ACAError):
            read_archive(self.archive, decoder="invalid")

    def test_validation_and_forced_store(self):
        (self.src / "rec.txt").write_bytes(b"report," * 700)
        p = self.plan(
            auto=True, group_mib=16, sample_mib=1, goal="fast", overrides={"text": "store"}
        )
        self.assertEqual(p["routes"]["text"]["codecs"], [])
        self.assertEqual(p["routes"]["text"]["group_mib"], 16)
        for key, v in (
            ("kind", "exec"),
            ("group_mib", 32),
            ("goal", "other"),
            ("codecs", ["zstd-19"]),
            ("path", "x"),
        ):
            altered = copy.deepcopy(p)
            altered["routes"]["text"][key] = v
            with self.assertRaises(ACAError):
                check_plan(altered)
        for change in (dict(routes={}), dict(auto=False), dict(shared_dict=False), dict(auto=1)):
            with self.assertRaises(ACAError):
                check_plan(dict(p, **change))
        pack([self.src], self.archive, p)
        self.assertEqual(self.restore()["decoder_counts"], {"raw": 1})
        self.assertMatches(self.src)
        with self.assertRaises(ACAError):
            routing.validate(
                dict(kind="text", goal="balanced", codecs=["eval"], group_mib=8), False
            )

    def test_many_single_extents_dedup_and_subset(self):
        for i in range(119):
            (self.src / f"log{i}.txt").write_bytes(b"L" * 8192 + bytes([i % 7]))
        p = self.plan(auto=True, evolve=1, goal="fast", sample_mib=1)
        r = pack([self.src], self.archive, p)
        self.assertGreater(r["references"], 100)
        read_archive(
            self.archive,
            mode="restore",
            destination=self.home / "one",
            member=f"{self.src.name}/log4.txt",
        )
        self.assertEqual(
            (self.home / "one" / self.src.name / "log4.txt").read_bytes(), b"L" * 8192 + b"\x04"
        )
        self.restore()
        self.assertMatches(self.src)
        self.assertFalse(list(self.home.glob(".aca-*")))

    def test_cancel_and_workspace(self):
        (self.src / "stats.txt").write_bytes(b"testing " * 800)
        self.dest.mkdir()
        ws = Workspace(self.src, self.dest, allow_write=True)
        self.assertTrue(ws.status()["auto"])
        self.assertEqual(ws.status()["native_frame_decode"], native)

        class Stop(Monitor):
            def tick(self, phase, **kw):
                if phase == "route":
                    self.stop.set()
                super().tick(phase, **kw)

        with self.assertRaises(Cancelled):
            ws.measure(Stop(), "plan", ["."], auto=True, sample_mib=1)
        p = ws.measure(Monitor(), "plan", ["."], auto=True, goal="fast", sample_mib=1)
        ws.create(Monitor(), p["plan_id"], "x.aca", 1)
        self.assertTrue(ws.archive(Monitor(), "verify", "x.aca", decoder="stream")["verified"])

    def test_multiple_encodings_and_damage(self):
        data = bytes(range(127)) * 173 + b"tail"
        digest = hashlib.sha256(data).digest()
        for codec in routing.CODECS:
            for mapped in (False, True):
                kind = routing.codec_kind(codec, mapped)
                block = solid.TILE.pack(0, 0, len(data)) + data if mapped else data
                frame = routing.frame(block, codec)
                for direct in (False, True):
                    engines = []
                    restored = solid.expand(
                        kind, frame, len(data), digest, wide=True, direct=direct, telemetry=engines
                    )
                    self.assertEqual(restored, data)
                    self.assertTrue(
                        engines[0].startswith("native_" if direct and native else "stream_")
                    )
                if native:
                    for bad in (frame[:-1], frame + b"\0", frame + frame):
                        with self.assertRaises(ACAError):
                            solid.expand(kind, bad, len(data), digest, wide=True)
                    with self.assertRaises(ACAError):
                        solid.expand(kind, frame, len(data), bytes(32), wide=True)

    @unittest.skipUnless(native, "Build the optional frame decoders")
    def test_direct_bounds_and_dispatch(self):
        k = rules.kernels
        payload = b"xyz" * 2000
        for codec, tag in [("zstd-22", 1), ("lzma2", 2)]:
            x = routing.frame(payload, codec)
            self.assertEqual(k.frame_decode(tag, x, len(payload), False, b""), payload)
            for lim in (-1, 0, 1, len(payload) + 1, 160 * BLOCK + 1):
                with self.assertRaises(ValueError):
                    k.frame_decode(tag, x, lim, False, b"")
        for bad in (b"\0", b"\x80", b"\x03ABC", b"\xe0\0\1\0\xff", b"\x01\0\1x\0"):
            with self.assertRaises(ValueError):
                k.frame_decode(2, bad, 100, True, b"")
        self.assertFalse(solid._dispatch(32 * BLOCK, BLOCK, 4, True, BLOCK, "auto")[0])
        self.assertTrue(solid._dispatch(32 * BLOCK, BLOCK, 3, True, 512 * BLOCK, "auto")[0])
        self.assertTrue(solid._dispatch(32 * BLOCK, BLOCK, 1, True, BLOCK, "auto")[0])
        self.assertFalse(solid._dispatch(32 * BLOCK, BLOCK, 1, True, 0, "stream")[0])

    @unittest.skipUnless(hasattr(rules.kernels, "unregions"), "Build native layout kernels")
    def test_all_region_and_lane_codes(self):
        k = rules.kernels
        data = random.Random(425).randbytes(32771)
        for width in range(2, 65):
            for n in (1, 7, 65, len(data)):
                self.assertEqual(k.unlanes(shuffle(data[:n], width), width), data[:n])
        step = 16384
        for tag in range(1, 15):
            if tag == 7:
                continue
            plain = data[:step] + data[step * 2 :]
            body = (
                bytes([tag, 0, tag]) + data[step : 2 * step] + structures._planes(plain, tag, False)
            )
            self.assertEqual(k.unregions(body, step, len(data)), data)
            self.assertEqual(
                k.unregions(body, step, len(data)), structures._unregions(body, step, len(data))
            )
        for bad in (7, 15, 128, 255):
            with self.assertRaises(ValueError):
                k.unregions(bytes([bad, 1]), step, 1)
        with self.assertRaises(ValueError):
            k.unregions(b"\0x", step, 1)
        with self.assertRaises(ValueError):
            k.unlanes(b"x", 65)

    @unittest.skipUnless(native, "Build the optional frame decoders")
    def test_declared_and_unknown_frame_size(self):
        payload = b"sample.\n" * 2048
        digest = hashlib.sha256(payload).digest()
        for mapped in (False, True):
            data = solid.TILE.pack(0, 0, len(payload)) + payload if mapped else payload
            kind = solid.MAPPED_ZSTD if mapped else solid.ZSTD
            frame = zstd.compress(data, options={zstd.CompressionParameter.content_size_flag: 0})
            engines = []
            result = solid.expand(kind, frame, len(payload), digest, wide=True, telemetry=engines)
            self.assertEqual(result, payload)
            self.assertEqual(engines, ["stream_zstd" if mapped else "native_zstd"])
            with self.assertRaises(ACAError):
                solid.expand(kind, frame + frame, len(payload), digest, wide=True)
            with self.assertRaises(ACAError):
                solid.expand(kind, frame, len(payload) - 1, digest, wide=True)

    @unittest.skipUnless(native, "Build the optional frame decoders")
    def test_dictionary_frames_with_and_without_mapping(self):
        samples = [(b"row-" + str(i).encode() + b"-suffix-") * 50 for i in range(128)]
        dictionary = zstd.train_dict(samples, 2048)
        payload = b"".join(samples[:18])
        digest = hashlib.sha256(payload).digest()
        for mapped in (False, True):
            data = solid.TILE.pack(0, 0, len(payload)) + payload if mapped else payload
            kind = solid.DICT_MAPPED if mapped else solid.DICT_ZSTD
            frame = solid.U32.pack(7) + zstd.compress(data, zstd_dict=dictionary.as_undigested_dict)
            for direct in (False, True):
                engines = []
                result = solid.expand(
                    kind,
                    frame,
                    len(payload),
                    digest,
                    wide=True,
                    direct=direct,
                    banks={7: dictionary},
                    telemetry=engines,
                )
                self.assertEqual(result, payload)
                self.assertEqual(engines, ["native_zstd" if direct else "stream_zstd"])
                with self.assertRaises(ACAError):
                    solid.expand(
                        kind,
                        frame,
                        len(payload),
                        digest,
                        wide=True,
                        direct=direct,
                        banks={3: dictionary},
                    )

    def test_parallel_writer_failure_aborts_publication(self):
        for i in range(100):
            (self.src / f"x{i}.txt").write_bytes(b"t" * 256 + bytes([i]))
        plan = self.plan(auto=True, sample_mib=1, overrides={"text": "store"})
        pack([self.src], self.archive, plan)
        original = solid._write_ranges
        error = []

        def fail_once(data, writes, paths, monitor, single):
            if any(slot == 1 for slot, *_ in writes):
                error.append(len(writes))
                raise OSError("test write failure")
            return original(data, writes, paths, monitor, single)

        with (
            patch.object(solid, "_write_ranges", fail_once),
            self.assertRaises((OSError, ACAError)),
        ):
            self.restore()
        self.assertEqual(len(error), 1)
        self.assertLess(error[0], 50)
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.home.glob(".aca-*")))
