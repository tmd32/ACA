"""Recompute both 0.21 result sets and verify the frozen study and offline report."""

import copy
import csv
import hashlib
import json
import math
import statistics
import unittest
from pathlib import Path

from examples import compare_phrases as bench
from examples import fetch_texts, text_inputs
from examples import phrase_dashboard as dashboard

ROOT = Path(__file__).resolve().parents[1] / "docs"
RESULTS = ROOT / "results"
FREEZE = "5b548fa722aeb059b100f01f8d778a14f1837d8937588b2faaf512f411dd0d4c"


class PhraseEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((RESULTS / "public-0.21.json").read_bytes())
        cls.snap = dashboard.snapshot(cls.report)

    def test_precommitment_and_downloads(self):
        old = json.loads((RESULTS / "public-0.20.json").read_bytes())
        study = self.report["frozen"]
        # Reproduce the Windows planning file, including the original line endings.
        original = json.dumps(study, indent=2, ensure_ascii=False).replace("\n", "\r\n").encode()
        self.assertEqual(hashlib.sha256(original).hexdigest(), FREEZE)
        self.assertEqual(self.report["freeze_sha256"], FREEZE)
        self.assertEqual(study["test"], list(bench.HOLDOUT))
        self.assertEqual(study["train"], list(bench.DEVELOPMENT))
        self.assertEqual(study["prior_cases"], list(bench.CORPORA))
        self.assertEqual(study["methods"], list(bench.PRIMARY))
        self.assertEqual(study["options"], {k: bench.options(k) for k in dashboard.NATIVE})
        machine = self.report["machine"]
        self.assertEqual(study["native"], machine["reader_kernel_sha256"])
        self.assertEqual(study["previous"], machine["reference_kernel_sha256"])
        self.assertEqual(study["previous"], old["machine"]["reader_kernel_sha256"])
        data = self.report["text"]
        self.assertEqual(len(data["sources"]), 10)
        for key, (name, n, digest) in text_inputs.FILES.items():
            entry = data["inputs"][key]
            src = data["sources"][name]
            self.assertEqual((src["name"], src["size"], src["sha256"]), (name, n, digest))
            self.assertEqual(
                (entry["total"], entry["files"], entry["sources"]), (n, 1, {name: digest})
            )
            if key in text_inputs.TREEBANKS:
                downloaded, size, expected, sentences = text_inputs.TREEBANKS[key]
                self.assertEqual(src["url"], fetch_texts.sources()[downloaded][0])
                self.assertEqual(src["sentences"], sentences)
                self.assertEqual([src["treebank"], src["code"]], study["texts"][key])
                self.assertTrue(src["url"].endswith("/" + study["release"] + "/" + downloaded))
            else:
                _, size, expected = text_inputs.LARGE
                self.assertEqual(src["checked"], list(fetch_texts.LARGE))
                self.assertEqual(src["member"], study["large"][key])
            self.assertEqual((src["download_size"], src["download_sha256"]), (size, expected))

    def test_matching_external_archives_and_source_bytes(self):
        prior = json.loads((RESULTS / "public-0.14.json").read_bytes())
        macro = self.report["macro"]
        self.assertEqual(macro["sources"], prior["sources"])
        self.assertEqual(sum(x["total"] for x in macro["inputs"].values()), 1297263073)
        for case, d in macro["inputs"].items():
            for k, v in prior["inputs"][case].items():
                self.assertEqual(d[k], v)
            for key in bench.base.EXTERNAL:
                old = prior["packing"][case][key]
                new = macro["packing"][case][key]
                self.assertEqual(new["archive_sha256"], old["archive_sha256"])
                self.assertEqual(new["archive_bytes"], old["archive_bytes"])
        for group in ("macro", "text"):
            data = self.report[group]
            for case, rows in data["packing"].items():
                entry = data["inputs"][case]
                self.assertRegex(entry["tar_sha256"], "^[0-9a-f]{64}$")
                self.assertLess(entry["total"], entry["tar_bytes"])
                for k, rec in rows.items():
                    self.assertTrue(math.isfinite(rec["pack_s"]) and rec["pack_s"] > 0)
                    if k in dashboard.NATIVE:
                        self.assertEqual(rec["logical_bytes"], entry["total"])
                        self.assertFalse(rec.get("dictionary_count", 0))
                        self.assertFalse(rec.get("predictions", {}).get("blocks", 0))
                        self.assertEqual(
                            rec["unique_bytes"]
                            + rec["exact_shared_bytes"]
                            + rec["chunk_shared_bytes"],
                            entry["total"],
                        )

    def test_offline_and_csv(self):
        self.assertEqual(
            dashboard.page(self.report), (ROOT / "PUBLIC-0.21.html").read_text("utf-8")
        )
        with (RESULTS / "public-0.21.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 400)
        expected = set()
        files = memory = controls = 0
        for group in ("macro", "text"):
            data = self.report[group]
            controls += len(data["controls"])
            files += len(data["files"]["restore_runs"])
            memory += len(data["memory"]["restore_runs"])
            for mode in ("files", "memory"):
                flat = self.snap[group][mode]
                for ds, profiles in flat.items():
                    for k, (n, size, seconds, times) in profiles.items():
                        self.assertGreater(n, 0)
                        self.assertGreater(size, 0)
                        self.assertEqual(len(times), data[mode]["rounds"])
                        if ds in data["cases"]:
                            self.assertEqual(seconds, statistics.median(times))
                        expected.add((group, mode, ds, k))
        self.assertEqual((files, memory, controls), (1150, 1150, 105))
        for item in rows:
            group, mode, ds, k = (item[f] for f in ("suite", "mode", "dataset", "method"))
            expected.remove((group, mode, ds, k))
            n, size, seconds, times = self.snap[group][mode][ds][k]
            self.assertEqual(int(item["rounds"]), len(times))
            self.assertEqual(int(item["input_bytes"]), n)
            self.assertEqual(int(item["archive_bytes"]), size)
            self.assertEqual(item["median_or_sum_seconds"], f"{seconds:.9f}")
            self.assertEqual(item["percent_of_input"], f"{100 * size / n:.6f}")
            self.assertEqual(item["mib_s"], f"{n / (1 << 20) / seconds:.6f}")
        self.assertFalse(expected)

    def test_reject_relabelled_or_mismatched_results(self):
        for section, part, change in (
            ("text", "memory", {"restore_s": 0.0}),
            ("macro", "files", {"iteration": 0}),
            ("text", "files", {"verified": False}),
            ("macro", "memory", {"workers": 4}),
            ("text", "memory", {"archive_bytes": 123}),
        ):
            report = copy.deepcopy(self.report)
            report[section][part]["restore_runs"][0].update(change)
            with self.assertRaises(ValueError):
                dashboard.snapshot(report)
        altered = copy.deepcopy(self.report)
        altered["text"]["controls"][0]["archive_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            dashboard.snapshot(altered)
