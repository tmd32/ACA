"""Exact JSON dictionaries, wire bounds, plan policy and full archive restoration."""

import copy
import hashlib
import random
import unittest
from array import array

from aca import fit, rules, solid, templates, values
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import BLOCK, ACAError
from aca.planner import check_plan
from aca.routing import frame
from tests.test_engine import Fixtures

K = rules.kernels
READERS = (None, K) if hasattr(K, "unvalues") else (None,)


def events(n=2800, gap=b",\r\n", seed=15):
    rng = random.Random(seed)
    return (
        b"[\n"
        + gap.join(
            b'{"site":"terminal-%03d","color":"channel-%03d","sector":%d}'
            % (rng.randrange(46), rng.randrange(117), rng.randrange(29))
            for _ in range(n)
        )
        + b"\n]"
    )


def literal(data):
    return templates.SHORT.pack(len(data)) + data


def wrap(lane, n=1, before=b"", after=b"", gap=None):
    blank = templates.LANE.pack(0, 0, 0)
    return (
        templates.HEAD.pack(b"J", 1, n)
        + b"\1" * n
        + (blank if gap is None else gap)
        + b"\1"
        + literal(before)
        + lane
        + literal(after)
    )


def book(words, rows):
    buf = bytearray(values.HEAD.pack(len(words), rows))
    for word in words:
        templates._number(buf, len(word))
    return bytes(buf) + b"".join(words)


def lane(words, codes, mode):
    if mode == values.BYTE:
        data = bytes(codes)
    elif mode == values.WORD:
        data = values._planes(array("H", codes))
    else:
        data = bytes(min(i, 255) for i in codes) + values._planes(
            array("H", (i - 255 for i in codes if i >= 255))
        )
    return values._lane(mode, book(words, len(codes)), data)


class Tokens(unittest.TestCase):
    def reject(self, buf, size):
        for decoder in READERS:
            with self.assertRaises(ACAError):
                values.inverse(buf, size, decoder)

    def verify(self, buf, raw):
        for decoder in READERS:
            self.assertEqual(values.inverse(buf, len(raw), decoder), raw)
            with self.assertRaises(ACAError):
                templates.inverse(buf, len(raw), decoder)

    def test_raw_lexemes_and_sparse_literals(self):
        rng = random.Random(25)
        fields = [
            b"1e-03",
            b"0.001",
            b"1E-3",
            b"-0",
            b"-0.00",
            b'""',
            b'"\\u0061"',
            b'"a"',
            b"true",
            b"null",
            b"false",
            b'"a,}\\r"',
            '"한글"'.encode(),
        ]
        seq = []
        for i in range(3200):
            record = b'{"v":%s, "v":%s,"text":"prefix-%03d"}' % (
                rng.choice(fields),
                rng.choice(fields),
                rng.randrange(73),
            )
            seq.append(record if i % 4 else b'{"list":[' + record + b"]}")
        raw = b" \r\n[" + b", ".join(seq) + b"]\n"
        raw = raw.replace(b"prefix-001", b"\\u0070refix-001")
        payload, stats = values.transform(raw)
        self.assertGreater(stats["value_columns"], 0)
        self.verify(payload, raw)

    def test_shared_scan_and_last_object(self):
        for sep in (b",", b"\r\n", b" ", b"_" * 128, b""):
            raw = events(900, sep) + b'\ntrailing {"broken":'
            layout = templates.collect(raw, "json")
            first, stats = templates.encode(layout)
            self.assertEqual(templates.inverse(first, len(raw)), raw)
            self.assertEqual(stats["rows"], 900)
            payload, new = values.transform(raw, layout)
            self.assertEqual(new["rows"], 899 if sep else 900)
            self.verify(payload, raw)
            self.assertEqual(stats["rows"], 900)

    def test_modes_and_copy_boundaries(self):
        for n, mode in ((1, 138), (256, 138), (257, 139), (257, 140), (773, 140), (1024, 139)):
            words = [bytes([k % 256]) * (1 + k % 37) for k in range(n)]
            codes = list(range(n)) * 3
            for extra in (b"", b"/", b"X" * 33):
                item = wrap(lane(words, codes, mode), len(codes), extra, b";")
                expected = b"".join(extra + words[i] + b";" for i in codes)
                self.verify(item, expected)
                self.reject(item, len(expected) + 1)
                self.reject(item, len(expected) - 1)
        for n in (1, 127, 128, 16383, 16384, 65535):
            self.verify(wrap(lane([b"x" * n], [0], 138)), b"x" * n)

    def test_no_benefit_and_caps(self):
        self.assertIsNone(values.transform(b"{}" * 2200))
        self.assertIsNone(values.transform(b'{"a":1,"b":2}\n' * 100))
        column = templates._Lane()
        for part in (b"x", b"y", b"z", b"z", b"y", b"x"):
            column.add(part)
        self.assertIsNone(values._index(column, 2))
        self.assertEqual(len(values._index(column, 3)[0]), 3)
        column.add(b"A" * (values.MAX_TOKEN + 1))
        self.assertIsNone(values._index(column, 4))
        with self.assertRaises(ACAError):
            values.Reader(138, book([b"x"], 1), b"\0", values.MAX_WORDS)

    def test_field_layout_for_shuffled_keys_and_arrays(self):
        rng = random.Random(619)
        rows = []
        for _ in range(2700):
            fields = [
                b'"station":"station-%03d"' % rng.randrange(80),
                b'"channel":{"id":"channel-%03d"}' % rng.randrange(91),
                b'"pair":[%d,%d.000]' % (rng.randrange(87), rng.randrange(99)),
                b'"sample":%d' % rng.randrange(21),
            ]
            rng.shuffle(fields)
            rows.append(b"{" + b",".join(fields) + b"}")
        raw = b"[\r\n" + b",\n".join(rows) + b"]"
        body, stats = values.transform(raw)
        self.assertEqual(stats["member_layout"], 1)
        self.assertGreater(stats["value_columns"], 2)
        self.assertTrue(values.probe(raw)["selected"])
        self.verify(body, raw)
        self.assertIsNone(templates.collect(raw, "json"))
        # Array-like literal bytes, arbitrary gaps and an incomplete last member.
        sketch = b'{"k":"[0,2,3]"}\x00' + raw[31:-18] + b"   [,."
        body, _ = values.transform(sketch)
        self.verify(body, sketch)

    def test_array_only_matching(self):
        rng = random.Random(811)
        raw = (
            b'{"events":['
            + b",\r\n".join(
                b"[%d, %d.125, -%d]" % (rng.randrange(67), rng.randrange(135), rng.randrange(49))
                for _ in range(2100)
            )
            + b"]}"
        )
        body, stats = values.transform(raw)
        self.assertTrue(stats["member_layout"])
        self.assertTrue(values.probe(raw)["selected"])
        self.verify(body, raw)

    def test_invalid_streams(self):
        h = values.HEAD.pack
        small = book([b"x"], 1)
        large = book([b"a"] * 257, 257)
        one = lane([b"x"], [0], 138)
        for m, b, d in (
            (138, b"", b""),
            (138, h(0, 1), b"\0"),
            (138, h(1, 0) + b"\x01x", b""),
            (138, h(1, 2000001) + b"\x01x", b""),
            (138, small, b"\x01"),
            (138, small, b"\0\0"),
            (138, small[:-1], b"\0"),
            (138, small + b"!", b"\0"),
            (138, h(1, 1) + b"\0", b"\0"),
            (138, h(1, 1) + b"\x81\x00x", b"\0"),
            (138, h(1, 1) + b"\x80\x80\x04", b"\0"),
            (138, large, bytes(257)),
            (139, small, b"\0\0"),
            (139, large, bytes(513)),
            (139, large, bytes(513) + b"\x02"),
            (140, small, b"\0"),
            (140, large, bytes(258)),
            (140, large, bytes(259)),
            (140, large, b"\xff" + bytes(256)),
            (140, large, b"\xff" + bytes(256) + b"\x02\x00"),
            (141, small, b"\0"),
        ):
            rows = 257 if b is large else 1
            self.reject(wrap(values._lane(m, b, d), rows), rows)
        good = wrap(one)
        self.reject(good + b"\0", 1)
        self.reject(b"R" + good[1:], 1)
        self.reject(wrap(one, gap=one), 1)
        self.reject(wrap(templates.LANE.pack(1, 0, 1) + b"x"), 1)
        self.reject(wrap(one, 2), 2)
        self.reject(wrap(lane([b"x"], [0, 0], 138)), 1)
        for i in range(len(good)):
            self.reject(good[:i], 1)

    def test_group_digest_and_memory_charge(self):
        raw = events(720)
        model, _ = values.transform(raw)
        digest = hashlib.sha256(raw).digest()
        for kind, codec in ((solid.VALUE_ZSTD, "zstd-22"), (solid.VALUE_LZMA, "lzma2-text")):
            frame_bytes = frame(model, codec)
            for direct in (False, True):
                self.assertEqual(
                    solid.expand(kind, frame_bytes, len(raw), digest, wide=True, direct=direct), raw
                )
                with self.assertRaises(ACAError):
                    solid.expand(kind, frame_bytes, len(raw), bytes(32), wide=True, direct=direct)
                # This modification preserves the dictionary syntax and lengths.
                changed = model.replace(b"terminal-", b"terminal_", 1)
                self.assertNotEqual(changed, model)
                self.assertNotEqual(raw, values.inverse(changed, len(raw)))
                with self.assertRaises(ACAError):
                    solid.expand(
                        kind, frame(changed, codec), len(raw), digest, wide=True, direct=direct
                    )
            with self.assertRaises(ACAError):
                solid.expand(kind, frame_bytes, len(raw), digest)
            direct, charge = solid._dispatch(len(raw), len(frame_bytes), kind, True, 0, "stream")
            self.assertFalse(direct)
            self.assertGreater(charge, 8 * BLOCK)
            self.assertGreater(kind, solid.METHOD_LIMIT[solid.MAGIC14])
            self.assertLessEqual(kind, solid.METHOD_LIMIT[solid.MAGIC15])


class Archives(Fixtures):
    def test_policy_and_old_readers(self):
        (self.src / "log.json").write_bytes(events())
        p = self.plan(features=["values"], goal="fast", sample_mib=1)
        self.assertEqual(p["features"], ["schema", "values"])
        self.assertTrue(p["optimize"])
        self.assertTrue(next(iter(p["routes"].values()))["values"])
        self.assertEqual(
            parser().parse_args(["plan", "src", "--structure-feature", "values"]).features,
            ["values"],
        )
        for changes in (dict(features=["values"]), dict(features=["schema"]), dict(optimize=False)):
            with self.assertRaises(ACAError):
                check_plan(dict(p, **changes))
        for flag in (None, 1, False, "yes"):
            changed = copy.deepcopy(p)
            next(iter(changed["routes"].values()))["values"] = flag
            with self.assertRaises(ACAError):
                check_plan(changed)
        result = pack([self.src], self.archive, p)
        self.assertIn("values_zstd", result["solid_methods"])
        self.assertGreater(result["optimization_trials"]["values"]["value_columns"], 0)
        self.assertTrue(read_archive(self.archive, decoder="stream", memory_mib=1)["verified"])
        blob = self.archive.read_bytes()
        self.assertEqual(blob[:8], solid.MAGIC15)
        invalid = solid.MAGIC14 + blob[8:-32]
        self.archive.write_bytes(invalid + hashlib.sha256(invalid).digest())
        with self.assertRaises(ACAError):
            self.restore()
        self.assertFalse(self.dest.exists())
        legacy = self.plan(features=["schema"], optimize=True, goal="fast", sample_mib=1)
        old = self.home / "legacy.aca"
        result = pack([self.src], old, legacy)
        self.assertEqual(old.read_bytes()[:8], solid.MAGIC11)
        self.assertNotIn("values_zstd", result["solid_methods"])
        self.assertTrue(read_archive(old)["verified"])

    def test_fast_automatic_json_layout(self):
        # Values and table frames compete on this data. Timing can decide
        # which one wins, but the reported trial must describe that frame.
        raw = events(1600)
        (self.src / "events.json").write_bytes(raw)
        policy = self.plan(optimize=True, by_extension=True, goal="fast", sample_mib=1)
        result = pack([self.src], self.archive, policy, workers=2, pack_memory_mib=4)
        (kind,) = result["solid_methods"]
        self.assertIn(kind, ("values_zstd", "table_zstd"))
        trial = result["optimization_trials"][kind.removesuffix("_zstd")]
        self.assertEqual(trial["selected_groups"], 1)
        self.assertTrue(self.restore(memory_mib=1)["verified"])
        self.assertEqual((self.dest / self.src.name / "events.json").read_bytes(), raw)

    def test_fit_partial_and_memory(self):
        raw = events(1600)
        (self.src / "events.json").write_bytes(raw)
        (self.src / "filler.txt").write_text("test" * 75, encoding="ascii")
        files = []
        for goal in ("fast", "smallest"):
            dst = self.home / goal
            # Pin the feature under test even if the competing table inverse is faster.
            p = self.plan(
                features=["values"], optimize=True, by_extension=True, goal=goal, sample_mib=1
            )
            result = pack([self.src], dst, p, workers=2, pack_memory_mib=4)
            self.assertEqual(dst.read_bytes()[:8], solid.MAGIC15)
            self.assertIn("values", result["optimization_trials"])
            files.append(dst)
        cap = min(f.stat().st_size for f in files)
        fitted = fit.fit([(*files, self.archive)], cap, group_workers=2)
        self.assertLessEqual(fitted["archive_bytes"], cap)
        member = self.src.name + "/events.json"
        restored = self.restore(member=member, group_workers=2, memory_mib=1)
        self.assertTrue(restored["verified"])
        self.assertEqual((self.dest / member).read_bytes(), raw)
        self.assertFalse((self.dest / self.src.name / "filler.txt").exists())
