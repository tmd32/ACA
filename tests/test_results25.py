"""Verify numeric field evidence and the offline ACA 0.25 comparison."""

import copy
import csv
import hashlib
import json
import statistics
import unittest
from pathlib import Path

from examples import compare_fields as bench
from examples import field_dashboard as dashboard
from examples import field_digests, field_inputs, field_synthetic
from examples import unit_dashboard as shared

DOCS = Path(__file__).resolve().parents[1] / "docs"
RESULTS = DOCS / "results"
STAMP = "25dc09e6c4a5316bedeae37601221e3ab16c0fef597c41fa466c8adba1363aba"
REGISTRATION = "35c2b66d885cff517e60bdbec95e3ab500c7d89b75a810da091ab7614db2c6e8"


class FieldEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((RESULTS / "public-0.25.json").read_bytes())
        cls.previous = json.loads((RESULTS / "public-0.24.json").read_bytes())
        cls.terrain = json.loads((RESULTS / "public-0.23.json").read_bytes())["terrain"]
        cls.data = dashboard.snapshot(cls.doc)

    def test_frozen_study(self):
        stamp = self.doc["frozen"]
        original = json.dumps(stamp, ensure_ascii=False, indent=2).encode()
        self.assertEqual(hashlib.sha256(original).hexdigest(), STAMP)
        self.assertEqual(self.doc["freeze_sha256"], STAMP)
        self.assertEqual(len(stamp["components"]), 96)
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
                "terrain_reference",
                "input_meta",
            }
        }
        raw = json.dumps(spec, indent=2).encode()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), REGISTRATION)
        self.assertEqual(stamp["seed"], field_synthetic.SEED)
        self.assertEqual(stamp["generated"], field_digests.GENERATED)
        self.assertEqual(
            stamp["terrain_reference"],
            hashlib.sha256((RESULTS / "public-0.23.json").read_bytes()).hexdigest(),
        )
        self.assertEqual(len(stamp["input_meta"]), 19)
        self.assertEqual(stamp["previous"], self.previous["machine"]["reader_kernel_sha256"])
        self.assertEqual(stamp["native"], self.doc["machine"]["reader_kernel_sha256"])
        self.assertEqual(stamp["previous"], self.doc["machine"]["reference_kernel_sha256"])
        self.assertEqual(stamp["comparison"], self.doc["machine"]["corpus_zstd_kernel_sha256"])
        self.assertEqual(
            stamp["reference"],
            hashlib.sha256((RESULTS / "public-0.24.json").read_bytes()).hexdigest(),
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
                c: dict(
                    suite=g,
                    path=path,
                    shape=shape,
                    size=size,
                    sha256=h,
                    manifest=list(field_inputs.SOURCES[g]),
                    urls=list(field_inputs.location(g, c)),
                )
                for g, items in field_inputs.FIELDS.items()
                for c, (path, shape, size, h) in items.items()
            },
        )
        for case, group in stamp["suites"]["macro"]["per_case"].items():
            for label, settings in group.items():
                opts = bench.corpus_options(case, label)
                if "propose" in opts:
                    fn = opts["propose"]
                    opts["propose"] = [fn.func.__module__, fn.func.__qualname__, case]
                self.assertEqual(settings, opts)

    def test_published_inputs(self):
        n = count = 0
        for suite in field_inputs.FIELDS:
            for case, record in self.doc[suite]["inputs"].items():
                n += record["total"]
                count += 1
                spec = self.doc["frozen"]["sources"][case]
                self.assertEqual(record["total"], spec["size"])
                self.assertEqual(self.doc[suite]["sources"][case], spec)
        self.assertEqual((count, n), (9, 299456352))
        self.assertEqual(
            sum(d["total"] for d in self.doc["generated"]["inputs"].values()), 10485767
        )
        self.assertEqual(self.doc["generated"]["sources"]["files"], field_digests.GENERATED)

    def test_archive_inventory_and_reuse(self):
        archived = existing = 0
        repeats = set()
        for g in bench.SUITES:
            section = self.doc[g]
            if g in ("terrain", "history", "macro"):
                prev = self.terrain if g == "terrain" else self.previous[g]
                self.assertEqual(section["inputs"], prev["inputs"])
                self.assertEqual(section["sources"], prev["sources"])
            for c in section["cases"]:
                raw = section["inputs"][c]["total"]
                for k, item in section["packing"][c].items():
                    archived += 1
                    self.assertEqual(
                        item["existing"],
                        g in ("macro", "history")
                        and k not in bench.CURRENT
                        or g == "terrain"
                        and k not in dashboard.ACA,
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
        self.assertEqual((archived, existing), (471, 113))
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
            totals, dict(files=4019, memory=4019, same_files=558, same_memory=558, controls=288)
        )
        self.assertEqual(
            self.doc["protocol"]["measurements"],
            dict(
                full_file_trials=4019,
                memory_controls=4019,
                same_archive_files=558,
                same_archive_memory=558,
                compatibility=288,
            ),
        )

    def test_offline_page_and_complete_csv(self):
        self.assertEqual(dashboard.page(self.doc), (DOCS / "PUBLIC-0.25.html").read_text("utf-8"))
        with (RESULTS / "public-0.25.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        expected = set()
        for g in bench.SUITES:
            for tag in ("files", "memory", "same_files", "same_memory"):
                for c, counts in self.data[g].get(tag, {}).items():
                    for k in counts:
                        expected.add((g, tag, c, k))
        self.assertEqual(len(rows), 1370)
        for row in rows:
            g = row["suite"]
            same = row["same_archive_reader"]
            c = row["dataset"]
            mode = ("same_" if same else "") + row["mode"]
            if same:
                self.assertEqual(row["method"], "aca24")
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
        original = self.doc["fp64"]
        protocol = bench.study("fp64")
        for key, value in (
            ("archive_sha256", "00" * 32),
            ("archive_key", "aca25"),
            ("key", "fast24"),
            ("reader", "wrong"),
            ("verified", False),
            ("archive_bytes", 0),
        ):
            section = copy.deepcopy(original)
            section["same_archive"]["memory"]["restore_runs"][0][key] = value
            with self.assertRaises(ValueError):
                shared._results(section, "fp64", protocol, "memory", same=True)
        section = copy.deepcopy(original)
        section["controls"][-1]["decoder_counts"]["native_precision_ans"] = 1
        with self.assertRaises(ValueError):
            shared._compatibility(section, protocol.cases, bench)
        section = copy.deepcopy(original)
        direct = next(x for x in section["files"]["restore_runs"] if x["key"] == "raw9e")
        direct["reader"] = "tar"
        with self.assertRaises(ValueError):
            shared._results(section, "fp64", protocol, "files")
        section = copy.deepcopy(original)
        section["packing"]["dpot"]["deep25"]["existing"] = True
        with self.assertRaises(ValueError):
            dashboard._identity(section, "fp64", protocol)

        section = copy.deepcopy(original)
        old = section["packing"]["pot0"]["aca24"]
        old["optimization_trials"]["precision"] = {"tried_groups": 1}
        with self.assertRaises(ValueError):
            dashboard._identity(section, "fp64", protocol)
        section = copy.deepcopy(original)
        section["packing"]["dpot"]["deep25"]["optimization_trials"]["precision"] = {
            "selected_groups": 999
        }
        with self.assertRaises(ValueError):
            dashboard._identity(section, "fp64", protocol)
        section = copy.deepcopy(original)
        section["memory"]["large_fields"]["deep25"]["mib_s"] = 0
        with self.assertRaises(ValueError):
            shared._results(
                section, "fp64", protocol, "memory", subsets={"large_fields": protocol.cases[:2]}
            )
