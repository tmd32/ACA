"""Verify matched-reader evidence and the offline ACA 0.32 comparison."""

import copy
import csv
import hashlib
import json
import statistics
import unittest
from pathlib import Path

from examples import compare_pipelines as bench
from examples import (
    geometry_inputs,
    groove_inputs,
    prefix_inputs,
    sequence_inputs,
    slice_inputs,
    text_inputs,
)
from examples import pipeline_dashboard as dashboard
from examples import unit_dashboard as shared

DOCS = Path(__file__).resolve().parents[1] / "docs"
RESULTS = DOCS / "results"
STAMP = "51e81aaa36dc9ba7e9acb2ca76ab840dd901829e96aec27474af1430911f81da"
REGISTRATION = "4cc443d2159d20c66b5c67de5e6c1b3d486c9eebeccf02b5041ba7fad0a61c58"


class PipelineEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((RESULTS / "public-0.32.json").read_bytes())
        cls.previous = json.loads((RESULTS / "public-0.31.json").read_bytes())
        cls.data = dashboard.snapshot(cls.doc)

    def test_frozen_study(self):
        stamp = self.doc["frozen"]
        original = json.dumps(stamp, ensure_ascii=False, indent=2).encode()
        self.assertEqual(hashlib.sha256(original).hexdigest(), STAMP)
        self.assertEqual(self.doc["freeze_sha256"], STAMP)
        self.assertEqual(len(stamp["components"]), 144)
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
                "pinned",
                "slice_manifest",
                "input_meta",
            }
        }
        self.assertEqual(
            spec["components"]["examples/compare_prefixes.py"],
            "5f956ea67596516f2927595ac18de311ce94f01d4d42f00bdc4f9e1bc310c511",
        )
        self.assertEqual(spec["aliases"], bench.ALIASES)
        self.assertEqual(
            spec["components"]["examples/compare_slices.py"],
            self.previous["frozen"]["components"]["examples/compare_slices.py"],
        )
        self.assertEqual((spec["workers"], spec["target_mib"]), (4, 512))
        raw = json.dumps(spec, indent=2).encode()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), REGISTRATION)
        self.assertEqual(stamp["prefixes"], prefix_inputs.manifest())
        self.assertEqual(stamp["pinned"], slice_inputs.manifest())
        self.assertEqual(
            stamp["slice_manifest"], hashlib.sha256(slice_inputs.MANIFEST.read_bytes()).hexdigest()
        )
        self.assertEqual(len(stamp["input_meta"]), 4)
        self.assertEqual(stamp["previous"], self.previous["machine"]["reader_kernel_sha256"])
        self.assertEqual(stamp["native"], self.doc["machine"]["reader_kernel_sha256"])
        self.assertEqual(stamp["previous"], self.doc["machine"]["reference_kernel_sha256"])
        self.assertEqual(stamp["comparison"], self.doc["machine"]["corpus_zstd_kernel_sha256"])
        self.assertEqual(
            stamp["reference"],
            hashlib.sha256((RESULTS / "public-0.31.json").read_bytes()).hexdigest(),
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
        self.assertEqual(stamp["sources"], {k: slice_inputs.source(k) for k in slice_inputs.CASES})
        self.assertEqual(
            stamp["previous_registration"], self.previous["frozen"]["registration_sha256"]
        )
        self.assertEqual(stamp["groove"], groove_inputs.manifest())
        self.assertEqual(stamp["geometry"], geometry_inputs.manifest())
        self.assertEqual(stamp["sequences"], sequence_inputs.manifest())
        for case, group in stamp["suites"]["macro"]["per_case"].items():
            for label, settings in group.items():
                opts = bench.corpus_options(case, label)
                if "propose" in opts:
                    fn = opts["propose"]
                    opts["propose"] = [fn.func.__module__, fn.func.__qualname__, case]
                self.assertEqual(settings, opts)

    def test_published_inputs(self):
        single = self.doc["prefixes"]
        combined = self.doc["bundle"]["inputs"]["collection"]
        self.assertEqual(single["sources"], self.doc["frozen"]["prefixes"])
        self.assertEqual(self.doc["bundle"]["sources"], single["sources"])
        self.assertEqual(sum(d["total"] for d in single["inputs"].values()), 200 << 20)
        self.assertEqual(combined["total"], 200 << 20)
        self.assertEqual(
            combined["sources"],
            {n: h for d in single["inputs"].values() for n, h in d["sources"].items()},
        )
        for mode in ("files", "memory", "same_files", "same_memory"):
            a = self.data["bundle"][mode]["all"]
            b = self.data["prefixes"][mode]["all"]
            self.assertTrue(all(v[0] == b[k][0] for k, v in a.items()))
        for c, (name, n, h) in text_inputs.FILES.items():
            archived = self.doc["texts"]["inputs"][c]
            self.assertEqual(archived["sources"], {name: h})
            self.assertEqual(archived["total"], n)

    def test_sequences(self):
        for part in sequence_inputs.SOURCES:
            totals = [self.doc[g]["inputs"][g + part]["total"] for g in sequence_inputs.VIEWS]
            self.assertGreater(totals[0], 0)
            self.assertEqual(totals[0], totals[1])
            self.assertGreater(totals[2], sum(totals[:2]))
        for case in sequence_inputs.SYNTHETIC:
            data = sequence_inputs.synthetic(case)
            self.assertEqual(
                self.doc["generated"]["sources"][case], sequence_inputs.describe(case, data)
            )
        self.assertEqual(set(self.doc["frozen"]["sequences"]), set(sequence_inputs.ALL))

    def test_archive_inventory_and_reuse(self):
        archived = existing = 0
        repeats = set()
        unique = set()
        for g in bench.SUITES:
            section = self.doc[g]
            if g in bench.previous.SUITES:
                prev = self.previous[g]
                self.assertEqual(section["inputs"], prev["inputs"])
                self.assertEqual(section["sources"], prev["sources"])
            for c in section["cases"]:
                raw = section["inputs"][c]["total"]
                for k, item in section["packing"][c].items():
                    archived += 1
                    self.assertTrue(item["existing"])
                    self.assertEqual(item["archive_key"], bench.stored(k))
                    unique.add((g, c, item["archive_key"]))
                    if item["existing"]:
                        existing += 1
                        old = prev["packing"][c][item["archive_key"]]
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
        self.assertEqual((archived, existing), (725, 725))
        self.assertEqual(len(unique), 505)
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
            totals, dict(files=6305, memory=6305, same_files=900, same_memory=900, controls=440)
        )
        self.assertEqual(
            self.doc["protocol"]["measurements"],
            dict(
                full_file_trials=6305,
                memory_controls=6305,
                same_archive_files=900,
                same_archive_memory=900,
                compatibility=440,
                worker_trials=252,
            ),
        )

    def test_prior_reads_and_slice_assignment(self):
        parts = self.doc["slices"]["inputs"]
        library = self.doc["volume"]["inputs"]["library"]
        self.assertEqual(len(parts), 3)
        self.assertEqual(library["files"], 3)
        self.assertEqual(library["total"], 150 << 20)
        self.assertEqual(
            library["sources"], {n: h for d in parts.values() for n, h in d["sources"].items()}
        )
        for case, row in slice_inputs.manifest().items():
            self.assertEqual(parts[case]["sources"], {row["name"]: row["sha256"]})
            self.assertEqual((row["start"], row["size"]), (50 << 20, 50 << 20))
        controls = [row for g in bench.SUITES for row in self.doc[g]["controls"]]
        self.assertEqual(len(controls), 440)
        for k in bench.PRIOR:
            both = [row for row in controls if row["archive_key"] == k]
            self.assertEqual(len(both), 110)
            self.assertEqual(sum(r["reader"] == "portable32" for r in both), 55)
            self.assertEqual(sum(r["reader"] == "aca32" for r in both), 55)

    def test_worker_ablation(self):
        counts = self.doc["worker_study"]
        self.assertEqual(counts["summary"], dashboard._workers(self.doc))
        self.assertEqual(len(counts["rows"]), 252)
        for key in ("aca31", "plain32", "aca32"):
            for n in (1, 2, 4):
                group = [t for t in counts["rows"] if (t["reader"], t["workers"]) == (key, n)]
                self.assertEqual(len(group), 28)
                self.assertTrue(
                    all(t["verified"] and t["logical_bytes"] == 50 << 20 for t in group)
                )
                sec = sum(
                    statistics.median(t["restore_s"] for t in group if t["case"] == case)
                    for case in bench.CASES["prefixes"]
                )
                item = counts["summary"][key][str(n)]
                self.assertAlmostEqual(item["mib_s"], 200 / sec)
                if n == 1 or key != "aca32":
                    self.assertEqual(item["pipeline_uses"], 0)
        self.assertGreater(counts["summary"]["aca32"]["4"]["pipeline_uses"], 0)
        for field, value in (
            ("archive_key", "fast31"),
            ("workers", 8),
            ("verified", False),
            ("pipeline_groups", 7),
        ):
            altered = copy.deepcopy(counts)
            altered["rows"][0][field] = value
            with self.assertRaises(ValueError):
                dashboard._workers(dict(self.doc, worker_study=altered))
        altered = copy.deepcopy(counts)
        altered["summary"]["aca32"]["2"]["mib_s"] += 1
        with self.assertRaises(ValueError):
            dashboard._workers(dict(self.doc, worker_study=altered))

    def test_joined_views_and_word_orders(self):
        scene = self.doc["gallery"]["inputs"]["combined"]
        members = [row for k in ("models", "textures") for row in self.doc[k]["inputs"].values()]
        self.assertEqual(sum(x["total"] for x in members), scene["total"])
        self.assertEqual(scene["total"], 44903348)
        self.assertEqual(scene["files"], 7)
        self.assertEqual(scene["sources"], {n: v for x in members for n, v in x["sources"].items()})
        self.assertEqual(
            set(scene["sources"]), {v["name"] for v in geometry_inputs.manifest().values()}
        )
        takes = self.doc["takes"]["inputs"]["sessions"]
        self.assertEqual(takes["files"], 1150)
        self.assertEqual(
            sum(row["total"] for row in self.doc["drums"]["inputs"].values()), takes["total"] + 4600
        )
        for g in bench.SUITES:
            for case in bench.CASES[g]:
                for k in dashboard.ACA:
                    archive = self.doc[g]["packing"][case][k]
                    counts = self.data[g]["profiles"][case][k]
                    order = archive["optimization_trials"].get("word_order", {})
                    used = order.get("selected_groups", 0)
                    self.assertEqual(counts[1], order.get("tried_groups", 0))
                    self.assertEqual(counts[6], archive.get("boundary_splits", 0))
                    self.assertEqual(counts[0], used)
                    self.assertEqual(counts[2], archive["solid_groups"])
                    self.assertEqual(counts, self.data[g]["profiles"][case][bench.stored(k)])
                    total = self.data[g]["assisted"][case][k]
                    self.assertEqual(
                        total[1], archive["solid_groups"] * self.doc[g]["files"]["rounds"]
                    )
                    if k in bench.PRIOR:
                        self.assertEqual(total[0], 0)
                    if used:
                        self.assertGreaterEqual(counts[4], 512 * used)
                        self.assertGreaterEqual(counts[7], used)
        for mode in ("files", "memory", "same_files", "same_memory"):
            aggregate = self.data["gallery"][mode]["all"]
            for k, v in aggregate.items():
                self.assertEqual(
                    v[0], sum(self.data[g][mode]["all"][k][0] for g in ("models", "textures"))
                )

    def test_offline_page_and_complete_csv(self):
        self.assertEqual(dashboard.page(self.doc), (DOCS / "PUBLIC-0.32.html").read_text("utf-8"))
        with (RESULTS / "public-0.32.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        expected = set()
        for g in bench.SUITES:
            for tag in ("files", "memory", "same_files", "same_memory"):
                for c, counts in self.data[g].get(tag, {}).items():
                    for k in counts:
                        expected.add((g, tag, c, k))
        self.assertEqual(len(rows), 2170)
        for row in rows:
            g = row["suite"]
            same = row["same_archive_reader"]
            c = row["dataset"]
            mode = ("same_" if same else "") + row["mode"]
            if same:
                self.assertEqual(row["method"], "aca31")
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
        original = self.doc["prefixes"]
        protocol = bench.study("prefixes")
        for key, value in (
            ("archive_sha256", "00" * 32),
            ("archive_key", "aca32"),
            ("key", "fast31"),
            ("reader", "wrong"),
            ("verified", False),
            ("archive_bytes", 0),
        ):
            section = copy.deepcopy(original)
            section["same_archive"]["memory"]["restore_runs"][0][key] = value
            with self.assertRaises(ValueError):
                shared._results(section, "prefixes", protocol, "memory", same=True)
        section = copy.deepcopy(original)
        section["controls"][-1]["decoder_counts"]["native_phrases_ans"] = 1
        with self.assertRaises(ValueError):
            shared._compatibility(section, protocol.cases, bench)
        section = copy.deepcopy(self.doc["texts"])
        direct = next(x for x in section["files"]["restore_runs"] if x["key"] == "raw9e")
        direct["reader"] = "tar"
        with self.assertRaises(ValueError):
            shared._results(section, "texts", bench.study("texts"), "files")
        section = copy.deepcopy(original)
        section["packing"]["english"]["deep32"]["existing"] = False
        with self.assertRaises(ValueError):
            dashboard._identity(section, "prefixes", protocol)

        section = copy.deepcopy(original)
        old = section["packing"]["english"]["aca31"]
        old["archive_key"] = "fast31"
        with self.assertRaises(ValueError):
            dashboard._identity(section, "prefixes", protocol)
        section = copy.deepcopy(original)
        section["packing"]["english"]["deep32"]["optimization_trials"].setdefault("word_order", {})[
            "words"
        ] = -1
        with self.assertRaises(ValueError):
            dashboard._identity(section, "prefixes", protocol)
        section = copy.deepcopy(self.doc["history"])
        section["memory"]["excluding_gzipzones"]["deep32"]["mib_s"] = 0
        with self.assertRaises(ValueError):
            shared._results(
                section,
                "history",
                bench.study("history"),
                "memory",
                subsets=dashboard.subsets("history", bench.CASES["history"]),
            )
        section = copy.deepcopy(self.doc["bundle"])
        section["inputs"]["collection"]["total"] -= 1
        with self.assertRaises(ValueError):
            dashboard._identity(section, "bundle", bench.study("bundle"))

        section = copy.deepcopy(self.doc["drums"])
        section["packing"]["drumtrain"]["deep32"]["optimization_trials"].setdefault("midi", {})[
            "notes"
        ] = 1 << 30
        with self.assertRaises(ValueError):
            dashboard._identity(section, "drums", bench.study("drums"))
        section = copy.deepcopy(self.doc["models"])
        key = bench.CASES["models"][0]
        section["packing"][key]["deep32"]["optimization_trials"].setdefault("mesh", {})[
            "traversals"
        ] = 1 << 30
        with self.assertRaises(ValueError):
            dashboard._identity(section, "models", bench.study("models"))
        section = copy.deepcopy(self.doc["gallery"])
        section["inputs"]["combined"]["files"] = 6
        with self.assertRaises(ValueError):
            dashboard._identity(section, "gallery", bench.study("gallery"))

        section = copy.deepcopy(original)
        section["controls"][0]["archive_key"] = "pair31"
        with self.assertRaises(ValueError):
            dashboard._paired(section, protocol.cases)
        changed = copy.deepcopy(original)
        item = next(t for t in changed["files"]["restore_runs"] if t["key"] == "deep32")
        item["archive_key"] = "fast31"
        with self.assertRaises(ValueError):
            dashboard._paired(changed, protocol.cases)
        section = copy.deepcopy(original)
        section["packing"]["english"]["deep32"]["boundary_splits"] = 1
        with self.assertRaises(ValueError):
            dashboard._identity(section, "prefixes", protocol)
