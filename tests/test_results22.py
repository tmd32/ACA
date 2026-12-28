"""Recompute the five 0.22 comparisons, both readers and all compatibility trials."""

import copy
import csv
import hashlib
import json
import statistics
import unittest
from pathlib import Path

from examples import compare_units as bench
from examples import unit_dashboard as dashboard
from examples import unit_digests, unit_inputs

DOCS = Path(__file__).resolve().parents[1] / "docs"
RESULTS = DOCS / "results"
STAMP = "3b76ef77380e7fc9fd47ea6ab02329fc4b5cfcc47ccfdbcde1c53df3890c480d"


class UnitEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((RESULTS / "public-0.22.json").read_bytes())
        cls.previous = json.loads((RESULTS / "public-0.21.json").read_bytes())
        cls.data = dashboard.snapshot(cls.doc)

    def test_frozen_study(self):
        stamp = self.doc["frozen"]
        original = json.dumps(stamp, ensure_ascii=False, indent=2).encode()
        self.assertEqual(hashlib.sha256(original).hexdigest(), STAMP)
        self.assertEqual(self.doc["freeze_sha256"], STAMP)
        self.assertEqual(len(stamp["components"]), 74)
        self.assertEqual(stamp["previous"], self.previous["machine"]["reader_kernel_sha256"])
        self.assertEqual(stamp["native"], self.doc["machine"]["reader_kernel_sha256"])
        self.assertEqual(stamp["previous"], self.doc["machine"]["reference_kernel_sha256"])
        self.assertEqual(stamp["comparison"], self.doc["machine"]["corpus_zstd_kernel_sha256"])
        self.assertEqual(stamp["options"], {key: bench.options(key) for key in dashboard.ACA})
        for g in bench.SUITES:
            planned = stamp["suites"][g]
            measured = self.doc[g]
            for name in ("cases", "methods"):
                self.assertEqual(planned[name], measured[name])
            self.assertEqual(planned["rounds"], measured["files"]["rounds"])
            self.assertEqual(planned["rounds"], measured["memory"]["rounds"])
        self.assertEqual(stamp["definition"], {k: list(v) for k, v in unit_inputs.CORPORA.items()})
        self.assertEqual(
            stamp["sources"], {name: urls[0] for name, urls in unit_inputs.sources().items()}
        )

    def test_derived_inputs_and_shared_originals(self):
        for g in unit_inputs.GROUPS:
            section = self.doc[g]
            self.assertEqual(len(section["sources"]), len(unit_inputs.cases(g)))
            for k in unit_inputs.cases(g):
                name = unit_inputs.name(k, g)
                c = unit_inputs.case(k, g)
                src = section["sources"][name]
                size, sha = unit_digests.FILES[g][k]
                self.assertEqual(
                    (src["case"], src["suite"], src["key"], src["size"], src["sha256"]),
                    (c, g, k, size, sha),
                )
                row = section["inputs"][c]
                self.assertEqual(
                    (row["total"], row["sources"], row["files"]), (size, {name: sha}, 1)
                )
                if g == "arrays":
                    self.assertNotIn("url", src)
                else:
                    filename, project, order = unit_inputs.PAIRS[k]
                    self.assertEqual(
                        (src["download_bytes"], src["download_sha256"], src["sentences"]),
                        unit_digests.TREEBANKS[k],
                    )
                    self.assertEqual(
                        (src["filename"], src["project"], src["order"]), (filename, project, order)
                    )
                    self.assertEqual(src["url"], unit_inputs.sources()[filename][0])

    def test_archive_inventory_and_reuse(self):
        archived = existing = 0
        repeats = set()
        for g in bench.SUITES:
            section = self.doc[g]
            if g in ("macro", "prior"):
                prev = self.previous["macro" if g == "macro" else "text"]
                self.assertEqual(section["inputs"], prev["inputs"])
                self.assertEqual(section["sources"], prev["sources"])
            for c in section["cases"]:
                raw = section["inputs"][c]["total"]
                for k, item in section["packing"][c].items():
                    archived += 1
                    if item["existing"]:
                        existing += 1
                        old = prev["packing"][c][k]
                        for field in ("archive_bytes", "archive_sha256", "pack_s"):
                            self.assertEqual(item[field], old[field])
                    if item.get("repeated_after_logging_failure"):
                        repeats.add((c, k))
                    if k in dashboard.ACA:
                        self.assertEqual(item["logical_bytes"], raw)
                        self.assertEqual(
                            item["unique_bytes"]
                            + item["chunk_shared_bytes"]
                            + item["exact_shared_bytes"],
                            raw,
                        )
        self.assertEqual((archived, existing), (545, 105))
        self.assertEqual(repeats, {("enwik9", "deep22"), ("kaist", "aca22"), ("silesia", "deep22")})

    def test_trial_count_and_per_case_median(self):
        totals = {"files": 0, "memory": 0, "same_files": 0, "same_memory": 0, "controls": 0}
        for g in bench.SUITES:
            section = self.doc[g]
            totals["controls"] += len(section["controls"])
            for mode in ("files", "memory"):
                totals[mode] += len(section[mode]["restore_runs"])
                if g != "macro":
                    totals["same_" + mode] += len(section["same_archive"][mode]["restore_runs"])
                for c in section["cases"]:
                    for measured in (mode, "same_" + mode) if g != "macro" else (mode,):
                        for item in self.data[g][measured][c].values():
                            self.assertEqual(item[2], statistics.median(item[3]))
        self.assertEqual(
            totals, dict(files=4685, memory=4685, same_files=630, same_memory=630, controls=320)
        )
        self.assertEqual(
            self.doc["protocol"]["measurements"],
            dict(
                full_file_trials=4685,
                memory_controls=4685,
                same_archive_files=630,
                same_archive_memory=630,
                compatibility=320,
            ),
        )

    def test_offline_page_and_complete_csv(self):
        self.assertEqual(dashboard.page(self.doc), (DOCS / "PUBLIC-0.22.html").read_text("utf-8"))
        with (RESULTS / "public-0.22.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        expected = set()
        for g in bench.SUITES:
            for tag in ("files", "memory", "same_files", "same_memory"):
                for c, counts in self.data[g].get(tag, {}).items():
                    for k in counts:
                        expected.add((g, tag, c, k))
        self.assertEqual(len(rows), 1402)
        for row in rows:
            g = row["suite"]
            same = row["same_archive_reader"]
            c = row["dataset"]
            mode = ("same_" if same else "") + row["mode"]
            if same:
                self.assertEqual(row["method"], "aca21")
            k = same or row["method"]
            expected.remove((g, mode, c, k))
            raw, n, elapsed, times = self.data[g][mode][c][k]
            self.assertEqual(int(row["rounds"]), len(times))
            self.assertEqual((int(row["input_bytes"]), int(row["archive_bytes"])), (raw, n))
            self.assertEqual(row["percent_of_input"], f"{100 * n / raw:.6f}")
            self.assertEqual(row["median_or_sum_seconds"], f"{elapsed:.9f}")
            self.assertEqual(row["mib_s"], f"{raw / (1 << 20) / elapsed:.6f}")
        self.assertFalse(expected)

    def test_reject_relabelled_or_inconsistent_results(self):
        original = self.doc["utf16"]
        protocol = bench.study("utf16")
        for key, value in (
            ("archive_sha256", "00" * 32),
            ("archive_key", "aca22"),
            ("key", "fast21"),
            ("reader", "wrong"),
            ("verified", False),
            ("archive_bytes", 0),
        ):
            section = copy.deepcopy(original)
            section["same_archive"]["memory"]["restore_runs"][0][key] = value
            with self.assertRaises(ValueError):
                dashboard._results(section, "utf16", protocol, "memory", same=True)
        section = copy.deepcopy(original)
        section["controls"][-1]["decoder_counts"]["native_units16_zstd"] = 1
        with self.assertRaises(ValueError):
            dashboard._compatibility(section, protocol.cases)
        section = copy.deepcopy(original)
        direct = next(x for x in section["files"]["restore_runs"] if x["key"] == "raw9e")
        direct["reader"] = "tar"
        with self.assertRaises(ValueError):
            dashboard._results(section, "utf16", protocol, "files")
        section = copy.deepcopy(original)
        section["packing"]["wkkt"]["deep22"]["existing"] = True
        with self.assertRaises(ValueError):
            dashboard._identity(section, "utf16", protocol)
