"""Verify version-history evidence and the offline ACA 0.24 comparison."""

import copy
import csv
import hashlib
import json
import statistics
import unittest
from pathlib import Path

from examples import compare_edits as bench
from examples import edit_dashboard as dashboard
from examples import history_digests, history_inputs, history_synthetic
from examples import unit_dashboard as shared

DOCS = Path(__file__).resolve().parents[1] / "docs"
RESULTS = DOCS / "results"
STAMP = "23f71729a90845d445982643a08ac7dab2b7340cb271697bdbebd77702084966"
REGISTRATION = "70684cbed44910ada8525c10936df5473d2f03bfda76941edd3c4c5089e17783"


class EditEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((RESULTS / "public-0.24.json").read_bytes())
        cls.previous = json.loads((RESULTS / "public-0.23.json").read_bytes())
        cls.data = dashboard.snapshot(cls.doc)

    def test_frozen_study(self):
        stamp = self.doc["frozen"]
        original = json.dumps(stamp, ensure_ascii=False, indent=2).encode()
        self.assertEqual(hashlib.sha256(original).hexdigest(), STAMP)
        self.assertEqual(self.doc["freeze_sha256"], STAMP)
        self.assertEqual(len(stamp["components"]), 88)
        self.assertEqual(stamp["registration_sha256"], REGISTRATION)
        spec = {
            k: v
            for k, v in stamp.items()
            if k
            not in {
                "registration_sha256",
                "native",
                "previous",
                "reference",
                "comparison",
                "pinned_input_sha256",
            }
        }
        raw = json.dumps(spec, indent=2).encode()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), REGISTRATION)
        self.assertEqual(stamp["seed"], history_synthetic.SEED)
        self.assertEqual(stamp["copies"], history_synthetic.COPIES)
        self.assertEqual(stamp["target_bytes"], history_synthetic.SIZE)
        self.assertEqual(
            stamp["pinned_input_sha256"],
            hashlib.sha256(
                Path(history_digests.__file__).read_bytes().replace(b"\r\n", b"\n")
            ).hexdigest(),
        )

        self.assertEqual(stamp["previous"], self.previous["machine"]["reader_kernel_sha256"])
        self.assertEqual(stamp["native"], self.doc["machine"]["reader_kernel_sha256"])
        self.assertEqual(stamp["previous"], self.doc["machine"]["reference_kernel_sha256"])
        self.assertEqual(stamp["comparison"], self.doc["machine"]["corpus_zstd_kernel_sha256"])
        self.assertEqual(
            stamp["reference"],
            hashlib.sha256((RESULTS / "public-0.23.json").read_bytes()).hexdigest(),
        )
        for g in bench.SUITES:
            planned = stamp["suites"][g]
            measured = self.doc[g]
            for name in ("cases", "methods"):
                self.assertEqual(planned[name], measured[name])
            self.assertEqual(planned["rounds"], measured["files"]["rounds"])
            self.assertEqual(planned["rounds"], measured["memory"]["rounds"])
            self.assertEqual(
                planned["options"], {k: bench.study(g).options(k) for k in dashboard.ACA}
            )
        self.assertEqual(
            stamp["sources"],
            {
                name: list(urls)
                for c, vs in history_inputs.RELEASES.items()
                for v in vs
                for name, urls in [history_inputs.location(c, v)]
            },
        )

    def test_version_inputs(self):
        self.assertEqual(self.doc["frames"]["inputs"], self.doc["history"]["inputs"])
        inputs = self.doc["history"]["sources"]
        self.assertEqual(len(inputs), 20)
        self.assertEqual(
            {k: [v["size"], v["sha256"]] for k, v in inputs.items()}, history_digests.DOWNLOADS
        )
        for name, source in inputs.items():
            self.assertIn(source["source"], self.doc["frozen"]["sources"][name])
        all_counts = []
        for g in ("history", "generated"):
            group = self.doc[g]
            count = total = 0
            for name in group["cases"]:
                record = group["inputs"][name]
                m = history_digests.FILES[name]
                self.assertEqual(record["sources"], {k: v[1] for k, v in m.items()})
                self.assertEqual(record["files"], len(m))
                count += len(m)
                total += record["total"]
            all_counts.append((count, total))
        self.assertEqual([k[0] for k in all_counts], [284, 40])
        self.assertEqual(sum(k[1] for k in all_counts), 96006942)

    def test_archive_inventory_and_reuse(self):
        archived = existing = 0
        repeats = set()
        for g in bench.SUITES:
            section = self.doc[g]
            if g in ("frames", "macro"):
                prev = self.doc["history"] if g == "frames" else self.previous[g]
                self.assertEqual(section["inputs"], prev["inputs"])
                self.assertEqual(section["sources"], prev["sources"])
            for c in section["cases"]:
                raw = section["inputs"][c]["total"]
                for k, item in section["packing"][c].items():
                    archived += 1
                    self.assertEqual(
                        item["existing"],
                        g == "macro"
                        and k not in bench.CURRENT
                        or g == "frames"
                        and k in bench.base.EXTERNAL,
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
                            + item["exact_shared_bytes"]
                            + item["predictions"].get("logical_bytes", 0),
                            raw,
                        )
        self.assertEqual((archived, existing), (275, 53))
        self.assertFalse(repeats)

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
            totals, dict(files=2255, memory=2255, same_files=360, same_memory=360, controls=200)
        )
        self.assertEqual(
            self.doc["protocol"]["measurements"],
            dict(
                full_file_trials=2255,
                memory_controls=2255,
                same_archive_files=360,
                same_archive_memory=360,
                compatibility=200,
            ),
        )

    def test_offline_page_and_complete_csv(self):
        self.assertEqual(dashboard.page(self.doc), (DOCS / "PUBLIC-0.24.html").read_text("utf-8"))
        with (RESULTS / "public-0.24.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        expected = set()
        for g in bench.SUITES:
            for tag in ("files", "memory", "same_files", "same_memory"):
                for c, counts in self.data[g].get(tag, {}).items():
                    for k in counts:
                        expected.add((g, tag, c, k))
        self.assertEqual(len(rows), 818)
        for row in rows:
            g = row["suite"]
            same = row["same_archive_reader"]
            c = row["dataset"]
            mode = ("same_" if same else "") + row["mode"]
            if same:
                self.assertEqual(row["method"], "aca23")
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
        original = self.doc["history"]
        protocol = bench.study("history")
        for key, value in (
            ("archive_sha256", "00" * 32),
            ("archive_key", "aca24"),
            ("key", "fast23"),
            ("reader", "wrong"),
            ("verified", False),
            ("archive_bytes", 0),
        ):
            section = copy.deepcopy(original)
            section["same_archive"]["memory"]["restore_runs"][0][key] = value
            with self.assertRaises(ValueError):
                shared._results(section, "history", protocol, "memory", same=True)
        section = copy.deepcopy(original)
        section["controls"][-1]["decoder_counts"]["native_edits_group"] = 1
        with self.assertRaises(ValueError):
            shared._compatibility(section, protocol.cases, bench)
        section = copy.deepcopy(original)
        direct = next(x for x in section["files"]["restore_runs"] if x["key"] == "xz9e")
        direct["reader"] = "xz"
        with self.assertRaises(ValueError):
            shared._results(section, "history", protocol, "files")
        section = copy.deepcopy(original)
        section["packing"]["amalgamation"]["deep24"]["existing"] = True
        with self.assertRaises(ValueError):
            dashboard._identity(section, "history", protocol)

        section = copy.deepcopy(original)
        old = section["packing"]["icudata"]["aca23"]
        old["predictions"]["edit_blocks"] = 1
        with self.assertRaises(ValueError):
            dashboard._identity(section, "history", protocol)
        section = copy.deepcopy(original)
        section["packing"]["ucd"]["deep24"]["optimization_trials"]["edits"] = {"blocks": 2345}
        with self.assertRaises(ValueError):
            dashboard._identity(section, "history", protocol)
        section = copy.deepcopy(original)
        section["memory"]["excluding_gzipzones"]["deep24"]["mib_s"] = 0
        with self.assertRaises(ValueError):
            shared._results(
                section,
                "history",
                protocol,
                "memory",
                subsets={"excluding_gzipzones": protocol.cases[:-1]},
            )
