"""Reconstruct matched mode comparisons from all AC17 JSON and fixed-reader trials."""

import csv
import json
import unittest
from pathlib import Path

from examples import compare_indexes, grid_dashboard, index_dashboard
from examples.compare_grids import DEVELOPMENT, STUDY

ROOT = Path(__file__).resolve().parents[1] / "docs" / "results"


class GridEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / "public-0.20.json").read_bytes()
        cls.doc = json.loads(cls.raw)
        cls.suite = cls.doc["suite"]
        cls.prior = json.loads((ROOT / "public-0.19.json").read_bytes())

    def test_sources_and_archive_identity(self):
        suite = self.suite
        self.assertEqual(self.doc["version"], STUDY.version)
        self.assertEqual(self.doc["reference"], self.prior["version"])
        self.assertEqual(
            self.doc["machine"]["reference_kernel_sha256"],
            self.prior["machine"]["reader_kernel_sha256"],
        )
        self.assertEqual(self.doc["machine"]["reader_kernel_sha256"], suite["frozen"]["native"])
        self.assertEqual(suite["frozen"]["test"], list(STUDY.holdout))
        self.assertEqual(suite["frozen"]["methods"], list(STUDY.methods))
        self.assertEqual(suite["development"], list(DEVELOPMENT))
        self.assertEqual(len(suite["sources"]), 16)
        for c, name_sha in STUDY.files.items():
            name, digest = name_sha
            self.assertEqual(suite["inputs"][c]["sources"], {name: digest})
            if c in STUDY.holdout:
                self.assertEqual(suite["frozen"]["urls"][c], suite["sources"][name]["url"])
        for c in STUDY.cases:
            entry = suite["inputs"][c]
            sources = suite["sources"]
            manifest = {}
            for name, digest in entry["sources"].items():
                self.assertEqual(sources[name]["sha256"], digest)
                self.assertTrue(sources[name]["url"].startswith("https://"))
                manifest[name] = [sources[name]["size"], digest]
            self.assertEqual(
                compare_indexes.tools.previous.manifest_digest(manifest),
                entry["manifest_hash"],
            )
            self.assertEqual(entry["total"], sum(i[0] for i in manifest.values()))
            if c not in STUDY.holdout:
                prior = self.prior["suite"]["inputs"][c]
                for field in (
                    "sources",
                    "manifest_hash",
                    "files",
                    "total",
                    "tar_bytes",
                    "tar_sha256",
                ):
                    self.assertEqual(entry[field], prior[field])
            if c in STUDY.holdout:
                name = STUDY.files[c][0]
                self.assertEqual(suite["frozen"]["git_blob"][c], sources[name]["blob"])
            for k in STUDY.methods:
                pack = suite["packing"][c][k]
                self.assertEqual((pack["case"], pack["key"]), (c, k))
                self.assertRegex(pack["archive_sha256"], "^[a-f0-9]{64}$")
                if k in compare_indexes.EXTERNAL:
                    continue
                self.assertEqual(pack["logical_bytes"], entry["total"])
                self.assertLessEqual(pack["sample_bytes"], pack["sample_limit_bytes"])
                self.assertEqual("grids" in pack["features"], k in ("aca20", "fast20", "deep20"))
        self.assertNotIn(b"\\\\Users\\\\", self.raw)
        self.assertNotIn(b"AppData", self.raw)

    def test_selected_families(self):
        packing = self.suite["packing"]
        for case in STUDY.cases:
            for key in ("aca19", "fast19", "deep19", "legacy20"):
                self.assertFalse(
                    any(label.startswith("grids_") for label in packing[case][key]["solid_methods"])
                )
        for case in set(STUDY.holdout) - {"budget"}:
            self.assertGreater(
                packing[case]["aca20"]["optimization_trials"]["grids"]["selected_groups"],
                0,
            )
        r = packing["counties"]["aca20"]["optimization_trials"]["grids"]
        self.assertEqual((r["row_references"], r["copied_row_bytes"]), (35069, 877558))
        self.assertEqual(r["canonical_columns"], 5)
        self.assertEqual(
            packing["tiles"]["aca20"]["optimization_trials"]["grids"]["dyadic_columns"],
            4,
        )
        self.assertFalse(
            packing["tour"]["aca20"]["optimization_trials"]["grids"].get("row_references")
        )
        for c in STUDY.holdout:
            self.assertEqual(
                packing[c]["aca19"]["archive_bytes"],
                packing[c]["legacy20"]["archive_bytes"],
            )
        self.assertEqual(sum(packing[c]["aca20"]["archive_bytes"] for c in STUDY.holdout), 873257)

    def test_every_decode(self):
        totals = self.doc["protocol"]["measurements"]
        for mode, field in (
            ("files", "full_file_trials"),
            ("memory", "memory_controls"),
        ):
            rows = self.suite[mode]["restore_runs"]
            self.assertEqual(len(rows), totals[field])
            self.assertEqual(len(rows), 1440)
            for r in rows:
                self.assertTrue(r["verified"])
                self.assertGreater(r["restore_s"], 0)
                self.assertAlmostEqual(r["mib_s"], r["bytes_in"] / 2**20 / r["restore_s"])
                case, key = r["case"], r["key"]
                if mode == "memory":
                    self.assertEqual(r["workers"], 1)
                    inp = self.suite["inputs"][case]
                    if key in compare_indexes.EXTERNAL:
                        self.assertEqual(r["decoded_bytes"], inp["tar_bytes"])
                    else:
                        self.assertEqual(r["decoded_bytes"], inp["total"])
                if key in compare_indexes.EXTERNAL:
                    if mode == "files":
                        self.assertEqual(r["reader"], "tar")
                    continue
                self.assertEqual(r["reader"], "aca19" if key in STUDY.prior_methods else "aca20")
                if mode == "files":
                    self.assertEqual((r["workers"], r["memory_mib"]), (4, 512))
                    self.assertEqual(
                        sum(r["decoder_counts"].values()),
                        self.suite["packing"][case][key]["solid_groups"],
                    )
        checks = self.suite["controls"]
        self.assertEqual(len(checks), totals["compatibility"])
        self.assertEqual(
            {(r["case"], r["key"], r["reader"]) for r in checks},
            {
                (c, k, reader)
                for c in STUDY.cases
                for k, reader in (("aca19", "aca20"), ("aca20", "portable20"))
            },
        )
        for r in checks:
            self.assertTrue(r["verified"])
            self.assertEqual(
                r["archive_bytes"],
                self.suite["packing"][r["case"]][r["key"]]["archive_bytes"],
            )
            if r["reader"] == "portable20":
                self.assertFalse(any(k.startswith("native_") for k in r["decoder_counts"]))

    def test_identical_archives_per_pair(self):
        part = self.suite["fixed"]
        count = 0
        self.assertEqual(part["methods"], ["aca19", "aca20"])
        for mode in ("files", "memory"):
            rows = part[mode]["restore_runs"]
            self.assertEqual(len(rows), 288)
            count += len(rows)
            for row in rows:
                self.assertEqual(row["key"], row["reader"])
                self.assertEqual(row["archive_key"], "aca19")
                ref = self.suite["packing"][row["case"]]["aca19"]
                self.assertTrue(row["verified"])
                self.assertEqual(row["archive_sha256"], ref["archive_sha256"])
                self.assertEqual(row["archive_bytes"], ref["archive_bytes"])
            self.assertEqual(
                compare_indexes.combine(rows, STUDY.cases, tuple(part["methods"]), 9),
                part[mode]["summary"],
            )
        self.assertEqual(count, self.doc["protocol"]["measurements"]["fixed"])
        self.assertEqual(count, 576)

    def test_reject_changed_digest_or_role(self):
        fixed = self.suite["fixed"]
        row = fixed["files"]["restore_runs"][0]
        for field, value in (
            ("archive_sha256", "0" * 64),
            ("archive_key", "aca20"),
            ("reader", "bogus"),
            ("verified", False),
        ):
            changed = [{**row, field: value}, *fixed["files"]["restore_runs"][1:]]
            part = {**fixed, "files": {**fixed["files"], "restore_runs": changed}}
            invalid = {**self.doc, "suite": {**self.suite, "fixed": part}}
            with self.subTest(field=field), self.assertRaises(ValueError):
                grid_dashboard.fixed_snapshot(invalid)

    def test_csv_and_dashboard(self):
        results = {
            "grids": index_dashboard.snapshot(self.doc, STUDY),
            "fixed": grid_dashboard.fixed_snapshot(self.doc),
        }
        with (ROOT / "public-0.20.csv").open(newline="", encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        expected = {
            (label, mode, dataset, key)
            for label, summary in results.items()
            for mode, items in summary.items()
            for dataset, results in items.items()
            for key in results
        }
        self.assertEqual(len(rows), 460)
        for r in rows:
            label = r["suite"]
            mode, dataset, key = r["mode"], r["dataset"], r["method"]
            expected.remove((label, mode, dataset, key))
            a = results[label][mode][dataset][key]
            self.assertEqual(int(r["archive_bytes"]), a["size"])
            self.assertEqual(int(r["input_bytes"]), a["raw"])
            self.assertEqual(int(r["rounds"]), len(a["rounds"]))
            self.assertAlmostEqual(
                float(r["percent_of_input"]), a["size"] / a["raw"] * 100, places=6
            )
            self.assertAlmostEqual(float(r["mib_s"]), a["speed"], places=6)
            self.assertAlmostEqual(float(r["median_or_sum_seconds"]), a["seconds"], places=8)
        self.assertFalse(expected)
        html = grid_dashboard.page(self.doc)
        self.assertEqual(html, (ROOT.parent / "PUBLIC-0.20.html").read_text(encoding="utf-8"))
        self.assertNotIn("__ACA_REPORT__", html)
        self.assertNotIn("__ACA_READERS__", html)
        self.assertIn('id="breakdown"', html)
        self.assertIn('id="older"', html)
        self.assertNotIn("https://", html)
        self.assertNotIn("<script src=", html)
        self.assertIn('id="cap"', html)
        self.assertIn('id="choices"', html)
