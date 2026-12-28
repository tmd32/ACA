"""Fixed scientific fields, independent benchmarks and preparation integrity."""

import hashlib
import math
from pathlib import Path
from unittest.mock import patch

from aca import distant
from examples import compare_fields as bench
from examples import field_digests
from examples import field_inputs as inputs
from examples import field_synthetic as synthetic
from tests.test_engine import Fixtures


class CompareFields(Fixtures):
    def test_profiles_and_suites(self):
        self.assertEqual(
            bench.FEATURES,
            tuple(
                x for x in distant.ALL_FEATURES if x not in ("deflate", "shifts", "mesh", "midi")
            ),
        )
        self.assertEqual(sum(map(len, bench.CASES.values())), 36)
        for suite in bench.SUITES:
            protocol = bench.study(suite)
            self.assertEqual(protocol.cases, tuple(bench.CASES[suite]))
            self.assertEqual(len(protocol.methods), 11 if suite in ("macro", "history") else 14)
            self.assertEqual(protocol.holdout, protocol.cases if suite in inputs.FIELDS else ())
            for key, old in zip(bench.CURRENT, bench.PRIOR, strict=True):
                a, b = protocol.options(key), protocol.options(old)
                if key == "pair25":
                    self.assertEqual(a.pop("features"), list(bench.FEATURES))
                    self.assertEqual(b.pop("features"), list(bench.previous.FEATURES))
                self.assertEqual(a, b)
        for call in (
            lambda: bench.study("else"),
            lambda: bench.options("deep23"),
            lambda: bench.corpus_options("sqlite", "fast99"),
        ):
            with self.assertRaises(ValueError):
                call()

    def test_published_sizes_and_revisions(self):
        total = 0
        paths = set()
        for suite, width in (("fp32", 4), ("fp64", 8)):
            dataset, revision, table = inputs.SOURCES[suite]
            self.assertRegex(revision, "^[a-f0-9]{40}$")
            self.assertRegex(table, "^[a-f0-9]{64}$")
            for key, (path, shape, length, digest) in inputs.FIELDS[suite].items():
                self.assertRegex(digest, "^[a-f0-9]{64}$")
                self.assertNotIn(Path(path).name, paths)
                paths.add(Path(path).name)
                self.assertEqual(length, width * math.prod(shape))
                single = bench.driver.direct.single({Path(path).name: [length, digest]})
                self.assertEqual(single, (Path(path).name, length, bytes.fromhex(digest)))
                total += length
                urls = inputs.location(suite, key)
                url = (
                    f"https://huggingface.co/datasets/sdrbench/{dataset}/resolve/{revision}/{path}"
                )
                self.assertEqual(urls, (url, url + "?download=true"))
                self.assertEqual(inputs.files(suite)[key], (Path(path).name, digest))
        self.assertEqual((len(paths), total), (9, 299456352))
        for key in ("", "../test", "xy"):
            with self.assertRaises(ValueError):
                inputs.location("fp32", key)

    def test_file_validation_and_atomic_preparation(self):
        sample = b"abcdefgh"
        digest = hashlib.sha256(sample).hexdigest()
        source = self.src / "one.f32"
        fields = dict(one=("x/one.f32", [2], 8, digest))
        with patch.dict(inputs.FIELDS, {"fp32": fields}):
            for body in (b"", sample + b"?", b"abcdefgh"[::-1]):
                source.write_bytes(body)
                with self.assertRaises(ValueError):
                    inputs.prepare(self.dest, downloads=self.src, select="fp32")
                self.assertFalse(self.dest.exists())
            source.write_bytes(sample)
            with patch.object(inputs.online, "_download") as fetch:
                inputs.prepare(self.dest, downloads=self.src, select="fp32")
                fetch.assert_not_called()
            self.assertEqual((self.dest / source.name).read_bytes(), sample)
            with self.assertRaises(FileExistsError):
                inputs.prepare(self.dest, downloads=self.src, select="fp32")
            with patch.object(inputs.online, "_download", return_value=sample) as fetch:
                inputs.prepare(self.home / "fresh", fetch=True, select="fp32")
                fetch.assert_called_once_with(
                    inputs.location("fp32", "one"), source.name, 8, digest
                )
        with self.assertRaises(ValueError):
            inputs.prepare(self.home / "other", downloads=self.src, fetch=True)
        with self.assertRaises(ValueError):
            inputs.prepare(self.home / "invalid", select="wrong", fetch=True)

    def test_generated_controls(self):
        self.assertEqual(tuple(field_digests.GENERATED), synthetic.NAMES)
        for k in synthetic.NAMES:
            sample = synthetic.generate(k, size=2048)
            self.assertEqual(len(sample), 2048 + 7 * (k == "sequence64"))
            self.assertEqual(sample, synthetic.generate(k, size=2048))
        with self.assertRaises(ValueError):
            synthetic.generate("bad")
        with self.assertRaises(ValueError):
            synthetic.generate("zeros", size=1033)
        synthetic.prepare(self.dest)
        for k, (name, digest) in synthetic.files().items():
            raw = (self.dest / name).read_bytes()
            self.assertEqual(len(raw), field_digests.GENERATED[k][0])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)
        with self.assertRaises(FileExistsError):
            synthetic.prepare(self.dest)
