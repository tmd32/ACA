"""Check the public ACA 0.10 experiment against its constituent observations offline."""

import csv
import itertools
import json
import statistics
import unittest

from examples import compare_compact as bench
from tests.test_results09 import RESULTS


class CompactResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads((RESULTS / "public-0.10.json").read_bytes())
        cls.old = json.loads((RESULTS / "public-0.9.json").read_bytes())

    def test_same_public_inputs(self):
        self.assertEqual(self.d["inputs"], self.old["inputs"])
        self.assertEqual(self.d["sources"], self.old["sources"])
        self.assertEqual(self.d["version"], "0.10.0")
        for c in self.d["inputs"]:
            for k in bench.bench.base:
                self.assertEqual(
                    self.d["packing"][c][k]["archive_bytes"],
                    self.old["packing"][c][k]["archive_bytes"],
                )
            for k in (*bench.OLD, *bench.NEW):
                self.assertEqual(
                    self.d["plans"][c][k]["programs"], self.old["plans"][c]["aca9"]["programs"]
                )
                r = self.d["packing"][c][k]
                self.assertEqual(sum(r["chosen_codecs"].values()), r["solid_groups"])

    def test_budget_from_xz_and_optimal_inverse_cost(self):
        data = self.d["fit"]
        cases = list(self.d["inputs"])
        self.assertTrue(data["verified"])
        self.assertEqual(data["max_bytes"], self.d["totals"]["xz9e"]["archive_bytes"] - 1)
        self.assertEqual(data["archive_bytes"], self.d["totals"]["fit10"]["archive_bytes"])
        self.assertLessEqual(data["archive_bytes"], data["max_bytes"])
        choices = data["choices"]
        self.assertEqual(len(choices), sum(r["solid_groups"] for r in data["archives"]))
        for i, c in enumerate(cases):
            rows = [r for r in choices if r["pair"] == i]
            enc = self.d["packing"][c]
            header = enc["aca10"]["archive_bytes"] - sum(r["sizes"][0] for r in rows)
            self.assertGreater(header, 0)
            self.assertEqual(
                header + sum(r["sizes"][1] for r in rows), enc["deep10"]["archive_bytes"]
            )
            self.assertEqual(
                header + sum(r["sizes"][r["picked"]] for r in rows), enc["fit10"]["archive_bytes"]
            )
        self.assertFalse(data["frontier_thinned"])
        self.assertLessEqual(len(choices), 18)
        # Independent enumeration is feasible for this particular experiment.
        best = min(
            sum(q["ns"][i] for q, i in zip(choices, bits, strict=True))
            for bits in itertools.product((0, 1), repeat=len(choices))
            if data["fixed_bytes"] + sum(q["sizes"][i] for q, i in zip(choices, bits, strict=True))
            <= data["max_bytes"]
        )
        self.assertEqual(best, sum(q["ns"][q["picked"]] for q in choices))

    def test_fresh_measurement_schedule(self):
        rows = self.d["restore_runs"]
        self.assertEqual(len(rows), 276)
        base = [*bench.bench.base, *bench.OLD, *bench.NEW, bench.TARGET]
        self.assertCountEqual(base, self.d["primary_methods"])
        for i in (1, 2, 3):
            self.assertEqual(
                [(r["case"], r["key"]) for r in rows if r["iteration"] == i],
                bench.schedule(self.d["inputs"], base, i, True),
            )
        for case, summary in self.d["summary"].items():
            for key, result in summary.items():
                sample = [
                    r
                    for r in rows + self.d["parallel_runs"]
                    if r["case"] == case and r["key"] == key
                ]
                self.assertEqual(sorted(r["iteration"] for r in sample), [1, 2, 3])
                times = [r["restore_s"] for r in sample]
                self.assertEqual(result["min_s"], min(times))
                self.assertEqual(result["max_s"], max(times))
                self.assertEqual(result["restore_s"], statistics.median(times))
                self.assertAlmostEqual(
                    result["mib_s"],
                    self.d["inputs"][case]["total"] / bench.bench.M / statistics.median(times),
                )
                for r in sample:
                    self.assertTrue(r["verified"])
                    self.assertEqual(
                        r["archive_bytes"],
                        self.d["packing"][case][key.split("_")[0]]["archive_bytes"],
                    )
                    if key not in bench.bench.base:
                        self.assertEqual(
                            r["memory_mib"],
                            1280 if "_p" in key else 768 if key.endswith("_768") else 512,
                        )
                        self.assertEqual(sum(r["decoder_counts"].values()), r["decoded_groups"])
                        self.assertTrue(
                            all(
                                n.startswith("stream_" if key.endswith("_stream") else "native_")
                                or n == "raw"
                                for n in r["decoder_counts"]
                            )
                        )

    def test_totals_and_csv(self):
        for section in ("totals", "without_enwik9"):
            scope = [c for c in self.d["inputs"] if section == "totals" or c != "enwik9"]
            size = sum(self.d["inputs"][c]["total"] for c in scope)
            for k, v in self.d[section].items():
                parts = [self.d["summary"][c][k] for c in scope]
                self.assertEqual(v["archive_bytes"], sum(q["archive_bytes"] for q in parts))
                self.assertAlmostEqual(v["stored_pct"], v["archive_bytes"] * 100 / size)
                self.assertAlmostEqual(
                    v["mib_s"], size / bench.bench.M / sum(q["restore_s"] for q in parts)
                )
        with (RESULTS / "public-0.10.csv").open(encoding="utf-8-sig", newline="") as f:
            csvrows = list(csv.DictReader(f))
        self.assertEqual(len(csvrows), 151)
        for r in csvrows:
            table = {
                "ALL": self.d["totals"],
                "WITHOUT_ENWIK9": self.d["without_enwik9"],
                **self.d["summary"],
            }[r["case"]]
            self.assertAlmostEqual(float(r["mib_s"]), table[r["key"]]["mib_s"], delta=1e-6)

    def test_parallel_scheduling_and_costs(self):
        runs = self.d["parallel_runs"]
        peak = self.d["parallel_peak_runs"]
        self.assertEqual(len(runs), 51)
        for i in (1, 2, 3):
            self.assertEqual(
                [(r["case"], r["key"]) for r in runs if r["iteration"] == i],
                bench.parallel_schedule(self.d["inputs"], self.d["primary_methods"], i),
            )
        self.assertCountEqual(
            [r["key"] for r in peak],
            ["aca9_p4", "fit10_p4", "deep10_p4", "fit10_p8", "deep10_p8"],
        )
        for r in runs + peak:
            key, c = r["key"], r["case"]
            self.assertTrue(r["verified"])
            self.assertEqual(r["memory_mib"], 1280)
            self.assertEqual(r["group_workers"], int(key[-1]))
            self.assertLessEqual(r["max_in_flight"], r["group_workers"])
            self.assertEqual(
                r["archive_bytes"], self.d["packing"][c][key.split("_")[0]]["archive_bytes"]
            )
            if c == "enwik9":
                self.assertEqual(r["max_in_flight"], r["group_workers"])
            else:
                self.assertLessEqual(r["max_in_flight"], 4)

    def test_verification_controls(self):
        peaks = self.d["isolated_peak_runs"]
        self.assertEqual(len(peaks), 20)
        self.assertEqual(len(self.d["parallel_peak_runs"]), 5)
        for r in peaks + self.d["parallel_peak_runs"]:
            self.assertTrue(r["verified"])
            self.assertEqual(
                r["peak_working_set_bytes"] / bench.bench.M,
                self.d["summary"][r["case"]][r["key"]]["peak_mib"],
            )
        other = self.d["portable_runs"]
        self.assertCountEqual([r["case"] for r in other], self.d["inputs"])
        for r in other:
            self.assertTrue(r["verified"] and r["key"] == "fit10_pure")
            self.assertTrue(
                all(name.startswith("stream_") or name == "raw" for name in r["decoder_counts"])
            )
