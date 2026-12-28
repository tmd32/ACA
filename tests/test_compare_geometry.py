"""Registration, trust boundaries and case selection for the GLB study."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aca import distant
from aca.core import ACAError
from examples import compare_geometry as study
from examples import geometry_inputs as glb


class GeometryStudy(unittest.TestCase):
    def test_boundaries_and_controls(self):
        self.assertEqual(study.FEATURES, tuple(x for x in distant.ALL_FEATURES if x != "midi"))
        self.assertEqual(study.FRESH, ("models", "textures", "gallery"))
        self.assertEqual(len(glb.GEOMETRY), 4)
        self.assertEqual(len(glb.TEXTURES), 3)
        self.assertEqual(set(glb.GEOMETRY).intersection(glb.TEXTURES), set())
        self.assertEqual(set(glb.GEOMETRY + glb.TEXTURES), set(glb.SOURCES))
        self.assertEqual(sum(glb.source(c)["size"] for c in glb.SCENES), 44903348)
        for c in ("DirectionalLight", "TransmissionTest", "DiffuseTransmissionTeacup"):
            self.assertNotIn(c, glb.SCENES)
        seen = set()
        for suite in study.SUITES:
            protocol = study.study(suite)
            self.assertFalse(seen.intersection(protocol.cases))
            seen.update(protocol.cases)
            self.assertEqual(protocol.pack_order, study.CASES[suite])
            self.assertEqual(
                protocol.holdout, study.CASES[suite] if suite in ("models", "textures") else ()
            )
            self.assertEqual(
                protocol.methods, study.SINGLE if suite in study.DIRECT else study.ARCHIVE
            )
        self.assertEqual(len(seen), 47)
        for prior, current in zip(study.PRIOR, study.CURRENT, strict=True):
            for case in (None, *study.CASES["macro"]):
                old = study._options(case, prior)
                new = study._options(case, current)
                for row in (old, new):
                    if "propose" in row:
                        row["propose"] = row["propose"].args
                if current == "pair29":
                    self.assertIn("mesh", new["features"])
                    new["features"].remove("mesh")
                self.assertEqual(old, new)
        with self.assertRaises(ValueError):
            study.options("deep27")
        with self.assertRaises(ValueError):
            study.study("unknown")
        with self.assertRaises(ValueError):
            glb.name("combined")
        with self.assertRaises(ValueError):
            glb.members("../model")
        with self.assertRaises(ValueError):
            glb.files("gallery")
        with self.assertRaises(ValueError):
            study.prepare(None, None, "combined", "models")

    def test_offline_catalog_and_hash_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            inputs = folder / "source"
            inputs.mkdir()
            manifest = folder / "manifest.json"
            rows = {}
            with patch.dict(glb.SOURCES), patch.object(glb, "MANIFEST", manifest):
                for i, key in enumerate(glb.SCENES):
                    data = bytes([64 + i]) * (i + 129)
                    (inputs / glb.name(key)).write_bytes(data)
                    blob = b"blob " + str(len(data)).encode() + b"\0" + data
                    sha = hashlib.sha1(blob, usedforsecurity=False).hexdigest()
                    glb.SOURCES[key] = (len(data), sha, "0" * 64, 25, 50)
                    rows[key] = glb.check(key, data)
                    with self.assertRaises(ACAError):
                        glb.check(key, bytes(len(data)))
                manifest.write_text(json.dumps(rows), encoding="utf8")
                glb.collect(folder / "target", downloads=inputs)
                for k in glb.SCENES:
                    name = glb.name(k)
                    self.assertEqual(
                        (inputs / name).read_bytes(), (folder / "target" / name).read_bytes()
                    )
                self.assertEqual(len(glb.members("combined")), 7)
                self.assertEqual(len(glb.files("textures")), 3)
                with self.assertRaises(FileExistsError):
                    glb.collect(folder / "target", downloads=inputs)
                with self.assertRaises(ValueError):
                    glb.collect(folder / "bad", downloads=inputs, fetch=True)
                (inputs / glb.name(glb.SCENES[0])).write_bytes(b"incorrect")
                with self.assertRaises((ValueError, ACAError)):
                    glb.collect(folder / "broken", downloads=inputs)
                manifest.write_text("{}", encoding="utf8")
                with self.assertRaises(ACAError):
                    glb.manifest()
