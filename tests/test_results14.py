"""Recompute AC11 totals from each audited extraction, without downloading inputs."""

import csv
import itertools
import json
import unittest

from aca import fit
from examples import compare_optimized as bench
from tests.test_results09 import RESULTS


class Results14(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((RESULTS / "public-0.14.json").read_bytes())
        cls.prior = json.loads((RESULTS / "public-0.13.json").read_bytes())

    def check_trials(self, phase, cases, keys, count, workers=4):
        self.assertEqual(phase["rounds"], count)
        rows = phase["restore_runs"]
        self.assertEqual(bench.combine(rows, cases, keys, count), phase["summary"])
        self.assertEqual(
            [(x["case"], x["key"], x["iteration"]) for x in rows],
            [(c, k, i) for i in range(1, count + 1) for c, k in bench.schedule(i, cases, keys)],
        )
        if "selection" in phase:
            files = phase["selection"]["outputs"]
        else:
            files = phase.get("packing", self.data["packing"])
        for r in rows:
            case, key = r["case"], r["key"]
            p = files[case][key]
            info = phase["input"] if case == "snapshots" else self.data["inputs"][case]
            self.assertTrue(r["verified"])
            self.assertEqual(r["bytes_in"], info["total"])
            self.assertEqual(r["archive_bytes"], p["archive_bytes"])
            self.assertRegex(p["archive_sha256"], "^[0-9a-f]{64}$")
            self.assertAlmostEqual(r["mib_s"] * r["restore_s"], r["bytes_in"] / (1 << 20))
            if key in bench.EXTERNAL:
                self.assertEqual((r["reader"], r["workers"], r["memory_mib"]), ("tar", None, None))
            else:
                reader = "aca13" if key in bench.OLD_READERS else "aca14"
                self.assertEqual(
                    (r["reader"], r["workers"], r["memory_mib"]), (reader, workers, 512)
                )
                self.assertEqual(sum(r["decoder_counts"].values()), p["solid_groups"])
                self.assertLessEqual(r["max_in_flight"], workers)

    def test_primary_series(self):
        x = self.data
        self.assertEqual(x["version"], "0.14.0")
        self.assertEqual(x["reference"], self.prior["version"])
        self.assertEqual(x["inputs"], self.prior["inputs"])
        self.assertEqual(x["sources"], self.prior["sources"])
        keys = (*bench.PRIMARY, *bench.PROFILES)
        self.check_trials(x, bench.CASES, keys, 7)
        self.check_trials(x["one_group_worker"], bench.CASES, ("aca13", "aca14"), 3, 1)
        excluded = [r for r in x["restore_runs"] if r["case"] != "enwik9"]
        self.assertEqual(x["excluding_enwik9"], bench.combine(excluded, bench.CASES[1:], keys, 7))
        for case, packs in x["packing"].items():
            for k in ("aca13", "aca14", "fast14", "deep14"):
                p = packs[k]
                self.assertEqual(p["logical_bytes"], x["inputs"][case]["total"])
                self.assertEqual(p["solid_groups"], sum(p["chosen_codecs"].values()))
                self.assertEqual(p["features"], ["records", "schema", "predict"])
                self.assertEqual(p["optimize"], k != "aca13")
                self.assertEqual(p["deep"], k == "deep14")
                self.assertEqual(p["sample_limit_bytes"], 3 << 20)
                self.assertEqual(p["evolve"], 3)
                self.assertGreater(p["pack_s"], 0)
            old = self.prior["packing"][case]["aca13"]
            self.assertEqual(packs["aca13"]["archive_bytes"], old["archive_bytes"])
            self.assertEqual(packs["aca13"]["programs"], old["programs"])
            self.assertEqual(packs["aca14"]["programs"], old["programs"])
            self.assertLess(packs["aca14"]["archive_bytes"], packs["xz9e"]["archive_bytes"])
            self.assertFalse(any("lzma" in k for k in packs["fast14"]["solid_methods"]))
        self.assertEqual(x["summary"]["aca14"]["bytes_in"], 1297263073)
        self.assertEqual(x["summary"]["aca14"]["archive_bytes"], 257904217)
        self.assertEqual(x["summary"]["xz9e"]["archive_bytes"], 269910144)

    def test_other_snapshots_and_controls(self):
        s = self.data["snapshots"]
        self.check_trials(s, ("snapshots",), bench.VERSION_KEYS, 7)
        self.assertEqual(s["input"]["files"], 2872)
        for version, (_, sha) in bench.SNAPSHOTS.items():
            self.assertEqual(s["input"]["sources"][version]["sha256"], sha)
        p = s["packing"]["snapshots"]
        for k in ("aca13", "aca14", "no_predict14"):
            self.assertEqual(p[k]["group_mib"], 8)
            self.assertEqual(p[k]["sample_limit_bytes"], 2 << 20)
        self.assertEqual(p["default14"]["group_mib"], 96)
        self.assertEqual(p["default13"]["group_mib"], 128)
        self.assertEqual(p["no_predict14"]["routes"], p["aca14"]["routes"])
        self.assertFalse(p["no_predict14"]["predictions"])
        self.assertFalse(p["default14"]["predictions"].get("blocks"))
        self.assertEqual(p["aca14"]["predictions"]["prefix_blocks"], 185)
        self.assertEqual(p["aca14"]["predictions"]["changed_lengths"], 177)
        self.assertLess(p["aca14"]["archive_bytes"], p["no_predict14"]["archive_bytes"])
        self.assertLess(p["default14"]["archive_bytes"], p["aca14"]["archive_bytes"])

    def test_cross_version_and_python(self):
        for group, key, reader in (
            ("cross_runs", "aca13", "aca14"),
            ("portable", "aca14", "portable14"),
        ):
            rows = self.data[group]
            self.assertCountEqual([r["case"] for r in rows], (*bench.CASES, "snapshots"))
            for row in rows:
                self.assertEqual((row["key"], row["reader"], row["iteration"]), (key, reader, 0))
                self.assertTrue(row["verified"])
                case = row["case"]
                main = self.data["snapshots"] if case == "snapshots" else self.data
                p = main["packing"][case][key]
                self.assertEqual(p["archive_bytes"], row["archive_bytes"])
                if group == "portable":
                    self.assertFalse(any(k.startswith("native_") for k in row["decoder_counts"]))
                    self.assertEqual(p["archive_sha256"], row["archive_sha256"])

    def test_budget(self):
        item = self.data["budget"]
        self.check_trials(item, bench.CASES, ("serial14", "parallel14"), 7)
        result = item["selection"]
        self.assertTrue(result["verified"])
        self.assertEqual(result["max_bytes"], 256000000)
        self.assertEqual(item["summary"]["parallel14"]["archive_bytes"], result["archive_bytes"])
        self.assertEqual((result["group_workers"], result["memory_mib"]), (4, 512))
        self.assertLessEqual(result["scheduled_estimate_ns"], result["serial_choice_estimate_ns"])
        rows = result["choices"]
        serial = [dict(r, picked=i) for r, i in zip(rows, result["serial_picks"], strict=True)]
        self.assertEqual(
            sum(x["picked"] != y["picked"] for x, y in zip(rows, serial, strict=True)),
            result["changed_groups"],
        )
        for key, picks, field in (
            ("parallel14", rows, "scheduled_estimate_ns"),
            ("serial14", serial, "serial_choice_estimate_ns"),
        ):
            size = result["fixed_bytes"] + sum(r["sizes"][r["picked"]] for r in picks)
            self.assertEqual(item["summary"][key]["archive_bytes"], size)
            self.assertLessEqual(size, result["max_bytes"])
            self.assertEqual(fit._estimate(picks, 4, 512 << 20), result[field])

    def test_csv(self):
        raw = (RESULTS / "public-0.14.csv").read_bytes()
        self.assertNotIn(b"\r", raw)
        rows = list(csv.DictReader(raw.decode().splitlines()))
        series = {
            "main": (self.data, (*bench.CASES, "all", "without_enwik9")),
            "one_group_worker": (self.data["one_group_worker"], (*bench.CASES, "all")),
            "snapshots": (self.data["snapshots"], ("snapshots",)),
            "budget": (self.data["budget"], (*bench.CASES, "all")),
        }
        expected = [
            (label, case, k)
            for label, (section, cases) in series.items()
            for case, k in itertools.product(cases, section["summary"])
        ]
        self.assertCountEqual([(r["series"], r["case"], r["key"]) for r in rows], expected)
        for row in rows:
            section = series[row["series"]][0]
            record = section["summary"][row["key"]]
            if row["case"] == "without_enwik9":
                record = self.data["excluding_enwik9"][row["key"]]
            elif row["case"] != "all":
                record = record["cases"][row["case"]]
            self.assertEqual(int(row["input_bytes"]), record["bytes_in"])
            self.assertEqual(int(row["archive_bytes"]), record["archive_bytes"])
            self.assertAlmostEqual(float(row["restore_mib_s"]), record["mib_s"], places=5)
            seconds = record.get("median_s", record.get("sum_medians_s"))
            self.assertAlmostEqual(float(row["restore_s"]), seconds, places=8)
            self.assertAlmostEqual(
                float(row["archive_pct"]),
                100 * record["archive_bytes"] / record["bytes_in"],
                places=5,
            )
            self.assertEqual(int(row["rounds"]), section["rounds"])
            if "packing" in section:
                relevant = record.get("cases", {row["case"]: record})
                duration = sum(section["packing"][c][row["key"]]["pack_s"] for c in relevant)
                self.assertAlmostEqual(float(row["pack_s"]), duration, places=5)
            else:
                self.assertEqual(row["pack_s"], "")
            self.assertEqual(row["checks_passed"], "true")
