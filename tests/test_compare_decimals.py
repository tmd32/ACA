"""Offline protocol checks for the decimal benchmark and compression timing control."""

import tarfile

from aca import archive, solid
from aca.core import ACAError
from examples import compare_indexes as run
from examples import field_screen
from examples.compare_decimals import DEVELOPMENT, STUDY, options
from tests.test_compare_indexes import info
from tests.test_decimals import tracks
from tests.test_engine import Fixtures


class VersionedDecimals(Fixtures):
    def test_readers_and_method_pairs(self):
        old = object()
        self.assertEqual(set(STUDY.pack_order), set(STUDY.cases))
        self.assertEqual(len(STUDY.methods), 10)
        self.assertEqual(len(STUDY.holdout), 5)
        self.assertEqual(set(STUDY.cases) - set(STUDY.holdout), set(DEVELOPMENT))
        self.assertEqual(STUDY.pack_order, (*STUDY.holdout, *DEVELOPMENT))
        for key in STUDY.methods:
            if key in run.EXTERNAL:
                with self.assertRaises(ValueError):
                    options(key)
                continue
            opts = options(key)
            self.assertTrue(opts["optimize"])
            if key == "legacy19":
                self.assertIn("values", opts["features"])
                self.assertNotIn("decimals", opts["features"])
            else:
                self.assertNotIn("features", opts)
            expected = (old, "aca18") if key.endswith("18") else (archive, "aca19")
            self.assertEqual(STUDY.reader(key, old), expected)
        for stem in ("aca", "fast", "deep"):
            self.assertEqual(options(stem + "18"), options(stem + "19"))

    def test_frame_control_and_portable_archive(self):
        case, key = "traces", "fast19"
        work = self.home / "samples"
        root = work / case
        root.mkdir(parents=True)
        raw = tracks(560)
        doc = root / "track.json"
        doc.write_bytes(raw)
        with tarfile.open(
            run.tools.bench.tarpath(work, case), "x", format=tarfile.PAX_FORMAT
        ) as out:
            run.tools.bench.newtar(work, out, doc)
        manifest = {doc.name: info(raw)}
        r = run.pack(work, case, key, manifest, None, study=STUDY)
        self.assertEqual(r["solid_methods"], {"decimals_zstd": 1})
        self.assertEqual(run.path(work, case, key).read_bytes()[:8], solid.MAGIC16)
        job = run.index_memory.prepare(work, case, key, manifest, None, reader_choice=STUDY.reader)
        row = job(1)
        self.assertTrue(row["verified"])
        self.assertEqual(row["bytes_in"], len(raw))
        self.assertEqual(row["decoded_bytes"], len(raw))

    def test_isolated_screening_replay(self):
        raw = tracks(600)
        settings = dict(
            program=None,
            route=dict(
                kind="json",
                group_mib=32,
                template="schema",
                goal="balanced",
                decimals=True,
                values=True,
                optimize=True,
                codecs=["zstd-22"],
                setup_ns_mib=0,
            ),
        )
        order = list(field_screen.sequence(2, ["synthetic"]))
        self.assertEqual([m for _, _, m in order], [True, False, False, True])
        rows = [field_screen.trial(raw, settings, *item) for item in order[:2]]
        summary = field_screen.summarize(rows, 1, ["synthetic"])
        self.assertEqual(summary["synthetic"]["screened_runs"], 0)
        with self.assertRaises(ACAError):
            field_screen.summarize(rows[:1], 1, ["synthetic"])
        with self.assertRaises(ACAError):
            field_screen.summarize([rows[0], dict(rows[1], screened=True)], 1, ["synthetic"])
        with self.assertRaises(ACAError):
            field_screen.summarize(list(reversed(rows)), 1, ["synthetic"])
