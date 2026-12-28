"""Reconstruct matched mode comparisons from all AC14 SQLite trials."""

import csv
import json
import unittest
from pathlib import Path

from examples import compare_indexes, index_dashboard, integer_dashboard
from examples.compare_integers import STUDY

ROOT = Path(__file__).resolve().parents[1] / "docs" / "results"


class NumericEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / "public-0.17.json").read_bytes()
        cls.doc = json.loads(cls.raw)
        cls.suite = cls.doc["suite"]
        cls.prior = json.loads((ROOT / "public-0.16.json").read_bytes())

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
        self.assertEqual(suite["development"], self.prior["suite"]["cases"])
        self.assertEqual(len(suite["sources"]), 7)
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
                compare_indexes.tools.previous.manifest_digest(manifest), entry["manifest_hash"]
            )
            self.assertEqual(entry["total"], sum(i[0] for i in manifest.values()))
            if c in suite["development"]:
                self.assertEqual(self.prior["suite"]["inputs"][c], entry)
            for k in STUDY.methods:
                pack = suite["packing"][c][k]
                self.assertEqual((pack["case"], pack["key"]), (c, k))
                self.assertRegex(pack["archive_sha256"], "^[a-f0-9]{64}$")
                if c in suite["development"] and (
                    k in STUDY.prior_methods or k in compare_indexes.EXTERNAL
                ):
                    self.assertEqual(
                        pack["archive_sha256"],
                        self.prior["suite"]["packing"][c][k]["archive_sha256"],
                    )
                if k in compare_indexes.EXTERNAL:
                    continue
                self.assertEqual(pack["logical_bytes"], entry["total"])
                self.assertLessEqual(pack["sample_bytes"], pack["sample_limit_bytes"])
                self.assertEqual("integers" in pack["features"], k in ("aca17", "fast17", "deep17"))
        self.assertNotIn(b"\\\\Users\\\\", self.raw)
        self.assertNotIn(b"AppData", self.raw)

    def test_every_decode(self):
        totals = self.doc["protocol"]["measurements"]
        for mode, field in (("files", "full_file_trials"), ("memory", "memory_controls")):
            rows = self.suite[mode]["restore_runs"]
            self.assertEqual(len(rows), totals[field])
            self.assertEqual(len(rows), 540)
            for r in rows:
                self.assertTrue(r["verified"])
                self.assertGreater(r["restore_s"], 0)
                self.assertAlmostEqual(r["mib_s"], r["bytes_in"] / 2**20 / r["restore_s"])
                case, key = r["case"], r["key"]
                if mode == "memory":
                    self.assertEqual(r["workers"], 1)
                if key in compare_indexes.EXTERNAL:
                    if mode == "files":
                        self.assertEqual(r["reader"], "tar")
                    continue
                self.assertEqual(r["reader"], "aca16" if key in STUDY.prior_methods else "aca17")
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
                for k, reader in (("aca16", "aca17"), ("aca17", "portable17"))
            },
        )
        for r in checks:
            self.assertTrue(r["verified"])
            self.assertEqual(
                r["archive_bytes"], self.suite["packing"][r["case"]][r["key"]]["archive_bytes"]
            )
            if r["reader"] == "portable17":
                self.assertFalse(any(k.startswith("native_") for k in r["decoder_counts"]))

    def test_csv_and_dashboard(self):
        summary = index_dashboard.snapshot(self.doc, STUDY)
        self.assertEqual(set(summary), {"files", "memory"})
        with (ROOT / "public-0.17.csv").open(newline="", encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        expected = {
            (mode, dataset, key)
            for mode, items in summary.items()
            for dataset, results in items.items()
            for key in results
        }
        self.assertEqual(len(rows), 180)
        for r in rows:
            self.assertEqual(r["suite"], "sqlite")
            mode, dataset, key = r["mode"], r["dataset"], r["method"]
            expected.remove((mode, dataset, key))
            a = summary[mode][dataset][key]
            self.assertEqual(int(r["archive_bytes"]), a["size"])
            self.assertEqual(int(r["input_bytes"]), a["raw"])
            self.assertEqual(int(r["rounds"]), len(a["rounds"]))
            self.assertAlmostEqual(
                float(r["percent_of_input"]), a["size"] / a["raw"] * 100, places=6
            )
            self.assertAlmostEqual(float(r["mib_s"]), a["speed"], places=6)
            self.assertAlmostEqual(float(r["median_or_sum_seconds"]), a["seconds"], places=8)
        self.assertFalse(expected)
        html = integer_dashboard.page(self.doc)
        self.assertEqual(html, (ROOT.parent / "PUBLIC-0.17.html").read_text(encoding="utf-8"))
        self.assertNotIn("__ACA_REPORT__", html)
        self.assertNotIn("https://", html)
        self.assertNotIn("<script src=", html)
        self.assertIn('id="cap"', html)
