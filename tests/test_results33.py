"""Recompute the fixed member extraction study without accessing any archive."""

import copy
import csv
import hashlib
import json
import re
import statistics
import unittest
from pathlib import Path

from aca.core import ACAError
from examples import member_dashboard as dash
from examples import member_study as protocol

DOCS = Path(__file__).resolve().parents[1] / "docs"
RESULTS = DOCS / "results"
STAMP = "9bede6b558b702c869de63b1f6797e34c01a1bcc9256ac8c58595c20ea0d045d"
REGISTRATION = "dda93c850aca0a7ed07aef0a365ecd482c84a1aaaf4c589c526e30c36616a28f"


def digest(data):
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, indent=2).encode()).hexdigest()


class ReceiptEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((RESULTS / "public-0.33.json").read_bytes())
        cls.previous = json.loads((RESULTS / "public-0.32.json").read_bytes())
        cls.records = dash.summarize(cls.doc)

    def test_trial_plan(self):
        f = self.doc["frozen"]
        self.assertEqual(digest(f), STAMP)
        self.assertEqual(self.doc["freeze_sha256"], STAMP)
        self.assertEqual(len(f["components"]), 145)
        self.assertEqual(f["registration_sha256"], REGISTRATION)
        self.assertEqual(f["previous_registration"], self.previous["frozen"]["registration_sha256"])
        self.assertEqual(
            f["writer_registration"],
            "7035309c6d5e50fff99d36a97f1385c59d9d0437a1cae21608a7ebaaeaf63f9e",
        )
        self.assertEqual(f["previous"], self.previous["machine"]["reader_kernel_sha256"])
        self.assertEqual(
            f["reference"], hashlib.sha256((RESULTS / "public-0.32.json").read_bytes()).hexdigest()
        )
        self.assertEqual(
            set(f["components"]) - set(self.previous["frozen"]["components"]),
            {"examples/member_study.py"},
        )
        plan = {
            k: v
            for k, v in f.items()
            if k not in {"registration_sha256", "native", "previous", "reference"}
        }
        self.assertEqual(digest(plan), REGISTRATION)
        self.assertEqual(f["options"], dict(group_workers=4, memory_mib=512, decoder="auto"))
        self.assertEqual(f["cases"], protocol.CASES)
        self.assertEqual(sum(len(v["targets"]) for v in f["inventory"].values()), 39)
        self.assertEqual(f["rounds"], 7)

    def test_same_archive_and_source(self):
        for name, g in protocol.CASES.items():
            case = self.doc["frozen"]["inventory"][name]
            ref = self.previous[g]["inputs"][name]
            self.assertEqual(case["manifest_sha256"], ref["manifest_hash"])
            self.assertEqual(case["files"], ref["files"])
            for key in protocol.PROFILES:
                h = case["archives"][key]
                other = self.previous[g]["packing"][name][key]
                self.assertEqual(h, {k: other[k] for k in h})
                self.assertEqual(h["logical_bytes"], ref["total"])

    def test_recompute_all(self):
        count = checks = 0
        medians = {}
        for case, profiles in self.doc["observations"].items():
            for profile, item in profiles.items():
                rows = item["rows"]
                count += len(rows)
                checks += sum(r["target"] is None for r in rows)
                for name in (None, *item["targets"]):
                    for key in protocol.READERS if name is not None else protocol.CHECKS:
                        samples = [r for r in rows if r["target"] == name and r["mode"] == key]
                        self.assertEqual([r["iteration"] for r in samples], list(range(1, 8)))
                        self.assertTrue(
                            all(r["source_checked"] is (name is not None) for r in samples)
                        )
                        self.assertTrue(
                            all(r["archive_verified"] is (key != "member33") for r in samples)
                        )
                        medians[case, profile, name, key] = statistics.median(
                            r["ns"] for r in samples
                        )
        self.assertEqual((count, checks), (1862, 224))
        self.assertEqual(len(self.records), 78)
        for r in self.records:
            for k in (*protocol.CHECKS, *protocol.READERS):
                self.assertEqual(
                    r[k + "_ns"],
                    medians[
                        r["case"], r["profile"], None if k in protocol.CHECKS else r["target"], k
                    ],
                )
            delta = r["full33_ns"] - r["member33_ns"]
            if delta <= 0:
                self.assertIsNone(r["crossover"])
            else:
                first = r["crossover"]
                self.assertLessEqual((first - 1) * delta, r["verify33_ns"])
                self.assertGreater(first * delta, r["verify33_ns"])
        self.assertEqual(dash.breakdown(self.records), self.doc["summary"])

    def test_reports(self):
        data = (RESULTS / "public-0.33.csv").read_bytes()
        self.assertEqual(dash.csv_bytes(self.doc), data)
        self.assertEqual(len(list(csv.DictReader(data.decode().splitlines()))), 78)
        html = (DOCS / "PUBLIC-0.33.html").read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(dash.render(self.doc), html)
        self.assertIn(b"default-src 'none'", html)
        self.assertNotRegex(
            html, rb"(?i)https?://|<iframe|<script src|[.]innerHTML|fetch[(]|eval[(]"
        )
        payload = json.loads(html.split(b'type="application/json">')[1].split(b"</script>")[0])
        self.assertEqual(payload["records"], self.records)
        self.assertEqual(payload["trials"], 1862)
        for suffix in ("md", "ko.md"):
            text = (DOCS / ("PUBLIC-0.33." + suffix)).read_text(encoding="utf8")
            self.assertIn(REGISTRATION, text)
            self.assertIn(STAMP, text)
            self.assertIn("1,862", text)
            self.assertEqual(len(re.findall(r"^\| `[^`]+` \| (Deep|Fast) \|", text, re.M)), 78)

    def test_corrupt_evidence(self):
        for field in ("sha", "median", "order", "flag", "bytes", "rows", "crossover"):
            bad = copy.deepcopy(self.doc)
            item = bad["observations"]["silesia"]["deep31"]
            if field == "sha":
                item["archive_sha256"] = "f" * 64
            elif field == "median":
                item["summary"]["verification_ns"]["verify33"] += 1
            elif field == "order":
                item["rows"].reverse()
            elif field == "flag":
                item["rows"][0]["archive_verified"] = False
            elif field == "bytes":
                item["rows"][0]["payload"] += 1
            elif field == "rows":
                item["rows"].pop()
            else:
                item["summary"]["members"]["xml"]["member33_ns"] += 100000
            with self.subTest(field=field), self.assertRaises(ACAError):
                dash.summarize(bad)
