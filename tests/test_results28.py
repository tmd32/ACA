"""Verify sequence evidence and the offline ACA 0.28 comparison."""

import copy
import csv
import hashlib
import json
import statistics
import unittest
from pathlib import Path

from examples import compare_sequences as bench
from examples import compare_wave as wave
from examples import prefix_inputs, sequence_inputs, text_inputs
from examples import sequence_dashboard as dashboard
from examples import unit_dashboard as shared

DOCS = Path(__file__).resolve().parents[1] / "docs"
RESULTS = DOCS / "results"
STAMP = "2c7555d740c714e52d978dbf0632aa3a87a3b2f67ff862a82a1452320a1201ec"
REGISTRATION = "8427bfcd18c22d597e616a4dbef0d269cdb97ad249d2fed5c273ecb1499ef1e0"


class SequenceEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((RESULTS / "public-0.28.json").read_bytes())
        cls.previous = json.loads((RESULTS / "public-0.27.json").read_bytes())
        cls.data = dashboard.snapshot(cls.doc)

    def test_frozen_study(self):
        stamp = self.doc["frozen"]
        original = json.dumps(stamp, ensure_ascii=False, indent=2).encode()
        self.assertEqual(hashlib.sha256(original).hexdigest(), STAMP)
        self.assertEqual(self.doc["freeze_sha256"], STAMP)
        self.assertEqual(len(stamp["components"]), 117)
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
                "sequence_manifest",
                "input_meta",
            }
        }
        amendment = spec.pop("control_correction")
        path = "examples/compare_prefixes.py"
        self.assertEqual(amendment["file"], path)
        self.assertEqual(
            amendment["registered"],
            "a8b5b328b1feec92cfabbe30e4e84f487c3dfa7cf29ecc09abc772d4574b61c0",
        )
        self.assertEqual(
            amendment["measured"],
            "5f956ea67596516f2927595ac18de311ce94f01d4d42f00bdc4f9e1bc310c511",
        )
        self.assertEqual(spec["components"][path], amendment["measured"])
        spec["components"] = dict(spec["components"])
        spec["components"][path] = amendment["registered"]
        raw = json.dumps(spec, indent=2).encode()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), REGISTRATION)
        self.assertEqual(stamp["prefixes"], prefix_inputs.manifest())
        self.assertEqual(stamp["pinned"], sequence_inputs.manifest())
        self.assertEqual(
            stamp["sequence_manifest"],
            hashlib.sha256(sequence_inputs.MANIFEST.read_bytes()).hexdigest(),
        )
        self.assertEqual(len(stamp["input_meta"]), 13)
        self.assertEqual(stamp["previous"], self.previous["machine"]["reader_kernel_sha256"])
        self.assertEqual(stamp["native"], self.doc["machine"]["reader_kernel_sha256"])
        self.assertEqual(stamp["previous"], self.doc["machine"]["reference_kernel_sha256"])
        self.assertEqual(stamp["comparison"], self.doc["machine"]["corpus_zstd_kernel_sha256"])
        self.assertEqual(
            stamp["reference"],
            hashlib.sha256((RESULTS / "public-0.27.json").read_bytes()).hexdigest(),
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
            stamp["sources"], {k: sequence_inputs.source(k) for k in sequence_inputs.SOURCES}
        )
        self.assertEqual(
            stamp["previous_registration"], self.previous["frozen"]["registration_sha256"]
        )
        self.assertEqual(stamp["width"], sequence_inputs.WIDTH)
        self.assertEqual(stamp["seed"], sequence_inputs.SEED)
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
        self.assertEqual(set(self.doc["frozen"]["pinned"]), set(sequence_inputs.ALL))

    def test_archive_inventory_and_reuse(self):
        archived = existing = 0
        repeats = set()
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
                    self.assertEqual(
                        item["existing"],
                        g in bench.previous.SUITES and k not in bench.CURRENT,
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
        self.assertEqual((archived, existing), (510, 224))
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
            totals, dict(files=4370, memory=4370, same_files=612, same_memory=612, controls=312)
        )
        self.assertEqual(
            self.doc["protocol"]["measurements"],
            dict(
                full_file_trials=4370,
                memory_controls=4370,
                same_archive_files=612,
                same_archive_memory=612,
                compatibility=312,
            ),
        )

    def test_surface_reader_observations(self):
        old = (RESULTS / "public-0.25.json").read_bytes()
        terrain = json.loads(old)
        blob = (RESULTS / "wave-0.28.json").read_bytes()
        self.assertEqual(
            hashlib.sha256(blob).hexdigest(),
            "2bd28e0786c77dbc1f99bbae51964c08cdef6905daea3356148e433772b84425",
        )
        replay = json.loads(blob)
        self.assertEqual(replay["registration_sha256"], REGISTRATION)
        self.assertEqual(
            replay["reader_kernel_sha256"], self.doc["machine"]["reader_kernel_sha256"]
        )
        self.assertEqual(
            replay["reference_kernel_sha256"], terrain["machine"]["reader_kernel_sha256"]
        )
        self.assertEqual(replay["reference"], hashlib.sha256(old).hexdigest())
        keys = wave.READERS
        cases = wave.STUDY.cases
        self.assertEqual(tuple(replay["cases"]), cases)
        prior = terrain["terrain"]["packing"]
        self.assertEqual(
            replay["archives"], {c: prior[c]["aca25"]["archive_sha256"] for c in cases}
        )
        for mode in ("files", "memory"):
            part = replay[mode]
            self.assertEqual(part["rounds"], 9)
            rows = part["restore_runs"]
            self.assertEqual(len(rows), 108)
            self.assertEqual(
                [(r["iteration"], r["case"], r["key"]) for r in rows],
                [(j, c, k) for j in range(1, 10) for c, k in bench.base.schedule(j, cases, keys)],
            )
            for r in rows:
                original = prior[r["case"]]["aca25"]
                self.assertTrue(r["verified"])
                self.assertEqual(r["reader"], r["key"])
                self.assertEqual(r["archive_key"], "aca25")
                self.assertEqual(r["archive_sha256"], original["archive_sha256"])
                self.assertEqual(r["bytes_in"], original["logical_bytes"])
                self.assertEqual(r["archive_bytes"], original["archive_bytes"])
                self.assertEqual(r["workers"], 4 if mode == "files" else 1)
                self.assertGreater(r["restore_s"], 0)
                if mode == "files":
                    self.assertEqual(r["decoder_counts"], {"native_surfaces_ans": 4})
                else:
                    self.assertEqual(r["decoded_bytes"], r["bytes_in"])
            self.assertEqual(bench.base.combine(rows, cases, keys, 9), part["summary"])

    def test_offline_page_and_complete_csv(self):
        self.assertEqual(dashboard.page(self.doc), (DOCS / "PUBLIC-0.28.html").read_text("utf-8"))
        with (RESULTS / "public-0.28.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        expected = set()
        for g in bench.SUITES:
            for tag in ("files", "memory", "same_files", "same_memory"):
                for c, counts in self.data[g].get(tag, {}).items():
                    for k in counts:
                        expected.add((g, tag, c, k))
        self.assertEqual(len(rows), 1470)
        for row in rows:
            g = row["suite"]
            same = row["same_archive_reader"]
            c = row["dataset"]
            mode = ("same_" if same else "") + row["mode"]
            if same:
                self.assertEqual(row["method"], "aca27")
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
            ("archive_key", "aca28"),
            ("key", "fast27"),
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
        section["packing"]["english"]["deep28"]["existing"] = True
        with self.assertRaises(ValueError):
            dashboard._identity(section, "prefixes", protocol)

        section = copy.deepcopy(original)
        old = section["packing"]["english"]["aca27"]
        old["optimization_trials"].setdefault("shifts", {})["tried_groups"] = 1
        with self.assertRaises(ValueError):
            dashboard._identity(section, "prefixes", protocol)
        section = copy.deepcopy(original)
        section["packing"]["english"]["deep28"]["optimization_trials"].setdefault("shifts", {})[
            "repriced_saved_bytes"
        ] = -1
        with self.assertRaises(ValueError):
            dashboard._identity(section, "prefixes", protocol)
        section = copy.deepcopy(self.doc["history"])
        section["memory"]["excluding_gzipzones"]["deep28"]["mib_s"] = 0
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
