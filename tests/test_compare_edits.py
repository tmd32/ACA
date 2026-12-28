"""Public history preparation and full block reconstruction in the memory test."""

import hashlib
import io
import tarfile
import zipfile
from compression import zstd
from unittest.mock import patch

from aca import archive, distant, solid
from aca.core import ACAError
from examples import compare_edits as bench
from examples import edit_memory
from examples import history_inputs as inputs
from examples import history_synthetic as synthetic
from tests.test_edits import NO_CHANGE, sha
from tests.test_engine import Fixtures


class CompareHistory(Fixtures):
    def test_isolated_profiles(self):
        self.assertEqual(
            bench.FEATURES,
            tuple(
                v
                for v in distant.ALL_FEATURES
                if v not in ("precision", "deflate", "shifts", "mesh", "midi")
            ),
        )
        for suite in bench.SUITES:
            proto = bench.study(suite)
            self.assertEqual(tuple(bench.CASES[suite]), proto.cases)
            self.assertEqual(len(proto.methods), 11)
            for version, prev in zip(bench.CURRENT, bench.PRIOR, strict=True):
                opts = proto.options(version)
                self.assertEqual(opts.get("file_frames", False), suite == "frames")
                old = proto.options(prev)
                if version == "pair24":
                    self.assertEqual(old.pop("features"), list(bench.previous.FEATURES))
                    self.assertEqual(opts.pop("features"), list(bench.FEATURES))
                self.assertEqual(old, opts)
        self.assertEqual(bench.study("history").cases, bench.study("frames").cases)
        with self.assertRaises(ValueError):
            bench.study("unknown")
        with self.assertRaises(ValueError):
            bench.options("raw9e")
        with self.assertRaises(ACAError):
            bench.validate_readers(archive)

    def test_releases(self):
        source = set()
        for family, versions in inputs.RELEASES.items():
            for version in versions:
                name, urls = inputs.location(family, version)
                self.assertNotIn(name, source)
                self.assertTrue(all(x.startswith("https://") for x in urls))
                source.add(name)
        self.assertEqual(len(source), 20)
        with self.assertRaises(ACAError):
            inputs.location("zones", "../bad")
        with self.assertRaises(ValueError):
            inputs.collect(self.home / "bad", fetch=True, downloads=self.src)
        with self.assertRaises(ValueError):
            inputs.collect(self.home / "bad", fetch=True, suite="generated")
        with self.assertRaises(FileExistsError):
            inputs.collect(self.src, fetch=True)
        with self.assertRaises(ACAError):
            inputs.split("ucd", "14.0.0", b"")
        self.assertEqual(inputs.split("ucd", "14.0.0", b"123"), {"UnicodeData.txt": b"123"})

    def test_bounded_selection(self):
        def bundle(names, link=False):
            b = io.BytesIO()
            with tarfile.open(mode="w:gz", fileobj=b) as tar:
                for name in names:
                    item = tarfile.TarInfo(name)
                    if link:
                        item.type = tarfile.SYMTYPE
                        item.linkname = "other"
                    else:
                        item.size = 1
                    tar.addfile(item, io.BytesIO(b"1"))
            return b.getvalue()

        sample = bundle([*sorted(inputs.TEXT), "ignored"])
        self.assertEqual(set(inputs.split("zones", "2024a", sample)), inputs.TEXT)
        self.assertEqual(inputs.split("gzipzones", "2024a", sample), {"zones.tar.gz": sample})
        for name in ("package/../bad.json", "package/./x.json", "package/CON.json"):
            with self.assertRaises(ACAError):
                inputs.split("cldrcore", "46.0.0", bundle([name]))
        with self.assertRaises(ACAError):
            inputs.split("zones", "2024a", bundle(["africa"], True))
        art = io.BytesIO()
        with zipfile.ZipFile(art, "w") as z:
            for name in (*inputs.SQLITE, "extra.py"):
                z.writestr("sqlite-amalgamation-3450000/" + name, b"int x;")
        self.assertEqual(
            set(inputs.split("amalgamation", "3450000", art.getvalue())), inputs.SQLITE
        )
        with self.assertRaises(ACAError):
            inputs.split("amalgamation", "3450300", art.getvalue())

    def test_generated_clones_and_integrity(self):
        root = self.home / "cases"
        data = synthetic.generate(32768, 3, 73)
        expected = {c: inputs.describe(x) for c, x in data.items()}
        self.assertEqual(data, synthetic.generate(32768, 3, 73))
        self.assertEqual(len(set(data["distinct"].values())), 3)
        self.assertEqual(len(set(data["duplicate"].values())), 1)
        with self.assertRaises(ACAError):
            inputs.write(root, data, {c: {} for c in data})
        self.assertFalse(root.exists())
        inputs.write(root, data, expected)
        with self.assertRaises(FileExistsError):
            inputs.write(root, data, expected)
        for case in data:
            self.assertEqual(inputs.prepare(root, case, expected[case]), expected[case])
            self.assertTrue(inputs.public_bench.tarpath(root, case).is_file())

    def test_known_group_dictionary_and_mixed_extent_kinds(self):
        rows = [(b"field-" + str(i).encode() + b"-values " * 2) * 80 for i in range(128)]
        bank = zstd.train_dict(rows, 2048)
        x = b"".join(rows[:11])
        y = x[:-7] + b"changed"
        z = x + b"words"
        begin = (
            solid.MAGIC21
            + b"K"
            + solid.dictionaries.HEADER.pack(1, len(bank.dict_content), sha(bank.dict_content))
            + bank.dict_content
        )
        compressed = solid.U32.pack(1) + zstd.compress(x, zstd_dict=bank.as_undigested_dict)
        body = (
            begin
            + b"G"
            + solid.GHEAD.pack(0, len(x), len(compressed), solid.DICT_ZSTD, sha(x))
            + compressed
        )
        name = b"compiled.bin"
        meta = (
            b"F" + solid.U32.pack(len(name)) + name + solid.U64.pack(2 * len(x) + len(y) + len(z))
        )
        meta += b"S" + solid.SPAN.pack(0, 0, len(x))
        w, delta = distant._residual(x, y)
        meta += b"X" + distant.PATCH.pack(0, 0, len(x), w, len(delta), sha(y)) + delta
        for tag, target, frame in (
            (b"Y", z, distant._prefix(x, z)),
            (b"Z", x, zstd.compress(NO_CHANGE)),
        ):
            meta += (
                tag
                + distant.PREFIX.pack(0, 0, len(x), len(target), len(frame), sha(target))
                + frame
            )
        encoded = zstd.compress(meta)
        body += b"M" + solid.PAGE_HEAD.pack(len(meta), len(encoded)) + encoded + b"E"
        self.archive.write_bytes(body + sha(body))
        info = archive.read_archive(self.archive)
        self.assertEqual(info["predicted_blocks"], 3)
        self.assertEqual(info["dictionary_count"], 1)
        expected = x + y + z + x
        names = {name.decode(): [len(expected), hashlib.sha256(expected).hexdigest()]}
        locations = {}

        def layout(numbers, records):
            locations.update(edit_memory.index_memory._spans(names, numbers, records))

        decode = edit_memory._preload(archive, self.archive, len(expected), files=1, layout=layout)
        for _ in range(2):
            blocks = decode()
            self.assertEqual(blocks, [x, y, z, x])
            edit_memory.index_memory._check_files(blocks, names, locations)
        # The timed closure calls the actual inverse on every pass.
        with patch.object(distant, "restore_edit", wraps=distant.restore_edit) as inverse:
            decode()
            self.assertEqual(inverse.call_count, 1)
        with self.assertRaises(ACAError):
            edit_memory._preload(archive, self.archive, len(expected), files=2, layout=layout)
