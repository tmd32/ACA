"""Validate the SQLite report against every published measurement, offline."""

import copy
import csv
import json
import unittest
from pathlib import Path

from examples import compare_indexes as runner
from examples import index_dashboard

ROOT = Path(__file__).resolve().parents[1] / "docs" / "results"


class SQLiteEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / "public-0.16.json").read_bytes()
        cls.doc = json.loads(cls.raw)
        cls.suite = cls.doc["suite"]
        cls.prior = json.loads((ROOT / "public-0.15.json").read_bytes())

    def test_inputs_and_versions(self):
        suite = self.suite
        self.assertEqual(self.doc["reference"], self.prior["version"])
        self.assertEqual(self.doc["version"], "0.16.0")
        self.assertEqual(suite["frozen"]["native"], self.doc["machine"]["reader_kernel_sha256"])
        self.assertEqual(
            self.doc["machine"]["reference_kernel_sha256"],
            self.prior["machine"]["reader_kernel_sha256"],
        )
        self.assertEqual(suite["frozen"]["test"], suite["holdout"])
        self.assertEqual(suite["holdout"], list(runner.FILES))
        self.assertEqual(suite["development"], ["sqlite"])
        self.assertEqual(
            self.prior["classic"]["inputs"]["sqlite"]["manifest_hash"],
            suite["inputs"]["sqlite"]["manifest_hash"],
        )
        for c, (name, sha) in runner.FILES.items():
            self.assertEqual(suite["inputs"][c]["sources"], {name: sha})
        for c in runner.CASES:
            inputs = suite["inputs"][c]
            self.assertEqual(len(inputs["sources"]), inputs["files"])
            manifest = {}
            for name, digest in inputs["sources"].items():
                entry = suite["sources"][name]
                self.assertEqual(entry["sha256"], digest)
                self.assertTrue(entry["url"].startswith("https://"))
                manifest[name] = [entry["size"], digest]
            self.assertEqual(sum(x[0] for x in manifest.values()), inputs["total"])
            self.assertEqual(
                runner.tools.previous.manifest_digest(manifest), inputs["manifest_hash"]
            )
            for k in runner.PRIMARY:
                pack = suite["packing"][c][k]
                self.assertEqual((pack["case"], pack["key"]), (c, k))
                self.assertRegex(pack["archive_sha256"], "^[0-9a-f]{64}$")
                if k in runner.EXTERNAL:
                    if c == "sqlite":
                        self.assertEqual(
                            pack["archive_sha256"],
                            self.prior["classic"]["packing"][c][k]["archive_sha256"],
                        )
                    continue
                self.assertLessEqual(pack["sample_bytes"], pack["sample_limit_bytes"])
                self.assertEqual(pack["logical_bytes"], inputs["total"])
                self.assertEqual("indexes" in pack["features"], k not in ("aca15", "legacy16"))
        self.assertNotIn(b"\\\\Users\\\\", self.raw)
        self.assertNotIn(b"AppData", self.raw)

    def test_trials_and_controls(self):
        totals = self.doc["protocol"]["measurements"]
        for mode, field in (("files", "full_file_trials"), ("memory", "memory_controls")):
            run = self.suite[mode]
            self.assertEqual(len(run["restore_runs"]), totals[field])
            for r in run["restore_runs"]:
                case, k = r["case"], r["key"]
                self.assertTrue(r["verified"])
                self.assertGreater(r["restore_s"], 0)
                self.assertAlmostEqual(r["mib_s"], r["bytes_in"] / 2**20 / r["restore_s"])
                if mode == "memory":
                    self.assertEqual(r["workers"], 1)
                elif k in runner.EXTERNAL:
                    self.assertEqual(r["reader"], "tar")
                else:
                    self.assertEqual(r["reader"], "aca15" if k == "aca15" else "aca16")
                    self.assertEqual((r["workers"], r["memory_mib"]), (4, 512))
                    pack = self.suite["packing"][case][k]
                    self.assertEqual(sum(r["decoder_counts"].values()), pack["solid_groups"])
        controls = self.suite["controls"]
        self.assertEqual(len(controls), totals["compatibility"])
        self.assertEqual(
            {(r["case"], r["reader"], r["key"]) for r in controls},
            {
                (c, reader, k)
                for c in runner.CASES
                for reader, k in (("aca16", "aca15"), ("portable16", "aca16"))
            },
        )
        for r in controls:
            self.assertTrue(r["verified"])
            self.assertEqual(
                r["archive_bytes"], self.suite["packing"][r["case"]][r["key"]]["archive_bytes"]
            )
            if r["reader"] == "portable16":
                self.assertFalse(any(k.startswith("native_") for k in r["decoder_counts"]))

    def test_csv_and_dashboard(self):
        summary = index_dashboard.snapshot(self.doc)
        self.assertEqual(set(summary), {"files", "memory"})
        with (ROOT / "public-0.16.csv").open(newline="", encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        expected = {
            (mode, dataset, key)
            for mode, items in summary.items()
            for dataset, results in items.items()
            for key in results
        }
        self.assertEqual(len(rows), 80)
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
        html = index_dashboard.page(self.doc)
        self.assertEqual(html, (ROOT.parent / "PUBLIC-0.16.html").read_text(encoding="utf-8"))
        self.assertNotIn("__ACA_REPORT__", html)
        self.assertNotIn("https://", html)
        self.assertNotIn("<script src=", html)
        self.assertIn('id="limit"', html)

    def test_invalid_evidence(self):
        for path, field, value in (
            ((), "reference", "0.12.0"),
            (("suite", "files", "restore_runs", 0), "verified", False),
            (("suite", "memory", "restore_runs", 20), "archive_bytes", 3),
            (("suite", "memory", "restore_runs", 10), "iteration", 70),
            (("suite", "memory", "summary", "aca16"), "mib_s", 0),
            (("suite", "files", "holdout", "aca15"), "archive_bytes", 0),
            (("suite",), "holdout", ["sqlite"]),
        ):
            obj = copy.deepcopy(self.doc)
            dst = obj
            for k in path:
                dst = dst[k]
            dst[field] = value
            with self.assertRaises(ValueError):
                index_dashboard.snapshot(obj)
