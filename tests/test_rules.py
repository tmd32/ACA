"""Agent language, sandbox, fallback and reader compatibility."""

import hashlib
import random
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from aca import rules
from aca.archive import MAGIC, MAGIC2, META, U32, U64, pack, read_archive
from aca.codecs import RULE, RULE_DELTA, decode, encode
from aca.core import BLOCK, ACAError
from aca.planner import plan
from aca.rules import check_synthetic, inverse, parse, transform, validate_program

ALIGN = {"op": "align", "radius": 96}
TAPS = {"op": "predict", "taps": [[12, 2], [24, -1]]}
LANES = {"op": "lanes", "width": 12}


def prog(*ops):
    return {"level": 3, "ops": list(ops)}


class Language(TestCase):
    def test_program_schema(self):
        for p in [
            None,
            {},
            prog(),
            prog(TAPS, ALIGN),
            prog(LANES, LANES, TAPS, TAPS, LANES),
            prog({"op": "predict", "taps": [[4, 1], [3, 2]]}),
            prog({"op": "predict", "taps": [[1, 0]]}),
            prog({"op": "predict", "taps": [[3, -128]]}),
            prog({"op": "lanes", "width": True}),
            prog({"op": "lanes", "width": 256}),
            prog({"op": "exec", "code": "untrusted"}),
            prog({"op": "align", "radius": 32768}),
            {**prog(LANES), "external": "program"},
        ]:
            with self.assertRaises(ACAError):
                validate_program(p)

    def test_bytecode_boundaries(self):
        for code in [
            b"",
            b"\x01",
            b"\x01\x00",
            b"\x02\x04\0",
            b"\xff\x03",
            b"\x01\x03" * 5,
            b"\x02\x01\0\0\x01",
            b"\x03\0\0",
            b"\0" * 57,
        ]:
            with self.assertRaises(ACAError):
                parse(code, False)
        with self.assertRaises(ACAError):
            parse(b"\x03\x00\x80", True)

    def test_generated_programs_and_cross_backend(self):
        rng = random.Random(1729)
        for _ in range(50):
            lags = sorted(rng.sample(range(1, 257), rng.randint(1, 4)))
            taps = [[k, rng.choice([-127, -3, -1, 1, 2, 127])] for k in lags]
            program = prog(
                {"op": "predict", "taps": taps}, {"op": "lanes", "width": rng.randint(2, 64)}
            )
            if rng.random() < 0.5:
                program["ops"].reverse()
            b = rng.randbytes(rng.randint(1, 5000))
            code, encoded = transform(b, validate_program(program), None)
            steps = parse(code, False)
            self.assertEqual(inverse(encoded, steps, None), b)
            with patch.object(rules, "kernels", None):
                self.assertEqual(transform(b, program, None), (code, encoded))
                self.assertEqual(inverse(encoded, steps, None), b)

    def test_align_positive_and_negative(self):
        base = random.Random(2026).randbytes(8192)
        for offset in (5, -7, 0):
            b = base[offset:] + base[:offset]
            for program in [prog(ALIGN), prog(ALIGN, TAPS, LANES)]:
                code, payload = encode(b, "rule-1", base, program)
                self.assertEqual(code, RULE_DELTA)
                self.assertEqual(decode(code, payload, len(b), base), b)
                with self.assertRaises(ACAError):
                    decode(code, payload, len(b))

    def test_synthetic_rule_check(self):
        self.assertTrue(check_synthetic(prog(ALIGN, TAPS, LANES))["round_trip"])

    def test_independent_program_bytecode(self):
        data = bytes(range(256)) * 33 + b"tail"
        code, payload = encode(data, "rule-1", None, prog(TAPS, LANES))
        self.assertEqual(code, RULE)
        self.assertEqual(decode(code, payload, len(data)), data)
        with self.assertRaises(ACAError):
            decode(code, b"\xff" + payload[1:], len(data))


class Integration(TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.src = self.root / "in"
        self.src.mkdir()
        self.out = self.root / "test.aca"

    def test_frozen_schema_generation(self):
        (self.src / "one.bin").write_bytes(bytes(range(255)) * 210)
        policy = plan(
            [self.src], rules={"numeric": [prog(TAPS, LANES)]}, overrides={"numeric": "rule-1"}
        )
        info = pack([self.src], self.out, policy)
        self.assertEqual(info["program_blocks"], 1)
        self.assertEqual(self.out.read_bytes()[:8], MAGIC2)
        with patch.object(rules, "kernels", None):
            read_archive(self.out, mode="restore", destination=self.root / "read")
        self.assertEqual(
            (self.src / "one.bin").read_bytes(), (self.root / "read/in/one.bin").read_bytes()
        )

    @patch("aca.archive.PARALLEL_THRESHOLD", 1)
    def test_ordered_workers_with_reference_and_tail(self):
        b = b"".join(bytes([i]) * BLOCK for i in range(9)) + bytes(BLOCK) + b"end"
        (self.src / "one.bin").write_bytes(b)
        result = pack([self.src], self.out, plan([self.src], sample_mib=1))
        self.assertEqual(result["references"], 1)
        read_archive(self.out, mode="restore", destination=self.root / "out")
        self.assertEqual((self.root / "out/in/one.bin").read_bytes(), b)
        archive = bytearray(self.out.read_bytes())
        archive[-34] ^= 1
        archive[-32:] = hashlib.sha256(archive[:-32]).digest()
        self.out.write_bytes(archive)
        with self.assertRaises(ACAError):
            read_archive(self.out, mode="restore", destination=self.root / "bad")
        self.assertFalse((self.root / "bad").exists())

    def test_snapshot_no_cache(self):
        b = random.Random(72).randbytes(BLOCK)
        for i in range(4):
            (self.src / f"{i}.db").write_bytes(b"a" * (i % 3) + b)
        p = plan([self.src], rules={"database": [prog(ALIGN)]}, goal="smallest")
        self.assertEqual(p["recipes"]["database"], "rule-1")
        result = pack([self.src], self.out, p)
        self.assertLess(result["archive_bytes"], BLOCK + 4096)
        self.assertGreater(result["delta_blocks"], 0)
        from aca.archive import Reader
        from aca.core import Monitor

        dest = self.root / "restored"
        dest.mkdir()
        with self.out.open("rb") as f:
            reader = Reader(f, Monitor(), cache_bytes=64)
            reader.process(destination=dest)
        for p in self.src.iterdir():
            self.assertEqual(p.read_bytes(), (dest / "in" / p.name).read_bytes())

    def test_fallback_and_legacy(self):
        (self.src / "random.bin").write_bytes(random.Random(2).randbytes(12000))
        p = plan([self.src], rules={"numeric": [prog(TAPS, LANES)]})
        self.assertEqual(p["programs"], {})
        del p["programs"]
        pack([self.src], self.out, p)
        self.assertEqual(self.out.read_bytes()[:8], MAGIC)
        self.assertTrue(read_archive(self.out)["verified"])

    def test_unknown_instruction_with_valid_footer(self):
        for magic in [MAGIC, MAGIC2]:
            # A valid footer cannot authorize an unknown operation.
            body = magic + b"F" + U32.pack(1) + b"x" + U64.pack(256)
            body += b"B" + META.pack(RULE, 256, 5, 0, bytes(32)) + b"\x02\xff\x01ab" + b"E"
            self.out.write_bytes(body + hashlib.sha256(body).digest())
            with self.assertRaises(ACAError):
                read_archive(self.out, mode="restore", destination=self.root / "extracted")
            self.assertFalse((self.root / "extracted").exists())

    def test_modified_plan_fails_closed(self):
        (self.src / "records.db").write_bytes(bytes(64))
        p = plan([self.src])
        p["recipes"]["database"] = "rule-1"
        p["programs"] = {"database": prog({"op": "lanes", "width": 0})}
        with self.assertRaises(ACAError):
            pack([self.src], self.out, p)
        self.assertFalse(self.out.exists())
