"""AC13 projected index references, mixed pages and strict format boundaries."""

import copy
import hashlib
import random
import sqlite3
import unittest
from contextlib import closing

from aca import fit, indexes, rules, solid
from aca import relational as rows
from aca.archive import pack, read_archive
from aca.cli import parser
from aca.core import BLOCK, ACAError
from aca.planner import check_plan
from aca.routing import frame

from .test_engine import Fixtures
from .test_optimized import table

K = rules.kernels


def indexed(page=1024, count=2500, *, mode="plain"):
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute(f"PRAGMA page_size={page}")
        db.execute("CREATE TABLE events(a,b,note,weight)")
        db.execute("CREATE INDEX lookup ON events(a,b)")
        rng = random.Random(160)
        for i in range(count):
            a = i // 47
            b = rng.randrange(215)
            if mode == "wide":
                b += 512
            if mode == "mixed" and 5 <= a <= 11:
                b += 255
            if mode == "ties":
                a = b = 1
            name = b"abc" * (16 if mode != "long" else 18)
            db.execute("INSERT INTO events VALUES(?,?,?,?)", (a, b, name, i % 16))
        if mode == "mixed":
            db.execute("CREATE INDEX extra ON events(weight,note)")
        db.commit()
        return db.serialize()


def stream_at(body, length, name):
    offset = 5 + (length >> body[0])
    for label in ("literal", "headers", "padding", "perm", "ids", "refs"):
        size = rows.U32.unpack_from(body, offset)[0]
        offset += 4
        if label == name:
            return offset, size
        offset += size
    raise AssertionError(name)


class RankedRows(unittest.TestCase):
    def projected(self, raw, page):
        original, new = rows.variants(raw, page)
        self.assertEqual(original, rows.transform(raw, page))
        body, stats = new
        self.assertGreater(stats["ranked_pages"], 0)
        self.assertGreater(stats["ranked_rows"], 0)
        self.assertLessEqual(stats["ranked_rows"], stats["links"])
        self.assertEqual(rows.inverse(original[0], len(raw)), raw)
        for kernel in (None, K, object()):
            self.assertEqual(indexes.inverse(body, len(raw), kernel), raw)
        return body, stats

    def test_projection_and_stable_ties(self):
        keys = []
        for i, record in enumerate(
            (
                b"\x03\x08\x09",
                b"\x03\x09\x08",
                b"\x03\x01\x01\x01\x00",
                b"\x03\x02\x02\xff\xff\x00\xff",
                b"\x03\x01\x02\x00\x01\x00",
                b"\x03\x0c\x08",
                b"\x02\x08",
                b"\x03\x01\x01\x00\x01",
            )
        ):
            indexes.append_key(keys, record, 1, i, i)
        order, ranks = indexes.order(keys, 8)
        self.assertEqual(list(order), [0, 7, 1, 2, 3])
        self.assertEqual(
            list(ranks), [0, 2, 3, 4, indexes.ABSENT, indexes.ABSENT, indexes.ABSENT, 1]
        )
        self.assertFalse(keys)
        self.assertGreaterEqual(indexes.MASK, rows.MAX_BASES)
        self.assertEqual(rows.MAX_GROUP, indexes.MAX_GROUP)

    def test_varied_pages_and_partial_tail(self):
        for page in (512, 1024, 4096, 8192, 16384):
            with self.subTest(page=page):
                self.projected(table(page) + b"\x00partial tail", page)

    def test_duplicate_keys_and_mixed_pages(self):
        self.projected(indexed(mode="ties"), 1024)
        _, stats = self.projected(indexed(mode="mixed"), 1024)
        self.assertLess(stats["ranked_rows"], stats["links"])
        self.assertLess(stats["ranked_rows"] * 2, stats["rows"])

    def test_fall_back_to_rows(self):
        raw = indexed(mode="wide")
        self.assertEqual(list(rows.variants(raw, 1024)), [rows.transform(raw, 1024)])
        self.assertFalse(list(rows.variants(b"", 4096)))
        self.assertFalse(list(rows.variants(bytes(512), 512)))

    def test_frame_digest_and_workspace(self):
        raw = indexed()
        body, _ = self.projected(raw, 1024)
        digest = hashlib.sha256(raw).digest()
        for kind, codec in ((solid.INDEX_ZSTD, "zstd-22"), (solid.INDEX_LZMA, "lzma2-text")):
            packed = frame(body, codec)
            for direct in (True, False):
                self.assertEqual(
                    solid.expand(kind, packed, len(raw), digest, wide=True, direct=direct), raw
                )
            for expected in (bytes(32), digest[:-1]):
                with self.assertRaises(ACAError):
                    solid.expand(kind, packed, len(raw), expected, wide=True)
            with self.assertRaises(ACAError):
                solid.expand(kind, packed, len(raw), digest)
            direct, memory = solid._dispatch(len(raw), len(packed), kind, True, 0, "stream")
            self.assertFalse(direct)
            self.assertGreater(memory, 88 * BLOCK)
            self.assertGreater(kind, solid.METHOD_LIMIT[solid.MAGIC12])
            self.assertLessEqual(kind, solid.METHOD_LIMIT[solid.MAGIC13])

    def test_reject_bad_intervals_and_stalled_permutations(self):
        raw = indexed(page=512, count=500)
        _, (body, stats) = rows.variants(raw, 512)
        self.assertEqual(stats["ranked_rows"], stats["links"])
        refs, nr = stream_at(body, len(raw), "refs")
        perm, np = stream_at(body, len(raw), "perm")
        self.assertGreater(nr, 5)
        self.assertGreater(np, 4)
        self.assertNotEqual(body[refs], 0)
        changes = [
            body[:-1],
            body + b"\0",
            b"\x08" + body[1:],
            body[:1] + rows.U32.pack(rows.MAX_BASES + 1) + body[5:],
            body[:refs] + b"\xff\xff\xff\xff\x0f" + body[refs + 5 :],
            body[:refs] + b"\x80\0" + body[refs + 2 :],
            body[:refs] + bytes(nr) + body[refs + nr :],
            body[:perm] + b"\0" + body[perm + 1 :],
            body[:perm] + b"\xff\xff\xff\xff\x10" + body[perm + 5 :],
        ]
        for item in changes:
            for kernel in (K, None):
                with self.assertRaises(ACAError):
                    indexes.inverse(item, len(raw), kernel)
        for size in (-1, 0, 1, len(raw) - 1, len(raw) + 1, rows.MAX_GROUP + 1):
            for kernel in (K, None):
                with self.assertRaises(ACAError):
                    indexes.inverse(body, size, kernel)

    @unittest.skipUnless(hasattr(K, "unranked"), "Build AC13 kernels")
    def test_native_error_parity(self):
        rng = random.Random(17)
        for mode in ("ties", "plain", "mixed"):
            raw = indexed(page=512, count=210, mode=mode)
            body = list(rows.variants(raw, 512))[-1][0]
            for _ in range(40):
                changed = bytearray(body)
                changed[rng.randrange(len(changed))] ^= 1 << rng.randrange(8)

                nbytes = len(raw)

                def trial(kernel, changed=bytes(changed), n=nbytes):
                    try:
                        return indexes.inverse(changed, n, kernel)
                    except ACAError:
                        return None

                self.assertEqual(trial(None), trial(K))
        for value in (b"", b"\0" * 5, b"\x10" + b"\xff" * 4):
            with self.assertRaises(ValueError):
                K.unranked(value, 512)


class IndexArchives(Fixtures):
    def test_routes_and_older_reader_policy(self):
        raw = indexed()
        (self.src / "sample.db").write_bytes(raw)
        p = self.plan(features=["indexes"], goal="fast", sample_mib=1)
        self.assertTrue(p["optimize"])
        self.assertEqual(p["features"], ["records", "indexes"])
        self.assertEqual(
            parser().parse_args(["plan", "src", "--structure-feature", "indexes"]).features,
            ["indexes"],
        )
        for change in (
            dict(features=["indexes"]),
            dict(features=["records"]),
            dict(optimize=False),
        ):
            with self.assertRaises(ACAError):
                check_plan(dict(p, **change))
        for value in (0, 1, False, None, "yes"):
            q = copy.deepcopy(p)
            route = next(iter(q["routes"].values()))
            self.assertTrue(route["indexes"])
            route["indexes"] = value
            with self.assertRaises(ACAError):
                check_plan(q)
        summary = pack([self.src], self.archive, p)
        self.assertIn("indexes_zstd", summary["solid_methods"])
        original = self.archive.read_bytes()
        self.assertEqual(original[:8], solid.MAGIC13)
        self.assertTrue(read_archive(self.archive, decoder="stream", memory_mib=1)["verified"])
        modified = solid.MAGIC12 + original[8:-32]
        self.archive.write_bytes(modified + hashlib.sha256(modified).digest())
        with self.assertRaises(ACAError):
            self.restore()
        self.assertFalse(self.dest.exists())
        self.archive.write_bytes(original[:-50] + bytes(50))
        with self.assertRaises(ACAError):
            self.restore()
        self.assertFalse(self.dest.exists())
        for legacy, magic in ((True, solid.MAGIC11), (False, solid.MAGIC10)):
            policy = self.plan(features=["records"], optimize=legacy, goal="fast", sample_mib=1)
            self.assertNotIn("indexes", next(iter(policy["routes"].values())))
            path = self.home / ("old" if legacy else "older")
            result = pack([self.src], path, policy)
            self.assertEqual(path.read_bytes()[:8], magic)
            if legacy:
                self.assertIn("rows", result["optimization_trials"])
            self.assertTrue(read_archive(path)["verified"])

    def test_mixed_columns_fit_and_partial_restore(self):
        from .test_tables import measurements

        raw = indexed()
        (self.src / "test.csv").write_bytes(measurements())
        (self.src / "sample.sqlite").write_bytes(raw)
        dm = [self.home / "base", self.home / "denser"]
        for deep, path in enumerate(dm):
            plan = self.plan(
                optimize=True,
                features=["tables", "indexes"],
                by_extension=True,
                deep=bool(deep),
                sample_mib=1,
                goal="smallest" if deep else "fast",
            )
            packed = pack([self.src], path, plan, pack_memory_mib=4)
            self.assertEqual(path.read_bytes()[:8], solid.MAGIC13)
            self.assertTrue(any(k.startswith("indexes_") for k in packed["solid_methods"]))
            self.assertTrue(any(k.startswith("table_") for k in packed["solid_methods"]))
        limit = min(p.stat().st_size for p in dm)
        result = fit.fit([(*dm, self.archive)], limit, group_workers=2)
        self.assertLessEqual(result["archive_bytes"], limit)
        member = self.src.name + "/sample.sqlite"
        restored = self.restore(member=member, group_workers=2)
        self.assertTrue(restored["verified"])
        self.assertEqual((self.dest / member).read_bytes(), raw)
        self.assertFalse((self.dest / self.src.name / "test.csv").exists())


def reordered(count=750, width=2048, *, reverse=False):
    rng = random.Random(731)
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute(f"PRAGMA page_size={width}")
        db.execute("CREATE TABLE samples(id INTEGER PRIMARY KEY, a, b, c, d, e, f, g, h)")
        for i in range(count):
            db.execute(
                "INSERT INTO samples VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    i + 1,
                    rng.randbytes(45),
                    i % 2,
                    rng.randbytes(50),
                    -1030 - i * 3,
                    rng.random(),
                    None if i % 5 == 0 else "한글",
                    rng.randbytes(39),
                    117 - i % 256,
                ),
            )
        order = "a,h,c,b,f,d,g,e" if reverse else "c,e,b,h,g,d,a,f"
        db.execute("CREATE INDEX sample_lookup ON samples(" + order + ")")
        db.commit()
        return db.serialize()


class FieldMaps(unittest.TestCase):
    def test_nonprefix_and_repeated_layouts(self):
        for reverse in (False, True):
            raw = reordered(reverse=reverse)
            base, (projected, stats) = rows.variants(raw, 2048)
            self.assertGreater(stats["mapped_pages"], 10)
            self.assertGreater(stats["mapped_rows"], 500)
            self.assertEqual(stats["ranked_pages"], 0)
            self.assertGreater(stats["links"], base[1].get("links", 0))
            self.assertLess(len(projected), len(base[0]))
            self.assertEqual(indexes.inverse(projected, len(raw)), raw)
            self.assertEqual(indexes.inverse(projected, len(raw), K), raw)
            self.assertEqual(rows.inverse(base[0], len(raw), K), raw)

    def test_check_field_numbers_and_header(self):
        raw = reordered(count=185)
        body, stats = list(rows.variants(raw, 2048))[-1]
        self.assertGreater(stats["mapped_pages"], 0)
        pos, size = stream_at(body, len(raw), "refs")
        self.assertGreater(size, 16)
        self.assertEqual(body[pos : pos + 2], b"\x00\x01")
        self.assertEqual(body[pos + 2 : pos + 10], bytes((3, 5, 2, 8, 7, 4, 1, 6)))
        for at, bad in (
            (pos, 2),
            (pos, 1),
            (pos + 1, 2),
            (pos + 2, 31),
            (pos + 9, 9),
            (pos + 4, 255),
        ):
            changed = body[:at] + bytes([bad]) + body[at + 1 :]
            for reader in (K, None):
                with self.assertRaises(ACAError):
                    indexes.inverse(changed, len(raw), reader)
        for reader in (None, K):
            with self.assertRaises(ACAError):
                indexes.inverse(body[: pos + 5], len(raw), reader)

    def test_small_projection_skips_unconfirmed_guesses(self):
        raw = indexed(mode="mixed")
        classic, (body, stats) = rows.variants(raw, 1024)
        self.assertGreater(stats["mapped_rows"], 100)
        self.assertGreater(stats["ranked_rows"], 100)
        self.assertLess(stats["mapped_rows"] + stats["ranked_rows"], stats["rows"])
        self.assertGreater(stats["links"], classic[1]["links"])
        self.assertEqual(indexes.inverse(body, len(raw), K), raw)
        self.assertEqual(indexes.inverse(body, len(raw)), raw)


def related(count=4500):
    """No indexes. Each code can predict either a compact or a long value."""
    rng = random.Random(2026)
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("PRAGMA page_size=2048")
        db.execute("CREATE TABLE history(id INTEGER PRIMARY KEY,code,price,band,optional)")
        for i in range(count):
            k = rng.randrange(64)
            if i % 10 == 3:
                k = 7
            use_price = (i // 201 + k) % 3 == 1
            price = k + 0.125 if use_price else k % 29
            extra = b"unit" + bytes((k,)) if i % 31 == 0 else k % 2
            db.execute(
                "INSERT INTO history(code,price,band,optional) VALUES(?,?,?,?)",
                (k, price, k % 29 % 7, extra),
            )
        db.commit()
        return db.serialize()


class CompactFields(unittest.TestCase):
    def test_context_only_without_index(self):
        raw = related()
        (normal, _), (body, summary) = rows.variants(raw, 2048)
        refs, size = stream_at(body, len(raw), "refs")
        self.assertEqual(size, 1)
        self.assertEqual(body[refs], 2)
        self.assertEqual(summary["ranked_pages"], 0)
        self.assertEqual(summary["mapped_pages"], 0)
        self.assertGreater(summary["context_predictions"], 800)
        self.assertEqual(rows.inverse(normal, len(raw), K), raw)
        self.assertEqual(indexes.inverse(body, len(raw)), raw)
        self.assertEqual(indexes.inverse(body, len(raw), K), raw)
        # A tag 9 in a first column has no left-hand key to refer to.
        first = refs + 1 + 4
        self.assertGreater(rows.U32.unpack_from(body, refs + 1)[0], 0)
        for at, value in ((refs, 0), (refs, 4), (first, 9), (refs, 3)):
            changed = body[:at] + bytes([value]) + body[at + 1 :]
            for kernel in (K, None):
                with self.assertRaises(ACAError):
                    indexes.inverse(changed, len(raw), kernel)

    def test_changed_context_is_literal_and_chain_remains_exact(self):
        for count in (430, 1531, 2049):
            raw = related(count)
            classic, extended = rows.variants(raw, 2048)
            self.assertGreater(extended[1]["context_predictions"], 0)
            self.assertEqual(rows.inverse(classic[0], len(raw)), raw)
            self.assertEqual(indexes.inverse(extended[0], len(raw), K), raw)
            self.assertEqual(indexes.inverse(extended[0], len(raw)), raw)
