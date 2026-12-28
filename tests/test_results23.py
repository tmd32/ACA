"""Recompute the eight 0.23 comparisons, both readers and all compatibility trials."""

import copy
import csv
import hashlib
import json
import statistics
import unittest
from pathlib import Path

from examples import compare_planes as bench
from examples import plane_dashboard as dashboard
from examples import plane_digests, plane_inputs
from examples import unit_dashboard as shared

DOCS = Path(__file__).resolve().parents[1] / "docs"
RESULTS = DOCS / "results"
STAMP = "34d22a8c97043865c6b217ff1c1cf83fccc6928f444036c788e7cd9d2e128de1"


class PlaneEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((RESULTS / "public-0.23.json").read_bytes())
        cls.previous = json.loads((RESULTS / "public-0.22.json").read_bytes())
        cls.data = dashboard.snapshot(cls.doc)

    def test_frozen_study(self):
        stamp = self.doc["frozen"]
        original = json.dumps(stamp, ensure_ascii=False, indent=2).encode()
        self.assertEqual(hashlib.sha256(original).hexdigest(), STAMP)
        self.assertEqual(self.doc["freeze_sha256"], STAMP)
        self.assertEqual(len(stamp["components"]), 81)
        self.assertEqual(stamp["tiles"], list(plane_inputs.TILES))
        self.assertEqual(stamp["previous"], self.previous["machine"]["reader_kernel_sha256"])
        self.assertEqual(stamp["native"], self.doc["machine"]["reader_kernel_sha256"])
        self.assertEqual(stamp["previous"], self.doc["machine"]["reference_kernel_sha256"])
        self.assertEqual(stamp["comparison"], self.doc["machine"]["corpus_zstd_kernel_sha256"])
        self.assertEqual(stamp["options"], {key: bench.options(key) for key in dashboard.ACA})
        self.assertEqual(
            stamp["reference"],
            hashlib.sha256((RESULTS / "public-0.22.json").read_bytes()).hexdigest(),
        )
        for g in bench.SUITES:
            planned = stamp["suites"][g]
            measured = self.doc[g]
            for name in ("cases", "methods"):
                self.assertEqual(planned[name], measured[name])
            self.assertEqual(planned["rounds"], measured["files"]["rounds"])
            self.assertEqual(planned["rounds"], measured["memory"]["rounds"])
        self.assertEqual(stamp["definition"], {k: list(v) for k, v in plane_inputs.TEXTS.items()})
        self.assertEqual(
            stamp["sources"], {name: urls[0] for name, urls in plane_inputs.sources().items()}
        )

    def test_derived_inputs_and_shared_originals(self):
        for g in plane_inputs.GROUPS:
            section = self.doc[g]
            self.assertEqual(len(section["sources"]), len(plane_inputs.cases(g)))
            for k in plane_inputs.cases(g):
                name = plane_inputs.name(k, g)
                c = plane_inputs.case(k, g)
                src = section["sources"][name]
                size, sha = plane_digests.FILES[g][k]
                self.assertEqual(
                    (src["case"], src["suite"], src["key"], src["size"], src["sha256"]),
                    (c, g, k, size, sha),
                )
                row = section["inputs"][c]
                self.assertEqual(
                    (row["total"], row["sources"], row["files"]), (size, {name: sha}, 1)
                )
                if g == "terrain":
                    self.assertEqual(src["samples"] * 2, size)
                    self.assertEqual(src["samples"], 3601**2)
                    self.assertEqual(src["filename"], k + ".hgt.gz")
                    self.assertEqual(
                        (src["download_bytes"], src["download_sha256"]), plane_digests.GZIP[k]
                    )
                else:
                    project, code, order, bound = plane_inputs.TEXTS[k]
                    self.assertEqual(
                        (src["download_bytes"], src["download_sha256"], src["sentences"]),
                        plane_digests.TREEBANKS[k],
                    )
                    self.assertEqual(
                        (src["project"], src["order"], src["limit_kib"], src["split"]),
                        (project, order, bound, "dev"),
                    )
                    self.assertEqual(src["filename"], code + "-ud-dev.conllu")
                    short8 = plane_digests.FILES["short8"][k][0]
                    self.assertLessEqual(short8, bound * 1024)
                    short16 = plane_digests.FILES["short16"][k][0]
                    self.assertEqual(short16 % 2, 0)
                    self.assertGreaterEqual(3 * (short16 - 2), 2 * short8)
                    self.assertLessEqual(short16, 2 * short8 + 2)
                self.assertEqual(src["url"], plane_inputs.sources()[src["filename"]][0])

    def test_archive_inventory_and_reuse(self):
        archived = existing = 0
        repeats = set()
        for g in bench.SUITES:
            section = self.doc[g]
            if g not in plane_inputs.GROUPS:
                prev = self.previous[g]
                self.assertEqual(section["inputs"], prev["inputs"])
                self.assertEqual(section["sources"], prev["sources"])
            for c in section["cases"]:
                raw = section["inputs"][c]["total"]
                for k, item in section["packing"][c].items():
                    archived += 1
                    self.assertEqual(
                        item["existing"], g not in plane_inputs.GROUPS and k not in bench.CURRENT
                    )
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
        self.assertEqual((archived, existing), (909, 385))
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
            totals, dict(files=7961, memory=7961, same_files=1098, same_memory=1098, controls=528)
        )
        self.assertEqual(
            self.doc["protocol"]["measurements"],
            dict(
                full_file_trials=7961,
                memory_controls=7961,
                same_archive_files=1098,
                same_archive_memory=1098,
                compatibility=528,
            ),
        )

    def test_offline_page_and_complete_csv(self):
        self.assertEqual(dashboard.page(self.doc), (DOCS / "PUBLIC-0.23.html").read_text("utf-8"))
        with (RESULTS / "public-0.23.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        expected = set()
        for g in bench.SUITES:
            for tag in ("files", "memory", "same_files", "same_memory"):
                for c, counts in self.data[g].get(tag, {}).items():
                    for k in counts:
                        expected.add((g, tag, c, k))
        self.assertEqual(len(rows), 2330)
        for row in rows:
            g = row["suite"]
            same = row["same_archive_reader"]
            c = row["dataset"]
            mode = ("same_" if same else "") + row["mode"]
            if same:
                self.assertEqual(row["method"], "aca22")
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
        original = self.doc["short16"]
        protocol = bench.study("short16")
        for key, value in (
            ("archive_sha256", "00" * 32),
            ("archive_key", "aca23"),
            ("key", "fast22"),
            ("reader", "wrong"),
            ("verified", False),
            ("archive_bytes", 0),
        ):
            section = copy.deepcopy(original)
            section["same_archive"]["memory"]["restore_runs"][0][key] = value
            with self.assertRaises(ValueError):
                shared._results(section, "short16", protocol, "memory", same=True)
        section = copy.deepcopy(original)
        section["controls"][-1]["decoder_counts"]["native_alphabets_zstd"] = 1
        with self.assertRaises(ValueError):
            shared._compatibility(section, protocol.cases, bench)
        section = copy.deepcopy(original)
        direct = next(x for x in section["files"]["restore_runs"] if x["key"] == "raw9e")
        direct["reader"] = "tar"
        with self.assertRaises(ValueError):
            shared._results(section, "short16", protocol, "files")
        section = copy.deepcopy(original)
        section["packing"]["pkak"]["deep23"]["existing"] = True
        with self.assertRaises(ValueError):
            shared._identity(section, "short16", protocol, driver=bench, ac20=True)
