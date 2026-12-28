"""Check the public report independently, without downloading or unpacking any corpus."""

import json
import statistics
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from examples import public_bench as bench


class PublicBenchmark(unittest.TestCase):
    def test_wrong_download_rejected_before_unpack(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "enwik9.zip").write_bytes(b"not a corpus")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                bench.prepare(root, root, "enwik9")
            self.assertFalse((root / "enwik9").exists())

    def test_measured_results(self):
        path = Path(__file__).resolve().parents[1] / "docs" / "results" / "public-0.8.json"
        report = json.loads(path.read_bytes())
        raw = report["restore_runs"]
        self.assertEqual(len(raw), 210)
        self.assertEqual(len(report["isolated_peak_runs"]), 12)
        self.assertTrue(all(row["verified"] for row in raw + report["isolated_peak_runs"]))
        self.assertEqual(sum(row["files"] for row in report["inputs"].values()), 2424)
        methods = [*bench.base, "aca8", "deep8"]
        for case, files in bench.SOURCES.items():
            self.assertEqual(files, report["inputs"][case]["sources"])
            keys = bench.compare_keys(case, methods, True, True)
            self.assertEqual(set(keys), set(report["summary"][case]))
            for key in keys:
                rows = [r for r in raw if r["case"] == case and r["key"] == key]
                self.assertEqual(sorted(r["iteration"] for r in rows), [1, 2, 3])
                result = report["summary"][case][key]
                seconds = statistics.median(r["restore_s"] for r in rows)
                self.assertEqual(result["restore_s"], seconds)
                self.assertAlmostEqual(
                    result["mib_s"], report["inputs"][case]["total"] / 2**20 / seconds
                )
                size = report["packing"][case][bench.pack_key(key)]["archive_bytes"]
                self.assertEqual(result["archive_bytes"], size)
                self.assertTrue(all(r["archive_bytes"] == size for r in rows))
            if "file_dict" in keys:
                enc = report["packing"][case]
                self.assertEqual(
                    enc["file_dict"]["dictionary_saved_bytes"],
                    enc["file_plain"]["archive_bytes"] - enc["file_dict"]["archive_bytes"],
                )
        for key, aggregate in report["totals"].items():
            rows = [r[key] for r in report["summary"].values()]
            size = sum(r["archive_bytes"] for r in rows)
            self.assertEqual(aggregate["archive_bytes"], size)
            self.assertAlmostEqual(aggregate["stored_pct"], 100 * size / 1297263073)
            self.assertAlmostEqual(
                aggregate["mib_s"], 1297263073 / 2**20 / sum(r["restore_s"] for r in rows)
            )
