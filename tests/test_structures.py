"""Round trips for ACA4 with real SQLite storage and arbitrary text fragments."""

import hashlib
import json
import random
import sqlite3
import tempfile
import unittest
from compression import zstd
from pathlib import Path
from unittest.mock import patch

from aca import rules
from aca import structures as st
from aca.archive import MAGIC3, MAGIC4, pack, read_archive
from aca.codecs import RULE, STRUCTURE_RULE, decode, encode
from aca.core import ACAError
from aca.planner import plan


def program(op):
    return dict(level=12, ops=[op])


def records(n=4000):
    # Repeated names, embedded escapes and spelling of numeric values are intentional.
    return (
        b'partial"\0'
        + b"".join(
            b'{"i":%d,"i":-0.0100e+03, "k":"a\\\\b\\"%d","flag":true,\r\n "sub":{"i":%d}}\n'
            % (i, i % 71, i + 31)
            for i in range(n)
        )
        + b'{"x":"unfinished\xff'
    )


def binary():
    rng = random.Random(421)
    chunk = 65536
    a = bytearray(chunk)
    a[::2] = rng.randbytes(chunk // 2)
    b = bytearray(chunk)
    b[::4] = rng.randbytes(chunk // 4)
    b[1::4] = rng.randbytes(chunk // 4)
    return bytes(a) + rng.randbytes(chunk) + bytes(b) + bytes(a) + b"tail!"


class Structures(unittest.TestCase):
    def test_page_directories_all_widths(self):
        rng = random.Random(7723)
        for width in st.PAGES:
            cuts = (0, 4, 8, min(width, 65535), 11, 23)
            size = len(cuts) * width + 7
            raw = rng.randbytes(size)
            header = bytes(range(6)) + bytes(x % 256 for x in cuts) + bytes(x // 256 for x in cuts)
            code = bytes((st.SQLITE, width.bit_length() - 1, 0))
            ref = st._unpages(header + raw, width, size)
            for backend in (None, rules.kernels):
                self.assertEqual(st.reverse_structure(header + raw, code, size, backend), ref)
                for broken in (
                    header + raw[:-1],
                    b"\x06" + header[1:] + raw,
                    b"\x01" + header[1:] + raw,
                ):
                    with self.assertRaises(ACAError):
                        st.reverse_structure(broken, code, size, backend)

    def round_trip(self, data, op):
        variants = list(st.variants(data, op))
        self.assertTrue(variants)
        for code, body in variants:
            for backend in (None, rules.kernels):
                self.assertEqual(st.reverse_structure(body, code, len(data), backend), data)
        return variants

    def test_json_preserves_all_bytes(self):
        data = records(200) + bytes(range(256))
        for mode in st.VALUES:
            self.round_trip(data, dict(op="json", values=mode, min_count=2, columns=2))

    def test_json_untrusted_directory(self):
        data = records(20)
        [(code, body)] = self.round_trip(data, dict(op="json"))
        marker = body.index(b"\0", 4 * (1 + code[1]))
        for bad in (
            body[:-1],
            body + b"x",
            b"\xff" * 4 + body[4:],
            body[: marker + 1] + b"\xff" + body[marker + 2 :],
            b"",
        ):
            for backend in (None, rules.kernels):
                with self.assertRaises(ACAError):
                    st.reverse_structure(bad, code, len(data), backend)
        for backend in (None, rules.kernels):
            with self.assertRaises(ACAError):
                st.reverse_structure(body, code, len(data) - 1, backend)

    def test_bad_frame_and_no_downgrade(self):
        src = records()
        codec, body = encode(src, "rule-1", program=program(dict(op="json")))
        self.assertEqual(codec, STRUCTURE_RULE)
        self.assertEqual(decode(codec, body, len(src)), src)
        for b in (body[:-1], body + b"x", b"\x02\xff\x02" + body[3:], b"\x02\x05\0" + body[3:]):
            with self.assertRaises((ACAError, zstd.ZstdError)):
                decode(codec, b, len(src))
        with self.assertRaises(ACAError):
            decode(RULE, body, len(src))
        with self.assertRaises(ACAError):
            decode(codec, body, len(src), src)

    def test_sqlite_file_and_page_alignment(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "events.sqlite3"
            con = sqlite3.connect(p)
            try:
                con.execute("PRAGMA page_size=1024")
                con.execute("CREATE TABLE events(id INTEGER PRIMARY KEY, row TEXT)")
                con.executemany(
                    "INSERT INTO events(row) VALUES (?)",
                    [
                        (json.dumps(dict(count=i, name=str(i % 43), note="x" * 1500)),)
                        for i in range(200)
                    ],
                )
                con.commit()
            finally:
                con.close()
            src = p.read_bytes()
            summary = st.inspect_structure([(0, src)], "database")
            self.assertEqual(summary["page_size"], 1024)
            self.assertGreater(summary["page_classes"]["table_leaf"], 0)
            variants = self.round_trip(
                src + b"odd-tail", dict(op="sqlite", page_size=1024, json=dict(op="json"))
            )
            self.assertEqual(len(variants), 2)
            self.assertEqual(variants[-1][0][0], st.SQLITE)
            self.assertGreater(variants[-1][0][2], 0)

    def test_overflow_and_corrupt_page_directory(self):
        src = b"".join(i.to_bytes(4, "big") + bytes(4092) for i in range(40, 70))
        self.assertEqual(st._detect_page(src), 4096)
        [(code, body)] = self.round_trip(src, dict(op="sqlite", page_size=4096))
        for b in (body[1:], b"\x06" + body[1:], body[:30] + b"\x08" + body[31:]):
            with self.assertRaises(ACAError):
                st.reverse_structure(b, code, len(src), None)

    def test_mixed_regions_and_tail(self):
        data = binary()
        op = dict(op="regions", kib=64, widths=[2, 4, 8], delta=False)
        [(code, body)] = self.round_trip(data, op)
        self.assertGreater(len(set(body[:5])), 1)
        self.assertEqual(code[0], st.REGIONS)
        with self.assertRaises(ACAError):
            st.reverse_structure(b"\xff" + body[1:], code, len(data), None)
        codec, payload = encode(data, "rule-1", program=program(op))
        self.assertEqual(codec, STRUCTURE_RULE)
        self.assertEqual(decode(codec, payload, len(data)), data)

    def test_uniform_regions_use_compact_codec(self):
        data = binary()[:65536] * 2
        op = dict(op="regions", kib=64, widths=[2], delta=False)
        codec, payload = encode(data, "rule-1", program=program(op))
        self.assertEqual(codec, RULE)
        self.assertEqual(decode(codec, payload, len(data)), data)

    def test_regions_delta_and_scalar_fallback(self):
        for tag in (0, 1, 3, 6, 8, 9, 12, 14):
            data = random.Random(tag).randbytes(6003)
            self.assertEqual(st._planes(st._planes(data, tag, False), tag, True), data)
        noise = random.Random(31).randbytes(8192)
        for op in (dict(op="json"), dict(op="regions"), dict(op="sqlite", page_size=4096)):
            codec, payload = encode(noise, "rule-1", program=program(op))
            self.assertLessEqual(len(payload), len(noise))
            self.assertEqual(decode(codec, payload, len(noise)), noise)

    def test_deep_comparison(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "batch.jsonl").write_bytes(records(500))
            p = plan([folder], infer_structures=True, deep=True, goal="smallest")
            group = p["groups"]["text"]
            self.assertIn("zstd-19", [t["recipe"] for t in group["trials"]])
            self.assertEqual(group["submitted"]["auto-json"]["level"], 19)
            with self.assertRaises(ACAError):
                rules.validate_program({"level": 20, "ops": [{"op": "json"}]})

    def test_bad_programs(self):
        for op in [
            dict(op="json", columns=129),
            dict(op="json", values="call"),
            dict(op="json", min_count=True),
            dict(op="sqlite", page_size=511),
            dict(op="sqlite", page_size=1024, json={"op": "sqlite"}),
            dict(op="regions", kib=1),
            dict(op="regions", widths=[True]),
            dict(op="regions", widths=[8, 8]),
            dict(op="regions", delta=False, widths=[1]),
            dict(op="regions", path="bad"),
        ]:
            with self.assertRaises(ACAError):
                rules.validate_program(program(op))
        with self.assertRaises(ACAError):
            rules.validate_program(dict(ops=[dict(op="json"), dict(op="regions")], level=1))

    def test_bytes_opaque_to_inference(self):
        report = st.inspect_structure(
            [(0, b'{"private-key":"private-value","index":0}\n' * 100)], "text"
        )
        self.assertNotIn("private", str(report))
        self.assertGreater(report["repeated_properties"], 0)

    def test_plan_pack_reference_and_version(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            src = base / "in"
            src.mkdir()
            for i in range(2):
                (src / f"{i}.jsonl").write_bytes(records())
            p = plan(
                [src],
                by_extension=True,
                infer_structures=True,
                overrides={"ext.jsonl": "auto-json"},
            )
            q = base / "run.aca"
            result = pack([src], q, p)
            self.assertEqual(result["references"], 1)
            self.assertEqual(result["structure_blocks"], {"json": 1})
            raw = q.read_bytes()
            self.assertEqual(raw[:8], MAGIC4)
            with patch.object(rules, "kernels", None):
                read_archive(q, mode="restore", destination=base / "ok", member="in/1.jsonl")
            self.assertEqual((base / "ok/in/1.jsonl").read_bytes(), records())
            body = MAGIC3 + raw[8:-32]
            q.write_bytes(body + hashlib.sha256(body).digest())
            with self.assertRaises(ACAError):
                read_archive(q, mode="restore", destination=base / "bad")
            self.assertFalse((base / "bad").exists())
