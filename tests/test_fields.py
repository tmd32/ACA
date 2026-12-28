"""Field discovery, serialization, reference implementation and compatibility."""

import hashlib
import random
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from aca import rules
from aca.archive import MAGIC2, MAGIC3, pack, read_archive
from aca.codecs import FIELD_RULE, RULE, decode, encode
from aca.core import ACAError
from aca.fields import MODES, apply_fields, compile_fields, parse_fields
from aca.inference import infer_layout
from aca.planner import plan
from aca.rules import inverse, parse, transform, validate_program


def layout(*cols, offset=0):
    return {"op": "fields", "fields": list(cols), "offset": offset}


def field(w=1, mode="delta", **kw):
    return {"width": w, "mode": mode, **kw}


def program(op):
    return {"level": 3, "ops": [op]}


def example():
    rng = random.Random(733)
    return b"".join(bytes([i % 256, (3 * i) % 256, rng.randrange(256), 255]) for i in range(18000))


class LayoutTests(TestCase):
    def test_explicit_vectors(self):
        # Header and tail are untouched. The second field is relative
        # to the first and predicted from two records back.
        op = layout(field(), field(mode="delta", base=0, lag=2), offset=1)
        src = bytes([99, 1, 4, 3, 7, 6, 15, 88])
        code, data = transform(src, program(op), None)
        self.assertEqual(data, bytes([99, 1, 2, 3, 3, 4, 6, 88]))
        self.assertEqual(inverse(data, parse(code, False), None), src)
        op = layout(field(2, "word"))
        code, data = transform(b"\xff\0\x01\x01\0\0", program(op), None)
        self.assertEqual(data, bytes([255, 2, 255, 0, 0, 254]))
        self.assertEqual(inverse(data, parse(code, False), None), b"\xff\0\x01\x01\0\0")

    def test_mixed_layouts_and_backends(self):
        rng = random.Random(663)
        for i in range(90):
            w = rng.randint(1, 8)
            mode = MODES[i % len(MODES)]
            lag = rng.choice([1, 2, 5, 32, 65535]) if mode not in ("raw", "split") else 1
            cols = [
                field(w, mode, lag=lag),
                field(w, mode, base=0, lag=lag),
                field(3, "split"),
                field(1, "raw"),
            ]
            op = layout(*cols, offset=rng.randrange(32))
            info = parse_fields(compile_fields(op))
            b = rng.randbytes(rng.randint(1, 4096))
            enc = apply_fields(b, info, False, rules.kernels)
            self.assertEqual(len(enc), len(b))
            self.assertEqual(apply_fields(b, info, False, None), enc)
            for backend in (None, rules.kernels):
                self.assertEqual(apply_fields(enc, info, True, backend), b)

    def test_max_layout_and_short_blocks(self):
        op = layout(*[field(8, "delta2", lag=65535) for _ in range(16)], offset=255)
        code = compile_fields(op)
        self.assertEqual(len(code), 83)
        for n in (0, 1, 254, 255, 256, 382, 383, 390, 8193):
            src = random.Random(n).randbytes(n)
            code, data = transform(src, program(op), None)
            self.assertEqual(inverse(data, parse(code, False), None), src)

    def test_reject_invalid_json(self):
        for op in (
            layout(),
            layout(*[field()] * 17),
            layout(field(9)),
            layout(field(0)),
            layout(field(-1)),
            layout(field(True)),
            layout(field(mode="run")),
            layout(field(extra=42)),
            layout(field(base=0)),
            layout(field(), field(2, base=0)),
            layout(field(lag=0)),
            layout(field(lag=65536)),
            layout(field(lag=True)),
            layout(field(mode="raw", lag=3)),
            layout(field(), offset=256),
            layout(field(), offset=-1),
        ):
            with self.assertRaises(ACAError):
                validate_program(program(op))
        with self.assertRaises(ACAError):
            validate_program({"level": 2, "ops": [layout(field()), {"op": "lanes", "width": 3}]})

    def test_malformed_bytecode(self):
        valid = compile_fields(layout(field()))
        for bad in [
            valid[:-1],
            valid + b"x",
            bytes([4, 0, 0]),
            bytes([4, 0, 17]) + valid[3:] * 17,
            *(
                valid[:idx] + bytes([value]) + valid[idx + 1 :]
                for idx, value in [(3, 9), (4, 6), (5, 1), (6, 0)]
            ),
        ]:
            with self.assertRaises(ACAError):
                parse(bad, False)
        with self.assertRaises(ACAError):
            parse(valid, True)
        if hasattr(rules.kernels, "fields"):
            for malformed in [
                b"",
                b"\x00" * 5,
                b"\x08\x01\0\x01\0",
                b"\x01\x05\x01\x01\0",
                b"\x01\x04\0\0\0",
            ]:
                with self.assertRaises(ValueError):
                    rules.kernels.fields(b"a", malformed, True)

    def test_codec_cross_version(self):
        src = example()
        codec, data = encode(
            src, "rule-1", program=program(layout(field(), field(), field(), field()))
        )
        self.assertEqual(codec, FIELD_RULE)
        self.assertEqual(decode(codec, data, len(src)), src)
        with self.assertRaises(ACAError):
            decode(RULE, data, len(src))
        with self.assertRaises(ACAError):
            decode(codec, data, len(src), src)

    def test_inference_and_abstention(self):
        r = infer_layout([(0, example())])
        self.assertEqual(r["stride"], 4)
        self.assertEqual(len(r["fields"]), 4)
        validate_program(r["candidate"])
        for data in [b"a", bytes(5000), b'{"x":5}\n' * 1000, random.Random(5).randbytes(32000)]:
            self.assertIsNone(infer_layout([(0, data)])["candidate"])

    def test_record_distance_probe(self):
        b = random.Random(18).randbytes(4096)
        diagnostic = infer_layout([(0, b * 60)])
        self.assertTrue(any(m["distance"] == 4096 for m in diagnostic["repeated_distances"]))

    def test_distance_to_lag_and_unstable_override(self):
        from aca.inference import _long_candidate

        result = dict(
            stride=8,
            fields=[dict(width=4), dict(width=4)],
            regions=2,
            repeated_distances=[dict(distance=4000, votes=5)],
            top_strides=[dict(stride=8, bits=4.1, support=2), dict(stride=40, bits=4.2, support=2)],
        )
        suggestion = _long_candidate(result)
        self.assertEqual(suggestion["ops"][0]["fields"], [field(8, "word", lag=100)] * 5)
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "note.txt").write_bytes(b"only text\n" * 1024)
            with self.assertRaises(ACAError):
                plan([folder], infer_fields=True, overrides={"text": "auto-fields"})
            with self.assertRaises(ACAError):
                plan([folder], by_extension=True, rules={"text": [suggestion]})

    def test_verified_cache_preserves_expensive_columns(self):
        from aca.archive import Reader
        from aca.core import Monitor

        reader = Reader(None, Monitor(), cache_bytes=8)
        reader.remember(1, b"rule", program=True)
        reader.remember(2, b"old!")
        reader.remember(3, b"tail")
        reader.remember(4, b"read", replay=True)
        self.assertEqual(set(reader.cache), {1, 3})
        self.assertEqual(reader.used, 8)
        self.assertEqual(reader.prior(1, 4), b"rule")
        for n in range(5, 15):
            reader.remember(n, b"deep", program=True)
        self.assertEqual(reader.used, 8)
        self.assertEqual(set(reader.cache), {13, 14})
        self.assertFalse(reader.ordinary)

    def test_archive_fallback_and_downgrade(self):
        with TemporaryDirectory() as tmp:
            w = Path(tmp)
            src = w / "data"
            src.mkdir()
            data = example()
            (src / "x.f32").write_bytes(data)
            policy = plan(
                [src], goal="smallest", infer_fields=True, overrides={"numeric": "auto-fields"}
            )
            q = w / "trace.aca"
            info = pack([src], q, policy)
            self.assertEqual(info["program_blocks"], 1)
            content = q.read_bytes()
            self.assertEqual(content[:8], MAGIC3)
            with patch.object(rules, "kernels", None):
                read_archive(q, mode="restore", destination=w / "ok")
            self.assertEqual((w / "ok/data/x.f32").read_bytes(), data)
            body = MAGIC2 + content[8:-32]
            q.write_bytes(body + hashlib.sha256(body).digest())
            with self.assertRaises(ACAError):
                read_archive(q, mode="restore", destination=w / "fail")
            self.assertFalse((w / "fail").exists())
