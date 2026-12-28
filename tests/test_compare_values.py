"""Exercise JSON benchmark policy and independent file reconstruction offline."""

import tarfile

from aca import archive
from aca.core import ACAError
from examples import compare_indexes as run
from examples.compare_values import STUDY, options
from tests.test_compare_indexes import info
from tests.test_engine import Fixtures
from tests.test_values import events


class VersionedJson(Fixtures):
    def test_study_readers(self):
        prior = object()
        self.assertNotIn("sqlite", STUDY.cases)
        self.assertEqual(set(STUDY.pack_order), set(STUDY.cases))
        self.assertEqual(len(STUDY.methods), 10)
        self.assertEqual(len(STUDY.holdout), 4)
        self.assertEqual(set(STUDY.cases) - set(STUDY.holdout), {"flights", "cldr"})
        for name in STUDY.methods:
            if name in run.EXTERNAL:
                with self.assertRaises(ValueError):
                    options(name)
                continue
            opts = options(name)
            self.assertTrue(opts["optimize"])
            if name == "legacy18":
                self.assertIn("integers", opts["features"])
                self.assertNotIn("values", opts["features"])
            else:
                self.assertNotIn("features", opts)
            expected = (prior, "aca17") if name.endswith("17") else (archive, "aca18")
            self.assertEqual(STUDY.reader(name, prior), expected)
        for p in ("aca", "fast", "deep"):
            self.assertEqual(options(p + "17"), options(p + "18"))

    def test_shared_extents_and_timed_groups(self):
        a, b = events(610), events(620, seed=23)
        folder = self.home / "samples"
        folder.mkdir()
        case = "mixed"
        root = folder / case
        root.mkdir()
        (root / "nested").mkdir()
        manifest = {}
        tar = run.tools.bench.tarpath(folder, case)
        with tarfile.open(tar, "x", format=tarfile.PAX_FORMAT) as out:
            for name, data in (("one.json", a), ("two.json", b), ("nested/same.json", a)):
                p = root / name
                p.write_bytes(data)
                run.tools.bench.newtar(folder, out, p)
                manifest[name] = info(data)
        logical = 2 * len(a) + len(b)
        for key in ("fast18", "zstd6"):
            run.pack(folder, case, key, manifest, None, study=STUDY)
            job = run.index_memory.prepare(
                folder, case, key, manifest, None, reader_choice=STUDY.reader
            )
            row = job(1)
            self.assertTrue(row["verified"])
            self.assertEqual(row["bytes_in"], logical)
            if key == "fast18":
                self.assertLess(row["decoded_bytes"], logical)
            else:
                self.assertEqual(row["decoded_bytes"], tar.stat().st_size)
            wrong = dict(manifest)
            wrong["nested/same.json"] = [len(a), "0" * 64]
            with self.assertRaisesRegex(ACAError, "Decoded bytes"):
                run.index_memory.prepare(
                    folder, case, key, wrong, None, reader_choice=STUDY.reader
                )(1)

    def test_reordered_spans(self):
        names = {"a": info(b"ab"), "b": info(b"ba"), "empty": info(b"")}
        records = [
            (b"F", ("empty", 0)),
            (b"F", ("a", 2)),
            (b"S", (83, 0, 1)),
            (b"S", (14, 0, 1)),
            (b"F", ("b", 2)),
            (b"S", (14, 0, 1)),
            (b"S", (83, 0, 1)),
        ]
        spans = run.index_memory._spans(names, [14, 83], records)
        run.index_memory._check_files([b"b", b"a"], names, spans)
        with self.assertRaises(ACAError):
            run.index_memory._check_files([b"b", b""], names, spans)
        with self.assertRaises(ACAError):
            run.index_memory._spans(names, [14], records)
        with self.assertRaises(ACAError):
            run.index_memory._spans(names, [14, 83], records[1:])
