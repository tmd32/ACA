"""Reconstruct matched mode comparisons from all AC16 JSON trials."""

import csv
import json
import unittest
from pathlib import Path

from examples import compare_indexes, decimal_dashboard, field_screen, index_dashboard
from examples.compare_decimals import STUDY

ROOT = Path(__file__).resolve().parents[1] / "docs" / "results"


class DecimalEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / "public-0.19.json").read_bytes()
        cls.doc = json.loads(cls.raw)
        cls.suite = cls.doc["suite"]
        cls.prior = json.loads((ROOT / "public-0.18.json").read_bytes())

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
        self.assertEqual(suite["development"], ["canada", "airports", "flights", "movies"])
        self.assertEqual(len(suite["sources"]), 9)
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
                self.assertEqual("decimals" in pack["features"], k in ("aca19", "fast19", "deep19"))
        self.assertNotIn(b"\\\\Users\\\\", self.raw)
        self.assertNotIn(b"AppData", self.raw)

    def test_selected_families(self):
        packing = self.suite["packing"]
        for case in STUDY.cases:
            for key in ("aca18", "fast18", "deep18", "legacy19"):
                self.assertFalse(
                    any(
                        label.startswith("decimals_")
                        for label in packing[case][key]["solid_methods"]
                    )
                )
        for case in ("airports", "canada", "countries", "winds", "market"):
            for key in ("aca19", "fast19", "deep19"):
                self.assertGreater(
                    packing[case][key]["optimization_trials"]["decimals"]["decimal_tokens"], 0
                )

    def test_every_decode(self):
        totals = self.doc["protocol"]["measurements"]
        for mode, field in (("files", "full_file_trials"), ("memory", "memory_controls")):
            rows = self.suite[mode]["restore_runs"]
            self.assertEqual(len(rows), totals[field])
            self.assertEqual(len(rows), 810)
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
                self.assertEqual(r["reader"], "aca18" if key in STUDY.prior_methods else "aca19")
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
                for k, reader in (("aca18", "aca19"), ("aca19", "portable19"))
            },
        )
        for r in checks:
            self.assertTrue(r["verified"])
            self.assertEqual(
                r["archive_bytes"], self.suite["packing"][r["case"]][r["key"]]["archive_bytes"]
            )
            if r["reader"] == "portable19":
                self.assertFalse(any(k.startswith("native_") for k in r["decoder_counts"]))

    def test_identical_plans_per_pair(self):
        part = self.suite["screening"]
        self.assertEqual(part["rounds"], 3)
        self.assertEqual(set(part["settings"]), set(self.suite["development"]))
        self.assertEqual(len(part["rows"]), self.doc["protocol"]["measurements"]["screening"])
        self.assertEqual(len(part["rows"]), 24)
        expected = field_screen.summarize(part["rows"], 3, self.suite["development"])
        self.assertEqual(expected, part["summary"])
        for r in part["rows"]:
            self.assertRegex(r["frame_sha256"], "^[0-9a-f]{64}$")
            self.assertEqual(r["bytes_in"], self.suite["inputs"][r["case"]]["total"])
            self.assertGreater(r["frame_bytes"], 0)
        self.assertTrue(any(r["screened_runs"] for r in expected.values()))

    def test_csv_and_dashboard(self):
        summary = index_dashboard.snapshot(self.doc, STUDY)
        self.assertEqual(set(summary), {"files", "memory"})
        with (ROOT / "public-0.19.csv").open(newline="", encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        expected = {
            (mode, dataset, key)
            for mode, items in summary.items()
            for dataset, results in items.items()
            for key in results
        }
        self.assertEqual(len(rows), 240)
        for r in rows:
            self.assertEqual(r["suite"], "decimals")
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
        html = decimal_dashboard.page(self.doc)
        self.assertEqual(html, (ROOT.parent / "PUBLIC-0.19.html").read_text(encoding="utf-8"))
        self.assertNotIn("__ACA_REPORT__", html)
        self.assertNotIn("__ACA_SAME__", html)
        self.assertIn('getElementById("identity").hidden=!true', html)
        self.assertNotIn("https://", html)
        self.assertNotIn("<script src=", html)
        self.assertIn('id="cap"', html)
        self.assertIn('id="choices"', html)
