"""AC12 scalar leaves. Every JSON token is restored from the stored byte streams."""

import random
import unittest

from aca import distant, routing, rules, solid, tabular
from aca.archive import pack
from aca.core import ACAError, Monitor
from tests.test_engine import Fixtures


def leaves(n=1900, seed=113):
    rng = random.Random(seed)
    for i in range(n):
        x = rng.randint(-240000, 240000)
        name = (b'"A\\"{}"', b'"s\\\\b"', b'"\\u1234"', '"가"'.encode())[i % 4]
        yield (
            b'{"id": "%08d", "scale":%d,  "corr":%d, "val":' % (i, x * 2, 16 - 5 * x) + name + b"}"
        )


class JsonColumns(unittest.TestCase):
    def check(self, data):
        trials = list(tabular.propose(data))
        self.assertTrue(trials)
        for body, stats in trials:
            self.assertEqual(body[0], 0)
            self.assertEqual(stats["rows"], stats["object_rows"])
            self.assertGreater(stats["related_columns"], 0)
            self.assertEqual(tabular.inverse(body, len(data)), data)
            self.assertEqual(tabular.inverse(body, len(data), rules.kernels), data)
        return trials

    def test_arrays_and_leaf_objects(self):
        records = list(leaves(720))
        self.check(b"[" + b",".join(records) + b"]")
        self.check(b"\n".join(records))
        self.check(b"\r\n".join(records) + b" \n\t\r\n")
        wrapped = b'{"points": [ ' + b",  ".join(records) + b"]}"
        self.check(wrapped)
        # Odd spacing, clipped ends, malformed objects and different field counts.
        records[55] = b'{"short":0,"value":false}'
        records[365] = b'{"z":0,??}'
        records[250] = b'{"a":"-0","b":7,"b":1,"c":true}'
        records[178] = records[178].replace(b'"id": ', b'"idx"   : ')
        partial = b"abc..." + b",\n".join(records) + b',{"id":'
        data = b"\xef\xbb\xbf" + partial + b"\xff" * 8
        trials = self.check(data)
        self.assertLess(trials[0][1]["covered_bytes"], len(data))

    def test_every_cut_in_first_object(self):
        data = b",".join(b'{"seq":%d,"name":"foo32","id":%d}' % (i, i) for i in range(160))
        for start in range(data.index(b"}") + 1):
            source = data[start:]
            layout = tabular.detect(source)
            self.assertEqual(layout, (tabular.JOIN, 7, False))
            body, stats = next(tabular.propose(source))
            self.assertGreaterEqual(stats["object_rows"], 159)
            self.assertEqual(tabular.inverse(body, len(source), rules.kernels), source)

    def test_reject_bad_join_headers_and_extents(self):
        raw = b"\n".join(leaves(300))
        body, _ = next(tabular.propose(raw))
        for kernels in (None, rules.kernels):
            for bad in (b"\0\1", b"\0\0\3", b"\0\0\4", b"\0\0\6", b"\0\0A", b"="):
                with self.assertRaises(ACAError):
                    tabular.inverse(bad + body[len(bad) :], len(raw), kernels)
            for bad in (body[:-1], body + b"\0", body[:13], body[1:]):
                with self.assertRaises(ACAError):
                    tabular.inverse(bad, len(raw), kernels)
            for delta in (-1, 1):
                with self.assertRaises(ACAError):
                    tabular.inverse(body, len(raw) + delta, kernels)

    def test_too_wide_and_unrelated(self):
        array = b"{" + b",".join(b'"k%d":9' % i for i in range(32)) + b"}"
        self.assertIsNone(tabular.detect(b"[" + b",".join([array] * 128) + b"]"))
        self.assertIsNone(tabular.detect(b"[" + b",".join(leaves(22)) + b"]"))
        self.assertFalse(list(tabular.propose(b"x" * 20000 + b"".join(leaves(60)))))

    def test_route_and_old_schema_selection(self):
        data = b"\n".join(leaves())

        def choose(features):
            return routing.select(
                [(0, data)],
                None,
                "balanced",
                False,
                None,
                Monitor(),
                compact=True,
                optimize=True,
                total=len(data),
                features=features,
            )

        route, probe = choose(list(distant.FEATURES))
        self.assertEqual(route["kind"], "table")
        self.assertTrue(probe["table"]["selected"])
        self.assertEqual(choose(["schema"])[0]["template"], "schema")
        self.assertEqual(choose(["tables"])[0]["kind"], "table")


class JsonCase(Fixtures):
    def test_json_archive_mixed_syntax(self):
        data = b'{"points":[' + b",\n".join(leaves()) + b"]}"
        (self.src / "frames.json").write_bytes(data)
        plan = self.plan(optimize=True, goal="fast", sample_mib=1)
        result = pack([self.src], self.archive, plan)
        self.assertEqual(result["solid_methods"], {"table_zstd": 1})
        self.assertEqual(self.archive.read_bytes()[:8], solid.MAGIC12)
        self.assertTrue(self.restore()["verified"])
        self.assertMatches(self.src)
