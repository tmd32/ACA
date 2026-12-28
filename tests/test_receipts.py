"""Full verification stays the default. Only a trusted index can select group payloads."""

import hashlib
import random
import struct
from compression import zstd
from unittest.mock import patch

from aca import archive, cli, dictionaries, rules, solid
from aca.core import ACAError, Cancelled, Monitor
from aca.service import Workspace

from .test_edits import BASE, packed_fixture
from .test_engine import Fixtures
from .test_long_range import multi
from .test_solid import file
from .test_versions import group, signature


def sha(data):
    return hashlib.sha256(data).digest()


def entry(name, number, data):
    return file(name, len(data)) + b"S" + solid.SPAN.pack(number, 0, len(data))


def group_bytes(number, data):
    return b"G" + solid.GHEAD.pack(number, len(data), len(data), 0, sha(data)) + data


def page_bytes(data):
    body = zstd.compress(data)
    return b"M" + solid.PAGE_HEAD.pack(len(data), len(body)) + body


def branches(alias=b"b", value=b"xyz", name=b"d/alias", version=26):
    a, b = b"abc", value
    one = entry(b"a", 1, a) + entry(b"b", 0, b)
    two = b"D" + solid.U32.pack(1) + b"d"
    two += entry(name, int(alias == b"a"), b)
    two += file(b"d/zero", 0)
    two += b"D" + solid.U32.pack(7) + b"d/empty"
    prefix = signature(version) + group_bytes(1, a) + page_bytes(one)
    wire = prefix + group_bytes(0, b) + page_bytes(two) + b"E"
    return wire + sha(wire)


class Receipt(Fixtures):
    def issue(self, wire=None):
        if wire is not None:
            self.archive.write_bytes(wire)
        result = archive.read_archive(self.archive, mode="verify")
        self.assertTrue(result["verified"])
        self.assertTrue(result["archive_verified"])
        self.assertEqual(result["verification_scope"], "archive")
        self.assertEqual(result["skipped_groups"], 0)
        return result["member_receipt"]

    def reject(self, **kw):
        with self.assertRaises(ACAError):
            self.restore(**kw)
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.home.glob(".aca-*")))

    def partial(self, result, count):
        self.assertTrue(result["selected_verified"])
        self.assertFalse(result["verified"])
        self.assertFalse(result["archive_verified"])
        self.assertEqual(result["verification_scope"], "member")
        self.assertEqual(result["decoded_groups"], count)
        self.assertEqual(result["skipped_groups"] + count, result["solid_groups"])
        self.assertIsNone(result["stream_sha256"])
        self.assertNotIn("member_receipt", result)

    def test_index_layout_and_every_solid_version(self):
        for v in range(6, 27):
            body = signature(v) + group() + b"E"
            wire = body + sha(body)
            code = self.issue(wire)
            # Independent reconstruction of the fixed version 1 receipt.
            raw, packed = struct.unpack_from("<II", wire, 9)
            self.assertGreater(raw, 0)
            start = 17 + packed
            digest = hashlib.sha256(
                b"ACA member index v1\0"
                + wire[:17]
                + wire[start : start + 46]
                + wire[-33:]
                + struct.pack("<Q", len(wire))
                + wire[17:start]
            )
            self.assertEqual(code, "aca-index-v1-" + digest.hexdigest())
            dest = self.home / f"r{v}"
            self.partial(
                archive.read_archive(
                    self.archive, mode="restore", member="x", receipt=code, destination=dest
                ),
                1,
            )
            self.assertEqual((dest / "x").read_bytes(), b"wire")

    def test_member_is_explicit_and_receipt_is_strict(self):
        code = self.issue(branches())
        listed = archive.read_archive(self.archive, mode="list")
        self.assertNotIn("member_receipt", listed)
        self.assertFalse(listed["verified"])
        for mode in ("verify", "list"):
            with self.assertRaises(ACAError):
                archive.read_archive(self.archive, mode=mode, receipt=code)
        self.reject(receipt=code)
        for name in ("", "no-entry", "./a", "a/../b", "/b", False):
            self.reject(member=name, receipt=code)
        for bad in (
            "",
            1,
            False,
            b"token",
            code[1:],
            code.upper(),
            code + " ",
            code[:-1] + "g",
            "0" * 64,
            "aca-index-v1-" + "0" * 64,
        ):
            self.reject(member="b", receipt=bad)
        self.reject(member="d", receipt=code, max_bytes=2)
        (self.src / "legacy").write_bytes(b"archive")
        old = self.home / "old.aca"
        archive.pack([self.src], old, self.plan())
        self.assertNotIn("member_receipt", archive.read_archive(old))
        with self.assertRaisesRegex(ACAError, "solid archive"):
            archive.read_archive(
                old, mode="restore", member=self.src.name, receipt=code, destination=self.dest
            )
        self.assertFalse(self.dest.exists())

    def test_alias_in_a_subtree_and_empty_outputs(self):
        code = self.issue(branches())
        self.assertEqual(code, self.issue())
        with patch.object(solid, "expand", wraps=solid.expand) as unpack:
            r = self.restore(member="d", receipt=code, max_bytes=3)
            self.assertEqual(unpack.call_count, 1)
        self.partial(r, 1)
        self.assertEqual(r["group_payload_bytes"], 3)
        self.assertEqual(r["selected_entries"], 4)
        self.assertEqual((self.dest / "d" / "alias").read_bytes(), b"xyz")
        self.assertEqual((self.dest / "d" / "zero").read_bytes(), b"")
        self.assertTrue((self.dest / "d" / "empty").is_dir())
        self.assertFalse((self.dest / "b").exists())
        for i, name in enumerate(("d/zero", "d/empty")):
            dest = self.home / str(i)
            r = archive.read_archive(
                self.archive,
                mode="restore",
                member=name,
                receipt=code,
                destination=dest,
                max_bytes=0,
            )
            self.partial(r, 0)
            self.assertEqual(r["group_payload_bytes"], 0)
            self.assertTrue((dest / name).exists())

    def test_order_and_scatter_across_sparse_group_ids(self):
        wire, expected = multi()
        code = self.issue(wire)
        with patch.object(solid, "expand", wraps=solid.expand) as unpack:
            r = self.restore(member="t/target", receipt=code, memory_mib=1, group_workers=8)
        self.partial(r, 6)
        self.assertLessEqual(r["peak_estimated_workspace_bytes"], 12)
        self.assertLessEqual(r["max_in_flight"], 6)
        self.assertEqual(unpack.call_count, 6)
        self.assertEqual(r["decoded_bytes"], 12)
        self.assertEqual((self.dest / "t/target").read_bytes(), expected)
        self.assertFalse((self.dest / "t/other").exists())

    def test_unselected_frame_is_never_requested(self):
        wire = branches()
        code = self.issue(wire)
        # The first physical group holds the bytes of member "a".
        lo = 8 + 1 + solid.GHEAD.size
        hi = lo + 3
        self.assertEqual(wire[lo:hi], b"abc")
        read = solid._exact

        def watch(stream, n):
            start = stream.tell()
            self.assertTrue(start + n <= lo or start >= hi)
            return read(stream, n)

        with patch.object(solid, "_exact", watch):
            self.partial(self.restore(member="b", receipt=code), 1)
        self.assertEqual((self.dest / "b").read_bytes(), b"xyz")

    def test_group_payload_digest_still_required(self):
        wire = branches()
        code = self.issue(wire)
        start = 8 + 1 + solid.GHEAD.size
        self.archive.write_bytes(wire[:start] + b"bad" + wire[start + 3 :])
        self.reject(receipt=code, member="a")

    def test_receipt_does_not_vouch_for_skipped_bytes(self):
        wire, expected = multi()
        code = self.issue(wire)
        # Group 6 contributes only to t/other. Preserve the original footer.
        damaged = wire[:-34] + bytes([wire[-34] ^ 1]) + wire[-33:]
        self.archive.write_bytes(damaged)
        with self.assertRaises(ACAError):
            self.issue()
        self.reject(member="t/target")
        self.reject(member="t/other", receipt=code)
        r = self.restore(member="t/target", receipt=code)
        self.partial(r, 6)
        self.assertEqual((self.dest / "t/target").read_bytes(), expected)

    def test_binding_even_with_original_footer(self):
        original = branches()
        code = self.issue(original)
        variants = (
            branches(name=b"d/other"),
            branches(alias=b"a"),
            branches(version=25),
            branches(value=b"zzz"),
        )
        with patch.object(solid, "expand", wraps=solid.expand) as unpack:
            for other in variants:
                for candidate in (other, other[:-32] + original[-32:]):
                    self.archive.write_bytes(candidate)
                    self.reject(member="d", receipt=code)
            for invalid in (original[:-1], original + b" ", original[:-32] + bytes(32)):
                self.archive.write_bytes(invalid)
                self.reject(member="d", receipt=code)
            self.assertEqual(unpack.call_count, 0)

    def test_cancel_and_existing_folder(self):
        code = self.issue(branches())

        class Stop(Monitor):
            def tick(self, phase, **kw):
                if phase == "restore":
                    self.stop.set()
                super().tick(phase, **kw)

        with self.assertRaises(Cancelled):
            self.restore(member="d", receipt=code, monitor=Stop())
        self.assertFalse(list(self.home.glob(".aca-*")))
        self.dest.mkdir()
        (self.dest / "sentinel").write_bytes(b"x")
        with self.assertRaises(ACAError):
            self.restore(member="d", receipt=code)
        self.assertEqual((self.dest / "sentinel").read_bytes(), b"x")

    def test_dictionary_id_and_integrity(self):
        rng = random.Random(1)
        common = rng.randbytes(800)
        for i in range(60):
            (self.src / f"{i}.bin").write_bytes(common + rng.randbytes(120))
        plan = self.plan(shared_dict=True, file_frames=True, group_mib=16, sample_mib=1)
        result = archive.pack([self.src], self.archive, plan)
        self.assertGreater(result["dictionary_groups"], 1)
        code = self.issue()
        wire = self.archive.read_bytes()
        self.assertEqual(wire[8:9], b"K")
        at = 9 + dictionaries.HEADER.size + 16
        self.archive.write_bytes(wire[:at] + bytes([wire[at] ^ 1]) + wire[at + 1 :])
        member = self.src.name + "/1.bin"
        self.reject(receipt=code, member=member)
        self.archive.write_bytes(wire)
        result = self.restore(member=member, receipt=code, decoder="stream")
        self.partial(result, 1)
        self.assertEqual((self.dest / member).read_bytes(), (self.src / "1.bin").read_bytes())

    def test_patch_selection_with_unselected_basis(self):
        for prefix in (True, False):
            base = random.Random(20 if prefix else 771).randbytes(31123 if prefix else 192 * 1024)
            if prefix:
                other = base[:2508] + b"added information" + base[2508:]
            else:
                other = bytearray(base)
                other[19::32] = bytes(len(other[19::32]))
            (self.src / "a.bin").write_bytes(base)
            (self.src / "z.bin").write_bytes(other)
            p = self.plan(
                optimize=prefix, file_frames=True, features=["predict"], cdc=False, sample_mib=1
            )
            path = self.home / f"{prefix}.aca"
            archive.pack([self.src], path, p)
            full = archive.read_archive(path)
            code = full["member_receipt"]
            self.assertEqual(full["predicted_blocks"], 1)
            self.assertEqual(full["prefix_blocks"], int(prefix))
            for name, expected, n in (("z.bin", other, 1), ("a.bin", base, 0)):
                member = self.src.name + "/" + name
                dest = self.home / f"{prefix}{name}"
                result = archive.read_archive(
                    path, mode="restore", member=member, destination=dest, receipt=code
                )
                self.partial(result, 1)
                self.assertEqual(result["decoded_predictions"], n)
                self.assertEqual((dest / member).read_bytes(), expected)
                self.assertEqual([p.name for p in (dest / self.src.name).iterdir()], [name])

    def test_edit_without_native_code(self):
        with patch.object(rules, "kernels", None):
            code = self.issue(packed_fixture())
            result = self.restore(member="result.bin", receipt=code)
        self.partial(result, 1)
        self.assertEqual(result["decoded_predictions"], 1)
        self.assertEqual((self.dest / "result.bin").read_bytes(), BASE)
        self.assertFalse((self.dest / "base.bin").exists())

    def test_cli_and_workspace(self):
        self.archive.write_bytes(branches())
        parser = cli.parser()
        args = parser.parse_args(["verify", str(self.archive)])
        code = cli.dispatch(args)["member_receipt"]
        out = self.home / "cli"
        args = parser.parse_args(
            ["restore", str(self.archive), str(out), "--receipt", code, "--member", "d"]
        )
        self.partial(cli.dispatch(args), 1)
        self.assertEqual((out / "d" / "alias").read_bytes(), b"xyz")
        dest = self.home / "workspace"
        dest.mkdir()
        path = dest / self.archive.name
        path.write_bytes(branches())
        w = Workspace(self.src, dest, allow_write=True)
        self.assertTrue(w.status()["member_receipts"])
        m = Monitor()
        self.assertEqual(w.archive(m, "verify", path.name)["member_receipt"], code)
        result = w.archive(
            m, "restore", path.name, destination="recovered", member="b", receipt=code
        )
        self.partial(result, 1)
        self.assertEqual((dest / "recovered" / "b").read_bytes(), b"xyz")
