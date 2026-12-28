"""Replay the calculations in the 0.11 comparison without the downloads."""

import csv
import json
import statistics
import unittest

from examples import compare_performance as perf
from tests.test_results09 import RESULTS


class Results11(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((RESULTS / "public-0.11.json").read_bytes())

    def test_inputs_and_archive_sizes(self):
        old = json.loads((RESULTS / "public-0.10.json").read_bytes())
        self.assertEqual(self.data["version"], "0.11.0")
        self.assertEqual(self.data["inputs"], old["inputs"])
        self.assertEqual(self.data["sources"], old["sources"])
        self.assertEqual(self.data["historical_xz9e"], old["totals"]["xz9e"]["archive_bytes"])
        self.assertEqual(self.data["historical_fit10"], old["totals"]["fit10"]["archive_bytes"])
        for c, k in perf.jobs():
            p = self.data["packing"][c][k]
            self.assertEqual(p["programs"], old["plans"][c]["aca10"]["programs"])
            self.assertEqual(sum(p["codecs"].values()), p["solid_groups"])
            self.assertEqual(p["raw_bytes"], self.data["inputs"][c]["total"])
        text = self.data["packing"]["enwik9"]
        self.assertEqual(text["aca10"]["sha256"], text["aca11"]["sha256"])
        self.assertEqual(text["aca11"]["skipped"], 8)
        self.assertEqual(text["text96"]["solid_groups"], 10)
        self.assertEqual(self.data["packing"]["sqlite"]["aca11"]["codecs"], {"lzma2-page": 4})

    def test_restore_matrix(self):
        values = self.data["restore_runs"]
        cross = self.data["cross_runs"]
        self.assertEqual((len(values), len(cross)), (72, 12))
        self.assertEqual([(x["case"], x["key"]) for x in cross], perf.jobs())
        self.assertEqual(perf.combine(values), self.data["summary"])
        for r in values + cross:
            p = self.data["packing"][r["case"]][r["key"]]
            self.assertEqual(p["archive_bytes"], r["archive_bytes"])
            self.assertTrue(r["verified"])
            self.assertEqual(r["workers"], 4 if r["memory_mib"] == 512 else 8)
            self.assertLessEqual(r["in_flight"], r["workers"])
            self.assertIn(r["publish_retries"], range(6))
            self.assertEqual(sum(r["decoder_counts"].values()), p["solid_groups"])
            self.assertEqual(
                r["reader"] == "aca10", (r["key"] in ("aca10", "deep10")) != (r["iteration"] == 0)
            )
            self.assertTrue(all(k == "raw" or k.startswith("native_") for k in r["decoder_counts"]))
            self.assertAlmostEqual(r["mib_s"], r["bytes_in"] / 1048576 / r["restore_s"])

    def test_combined_speed_and_csv(self):
        summary = self.data["summary"]
        for r in summary:
            if r["case"] not in ("ALL", "WITHOUT_ENWIK9"):
                continue
            n = stored = 0
            seconds = 0.0
            for c in self.data["inputs"]:
                if c == "enwik9" and r["case"] == "WITHOUT_ENWIK9":
                    continue
                key = r["profile"]
                if key == "mix10":
                    key = "deep10" if c == "sqlite" else "aca10"
                if key == "mix96":
                    key = "text96" if c == "enwik9" else "aca11"
                runs = [
                    a
                    for a in self.data["restore_runs"]
                    if a["case"] == c and a["key"] == key and a["memory_mib"] == r["memory_mib"]
                ]
                self.assertEqual(len(runs), 3)
                n += self.data["inputs"][c]["total"]
                stored += self.data["packing"][c][key]["archive_bytes"]
                seconds += statistics.median(q["restore_s"] for q in runs)
            self.assertEqual((n, stored), (r["bytes_in"], r["archive_bytes"]))
            self.assertAlmostEqual(n / 1048576 / seconds, r["mib_s"])
            self.assertAlmostEqual(100 * stored / n, r["stored_pct"])
        with (RESULTS / "public-0.11.csv").open(encoding="utf-8-sig", newline="") as f:
            table = list(csv.DictReader(f))
        self.assertEqual(len(table), 56)
        for item, row in zip(table, summary, strict=True):
            for k, v in row.items():
                if type(v) is float:
                    self.assertAlmostEqual(float(item[k]), v, delta=1e-7)
                else:
                    self.assertEqual(item[k], str(v))

    def test_group_encoder(self):
        probes = self.data["encode_check"]
        self.assertEqual(len(probes), 6)
        self.assertEqual(len({x["payload_sha256"] for x in probes}), 1)
        for k in ("aca10", "aca11"):
            group = [x for x in probes if x["key"] == k]
            self.assertEqual([x["iteration"] for x in group], [1, 2, 3])
            self.assertTrue(
                all(
                    x["verified"] and x["bytes_in"] == 16 * 1048576 and x["encode_s"] > 0
                    for x in group
                )
            )
            self.assertEqual(len({x["payload_sha256"] for x in group}), 1)

    def test_paired_reads(self):
        pairs = self.data["paired_runs"]
        self.assertEqual(len(pairs), 24)
        self.assertEqual(
            [(r["iteration"], r["memory_mib"], r["reader"]) for r in pairs], list(perf.pair_order())
        )
        self.assertTrue(
            all(r["verified"] and r["case"] == "enwik9" and r["key"] == "aca10" for r in pairs)
        )
        for budget in (512, 1280):
            rows = [q for q in pairs if q["memory_mib"] == budget]
            self.assertEqual(len(rows), 12)
            self.assertEqual(len({q["archive_bytes"] for q in rows}), 1)
            self.assertEqual(sum(q["reader"] == "aca11" for q in rows[::2]), 3)
            self.assertEqual(sum(q["reader"] == "aca10" for q in rows[1::2]), 3)

    def test_grouped_output_uses_one_handle_for_batches(self):
        for r in self.data["restore_runs"] + self.data["cross_runs"] + self.data["paired_runs"]:
            expected = (
                r["case"] == "enwik9"
                and r["reader"] == "aca11"
                and (r["memory_mib"] == 512 or r["key"] == "text96")
            )
            self.assertEqual(r["shared_output"], expected)
        pre = self.data["pre_shared_output"]
        self.assertEqual((len(pre["restore_runs"]), len(pre["paired_runs"])), (72, 24))
        self.assertEqual(pre["summary"], perf.combine(pre["restore_runs"]))
