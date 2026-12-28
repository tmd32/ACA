"""Independent checks for separate views of the public sequence sets."""

import json
import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from aca import distant, service
from aca.core import ACAError
from examples import compare_sequences as study
from examples import sequence_inputs as seq


class SequenceComparison(unittest.TestCase):
    def test_separate_views_and_profiles(self):
        self.assertEqual(
            study.FEATURES, tuple(x for x in distant.ALL_FEATURES if x not in ("mesh", "midi"))
        )
        self.assertEqual(study.FRESH, ("pitch", "velocity", "midi", "generated"))
        self.assertEqual(sum(v[0] for v in seq.SOURCES.values()), 1113)
        self.assertEqual(sum(v[1] for v in seq.SOURCES.values()), 50519503)
        self.assertEqual(len(set(seq.ALL)), 13)
        cases = set()
        for g in study.SUITES:
            protocol = study.study(g)
            self.assertFalse(cases.intersection(protocol.cases))
            cases.update(protocol.cases)
            self.assertEqual(protocol.pack_order, study.CASES[g])
            self.assertEqual(protocol.holdout, study.CASES[g] if g in seq.VIEWS else ())
            self.assertEqual(protocol.methods, study.SINGLE if g in study.DIRECT else study.ARCHIVE)
        for prior, current in zip(study.PRIOR, study.CURRENT, strict=True):
            for case in (None, *study.CASES["macro"]):
                old = study._options(case, prior)
                new = study._options(case, current)
                for options in (old, new):
                    if "propose" in options:
                        options["propose"] = options["propose"].args
                if current == "pair28":
                    self.assertEqual(new["features"].pop(), "shifts")
                self.assertEqual(old, new)
        with self.assertRaises(ValueError):
            study.options("deep26")
        with self.assertRaises(ValueError):
            study.study("unknown")

    def test_projection_preserves_members_and_order(self):
        def parse(raw):
            return SimpleNamespace(
                tracks=[
                    [
                        SimpleNamespace(type="meta"),
                        SimpleNamespace(type="note_on", note=raw[0], velocity=15),
                    ],
                    [
                        SimpleNamespace(type="note_off", velocity=99),
                        SimpleNamespace(type="note_on", note=51, velocity=0),
                        SimpleNamespace(type="note_on", note=20, velocity=raw[-1]),
                    ],
                ]
            )

        first = bytes((21, 55, 1))
        last = bytes((43, 21))
        result = seq.projection([first, last], 2, parse)
        self.assertEqual(result["pitch"], bytes((21, 20, 43, 20)))
        self.assertEqual(result["velocity"], bytes((15, 1, 15, 21)))
        self.assertEqual(result["midi"], struct.pack("<I3sI2s", 3, first, 2, last))
        for bad in ([None], [first], [], [b"", first]):
            with self.assertRaises(ValueError):
                seq.projection(bad, 2, parse)
        with self.assertRaises(ValueError):
            seq.partition(b"wrong", "test")

    def test_controls_and_offline_copy(self):
        for k in seq.SYNTHETIC:
            self.assertEqual(seq.synthetic(k, 699), seq.synthetic(k, 3500)[:699])
        with self.assertRaises(ValueError):
            seq.synthetic("unknown")
        with tempfile.TemporaryDirectory() as base:
            root = Path(base)
            dest = root / "data"
            catalog = root / "catalog.json"
            entries = {k: k.encode() * 100 for k in seq.ALL}
            manifest = {k: seq.describe(k, data) for k, data in entries.items()}
            catalog.write_text(json.dumps(manifest), encoding="utf-8")
            with (
                patch.object(seq, "MANIFEST", catalog),
                patch.object(seq, "generate", return_value=entries.items()),
            ):
                seq.collect(dest, downloads=root)
                with self.assertRaises(FileExistsError):
                    seq.collect(dest, downloads=root)
                with self.assertRaises(ValueError):
                    seq.collect(root / "second", downloads=root, fetch=True)
                for g in study.FRESH:
                    for k in study.CASES[g]:
                        inputs = study.prepare(dest, root, k, g)
                        self.assertEqual(tuple(inputs), (seq.name(k),))
                        self.assertEqual((root / k / seq.name(k)).read_bytes(), entries[k])
                manifest["translated"]["name"] = "../file"
                catalog.write_text(json.dumps(manifest), encoding="utf-8")
                with self.assertRaises(ACAError):
                    seq.manifest()

    def test_independent_caps(self):
        with tempfile.TemporaryDirectory() as home:
            src = Path(home) / "src"
            dst = Path(home) / "dst"
            src.mkdir()
            dst.mkdir()
            ws = service.Workspace(src, dst)
            for kernel in (None, SimpleNamespace(unshifts=True), service.kernels):
                with patch.object(service, "kernels", kernel):
                    status = ws.status()
                    self.assertEqual(
                        status["native_shift_encoder"], hasattr(kernel, "shift_candidates")
                    )
                    self.assertEqual(status["native_shifts"], hasattr(kernel, "unshifts"))
                    self.assertFalse(status["allow_write"])
