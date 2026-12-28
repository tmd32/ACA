"""Exercise the SQLite benchmark offline with synthetic inputs."""

import hashlib
from compression import zstd
from unittest.mock import patch

from aca import rules
from aca.core import ACAError
from examples import compare_indexes as runner
from examples import index_memory
from tests.test_engine import Fixtures
from tests.test_indexes import indexed


def info(raw):
    return [len(raw), hashlib.sha256(raw).hexdigest()]


class IndexProtocol(Fixtures):
    def test_case_preparation_and_memory_checks(self):
        body = indexed(count=570)
        name = "fixture.db"
        path = self.src / name
        path.write_bytes(body)
        spec = {"fixture": (name, info(body)[1])}
        manifest = runner.tools.prepare(self.src, self.home, "fixture", files=spec)
        self.assertEqual(manifest, {name: info(body)})
        path.write_bytes(body[:-1])
        with self.assertRaisesRegex(ValueError, "digest"):
            runner.tools.prepare(self.src, self.home, "fixture", files=spec)
        for method in ("aca16", "zstd6"):
            pack = runner.pack(self.home, "fixture", method, manifest, None)
            stored = runner.path(self.home, "fixture", method)
            self.assertEqual(pack["archive_sha256"], runner.tools.bench.sha(stored))
            job = index_memory.prepare(self.home, "fixture", method, manifest, None)
            record = job(7)
            self.assertTrue(record["verified"])
            self.assertEqual(
                (record["bytes_in"], record["workers"], record["iteration"]), (len(body), 1, 7)
            )
            broken = {name: [len(body), "0" * 64]}
            with self.assertRaisesRegex(ValueError, "Decoded bytes"):
                index_memory.prepare(self.home, "fixture", method, broken, None)(1)
        self.assertTrue(
            runner.trial(self.home, "fixture", "aca16", 1, manifest, None, None)["verified"]
        )
        portable = runner.control(self.home, "fixture", manifest, portable=True)
        self.assertEqual(portable["reader"], "portable16")
        self.assertFalse(any(k.startswith("native_") for k in portable["decoder_counts"]))

    def test_two_files_and_boundaries(self):
        a, b = b"first", b"something else"
        manifest = {"a": info(a), "b": info(b)}
        for raw in (a + b, b + a):
            index_memory._check_parts([raw[:3], raw[3:8], raw[8:]], manifest)
        for raw in (a + b + b"!", a + b[:-1], a + a, b + b):
            with self.assertRaisesRegex(ValueError, "Decoded bytes"):
                index_memory._check_parts([raw], manifest)
        with self.assertRaises(ACAError):
            index_memory._check_parts([], {})

    def test_memory_zstd_without_kernels(self):
        data = b"plain zstd" * 9000
        source = self.home / "payload.zst"
        frame = zstd.compress(data)
        digest = hashlib.sha256(data).digest()
        with patch.object(rules, "kernels", None):

            def decode(n):
                return index_memory.table_memory._external(source, "zstd6", n, digest)()

            source.write_bytes(frame)
            self.assertEqual(decode(len(data)), [data])
            with self.assertRaises(ACAError):
                decode(len(data) - 1)
            for invalid in (frame[:-1], frame + frame):
                source.write_bytes(invalid)
                with self.assertRaises(ACAError):
                    decode(len(data))

    def test_balanced_and_controls(self):
        for key in runner.PRIMARY:
            if key in runner.EXTERNAL:
                with self.assertRaises(ValueError):
                    runner.options(key)
                continue
            opts = runner.options(key)
            self.assertEqual(opts["propose"].args, ("sqlite",))
            self.assertTrue(opts["optimize"])
            self.assertEqual(
                opts.get("goal", "balanced"),
                {"fast16": "fast", "deep16": "smallest"}.get(key, "balanced"),
            )
            self.assertEqual("features" in opts, key == "legacy16")
            if key == "legacy16":
                self.assertNotIn("indexes", opts["features"])
