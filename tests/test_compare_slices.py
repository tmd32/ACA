"""Protocol and reading direction for the disjoint text samples."""

import unittest
from unittest.mock import patch

from aca import distant
from examples import compare_slices as study
from examples import slice_inputs as inputs


class SecondStudy(unittest.TestCase):
    def test_boundaries_and_controls(self):
        self.assertEqual(study.FEATURES, distant.ALL_FEATURES)
        self.assertEqual(study.FRESH, ("slices", "volume"))
        self.assertEqual(tuple(inputs.CASES), study.CASES["slices"])
        self.assertEqual(study.CASES["volume"], ("library",))
        for case in inputs.CASES:
            row = inputs.source(case)
            self.assertEqual((row["start"], row["size"]), (50 << 20, 50 << 20))
            self.assertTrue(row["name"].endswith(".second.50MB"))
            self.assertTrue(row["url"].endswith(".100MB.gz"))
        seen = set()
        for suite in study.SUITES:
            protocol = study.study(suite)
            self.assertFalse(seen.intersection(protocol.cases))
            seen.update(protocol.cases)
            self.assertEqual(protocol.pack_order, study.CASES[suite])
            self.assertEqual(protocol.holdout, study.CASES[suite] if suite == "slices" else ())
            self.assertEqual(
                protocol.methods, study.SINGLE if suite in study.DIRECT else study.ARCHIVE
            )
        self.assertEqual(len(seen), 55)
        for prior, current in zip(study.PRIOR, study.CURRENT, strict=True):
            for case in (None, *study.CASES["macro"]):
                old = study._options(case, prior)
                new = study._options(case, current)
                for row in (old, new):
                    if "propose" in row:
                        row["propose"] = row["propose"].args
                self.assertEqual(old, new)
        with self.assertRaises(ValueError):
            study.options("deep29")
        with self.assertRaises(ValueError):
            study.study("unknown")
        with self.assertRaises(ValueError):
            inputs.members("unknown")
        with self.assertRaises(ValueError):
            inputs.files("volume")
        with self.assertRaises(ValueError):
            study.prepare(None, None, "library", "slices")

    def test_standalone_control_by_tar_size(self):
        protocol = study.study("volume")
        args = "input", "library"
        with (
            patch.object(study.base.tools.bench, "tarpath") as tar,
            patch.object(study.driver.corpus_memory, "prepare") as large,
            patch.object(study.previous, "prepare_job") as other,
        ):

            def job(k, mem=True, selected=protocol):
                return study.prepare_job(*args, k, {}, None, "tar", selected, memory=mem)

            tar.return_value.stat.return_value.st_size = 128 << 20
            self.assertIs(job("zstd22"), other.return_value)
            tar.return_value.stat.return_value.st_size += 1
            for key in ("zstd6", "zstd22"):
                self.assertIs(job(key), large.return_value)
                large.assert_called_with(*args, key, {}, None, study=protocol, large=True)
                self.assertIs(job(key, False), other.return_value)
                for suite in ("macro", "bundle"):
                    self.assertIs(job(key, True, study.study(suite)), other.return_value)
            for key in ("xz9e", *study.CURRENT, *study.PRIOR):
                self.assertIs(job(key), other.return_value)
            self.assertEqual(large.call_count, 2)

    def test_prior_build_opens_new_file(self):
        reader = object()
        with patch.object(study.base, "timed_restore") as restore:
            for key in study.CURRENT:
                study.legacy_control("root", "library", key, {}, reader)
                restore.assert_called_with("root", "library", key, 512, 0, {}, reader, "aca30")
            with self.assertRaises(ValueError):
                study.legacy_control("root", "library", study.PRIOR[0], {}, reader)
            self.assertEqual(restore.call_count, 4)
