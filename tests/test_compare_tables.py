"""Exercise report generation on local in-memory fixtures only."""

import hashlib
import unittest
from unittest.mock import patch

from aca import rules
from aca.core import ACAError
from examples import compare_tables as t
from examples import table_memory, table_study
from tests.test_engine import Fixtures
from tests.test_tables import measurements


class Protocol(Fixtures):
    def prepare(self):
        data = measurements(530)
        name = "test.txt"
        raw = self.src / name
        raw.write_bytes(data)
        fixtures = {"measures": (name, hashlib.sha256(data).hexdigest())}
        with patch.dict(t.FILES, fixtures):
            manifest = t.prepare(self.src, self.home, "measures")
            raw.write_bytes(data[:-1])
            with self.assertRaisesRegex(ValueError, "digest"):
                t.prepare(self.src, self.home, "measures")
        return manifest

    def test_identity_and_control(self):
        manifest = self.prepare()
        case = "measures"
        result = t.pack(self.home, case, "aca15", manifest, None)
        source = t.path(self.home, case, "aca15")
        report = table_study.measure(source)
        self.assertEqual(result["archive_sha256"], t.bench.sha(source))
        self.assertEqual(report["archive_bytes"], result["archive_bytes"])
        self.assertEqual(
            report["payloads"]["sparse"] + report["fixed_bytes"], result["archive_bytes"]
        )
        self.assertTrue(all(k <= report["payloads"]["raw"] for k in report["payloads"].values()))
        self.assertEqual(report["bytes_in"], sum(v[0] for v in manifest.values()))
        trials = list(t.trials(self.home, {case: manifest}, ("aca15",), 1, None, None))
        self.assertTrue(trials[0]["verified"])
        self.assertFalse(list(self.home.glob("restore-*")))
        probe = list(table_memory.trials(self.home, {case: manifest}, ("aca15",), 1, None))
        self.assertTrue(probe[0]["verified"])
        self.assertEqual(probe[0]["workers"], 1)

    def test_reject_wrong_file_bytes(self):
        manifest = self.prepare()
        case = "measures"
        t.pack(self.home, case, "aca15", manifest, None)
        manifest["test.txt"][1] = "0" * 64
        with self.assertRaisesRegex(ACAError, "Wrong payload"):
            list(table_memory.trials(self.home, {case: manifest}, ("aca15",), 1, None))
        with self.assertRaises(ACAError):
            list(table_memory.trials(self.home, {case: manifest}, ("aca15",), 0, None))

    @unittest.skipUnless(hasattr(rules.kernels, "frame_decode"), "Needs the extended frame module")
    def test_standalone_memory_controls(self):
        manifest = self.prepare()
        case = "measures"
        for key in ("zstd6", "xz9e"):
            t.pack(self.home, case, key, manifest, None)
            report = list(table_memory.trials(self.home, {case: manifest}, (key,), 1, None))
            self.assertTrue(report[0]["verified"])
            self.assertEqual(report[0]["bytes_in"], manifest["test.txt"][0])
            file = t.path(self.home, case, key)
            tar = t.bench.tarpath(self.home, case)
            test = table_memory._external(file, key, tar.stat().st_size, bytes(32))
            with self.assertRaises(ACAError):
                test()
