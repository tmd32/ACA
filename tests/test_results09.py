"""Recompute the 0.9 publication from independent trial records. No corpus downloads."""

import csv
import json
import statistics
import unittest
from pathlib import Path

from aca import rules
from examples import compare_auto as compare
from examples import public_bench as bench

RESULTS = Path(__file__).resolve().parents[1] / "docs" / "results"


class PublicAutomatic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((RESULTS / "public-0.9.json").read_bytes())
        cls.last = json.loads((RESULTS / "public-0.8.json").read_bytes())

    def test_inputs_and_plans(self):
        self.assertEqual(self.data["inputs"], self.last["inputs"])
        self.assertEqual(self.data["sources"], self.last["sources"])
        self.assertEqual(self.data["version"], "0.9.0")
        for case, names in bench.SOURCES.items():
            self.assertEqual(self.data["inputs"][case]["sources"], names)
            current = self.data["packing"][case]
            for k in (*bench.base, *compare.PREVIOUS):
                self.assertEqual(
                    current[k]["archive_bytes"], self.last["packing"][case][k]["archive_bytes"]
                )
            for k in compare.CURRENT:
                plan = self.data["plans"][case][k]
                self.assertEqual(plan["routes"], current[k]["routes"])
                self.assertEqual(
                    sum(current[k]["chosen_codecs"].values()), current[k]["solid_groups"]
                )
                self.assertEqual(plan["trials"].keys(), plan["routes"].keys())
                for trial in plan["trials"].values():
                    self.assertTrue(trial["round_trip"])
                    self.assertLessEqual(trial["probe_bytes"], 384 << 10)
                    self.assertTrue(all(r["ns"] > 0 for r in trial["trials"]))

    def check_trials(self, case, key, raw, summary):
        rows = [r for r in raw if r["key"] == key and r["case"] == case]
        self.assertEqual(sorted(r["iteration"] for r in rows), [1, 2, 3])
        self.assertTrue(all(r["verified"] for r in rows))
        times = [r["restore_s"] for r in rows]
        size = self.data["packing"][case][key.split("_")[0]]["archive_bytes"]
        count = self.data["inputs"][case]["total"]
        self.assertTrue(all(r["archive_bytes"] == size for r in rows))
        self.assertEqual(summary["archive_bytes"], size)
        self.assertEqual(summary["restore_s"], statistics.median(times))
        self.assertEqual(summary["min_s"], min(times))
        self.assertEqual(summary["max_s"], max(times))
        self.assertAlmostEqual(summary["mib_s"], count / bench.M / statistics.median(times))
        self.assertAlmostEqual(summary["stored_pct"], size * 100 / count)
        if key not in (*bench.base, *compare.PREVIOUS):
            prefix = "stream_" if key.endswith("_stream") else "native_"
            groups = self.data["packing"][case][key.split("_")[0]]["solid_groups"]
            for r in rows:
                self.assertTrue(
                    all(k.startswith(prefix) or k == "raw" for k in r["decoder_counts"])
                )
                self.assertEqual(sum(r["decoder_counts"].values()), groups)

    def test_timings_and_totals(self):
        primary = compare.methods([*bench.base, *compare.CURRENT], True, False)
        all_keys = compare.methods([*bench.base, *compare.CURRENT], True, True)
        self.assertCountEqual(self.data["primary_methods"], primary)
        self.assertCountEqual(self.data["totals"], all_keys)
        raw = self.data["restore_runs"]
        self.assertEqual(len(raw), 240)
        for key in all_keys:
            records = []
            for case in bench.SOURCES:
                result = self.data["summary"][case][key]
                self.check_trials(case, key, raw, result)
                records.append(result)
            total = self.data["totals"][key]
            size = sum(r["archive_bytes"] for r in records)
            elapsed = sum(r["restore_s"] for r in records)
            count = sum(r["bytes_in"] for r in records)
            self.assertEqual(count, 1297263073)
            self.assertEqual(total["archive_bytes"], size)
            self.assertAlmostEqual(total["stored_pct"], 100 * size / count)
            self.assertAlmostEqual(total["restore_s"], elapsed)
            self.assertAlmostEqual(total["mib_s"], count / bench.M / elapsed)

    def test_independent_controls(self):
        serial = self.data["serial_runs"]
        self.assertEqual(len(serial), 12)
        self.assertTrue(all(r["max_in_flight"] == 1 for r in serial))
        for k in compare.CURRENT:
            for suffix in ("_serial", "_serial_stream"):
                key = k + suffix
                self.check_trials("enwik9", key, serial, self.data["serial_summary"][key])
        peaks = self.data["isolated_peak_runs"]
        self.assertEqual(len(peaks), 16)
        for r in peaks:
            self.assertTrue(r["verified"])
            group = self.data["summary"][r["case"]][r["key"]]
            self.assertEqual(group["peak_mib"], r["peak_working_set_bytes"] / bench.M)
        checks = self.data["compatibility_runs"]
        self.assertTrue(all(r["verified"] for r in checks))
        self.assertCountEqual(
            [(r["case"], r["key"]) for r in checks],
            [
                (c, k + suffix)
                for c in bench.SOURCES
                for k in compare.CURRENT
                for suffix in ("_old", "_pure")
            ],
        )
        current = rules.kernels
        self.assertIsNone(compare.portable_reader().solid.rules.kernels)
        self.assertIs(rules.kernels, current)

    def test_csv(self):
        with (RESULTS / "public-0.9.csv").open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 100)
        for row in rows:
            case, key = row["case"], row["key"]
            if case == "ALL":
                record = self.data["totals"][key]
            elif "_serial" in key:
                record = self.data["serial_summary"][key]
            else:
                record = self.data["summary"][case][key]
            self.assertEqual(int(row["archive_bytes"]), record["archive_bytes"])
            for field in ("stored_pct", "restore_s", "mib_s"):
                self.assertAlmostEqual(float(row[field]), record[field], delta=1e-6)

    def test_reproduction_aggregate(self):
        raw = self.data["restore_runs"]
        sizes = {c: row["total"] for c, row in self.data["inputs"].items()}
        keys = list(self.data["totals"])
        values = compare.aggregate(raw, sizes, keys, 3)
        for k, summary in values.items():
            for field, v in summary.items():
                self.assertEqual(v, self.data["totals"][k][field])
        for bad in (raw[1:], raw + [raw[0]], [dict(raw[0], verified=False), *raw[1:]]):
            with self.assertRaises(ValueError):
                compare.aggregate(bad, sizes, keys, 3)

    def test_posthoc_legacy_reader_comparison(self):
        rows = self.data["followup_runs"]
        self.assertEqual(len(rows), 9)
        for key in ("aca8", "aca8_new", "aca8_new_stream"):
            result = self.data["followup_summary"][key]
            self.check_trials("enwik9", key, rows, result)
            self.assertEqual(
                result["archive_bytes"], self.data["packing"]["enwik9"]["aca8"]["archive_bytes"]
            )
