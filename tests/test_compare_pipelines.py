"""A single .dat per profile supports two readers and both timing modes."""

from unittest.mock import patch

from aca import archive
from aca.core import ACAError
from examples import compare_pipelines as study
from examples import worker_study as workers
from tests.test_engine import Fixtures


class MatchedReaders(Fixtures):
    def test_plan(self):
        self.assertEqual(study.PRIOR, study.previous.CURRENT)
        self.assertEqual(study.SUITES, study.previous.SUITES)
        for suite in study.SUITES:
            cfg = study.study(suite)
            self.assertFalse(cfg.holdout)
            self.assertEqual(cfg.cases, study.CASES[suite])
            self.assertEqual(cfg.methods, study.SINGLE if suite in study.DIRECT else study.ARCHIVE)
            for k in cfg.methods:
                disk = study.stored(k)
                self.assertLessEqual(cfg.methods.index(disk), cfg.methods.index(k))
                self.assertEqual(study.stored(disk), disk)
                if k in study.CURRENT:
                    self.assertTrue(disk.endswith("31"))
                    self.assertEqual(k[:-2], disk[:-2])
                    with self.assertRaises(ValueError):
                        study.pack(None, cfg.cases[0], k, None, None, cfg)
        with self.assertRaises(ValueError):
            study.stored("deep30")
        with self.assertRaises(ValueError):
            study.prepare_job(
                None, "library", "raw9e", None, None, None, study.study("volume"), memory=True
            )

    def test_worker_schedule(self):
        jobs = list(workers.schedule())
        self.assertEqual(len(jobs), 252)
        self.assertEqual(len(set(jobs)), len(jobs))
        for i in range(1, 8):
            self.assertEqual(
                {(tag, case, n) for j, tag, case, n in jobs if j == i},
                {
                    (tag, case, n)
                    for tag in ("aca31", "plain32", "aca32")
                    for case in study.CASES["prefixes"]
                    for n in (1, 2, 4)
                },
            )
        for label, n in (("aca30", 4), ("aca31", 3)):
            with self.assertRaises(ACAError):
                workers.trial(None, None, "english", {}, n, None, label, 1)

    def test_extra_control_disables_helpers_and_restores_settings(self):
        layouts = archive.solid._PIPE_LAYOUT
        seen = []

        def fail(*args, **kwargs):
            seen.append(archive.solid._PIPE_LAYOUT)
            raise RuntimeError("trial interrupted")

        with patch.object(archive, "read_archive", fail):
            for key in ("plain32", "aca32"):
                with self.assertRaisesRegex(RuntimeError, "trial interrupted"):
                    workers.trial(self.home, None, "english", {}, 4, archive, key, 1)
                self.assertIs(archive.solid._PIPE_LAYOUT, layouts)
        self.assertEqual(seen, [{}, layouts])
        with self.assertRaisesRegex(ACAError, "Mismatched reader"):
            workers.trial(self.home, None, "english", {}, 4, archive, "aca31", 1)

    def test_physical_identity(self):
        # Reader labels are tested with one local build. The measured study
        # additionally requires independent, version-checked installations.
        protocol = study.study("volume")
        case = "library"
        src = self.home / case
        src.mkdir()
        self.src = src
        path = src / "words.txt"
        path.write_bytes(b"pair one two names and numbers \r\n" * 530)
        bench = study.base.tools.bench
        manifest = {path.name: [path.stat().st_size, bench.sha(path)]}
        file = study.base.path(self.home, case, "deep31")
        archive.pack([src], file, self.plan(optimize=True, sample_mib=1))
        before = bench.sha(file)
        for memory in (False, True):
            for key in ("deep31", "deep32"):
                job = study.prepare_job(
                    self.home, case, key, manifest, archive, "tar", protocol, memory=memory
                )
                row = job(1)
                self.assertEqual((row["key"], row["reader"]), (key, "aca" + key[-2:]))
                self.assertEqual(row.get("archive_key", key), "deep31")
                self.assertTrue(row["verified"])
                self.assertEqual(row["archive_bytes"], file.stat().st_size)
                self.assertEqual(row["workers"], 1 if memory else 4)
        self.assertEqual([file], list(self.home.glob("*.dat")))
        self.assertEqual(bench.sha(file), before)

    def test_wrong_reader_rejected(self):
        protocol = study.study("volume")
        with patch.object(study.previous, "prepare_job") as setup:
            setup.return_value.return_value = dict(key="aca31", reader="aca31", verified=True)
            trial = study.prepare_job(
                None, "library", "aca32", {}, None, "tar", protocol, memory=True
            )
            with self.assertRaises(ACAError):
                trial(1)
