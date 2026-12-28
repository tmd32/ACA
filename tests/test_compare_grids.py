"""Offline protocol checks for the grid benchmark and fixed-archive readers."""

import tarfile

from aca import archive, solid
from aca.core import ACAError
from examples import compare_indexes as run
from examples import same_archive
from examples.compare_grids import DEVELOPMENT, STUDY, options
from tests.test_compare_indexes import info
from tests.test_engine import Fixtures
from tests.test_grids import path_rows


class VersionedGrids(Fixtures):
    def test_readers_and_method_pairs(self):
        old = object()
        self.assertEqual(set(STUDY.pack_order), set(STUDY.cases))
        self.assertEqual(len(STUDY.methods), 10)
        self.assertEqual(len(STUDY.holdout), 7)
        self.assertEqual(set(STUDY.cases) - set(STUDY.holdout), set(DEVELOPMENT))
        self.assertEqual(STUDY.pack_order, (*STUDY.holdout, *DEVELOPMENT))
        for key in STUDY.methods:
            if key in run.EXTERNAL:
                with self.assertRaises(ValueError):
                    options(key)
                continue
            opts = options(key)
            self.assertTrue(opts["optimize"])
            if key == "legacy20":
                self.assertIn("decimals", opts["features"])
                self.assertNotIn("grids", opts["features"])
            else:
                self.assertNotIn("features", opts)
            expected = (old, "aca19") if key.endswith("19") else (archive, "aca20")
            self.assertEqual(STUDY.reader(key, old), expected)
        for stem in ("aca", "fast", "deep"):
            self.assertEqual(options(stem + "19"), options(stem + "20"))

    def test_frame_control_and_portable_archive(self):
        case, key = "traces", "fast20"
        work = self.home / "samples"
        root = work / case
        root.mkdir(parents=True)
        raw = path_rows(560)
        doc = root / "track.json"
        doc.write_bytes(raw)
        with tarfile.open(
            run.tools.bench.tarpath(work, case), "x", format=tarfile.PAX_FORMAT
        ) as out:
            run.tools.bench.newtar(work, out, doc)
        manifest = {doc.name: info(raw)}
        r = run.pack(work, case, key, manifest, None, study=STUDY)
        self.assertEqual(r["solid_methods"], {"grids_zstd": 1})
        self.assertEqual(run.path(work, case, key).read_bytes()[:8], solid.MAGIC17)
        job = run.index_memory.prepare(work, case, key, manifest, None, reader_choice=STUDY.reader)
        row = job(1)
        self.assertTrue(row["verified"])
        self.assertEqual(row["bytes_in"], len(raw))
        self.assertEqual(row["decoded_bytes"], len(raw))

    def test_fixed_archive_methods_and_verification(self):
        case = "paired"
        work = self.home / "series"
        root = work / case
        root.mkdir(parents=True)
        raw = path_rows(320)
        doc = root / "paths.json"
        doc.write_bytes(raw)
        manifest = {doc.name: info(raw)}
        # The same fixture reader stands in for the prior release in unit tests.
        run.pack(work, case, STUDY.prior, manifest, archive, study=STUDY)
        path = run.path(work, case, STUDY.prior)
        digest = run.tools.bench.sha(path)
        for mode in ("files", "memory"):
            received = []
            result = same_archive.run(
                work, {case: manifest}, archive, mode, 2, emit=received.append
            )
            self.assertEqual(len(received), 4)
            self.assertEqual(result["restore_runs"], received)
            self.assertEqual(set(result["summary"]), set(same_archive.READERS))
            self.assertEqual(
                [(r["iteration"], r["key"]) for r in received],
                [(i, k) for i in (1, 2) for _, k in run.schedule(i, (case,), same_archive.READERS)],
            )
            for r in received:
                self.assertEqual(r["key"], r["reader"])
                self.assertEqual(r["archive_key"], STUDY.prior)
                self.assertEqual(r["archive_sha256"], digest)
                self.assertTrue(r["verified"])
        with self.assertRaises(ACAError):
            same_archive.run(work, {case: manifest}, archive, "files", 0)
        with self.assertRaises(ACAError):
            same_archive.run(work, {case: manifest}, archive, "invalid", 1)

        def alter_after_decode(row):
            if row["iteration"] == 1 and row["key"] == last:
                with path.open("ab") as f:
                    f.write(b"X")

        last = list(run.schedule(1, (case,), same_archive.READERS))[-1][1]
        with self.assertRaisesRegex(ACAError, "Archive changed"):
            same_archive.run(work, {case: manifest}, archive, "memory", 1, emit=alter_after_decode)
