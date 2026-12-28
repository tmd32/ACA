"""Registration, trust boundaries and case selection for the Groove MIDI study."""

import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from aca import distant
from aca.core import ACAError
from examples import compare_groove as study
from examples import groove_inputs as groove


class PerformanceStudy(unittest.TestCase):
    def test_boundaries_and_controls(self):
        self.assertEqual(study.FEATURES, distant.ALL_FEATURES)
        self.assertEqual(study.FRESH, ("drums", "takes"))
        self.assertEqual(groove.SPLITS, ("test", "validation", "train"))
        self.assertEqual(groove.PARTS, study.CASES["drums"])
        self.assertEqual(study.CASES["takes"], ("sessions",))
        self.assertEqual(groove.source()["size"], 3260318)
        seen = set()
        for suite in study.SUITES:
            protocol = study.study(suite)
            self.assertFalse(seen.intersection(protocol.cases))
            seen.update(protocol.cases)
            self.assertEqual(protocol.pack_order, study.CASES[suite])
            self.assertEqual(protocol.holdout, study.CASES[suite] if suite == "drums" else ())
            self.assertEqual(
                protocol.methods, study.SINGLE if suite in study.DIRECT else study.ARCHIVE
            )
        self.assertEqual(len(seen), 51)
        for prior, current in zip(study.PRIOR, study.CURRENT, strict=True):
            for case in (None, *study.CASES["macro"]):
                old = study._options(case, prior)
                new = study._options(case, current)
                for row in (old, new):
                    if "propose" in row:
                        row["propose"] = row["propose"].args
                if current == "pair30":
                    self.assertIn("midi", new["features"])
                    new["features"].remove("midi")
                self.assertEqual(old, new)
        with self.assertRaises(ValueError):
            study.options("deep28")
        with self.assertRaises(ValueError):
            study.study("unknown")
        with self.assertRaises(ValueError):
            groove.name("sessions")
        with self.assertRaises(ValueError):
            groove.members("../model")
        with self.assertRaises(ValueError):
            groove.files("takes")
        with self.assertRaises(ValueError):
            study.prepare(None, None, "sessions", "drums")

    @staticmethod
    def fixture(corrupt=False):
        f = io.BytesIO()
        rows = ["midi_filename,split"]
        packed = {k: bytearray() for k in groove.PARTS}
        with zipfile.ZipFile(f, "w") as z:
            for i in range(1150):
                filename = f"artiste/{1150 - i}.mid"
                take = b"MThd" + i.to_bytes(3, "big")
                group = groove.SPLITS[i % 3]
                z.writestr("groove/" + filename, take)
                rows.append(f"{filename},{group}")
                packed["drum" + group].extend(len(take).to_bytes(4, "little") + take)
            if corrupt:
                rows.append(rows[1])
            z.writestr("groove/info.csv", "\r\n".join(rows))
        return f.getvalue(), packed

    def test_verified_catalog_and_order(self):
        raw, packed = self.fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / groove.NAME).write_bytes(raw)
            manifest = root / "index.json"
            with patch.multiple(
                groove, MANIFEST=manifest, SIZE=len(raw), SHA256=groove._digest(raw)
            ):
                contents = groove.prepare(raw)
                for k, b in packed.items():
                    self.assertEqual(contents[k], {groove.name(k): bytes(b)})
                self.assertEqual(len(contents["sessions"]), 1150)
                self.assertEqual(
                    contents["sessions"]["take1149.mid"], b"MThd" + (1149).to_bytes(3, "big")
                )
                with self.assertRaises(ACAError):
                    groove.prepare(raw[:-1] + bytes([(raw[-1] + 1) % 256]))
                data = groove.describe(contents)
                manifest.write_text(json.dumps(data), encoding="utf-8")
                self.assertEqual(groove.members("sessions"), data["sessions"])
                self.assertEqual(tuple(groove.files("drums")), groove.PARTS)
                with self.assertRaises(ValueError):
                    groove.collect(root / "bad", downloads=root, fetch=True)
                target = root / "takes"
                groove.collect(target, downloads=root)
                with self.assertRaises(FileExistsError):
                    groove.collect(target, downloads=root)
                for k, b in packed.items():
                    self.assertEqual((target / groove.name(k)).read_bytes(), b)
                self.assertEqual((target / "take0000.mid").read_bytes(), b"MThd\0\0\0")
                (target / "take0000.mid").write_bytes(b"MThdxyz")
                with self.assertRaises(ACAError):
                    study.prepare(target, root / "out", "sessions", "takes")
                data["sessions"].pop("take0000.mid")
                manifest.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(ACAError):
                    groove.manifest()

    def test_duplicate_and_unpinned_input(self):
        raw, _ = self.fixture(True)
        with self.assertRaises(ACAError):
            groove.prepare(raw)
        with patch.multiple(groove, SIZE=len(raw), SHA256=groove._digest(raw)):
            with self.assertRaises(ACAError):
                groove.prepare(raw)
