"""Audit the public paired runs and the separate structural controls."""

import csv
import json
import statistics
import unittest

from examples import compare_structural as perf
from tests.test_results09 import RESULTS


class Results13(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((RESULTS / "public-0.13.json").read_bytes())

    def test_matching_inputs_and_plans(self):
        old = json.loads((RESULTS / "public-0.12.json").read_bytes())
        self.assertEqual(self.data["version"], "0.13.0")
        self.assertEqual(self.data["reference"], old["version"])
        for key in ("inputs", "sources", "historical_xz9e"):
            self.assertEqual(self.data[key], old[key])
        for c in perf.CASES:
            for k in perf.VERSIONS:
                p = self.data["packing"][c][k]
                self.assertEqual(p["programs"], old["packing"][c]["aca12"]["programs"])
                self.assertEqual(p["logical_bytes"], self.data["inputs"][c]["total"])
                self.assertEqual(p["solid_groups"], sum(p["chosen_codecs"].values()))
                self.assertEqual(
                    p["features"], ["records", "schema", "predict"] if k == "aca13" else []
                )
                self.assertRegex(p["sha256"], r"^[0-9a-f]{64}$")

    def test_readers_and_summaries(self):
        runs = self.data["restore_runs"]
        cross = self.data["cross_runs"]
        self.assertEqual(perf.combine(runs), self.data["summary"])
        self.assertCountEqual([r["case"] for r in cross], perf.CASES)
        for r in cross:
            self.assertEqual((r["iteration"], r["reader"], r["key"]), (0, "aca13", "aca12"))
        portable = self.data["portable"]
        self.assertEqual(
            (portable["reader"], portable["case"], portable["key"]),
            ("portable13", "sqlite", "aca13"),
        )
        for r in runs + cross + [portable]:
            p = self.data["packing"][r["case"]][r["key"]]
            self.assertTrue(r["verified"])
            self.assertEqual((r["memory_mib"], r["workers"]), (512, 4))
            self.assertEqual(r["archive_bytes"], p["archive_bytes"])
            self.assertEqual(r["bytes_in"], p["logical_bytes"])
            self.assertEqual(sum(r["decoder_counts"].values()), p["solid_groups"])
            self.assertAlmostEqual(r["mib_s"], r["bytes_in"] / perf.bench.M / r["restore_s"])
            if r is not portable:
                self.assertTrue(
                    all(n.startswith("native_") or n == "raw" for n in r["decoder_counts"])
                )

    def test_measured_benefit(self):
        p = self.data["packing"]
        db = p["sqlite"]["aca13"]["template_trials"]["records"]
        self.assertEqual(db["selected_groups"], 4)
        self.assertEqual(db["rows"], 1290687)
        savings = p["sqlite"]["aca12"]["archive_bytes"] - p["sqlite"]["aca13"]["archive_bytes"]
        self.assertEqual(db["saved_vs_regular_bytes"], savings)
        a, b = [r for r in self.data["summary"] if r["case"] == "ALL"]
        self.assertEqual(a["archive_bytes"] - b["archive_bytes"], savings)
        for c in perf.CASES:
            self.assertFalse(p[c]["aca13"]["predictions"].get("blocks", 0))
            if c != "sqlite":
                self.assertEqual(p[c]["aca12"]["archive_bytes"], p[c]["aca13"]["archive_bytes"])
        schema = p["cldr"]["aca13"]["template_trials"]["schema"]
        self.assertEqual(schema["found_rows"], 92143)
        self.assertFalse(schema.get("selected_groups"))
        self.assertGreater(
            self.data["preliminary"]["cldr"]["archive_bytes"], p["cldr"]["aca13"]["archive_bytes"]
        )

    def test_synthetic_controls(self):
        obj, dist = self.data["synthetic"]
        self.assertEqual([obj["case"], dist["case"]], list(perf.EXTRA))
        schema = obj["packs"]["on"]["template_trials"]["schema"]
        self.assertEqual((schema["templates"], schema["rows"]), (1, 32768))
        pred = dist["packs"]["on"]["predictions"]
        self.assertGreater(pred["max_distance_bytes"], 128 * perf.bench.M)
        self.assertLess(pred["metadata_bytes"], pred["logical_bytes"])
        self.assertTrue(dist["subset_verified"])
        summaries = {(r["case"], r["key"]): r for r in self.data["synthetic_summary"]}
        for x in (obj, dist):
            self.assertEqual(x["features"], [x["case"]])
            self.assertLess(x["packs"]["on"]["archive_bytes"], x["packs"]["off"]["archive_bytes"])
            for k in ("off", "on"):
                pack = x["packs"][k]
                s = summaries[x["case"], k]
                runs = [r for r in x["restore_runs"] if r["key"] == k]
                self.assertEqual([r["iteration"] for r in runs], list(perf.ROUNDS))
                for r in runs:
                    self.assertTrue(r["verified"])
                    self.assertEqual(r["archive_bytes"], pack["archive_bytes"])
                    self.assertEqual(r["bytes_in"], pack["logical_bytes"])
                times = [r["restore_s"] for r in runs]
                self.assertEqual(s["restore_s"], statistics.median(times))
                self.assertEqual((s["min_s"], s["max_s"]), (min(times), max(times)))
                self.assertEqual(s["archive_bytes"], pack["archive_bytes"])
                self.assertEqual(s["mib_s"], pack["logical_bytes"] / perf.bench.M / s["restore_s"])

    def test_csv(self):
        with (RESULTS / "public-0.13.csv").open(encoding="utf8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 18)
        for row, source in zip(
            rows, self.data["summary"] + self.data["synthetic_summary"], strict=True
        ):
            self.assertEqual(
                {k: v for k, v in row.items() if v}, {k: str(v) for k, v in source.items()}
            )
