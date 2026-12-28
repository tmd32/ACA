"""Verify package evidence and the offline ACA 0.26 comparison."""

import copy
import csv
import hashlib
import json
import statistics
import unittest
from pathlib import Path

from examples import archive_digests, archive_synthetic, package_inputs
from examples import compare_packages as bench
from examples import package_dashboard as dashboard
from examples import unit_dashboard as shared

DOCS = Path(__file__).resolve().parents[1] / "docs"
RESULTS = DOCS / "results"
STAMP = "62677eda873ed333223693c64987c38a35f035c68538f1ae4cd94cd15afbb5e2"
REGISTRATION = "a847cb58d70bff87075a6e2fae8792c1b1394691815a7136e62d091b339eaca4"


class PackageEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((RESULTS / "public-0.26.json").read_bytes())
        cls.previous = json.loads((RESULTS / "public-0.25.json").read_bytes())
        cls.texts = json.loads((RESULTS / "public-0.23.json").read_bytes())
        cls.data = dashboard.snapshot(cls.doc)

    def test_frozen_study(self):
        stamp = self.doc["frozen"]
        original = json.dumps(stamp, ensure_ascii=False, indent=2).encode()
        self.assertEqual(hashlib.sha256(original).hexdigest(), STAMP)
        self.assertEqual(self.doc["freeze_sha256"], STAMP)
        self.assertEqual(len(stamp["components"]), 102)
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
                "short_reference",
                "input_meta",
            }
        }
        raw = json.dumps(spec, indent=2).encode()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), REGISTRATION)
        self.assertEqual(stamp["seed"], archive_synthetic.SEED)
        self.assertEqual(stamp["generated"], archive_digests.FILES)
        self.assertEqual(
            stamp["short_reference"],
            hashlib.sha256((RESULTS / "public-0.23.json").read_bytes()).hexdigest(),
        )
        self.assertEqual(len(stamp["input_meta"]), 65)
        self.assertEqual(stamp["previous"], self.previous["machine"]["reader_kernel_sha256"])
        self.assertEqual(stamp["native"], self.doc["machine"]["reader_kernel_sha256"])
        self.assertEqual(stamp["previous"], self.doc["machine"]["reference_kernel_sha256"])
        self.assertEqual(stamp["comparison"], self.doc["machine"]["corpus_zstd_kernel_sha256"])
        self.assertEqual(
            stamp["reference"],
            hashlib.sha256((RESULTS / "public-0.25.json").read_bytes()).hexdigest(),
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
        self.assertEqual(stamp["sources"], package_inputs.singles())
        self.assertEqual(
            stamp["metadata"], "50d2b01394ce6adb938deb0957b6e873636a9625ad1b3b5079a042a617a72ec5"
        )
        for case, group in stamp["suites"]["macro"]["per_case"].items():
            for label, settings in group.items():
                opts = bench.corpus_options(case, label)
                if "propose" in opts:
                    fn = opts["propose"]
                    opts["propose"] = [fn.func.__module__, fn.func.__qualname__, case]
                self.assertEqual(settings, opts)

    def test_published_inputs(self):
        single = self.doc["individual"]
        self.assertEqual(single["sources"], self.doc["frozen"]["sources"])
        self.assertEqual(sum(d["total"] for d in single["inputs"].values()), 36930598)
        for group in package_inputs.GROUPS:
            section = self.doc[group]
            self.assertEqual(section["sources"], package_inputs.distributions(group))
            for family, members in package_inputs.groups(group).items():
                record = section["inputs"][family]
                self.assertEqual(
                    record["total"], sum(single["inputs"][k]["total"] for k in members)
                )
                self.assertEqual(
                    record["sources"],
                    {n: h for k in members for n, h in single["inputs"][k]["sources"].items()},
                )
            for mode in ("files", "memory", "same_files", "same_memory"):
                a = self.data[group][mode]["all"]
                b = self.data["individual"][mode]["apart_" + group]
                self.assertTrue(all(v[0] == b[k][0] for k, v in a.items()))
        for g, cs in archive_synthetic.GROUPS.items():
            self.assertEqual(
                self.doc[g]["sources"]["files"], {c: archive_digests.FILES[c] for c in cs}
            )
        self.assertEqual({v["total"] for v in self.doc["folders"]["inputs"].values()}, {2 << 20})

    def test_archive_inventory_and_reuse(self):
        archived = existing = 0
        repeats = set()
        for g in bench.SUITES:
            section = self.doc[g]
            if g in ("numeric", "history", "macro"):
                prev = self.previous["generated" if g == "numeric" else g]
                self.assertEqual(section["inputs"], prev["inputs"])
                self.assertEqual(section["sources"], prev["sources"])
            if g == "short":
                self.assertEqual(
                    section["sources"], {k: self.texts[k]["sources"] for k in bench.SHORT}
                )
            for c in section["cases"]:
                if g == "short":
                    prev = self.texts["short8" if c.startswith("s") else "short16"]
                    self.assertEqual(section["inputs"][c], prev["inputs"][c])
                raw = section["inputs"][c]["total"]
                for k, item in section["packing"][c].items():
                    archived += 1
                    self.assertEqual(
                        item["existing"],
                        g in ("macro", "history", "numeric")
                        and k not in bench.CURRENT
                        or g == "short"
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
        self.assertEqual((archived, existing), (1376, 297))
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
            totals, dict(files=12164, memory=12164, same_files=1818, same_memory=1818, controls=848)
        )
        self.assertEqual(
            self.doc["protocol"]["measurements"],
            dict(
                full_file_trials=12164,
                memory_controls=12164,
                same_archive_files=1818,
                same_archive_memory=1818,
                compatibility=848,
            ),
        )

    def test_offline_page_and_complete_csv(self):
        self.assertEqual(dashboard.page(self.doc), (DOCS / "PUBLIC-0.26.html").read_text("utf-8"))
        with (RESULTS / "public-0.26.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        expected = set()
        for g in bench.SUITES:
            for tag in ("files", "memory", "same_files", "same_memory"):
                for c, counts in self.data[g].get(tag, {}).items():
                    for k in counts:
                        expected.add((g, tag, c, k))
        self.assertEqual(len(rows), 3742)
        for row in rows:
            g = row["suite"]
            same = row["same_archive_reader"]
            c = row["dataset"]
            mode = ("same_" if same else "") + row["mode"]
            if same:
                self.assertEqual(row["method"], "aca25")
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
        original = self.doc["streams"]
        protocol = bench.study("streams")
        for key, value in (
            ("archive_sha256", "00" * 32),
            ("archive_key", "aca26"),
            ("key", "fast25"),
            ("reader", "wrong"),
            ("verified", False),
            ("archive_bytes", 0),
        ):
            section = copy.deepcopy(original)
            section["same_archive"]["memory"]["restore_runs"][0][key] = value
            with self.assertRaises(ValueError):
                shared._results(section, "streams", protocol, "memory", same=True)
        section = copy.deepcopy(original)
        section["controls"][-1]["decoder_counts"]["native_deflate_zstd"] = 1
        with self.assertRaises(ValueError):
            shared._compatibility(section, protocol.cases, bench)
        section = copy.deepcopy(self.doc["numeric"])
        direct = next(x for x in section["files"]["restore_runs"] if x["key"] == "raw9e")
        direct["reader"] = "tar"
        with self.assertRaises(ValueError):
            shared._results(section, "numeric", bench.study("numeric"), "files")
        section = copy.deepcopy(original)
        section["packing"]["gzipset"]["deep26"]["existing"] = True
        with self.assertRaises(ValueError):
            dashboard._identity(section, "streams", protocol)

        section = copy.deepcopy(original)
        old = section["packing"]["zipset"]["aca25"]
        old["optimization_trials"]["deflate"] = {"tried_groups": 1}
        with self.assertRaises(ValueError):
            dashboard._identity(section, "streams", protocol)
        section = copy.deepcopy(original)
        section["packing"]["gzipset"]["deep26"]["optimization_trials"]["deflate"] = {
            "selected_groups": 999
        }
        with self.assertRaises(ValueError):
            dashboard._identity(section, "streams", protocol)
        section = copy.deepcopy(original)
        section["memory"]["aligned_tokens"]["deep26"]["mib_s"] = 0
        with self.assertRaises(ValueError):
            shared._results(
                section,
                "streams",
                protocol,
                "memory",
                subsets={"aligned_tokens": protocol.cases[:4]},
            )
