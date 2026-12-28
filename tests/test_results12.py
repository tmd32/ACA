"""Recompute ACA 0.12 tables and check the comparisons without retaining the corpora."""

import csv
import json
import statistics
import unittest

from examples import compare_cost as perf
from tests.test_results09 import RESULTS


class Results12(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((RESULTS / "public-0.12.json").read_bytes())

    def test_pinned_inputs_and_candidates(self):
        old = json.loads((RESULTS / "public-0.11.json").read_bytes())
        self.assertEqual(self.data["version"], "0.12.0")
        self.assertEqual(self.data["reference"], old["version"])
        for key in ("inputs", "sources", "historical_xz9e"):
            self.assertEqual(self.data[key], old[key])
        for c, k in perf.jobs():
            p = self.data["packing"][c][k]
            self.assertEqual(p["programs"], old["packing"][c]["aca11"]["programs"])
            self.assertEqual(p["raw_bytes"], self.data["inputs"][c]["total"])
            self.assertEqual(p["solid_groups"], len(p["groups"]))
            self.assertEqual(p["solid_groups"], sum(p["codecs"].values()))
            self.assertGreater(p["archive_bytes"], sum(g["stored_bytes"] for g in p["groups"]))
            if k == perf.NEW:
                for family, stats in p["profile"].items():
                    trial = stats["route_trial"]
                    self.assertTrue(trial["round_trip"])
                    setup = p["routes"][family]["setup_ns_mib"]
                    n = stats["logical_bytes"]
                    probe = trial["probe_bytes"]
                    for candidate in trial["trials"]:
                        self.assertEqual(
                            candidate["estimated_ns"],
                            (n * candidate["ns"] + probe - 1) // probe + setup * n // perf.bench.M,
                        )
                        self.assertEqual(
                            candidate["estimated_bytes"],
                            (n * candidate["bytes"] + probe - 1) // probe,
                        )
        for c in ("cpython", "enwik9"):
            p = self.data["packing"][c]
            self.assertEqual(p["aca11"]["sha256"], p["aca12"]["sha256"])

    def test_balance_and_decisions(self):
        db = self.data["packing"]["sqlite"]
        old, new = ([g["raw_bytes"] for g in db[k]["groups"]] for k in perf.VERSIONS)
        self.assertEqual(sum(old), sum(new))
        self.assertEqual(len(new), 4)
        self.assertLess(max(new), max(old))
        self.assertGreater(min(new), min(old))
        self.assertEqual(max(new), db["aca12"]["routes"]["ext.sqlite"]["split_kib"] * 1024)
        self.assertEqual(db["aca12"]["cost_trials"]["groups"], 4)
        cldr = self.data["packing"]["cldr"]["aca12"]
        self.assertGreater(cldr["routes"]["ext.json"]["setup_ns_mib"], 0)
        self.assertEqual(cldr["cost_trials"]["groups"], 1)
        self.assertEqual(cldr["codecs"], {"lzma2-text": 1})

    def test_schedule_and_cross_reads(self):
        rows = self.data["restore_runs"]
        cross = self.data["cross_runs"]
        self.assertEqual((len(rows), len(cross)), (100, 10))
        self.assertEqual([(r["case"], r["key"]) for r in cross], perf.jobs())
        self.assertEqual(perf.combine(rows), self.data["summary"])
        for a, b in zip(rows[::2], rows[1::2], strict=True):
            self.assertNotEqual(a["key"], b["key"])
            for name in ("case", "memory_mib", "iteration", "bytes_in"):
                self.assertEqual(a[name], b[name])
        for r in rows + cross:
            p = self.data["packing"][r["case"]][r["key"]]
            self.assertTrue(r["verified"])
            self.assertEqual(r["reader"] != r["key"], r["iteration"] == 0)
            self.assertEqual(
                r["parallel_setup"], r["reader"] == perf.NEW and r["case"] in ("cldr", "cpython")
            )
            self.assertEqual(r["archive_bytes"], p["archive_bytes"])
            self.assertEqual(sum(r["decoder_counts"].values()), p["solid_groups"])
            self.assertEqual(r["workers"], 4 if r["memory_mib"] == 512 else 8)
            self.assertTrue(1 <= r["in_flight"] <= r["workers"])
            self.assertAlmostEqual(r["mib_s"], p["raw_bytes"] / perf.bench.M / r["restore_s"])

    def test_aggregates_and_csv(self):
        rows = self.data["restore_runs"]
        summary = self.data["summary"]
        self.assertEqual(len(summary), 32)
        for rec in summary:
            if rec["case"] in self.data["inputs"]:
                continue
            n = size = 0
            seconds = 0.0
            for c in self.data["inputs"]:
                if (rec["case"] == "SMALL_FILES" and c not in ("cldr", "cpython")) or (
                    rec["case"] == "WITHOUT_ENWIK9" and c == "enwik9"
                ):
                    continue
                runs = [
                    r["restore_s"]
                    for r in rows
                    if r["case"] == c
                    and r["memory_mib"] == rec["memory_mib"]
                    and r["key"] == rec["key"]
                ]
                self.assertEqual(len(runs), 5)
                seconds += statistics.median(runs)
                n += self.data["inputs"][c]["total"]
                size += self.data["packing"][c][rec["key"]]["archive_bytes"]
            self.assertEqual((n, size), (rec["bytes_in"], rec["archive_bytes"]))
            self.assertAlmostEqual(n / perf.bench.M / seconds, rec["mib_s"])
            self.assertAlmostEqual(size * 100 / n, rec["stored_pct"])
        with (RESULTS / "public-0.12.csv").open(encoding="utf-8-sig", newline="") as f:
            for rec, r in zip(summary, csv.DictReader(f), strict=True):
                for key, value in rec.items():
                    self.assertEqual(str(value), r[key])
