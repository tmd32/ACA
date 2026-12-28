"""Offline tests for the multilingual and mixed-corpus comparisons."""

import io
import tarfile
import unittest
import zipfile
from compression import zstd
from unittest.mock import patch

from aca import archive, distant, solid
from aca.core import ACAError
from examples import compare_indexes as base
from examples import compare_phrases as bench
from examples import corpus_memory, fetch_texts, text_inputs
from tests.test_compare_indexes import info
from tests.test_engine import Fixtures
from tests.test_utf8 import multilingual


def _zip(**items):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as f:
        for name, data in items.items():
            f.writestr(name, data)
    return buffer.getvalue()


class TextPreparation(Fixtures):
    def test_extraction_preserves_unicode_spaces_and_punctuation(self):
        src = "# sent_id = 1\r\n# text =  한 글\r\n# text =Hà Nội\n# text = é \n".encode()
        self.assertEqual(text_inputs.sentences(src, 3), " 한 글\nHà Nội\né \n".encode())
        with self.assertRaises(ValueError):
            text_inputs.sentences(src, 2)
        with self.assertRaises(UnicodeDecodeError):
            text_inputs.sentences(b"# text = \xff", 1)

    def test_download_limits_hash_and_no_clobber(self):
        class Source(io.BytesIO):
            def geturl(self):
                return "https://example.org/sample"

        with patch.object(fetch_texts, "urlopen") as get:
            with self.assertRaises(FileExistsError):
                fetch_texts.prepare(self.src)
            get.assert_not_called()
            get.return_value = Source(b"abc!")
            with self.assertRaisesRegex(ValueError, "mismatch"):
                fetch_texts._download(["https://example.org/sample"], "sample", *info(b"abc"))
            get.return_value = Source(b"bca")
            with self.assertRaisesRegex(ValueError, "mismatch"):
                fetch_texts._download(["https://example.org/sample"], "sample", *info(b"abc"))
            get.side_effect = [TimeoutError(), Source(b"abc")]
            with patch.object(fetch_texts.time, "sleep") as pause:
                actual = fetch_texts._download(
                    ["https://a.example", "https://b.example"], "sample", *info(b"abc")
                )
                pause.assert_called_once_with(1)
                self.assertEqual(actual, b"abc")
                get.assert_called_with("https://b.example", timeout=90)

    def test_pinned_local_inputs_no_implicit_overwrite(self):
        conllu = b"# text = hello\n# text =world\n"
        data = b"hello\nworld\n"
        blob = _zip(**{"a/ONE.TXT": b"one", "two.txt": b"two", "../ignored": b"ignored"})
        files = {
            "fixture": ("text.txt", *info(data)),
            "bible": ("one.txt", *info(b"one")),
            "world": ("two.txt", *info(b"two")),
        }
        ud = {"fixture": ("sample.conllu", *info(conllu), 2)}
        (self.src / "sample.conllu").write_bytes(conllu)
        target = self.home / "target"
        archive_path = self.src / "data.zip"
        with patch.multiple(
            text_inputs, FILES=files, TREEBANKS=ud, LARGE=("data.zip", *info(blob))
        ):
            archive_path.write_bytes(blob + b"!")
            with self.assertRaisesRegex(ValueError, "mismatch"):
                text_inputs.prepare(self.src, target)
            self.assertFalse(target.exists())
            archive_path.write_bytes(blob)
            text_inputs.prepare(self.src, target)
            self.assertEqual(
                {p.name: p.read_bytes() for p in target.iterdir()},
                {"text.txt": data, "one.txt": b"one", "two.txt": b"two"},
            )
            self.assertFalse((self.home / "ignored").exists())
            with self.assertRaises(FileExistsError):
                text_inputs.prepare(self.src, target)

    def test_zip_cardinality_and_member_digest(self):
        blob = _zip(**{"sample": b"a", "d/SAMPLE": b"b", "one": b"ok"})
        with zipfile.ZipFile(io.BytesIO(blob)) as source:
            for name, test in (("sample", b"a"), ("absent", b"b"), ("one", b"no"), ("one", b"!")):
                with self.subTest(case=name, payload=test), self.assertRaises(ValueError):
                    text_inputs._member(source, name, *info(test))


class Comparisons(Fixtures):
    def test_options_and_labels(self):
        study = bench.STUDY
        self.assertEqual(len(study.cases), 10)
        self.assertEqual(len(study.holdout), 9)
        self.assertEqual(study.cases, ("kaist", *study.holdout))
        self.assertEqual(study.pack_order, (*study.holdout, "kaist"))
        self.assertEqual(len(bench.CORPORA), 5)
        self.assertEqual(
            bench.PAIR_FEATURES,
            tuple(
                x
                for x in distant.ALL_FEATURES
                if x
                not in (
                    "units16",
                    "surfaces",
                    "alphabets",
                    "edits",
                    "precision",
                    "deflate",
                    "shifts",
                    "mesh",
                    "midi",
                )
            ),
        )
        self.assertEqual(len(study.methods), 10)
        for name in ("aca", "fast", "deep"):
            self.assertEqual(bench.options(name + "20"), bench.options(name + "21"))
        old = object()
        for key in study.methods:
            if key in base.EXTERNAL:
                with self.assertRaises(ValueError):
                    bench.options(key)
                with self.assertRaises(ValueError):
                    bench.control(self.home, "kaist", {}, key)
                continue
            opts = bench.options(key)
            self.assertTrue(opts["optimize"])
            for c in bench.CORPORA:
                large = bench.corpus_options(c, key)
                self.assertEqual(large["propose"].args, (c,))
                self.assertEqual(large["evolve"], 3)
                self.assertEqual({k: large[k] for k in opts}, opts)
                self.assertEqual("features" in large, key == "pair21")
            expected = (old, "aca20") if key.endswith("20") else (archive, "aca21")
            self.assertEqual(study.reader(key, old), expected)
        with self.assertRaises(ValueError):
            bench.corpus_options("missing", "aca21")

    def test_portable_and_new_reader_controls(self):
        case = "roundtrip"
        root = self.home / case
        root.mkdir()
        raw = multilingual()
        doc = root / "name.txt"
        doc.write_bytes(raw)
        manifest = {doc.name: info(raw)}
        for key, label in (("aca20", "aca21"), ("aca21", "portable21")):
            # Exercise the historical format with the 0.21 default features.
            features = tuple(k for k in bench.PAIR_FEATURES if k != "phrases")
            with patch.object(distant, "FEATURES", features):
                base.pack(self.home, case, key, manifest, archive, study=bench.STUDY)
            row = bench.control(self.home, case, manifest, key)
            self.assertEqual(row["reader"], label)
            self.assertTrue(row["verified"])
            run = corpus_memory.prepare(
                self.home, case, key, manifest, archive, study=bench.STUDY, large=False
            )
            self.assertTrue(run(1)["verified"])
        path = base.path(self.home, case, "aca21")
        self.assertEqual(path.read_bytes()[:8], solid.MAGIC18)

    def test_zstd_full_tar_checks_stream_and_files(self):
        case = "mixed"
        root = self.home / case
        root.mkdir()
        tools = base.tools.bench
        manifest = {}
        with tarfile.open(tools.tarpath(self.home, case), "x") as out:
            for i, payload in enumerate((b"abc" * 512, b"xyz", b"a" * 9000)):
                doc = root / f"{i}.txt"
                doc.write_bytes(payload)
                manifest[doc.name] = info(payload)
                tools.newtar(self.home, out, doc)
        key = "zstd6"
        target = base.path(self.home, case, key)
        tools.packbase(self.home, case, key, manifest, target)

        def decoder(frame, size):
            raw = zstd.decompress(frame)
            self.assertEqual(len(raw), size)
            return raw

        work = (self.home, case, key)
        job = corpus_memory.zstd_job(*work, manifest, decoder)
        result = job(1)
        self.assertTrue(result["verified"])
        self.assertEqual(result["bytes_in"], 10539)
        self.assertEqual(result["decoded_bytes"], tools.tarpath(self.home, case).stat().st_size)
        bad = {**manifest, "1.txt": info(b"bad")}
        with self.assertRaises(ACAError):
            corpus_memory.zstd_job(*work, bad, decoder)(1)
        with self.assertRaises(ACAError):
            corpus_memory.zstd_job(*work, manifest, lambda frame, size: bytes(size))(1)
        with self.assertRaises(ACAError):
            corpus_memory.zstd_job(*work, {"extra": info(b"")}, decoder)


if __name__ == "__main__":
    unittest.main()
