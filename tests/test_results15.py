"""Recompute the 0.15 public figures from the published trial records."""

import csv
import itertools
import json
import statistics
import unittest
from pathlib import Path

from examples import compare_tables as runner
from examples import public_dashboard, table_study

ROOT = Path(__file__).resolve().parents[1] / "docs" / "results"


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / "public-0.15.json").read_bytes()
        cls.doc = json.loads(cls.raw)
        cls.tables = cls.doc["tables"]
        cls.classic = cls.doc["classic"]
        cls.old = json.loads((ROOT / "public-0.14.json").read_bytes())

    def test_sources_and_separate_groups(self):
        self.assertEqual(self.doc["version"], "0.15.0")
        self.assertEqual(self.doc["reference"], "0.14.0")
        self.assertEqual(self.classic["inputs"], self.old["inputs"])
        self.assertEqual(self.classic["sources"], self.old["sources"])
        self.assertEqual(tuple(self.classic["cases"]), runner.previous.CASES)
        self.assertEqual(self.tables["cases"], self.tables["development"] + self.tables["holdout"])
        self.assertEqual(self.tables["holdout"], ["air", "flights"])
        self.assertEqual(self.tables["frozen"]["test"], self.tables["holdout"])
        self.assertEqual(
            self.tables["frozen"]["native"], self.doc["machine"]["reader_kernel_sha256"]
        )
        self.assertEqual(
            self.doc["machine"]["reference_kernel_sha256"],
            self.old["machine"]["reader_kernel_sha256"],
        )
        self.assertEqual(tuple(self.tables["cases"]), runner.CASES)
        for c, (name, sha) in runner.FILES.items():
            source = self.tables["inputs"][c]
            self.assertEqual((source["name"], source["sha256"]), (name, sha))
            self.assertTrue(source["url"].startswith("https://"))
            self.assertGreater(source["size"], 0)
            self.assertRegex(source["download_sha256"], "^[a-f0-9]{64}$")
        self.assertNotIn(b"\\\\Users\\\\", self.raw)
        self.assertNotIn(b"AppData", self.raw)

    def test_timed_runs_and_subsets(self):
        protocol = self.doc["protocol"]["measurements"]
        files = memory = 0
        for sec, mode, rounds in (
            (self.tables, "files", 9),
            (self.tables, "memory", 9),
            (self.classic, "files", 7),
        ):
            cases, methods = sec["cases"], sec["methods"]
            series = sec[mode]
            self.assertEqual(series["rounds"], rounds)
            rows = series["restore_runs"]
            schedule = [
                (i, c, k)
                for i in range(1, rounds + 1)
                for c, k in runner.previous.schedule(i, cases, methods)
            ]
            self.assertEqual([(r["iteration"], r["case"], r["key"]) for r in rows], schedule)
            if mode == "files":
                files += len(rows)
            else:
                memory += len(rows)
            for r in rows:
                self.assertTrue(r["verified"])
                self.assertLess(r["restore_s"], 1000)
                self.assertGreater(r["restore_s"], 0)
                self.assertAlmostEqual(r["mib_s"], r["bytes_in"] / 2**20 / r["restore_s"])
                pack = sec["packing"][r["case"]][r["key"]]
                self.assertEqual(r["archive_bytes"], pack["archive_bytes"])
                self.assertRegex(pack["archive_sha256"], "^[0-9a-f]{64}$")
                sample = sec["inputs"][r["case"]]
                self.assertEqual(r["bytes_in"], sample.get("total", sample.get("size")))
                if mode == "memory":
                    self.assertEqual(r["workers"], 1)
                elif r["key"] in runner.previous.EXTERNAL:
                    self.assertEqual(r["reader"], "tar")
                else:
                    self.assertEqual(r["reader"], "aca14" if r["key"] == "aca14" else "aca15")
                    self.assertEqual(r["workers"], 4)
                    self.assertEqual(r["memory_mib"], 512)
                    self.assertEqual(sum(r["decoder_counts"].values()), pack["solid_groups"])

            def compute(subset, rows=rows, methods=methods, rounds=rounds):
                return runner.previous.combine(
                    [r for r in rows if r["case"] in subset], subset, methods, rounds
                )

            self.assertEqual(series["summary"], compute(cases))
            if sec is self.tables:
                for group in ("development", "holdout"):
                    self.assertEqual(series[group], compute(sec[group]))
            else:
                self.assertEqual(
                    series["excluding_enwik9"], compute([k for k in cases if k != "enwik9"])
                )
        self.assertEqual((files, memory), (391, 216))
        self.assertEqual(
            (protocol["full_file_trials"], protocol["memory_controls"]), (files, memory)
        )

    def test_classic_reference_identity(self):
        for c, k in itertools.product(self.classic["cases"], runner.PRIMARY):
            if k == "aca15":
                continue
            a = self.old["packing"][c][k]
            b = self.classic["packing"][c][k]
            for field in ("archive_bytes", "archive_sha256"):
                self.assertEqual(a[field], b[field])
        record = self.classic["packing"]["silesia"]["aca15"]["optimization_trials"]["tagged"]
        self.assertEqual(record["mixed_groups"], record["selected_groups"])
        self.assertGreater(record["saved_vs_previous_bytes"], 0)

    def test_full_and_portable_controls(self):
        count = 0
        for suite in self.tables, self.classic:
            requested = {(c, "aca14", "aca15") for c in suite["cases"]}
            if suite is self.tables:
                requested |= {(c, "aca15", "portable15") for c in suite["cases"]}
            rows = suite["controls"]
            self.assertEqual(requested, {(r["case"], r["key"], r["reader"]) for r in rows})
            self.assertEqual(len(rows), len(requested))
            for r in rows:
                self.assertEqual(
                    r["archive_bytes"], suite["packing"][r["case"]][r["key"]]["archive_bytes"]
                )
                self.assertTrue(r["verified"])
                if r["reader"] == "portable15":
                    self.assertTrue(all(not k.startswith("native_") for k in r["decoder_counts"]))
                count += 1
        self.assertEqual(count, self.doc["protocol"]["measurements"]["compatibility"])
        self.assertEqual(count, 13)

    def test_steps_and_gates(self):
        inputs = self.tables["inputs"]
        actual = self.tables["packing"]
        self.assertEqual(self.tables["stages"], list(table_study.STAGES))
        self.assertEqual(set(self.tables["study"]), set(self.tables["development"]))
        for c, run in self.tables["study"].items():
            frames = run["groups"]
            self.assertEqual(len(frames), actual[c]["aca15"]["solid_groups"])
            self.assertEqual(sum(r["bytes_in"] for r in frames), inputs[c]["size"])
            for row in frames:
                self.assertEqual(row["recorded"], row["payloads"]["sparse"])
                self.assertLessEqual(max(row["payloads"].values()), row["payloads"]["raw"])
            for key in self.tables["stages"]:
                self.assertEqual(run["payloads"][key], sum(r["payloads"][key] for r in frames))
            self.assertEqual(
                run["payloads"]["sparse"] + run["fixed_bytes"], actual[c]["aca15"]["archive_bytes"]
            )
        for c, info in self.tables["probes"].items():
            probe = info["probe"]
            self.assertLessEqual(probe["sample_bytes"], 192 * 1024)
            self.assertEqual(
                probe["selected"], probe["table_bytes"] * 10 <= probe["control_bytes"] * 9
            )
            self.assertEqual(info["kind"] == "table", probe["selected"])
            self.assertEqual(
                next(iter(actual[c]["aca15"]["routes"].values()))["kind"], info["kind"]
            )
        self.assertFalse(self.tables["probes"]["flights"]["probe"]["selected"])
        self.assertTrue(self.tables["probes"]["air"]["probe"]["selected"])
        for c, name in (("weather", "keyed_columns"), ("power", "related_columns")):
            self.assertGreater(actual[c]["aca15"]["optimization_trials"]["table"][name], 0)

    def test_csv_reproduces_summaries(self):
        with (ROOT / "public-0.15.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        unique = set()
        for row in rows:
            label, mode, case, k = (row[x] for x in ("suite", "mode", "dataset", "method"))
            unique.add((label, mode, case, k))
            report = self.doc[label][mode]
            if case == "all":
                value = report["summary"][k]
            elif case in ("development", "holdout", "excluding_enwik9"):
                value = report[case][k]
            else:
                value = report["summary"][k]["cases"][case]
            self.assertEqual(int(row["rounds"]), report["rounds"])
            self.assertEqual(int(row["input_bytes"]), value["bytes_in"])
            self.assertEqual(int(row["archive_bytes"]), value["archive_bytes"])
            self.assertAlmostEqual(
                float(row["percent_of_input"]),
                100 * value["archive_bytes"] / value["bytes_in"],
                places=5,
            )
            self.assertAlmostEqual(float(row["mib_s"]), value["mib_s"], places=5)
            self.assertAlmostEqual(
                float(row["median_or_sum_seconds"]),
                value.get("median_s", value.get("sum_medians_s")),
                places=8,
            )
        self.assertEqual(len(rows), len(unique))
        self.assertEqual(len(rows), 119)

    def test_pilots_are_separate(self):
        runs = self.doc["silesia_experiments"]
        num = 0
        for stage, field in (("delay", "strategy"), ("reuse", "reuse")):
            pilot = runs[stage]
            groups = {}
            for r in pilot["runs"]:
                self.assertTrue(r["verified"])
                groups.setdefault(r["key"] + "/" + str(r[field]), []).append(r["mib_s"])
                num += 1
            self.assertEqual({k: statistics.median(v) for k, v in groups.items()}, pilot["medians"])
        order = runs["physical_order"]
        self.assertEqual(
            order["summary"],
            runner.previous.combine(order["rows"], ["silesia"], tuple(order["summary"]), 9),
        )
        num += len(order["rows"])
        self.assertEqual(num, self.doc["protocol"]["measurements"]["separate_pilots"])

    def test_offline_dashboard(self):
        page = public_dashboard.page(self.doc)
        live = (ROOT.parent / "PUBLIC-0.15.html").read_text(encoding="utf8")
        self.assertEqual(page, live)
        self.assertNotIn("__ACA_REPORT__", page)
        self.assertNotIn("<script src", page)
        self.assertNotIn("https:", page)
        self.assertIn("default-src 'none'", page)
        payload = json.loads(page.split('id="evidence">')[1].split("</script>")[0])
        for suite, value in (("tables", self.tables), ("classic", self.classic)):
            for mode, cases in payload[suite].items():
                self.assertEqual(set(cases["all"]), set(value["methods"]))
                for name in ["all", *value["cases"]]:
                    for key, cell in cases[name].items():
                        orig = value[mode]["summary"][key]
                        src = orig if name == "all" else orig["cases"][name]
                        self.assertEqual(cell["size"], src["archive_bytes"])
                        self.assertEqual(cell["raw"], src["bytes_in"])
                        self.assertEqual(cell["speed"], src["mib_s"])
                        self.assertEqual(len(cell["rounds"]), value[mode]["rounds"])
        for name, series in payload["study"].items():
            self.assertEqual(len(series), len(table_study.STAGES))
            self.assertEqual(series[-1], payload["tables"]["files"][name]["aca15"]["size"])

    def test_dashboard_rejects_invalid_evidence(self):
        with self.assertRaises(ValueError):
            public_dashboard.snapshot({"version": "0.10.0"})
        doc = json.loads(self.raw)
        doc["classic"]["files"]["restore_runs"][7]["verified"] = False
        with self.assertRaises(ValueError):
            public_dashboard.snapshot(doc)
        doc = json.loads(self.raw)
        doc["tables"]["files"]["summary"]["aca15"]["archive_bytes"] += 1
        with self.assertRaises(ValueError):
            public_dashboard.snapshot(doc)
