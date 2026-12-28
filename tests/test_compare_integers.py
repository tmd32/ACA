"""Use a local fixture to check the SQL benchmark version and input switches."""

from aca import archive
from examples import compare_indexes as run
from examples.compare_integers import STUDY, options
from tests.test_compare_indexes import info
from tests.test_engine import Fixtures
from tests.test_integers import signed


class VersionedCases(Fixtures):
    def test_settings_and_reader(self):
        marker = object()
        self.assertEqual(set(STUDY.pack_order), set(STUDY.cases))
        self.assertEqual(len(STUDY.methods), 10)
        for k in STUDY.methods:
            if k in run.EXTERNAL:
                with self.assertRaises(ValueError):
                    options(k)
                continue
            opts = options(k)
            self.assertEqual(opts["propose"].args, ("sqlite",))
            self.assertTrue(opts["optimize"])
            self.assertEqual(k == "legacy17", "features" in opts)
            if k == "legacy17":
                self.assertIn("indexes", opts["features"])
                self.assertNotIn("integers", opts["features"])
            expected = (marker, "aca16") if k.endswith("16") else (archive, "aca17")
            self.assertEqual(STUDY.reader(k, marker), expected)
        for goal in ("aca", "fast", "deep"):
            before, after = (options(goal + version) for version in ("16", "17"))
            self.assertEqual(before.pop("propose").args, after.pop("propose").args)
            self.assertEqual(before, after)

    def test_pinned_input_and_controls(self):
        body = signed(1100)
        name = "sensor.db"
        manifest = {name: info(body)}
        case = "measure"
        (self.src / name).write_bytes(body)
        observed = run.tools.prepare(
            self.src, self.home, case, files={case: (name, manifest[name][1])}
        )
        self.assertEqual(observed, manifest)
        for method in ("aca17", "legacy17", "zstd6"):
            record = run.pack(self.home, case, method, manifest, None, study=STUDY)
            self.assertEqual(
                record["archive_sha256"], run.tools.bench.sha(run.path(self.home, case, method))
            )
            trial = run.index_memory.prepare(
                self.home, case, method, manifest, None, reader_choice=STUDY.reader
            )
            measured = trial(1)
            self.assertTrue(measured["verified"])
            self.assertEqual(measured["reader"], "zstd" if method == "zstd6" else "aca17")
        result = run.control(self.home, case, manifest, portable=True, study=STUDY)
        self.assertTrue(result["verified"])
        self.assertEqual(result["reader"], "portable17")
        self.assertFalse(any(k.startswith("native_") for k in result["decoder_counts"]))
