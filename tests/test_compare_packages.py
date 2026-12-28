"""Independent controls for package histories and the short-file benchmark."""

import hashlib
import random
import unittest
from compression import zstd
from pathlib import Path
from unittest.mock import patch

from aca import distant, precision, rules, solid
from examples import archive_synthetic as controls
from examples import compare_packages as bench
from examples import field_synthetic
from examples import package_inputs as inputs
from tests.test_engine import Fixtures


class ComparePackages(Fixtures):
    def test_frozen_methods(self):
        self.assertEqual(
            bench.FEATURES,
            tuple(x for x in distant.ALL_FEATURES if x not in ("shifts", "mesh", "midi")),
        )
        self.assertEqual(len(set(k for v in bench.CASES.values() for k in v)), 106)
        comparisons = 0
        for suite in bench.SUITES:
            protocol = bench.study(suite)
            self.assertEqual(protocol.cases, tuple(bench.CASES[suite]))
            self.assertEqual(len(protocol.methods), 14 if suite in bench.DIRECT else 11)
            comparisons += len(protocol.cases) * len(protocol.methods)
            self.assertEqual(protocol.holdout, protocol.cases if suite in bench.FRESH else ())
            for key, old in zip(bench.CURRENT, bench.PRIOR, strict=True):
                a, b = protocol.options(key), protocol.options(old)
                if key == "pair26":
                    self.assertEqual(a.pop("features"), list(bench.FEATURES))
                    self.assertEqual(b.pop("features"), list(bench.previous.FEATURES))
                self.assertEqual(a, b)
        self.assertEqual(comparisons, 1376)
        for call in (
            lambda: bench.study("other"),
            lambda: bench.options("deep24"),
            lambda: bench.corpus_options("sqlite", "aca27"),
            lambda: inputs.distributions("wheel"),
            lambda: controls.prepare(self.dest, "bad"),
        ):
            with self.assertRaises(ValueError):
                call()

    def test_distributions(self):
        items = inputs.singles()
        self.assertEqual(len(items), 40)
        self.assertEqual(len(set(r["name"] for r in items.values())), 40)
        self.assertEqual(sum(r["size"] for r in items.values()), 36930598)
        self.assertEqual(sum(r["size"] for r in inputs.distributions("wheels").values()), 14147623)
        all_cases = []
        for suite in inputs.GROUPS:
            groups = inputs.groups(suite)
            self.assertEqual(len(groups), 5)
            for family, keys in groups.items():
                self.assertEqual(len(keys), 4)
                self.assertEqual(tuple(items[k]["cutoff"] for k in keys), inputs.CUTOFFS)
                self.assertEqual(len({items[k]["version"] for k in keys}), 4)
                for key in keys:
                    row = items[key]
                    self.assertEqual(row["suite"], suite)
                    self.assertEqual(row["family"], family)
                    self.assertLess(row["uploaded"], row["cutoff"] + "T00:00:00.000000Z")
                    self.assertRegex(row["sha256"], "^[a-f0-9]{64}$")
                    self.assertRegex(row["version"], r"^\d+\.\d+(?:\.\d+)?$")
                    name = row["name"]
                    self.assertEqual(name, Path(name).name)
                    self.assertTrue(row["url"].startswith(inputs.BASE))
                    self.assertTrue(row["url"].endswith("/" + name))
                    self.assertEqual(
                        inputs.manifests(suite)[family][name], [row["size"], row["sha256"]]
                    )
                    self.assertEqual(
                        inputs.manifests("individual")[key], {name: [row["size"], row["sha256"]]}
                    )
                    all_cases.append(key)
        self.assertCountEqual(all_cases, items)
        self.assertEqual(
            bench.study("individual").files, {k: (r["name"], r["sha256"]) for k, r in items.items()}
        )

    def test_package_preparation(self):
        raw = b"opaque sample"
        name = "sample-py3-none-any.whl"
        digest = hashlib.sha256(raw).hexdigest()
        row = dict(name=name, size=len(raw), sha256=digest, url=inputs.BASE + name)
        with (
            patch.object(inputs, "distributions", return_value={"single": row}),
            patch.object(inputs.online, "_download", return_value=raw) as online,
        ):
            for damaged in (raw[::-1], raw + b"x", raw[:-1]):
                (self.src / name).write_bytes(damaged)
                with self.assertRaises(ValueError):
                    inputs.prepare(self.dest, downloads=self.src, select="wheels")
                self.assertFalse(self.dest.exists())
            (self.src / name).write_bytes(raw)
            inputs.prepare(self.dest, downloads=self.src, select="wheels")
            self.assertEqual((self.dest / name).read_bytes(), raw)
            with self.assertRaises(FileExistsError):
                inputs.prepare(self.dest, fetch=True, select="wheels")
            online.assert_not_called()
            path = self.home / "fresh"
            inputs.prepare(path, fetch=True, select="wheels")
            online.assert_called_once_with((inputs.BASE + name,), name, len(raw), digest)
            self.assertEqual((path / name).read_bytes(), raw)
            for kw in (
                {},
                {"fetch": True, "downloads": self.src},
                {"fetch": True, "select": "wheel"},
            ):
                with self.assertRaises(ValueError):
                    inputs.prepare(self.home / "bad", **kw)

    def test_benchmark_consistency(self):
        raw = b"keep bytes"
        case = bench.CASES["wheels"][0]
        manifest = {"r1.whl": [len(raw), hashlib.sha256(raw).hexdigest()]}
        path = self.src / "r1.whl"
        out = self.home / "target"
        out.mkdir()
        with patch.object(inputs, "manifests", return_value={case: manifest}):
            path.write_bytes(raw[::-1])
            with self.assertRaises(ValueError):
                bench.prepare(self.src, out, case, "wheels")
            self.assertFalse((out / case).exists())
            path.write_bytes(raw)
            self.assertEqual(bench.prepare(self.src, out, case, "wheels"), manifest)
            self.assertEqual((out / case / path.name).read_bytes(), raw)
            self.assertTrue(bench.base.tools.bench.tarpath(out, case).is_file())

    def test_synthetic_sources(self):
        from examples.archive_digests import FILES

        self.assertEqual(tuple(FILES), (*controls.STREAMS, *controls.FOLDERS))
        controls.prepare(self.dest, "streams")
        for case in controls.STREAMS:
            self.assertEqual(len(FILES[case]), 4)
            bench.base.tools.bench.validate(self.dest / case, FILES[case])
        data = controls.folders()
        raw = random.Random(controls.SEED + 999).randbytes(controls.FOLDER_BYTES)
        for (case, items), n in zip(data.items(), controls.COUNTS, strict=True):
            self.assertEqual(len(items), n)
            self.assertEqual(b"".join(items.values()), raw)
            self.assertEqual(controls.history_inputs.describe(items), FILES[case])
        for size in (0, 65536):
            with self.assertRaises(ValueError):
                controls.stored(bytes(size))

    def test_multi_level_encoding_is_independent_per_lane(self):
        for data in (b"test" * 20000, random.Random(7283).randbytes(8192), bytes(range(250)) * 300):
            for trial in ((1, 9), (1, 9, 12, 19)):
                expected = min((zstd.compress(data, level=k) for k in trial), key=len)
                actual = precision._plane_frame(data, trial)
                self.assertEqual(actual, expected)
                self.assertEqual(zstd.decompress(actual), data)

    @unittest.skipUnless(hasattr(rules.kernels, "precision_lags"), "native encoder required")
    def test_smallest_tries_shorter_numeric_levels(self):
        for name in ("meter64", "sequence64", "binary64"):
            data = field_synthetic.generate(name)
            choices = []
            for goal in ("balanced", "smallest"):
                method, body, *_ = min(
                    precision.trials(data, goal, rules.kernels), key=lambda t: len(t[1])
                )
                self.assertEqual(
                    solid.expand(method, body, len(data), hashlib.sha256(data).digest(), wide=True),
                    data,
                )
                choices.append(len(body))
            self.assertLessEqual(choices[1], choices[0], name)
