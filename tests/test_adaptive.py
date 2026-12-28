"""Measured evolution, dictionary accounting, bad references and bounded restore."""

import hashlib
import json
import random
from compression import zstd
from unittest.mock import patch

from aca import dictionaries as banks
from aca import evolution, solid
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import BLOCK, ACAError, Cancelled, Monitor
from aca.planner import check_plan

from .test_engine import Fixtures
from .test_long_range import multi


class Adaptive(Fixtures):
    def test_measured_feedback(self):
        traces = []

        def model(feedback):
            traces.append(feedback)
            return [dict(level=12, ops=[dict(op="lanes", width=4)])]

        rng = random.Random(5)
        for i in range(4):
            body = b"".join(rng.randbytes(1) + b"\x00\x00\x00" for _ in range(4000))
            (self.src / f"private_{i}.bin").write_bytes(body)
        p = self.plan(evolve=3, sample_mib=1, propose=model)
        family = next(iter(p["groups"]))
        report = p["groups"][family]["evolution"]
        self.assertEqual(report["split"], "files")
        self.assertTrue(report["accepted"])
        self.assertLess(report["holdout_candidate"], report["holdout_raw"])
        self.assertEqual(p["recipes"][family], "evolved")
        self.assertEqual(len(traces), 3)
        self.assertLessEqual(report["evaluated"], 24)
        self.assertNotIn("private", json.dumps(traces))
        self.assertEqual(traces[1]["previous"][0], report["generations"][0])
        self.assertNotIn("propose", json.dumps(p))
        pack([self.src], self.archive, p)
        self.restore()
        self.assertMatches(self.src)
        with self.assertRaises(ACAError):
            self.plan(evolve=1, propose=lambda f: [{"level": 1, "ops": [{"op": "run"}]}])
        with self.assertRaises(ACAError):
            self.plan(evolve=1, propose=lambda f: [{}] * 5)

    def test_proposal_that_overfits_is_rejected(self):
        data = random.Random(20).randbytes(8000)
        self.assertIsNone(evolution.search("binary", [(0, b"a")], [(0, "")], [], 2, Monitor())[0])
        with patch.object(
            evolution, "_measure", side_effect=[(100, 0)] + [(60, 1)] * 8 + [(99, 0), (101, 1)]
        ):
            winner, r = evolution.search("binary", [(0, data)], [(0, "")], [], 1, Monitor())
        self.assertIsNone(winner)
        self.assertEqual(r["reason"], "no holdout gain")
        self.assertEqual(r["split"], "ranges")
        hint = {"top_lags": [{"lag": 128}, {"lag": 4096}]}
        with patch.object(evolution.rules, "signals", return_value=hint):
            winner, r = evolution.search(
                "binary", [(0, data), (1, data)], [(0, ""), (0, "")], [], 3, Monitor()
            )
        self.assertEqual(r["split"], "blocks")

    def test_dictionary_accounting_and_validation(self):
        rng = random.Random(1)
        shared = rng.randbytes(800)
        for i in range(60):
            (self.src / f"{i}.bin").write_bytes(shared + rng.randbytes(120))
        cfg = self.plan(shared_dict=True, file_frames=True, group_mib=16, sample_mib=1)
        first = pack([self.src], self.home / "bare", dict(cfg, shared_dict=False))
        result = pack([self.src], self.archive, cfg)
        self.assertGreater(result["dictionary_groups"], 1)
        self.assertGreater(result["dictionary_bytes"], banks.HEADER.size)
        self.assertEqual(
            first["archive_bytes"] - result["archive_bytes"], result["dictionary_saved_bytes"]
        )
        self.assertEqual(read_archive(self.archive, mode="list")["dictionary_count"], 1)
        self.assertEqual(self.restore(memory_mib=1)["max_in_flight"], 1)
        self.assertMatches(self.src)
        raw = self.archive.read_bytes()
        self.assertEqual(raw[:9], solid.MAGIC8 + b"K")
        num, length, sha = banks.HEADER.unpack_from(raw, 9)
        start = 9 + banks.HEADER.size
        tail = start + length
        ref = tail + 1 + solid.GHEAD.size
        self.assertEqual(raw[tail : tail + 1], b"G")
        self.assertEqual(solid.U32.unpack_from(raw, ref)[0], num)
        bodies = [
            raw[:start] + bytes(length) + raw[tail:],
            raw[:9] + banks.HEADER.pack(num, banks.MAX_BYTES + 1, sha) + raw[start:],
            raw[:9] + banks.HEADER.pack(banks.MAX_COUNT, length, sha) + raw[start:],
            raw[:tail] + raw[8:],
            raw[:8] + raw[tail:],
            raw[:ref] + solid.U32.pack(45) + raw[ref + 4 :],
            solid.MAGIC7 + raw[8:],
            raw[:tail] + b"E" + bytes(32),
        ]
        for i, body in enumerate(bodies):
            with self.subTest(i=i):
                self.archive.write_bytes(body[:-32] + hashlib.sha256(body[:-32]).digest())
                with self.assertRaises(ACAError):
                    read_archive(self.archive, mode="list")
        self.archive.write_bytes(raw[:-32] + bytes(32))
        with self.assertRaises(ACAError):
            read_archive(self.archive, mode="restore", destination=self.home / "bad")
        self.assertFalse((self.home / "bad").exists())

    def test_break_even(self):
        writes = []
        records = []
        s = banks.Selection(records.append, lambda m, c: writes.append(c))
        overhead = 1 + banks.HEADER.size + 100
        bank = (0, b"z" * 100)
        base = (1, b"z" * (overhead + 20), 0)
        alt = (5, b"x" * 20, 0)
        s.add(1, bank, base, alt)
        s.flush()
        self.assertEqual(writes, [base])
        self.assertFalse(records)
        s.add(2, bank, base, alt)
        s.add(3, bank, base, alt)
        self.assertEqual(s.stats["dictionary_saved_bytes"], overhead)
        self.assertEqual(writes, [base, alt, alt])
        self.assertEqual(len(records), 1)

    def test_memory_controls_and_plan(self):
        args = parser().parse_args(
            ["plan", "a", "--shared-dict", "--group-mib", "32", "--evolve", "2", "--file-frames"]
        )
        self.assertTrue(args.shared_dict and args.file_frames and args.evolve == 2)
        (self.src / "tiny").write_bytes(b"abc")
        p = self.plan(shared_dict=True)
        self.assertEqual(p["group_mib"], 64)
        result = pack([self.src], self.archive, p)
        self.assertEqual(result["dictionary_count"], 0)
        self.assertTrue(read_archive(self.archive)["verified"])
        for change in (
            dict(group_mib=7),
            dict(evolve=7),
            dict(evolve=True),
            dict(shared_dict=1),
            dict(file_frames=1),
            dict(long_range=False),
        ):
            with self.assertRaises(ACAError):
                check_plan(dict(p, **change))
        for bad in (True, -1, 65537):
            with self.assertRaises(ACAError):
                read_archive(self.archive, memory_mib=bad)
        self.archive.write_bytes(multi()[0])
        self.assertEqual(read_archive(self.archive, memory_mib=0)["max_in_flight"], 4)
        self.assertTrue(solid._workspace(128 * BLOCK, 32 * BLOCK, 1, True) > 256 * BLOCK)

    def test_cancellation_and_page_sampling(self):
        class Stop(Monitor):
            def tick(self, phase, **kw):
                if phase == "dictionary":
                    self.stop.set()
                super().tick(phase, **kw)

        for i in range(3):
            (self.src / f"{i}.sqlite").write_bytes(
                b"SQLite format 3\0\x10\x00" + bytes([i]) * 20000
            )
        cfg = self.plan(shared_dict=True, sample_mib=1)
        with self.assertRaises(Cancelled):
            pack([self.src], self.archive, cfg, monitor=Stop())
        self.assertFalse(self.archive.exists())
        with patch.object(zstd, "train_dict", side_effect=zstd.ZstdError("no dict")):
            self.assertFalse(pack([self.src], self.archive, cfg)["dictionary_count"])
        self.restore()
        self.assertMatches(self.src)
