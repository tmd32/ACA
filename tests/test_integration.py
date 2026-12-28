import asyncio
import importlib.util
import json
import sys
import tempfile
import threading
import tomllib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from aca.cli import main
from aca.core import ACAError, Monitor
from aca.service import Jobs, Workspace

HAS_MCP = importlib.util.find_spec("mcp") is not None


class Integration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.src, self.out = self.root / "input", self.root / "output"
        self.src.mkdir()
        self.out.mkdir()
        (self.src / "test.json").write_bytes(b"{}\n" * 500)
        self.ws = Workspace(self.src, self.out)

    def cli(self, *args, fail=False):
        out, err = StringIO(), StringIO()
        with (
            patch.object(sys, "argv", ["aca", *map(str, args)]),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            self.assertEqual(main(), 1 if fail else 0, err.getvalue())
        return out.getvalue()

    def test_mixed_field_cli(self):
        from .test_fields import example

        (self.src / "pixels.bgra8").write_bytes(example())
        planpath = self.out / "policy.json"
        q = self.out / "pair.aca"
        cfg = json.loads(
            self.cli(
                "plan",
                self.src,
                "--sample-mib",
                1,
                "--by-extension",
                "--infer-fields",
                "--override",
                "ext.bgra8=auto-fields",
                "--save",
                planpath,
            )
        )
        self.assertLessEqual(cfg["sample_bytes"], 1048576)
        self.assertEqual(set(cfg["recipes"]), {"ext.json", "ext.bgra8"})
        self.assertEqual(cfg["groups"]["ext.bgra8"]["layout"]["stride"], 4)
        self.assertEqual(
            json.loads(self.cli("pack", q, self.src, "--plan", planpath))["program_blocks"], 1
        )
        self.cli("restore", q, self.out / "ready")
        self.assertEqual((self.out / "ready/input/pixels.bgra8").read_bytes(), example())
        self.assertEqual(
            (self.out / "ready/input/test.json").read_bytes(), (self.src / "test.json").read_bytes()
        )

    def test_workspace_scope(self):
        for bad in ("../x", "..", "C:/other", "/root", "sub//x", "a:b", "x\\y"):
            with self.assertRaises(ACAError):
                self.ws.sources([bad])
        for bad in ("sub/name.aca", "../x.aca", "CON.aca", "x.zip"):
            with self.assertRaises(ACAError):
                self.ws.output_file(bad)
        with self.assertRaises(ACAError):
            Workspace(self.src, self.root)

    def test_long_range_cli_and_workspace(self):
        saved = self.out / "long.json"
        self.cli("plan", self.src, "--long-range", "--save", saved)
        self.assertTrue(json.loads(saved.read_bytes())["long_range"])
        q = self.out / "wide.aca"
        self.cli("pack", q, self.src, "--plan", saved)
        result = json.loads(self.cli("restore", q, self.out / "long-check"))
        self.assertEqual(result["decoded_groups"], 1)
        self.assertTrue(result["long_range"])
        self.assertEqual((self.out / "long-check/input/test.json").read_bytes(), b"{}\n" * 500)
        ws = Workspace(self.src, self.out, allow_write=True)
        self.assertTrue(ws.status()["long_range"])
        m = Monitor()
        p = ws.measure(m, "plan", ["."], long_range=True)
        ws.create(m, p["plan_id"], "again.aca", 1)
        checked = ws.archive(m, "restore", "again.aca", destination="ws-long")
        self.assertEqual(checked["decoded_groups"], checked["solid_groups"])
        self.assertTrue(checked["verified"])

    def test_write_gate(self):
        m = Monitor()
        p = self.ws.measure(m, "plan", ["."])
        with self.assertRaisesRegex(ACAError, "read-only"):
            self.ws.create(m, p["plan_id"], "a.aca", 1)
        with self.assertRaisesRegex(ACAError, "read-only"):
            self.ws.archive(m, "restore", "a.aca", destination="dest")
        self.assertEqual(list(self.out.iterdir()), [])

    def test_cli(self):
        policy = self.out / "plan.json"
        archive = self.out / "my.aca"
        dest = self.out / "restored"
        self.cli("plan", self.src, "--save", policy, "--cross-file", "--override", "text=zstd-1")
        self.assertTrue(json.loads(policy.read_bytes())["cross_file"])
        self.cli("pack", archive, self.src, "--plan", policy)
        self.assertTrue(json.loads(self.cli("verify", archive))["verified"])
        self.assertTrue(json.loads(self.cli("list", archive))["members"])
        self.cli("restore", archive, dest)
        self.assertEqual(
            (dest / "input" / "test.json").read_bytes(), (self.src / "test.json").read_bytes()
        )
        self.cli("plan", self.src, "--save", policy, fail=True)

    def test_sample_comparison(self):
        from examples.compare_reuse import compare

        design = self.root / "design"
        design.mkdir()
        for d in (design, self.src):
            for i in range(2):
                (d / f"rows-{i}.json").write_bytes(
                    (b'{"row":1,"count":2}\n' * 200) + bytes([48 + i])
                )
        data = compare(self.src, design, rounds=1)
        self.assertTrue(data["compared"])
        self.assertEqual(len(data["medians"]), 6)
        solid = compare(self.src, design, rounds=1, solid=True)
        self.assertIn("aca-solid", solid["medians"])
        self.assertEqual(data["source_bytes"], sum(p.stat().st_size for p in self.src.iterdir()))

    def test_connection_config(self):
        args = ["connect", "--input-root", self.src, "--output-root", self.out]
        codex = tomllib.loads(self.cli(*args))
        client = json.loads(self.cli(*args, "--client", "json"))
        self.assertEqual(codex["mcp_servers"]["aca"]["args"], client["mcpServers"]["aca"]["args"])
        self.assertNotIn("--allow-write", client["mcpServers"]["aca"]["args"])

    def test_unicode_config_round_trip(self):
        source = self.root / "자료 📁"
        source.mkdir()
        config = self.cli("connect", "--input-root", source, "--output-root", self.out)
        self.assertTrue(config.isascii())
        self.assertIn(str(source.resolve()), tomllib.loads(config)["mcp_servers"]["aca"]["args"])

    def test_skill_export(self):
        target = self.root / "skills" / "aca"
        self.cli("skill", target)
        self.assertIn("aca_plan", (target / "SKILL.md").read_text(encoding="utf-8"))
        self.assertTrue((target / "references" / "rules.md").is_file())
        self.cli("skill", target, fail=True)


class JobTest(unittest.IsolatedAsyncioTestCase):
    async def test_busy_and_cancel(self):
        jobs = Jobs()
        wait = threading.Event()

        def blocked(monitor):
            wait.wait(2)
            monitor.tick("busy")
            return 1

        state = await jobs.run(True, blocked)
        key = state["job_id"]
        with self.assertRaises(ACAError):
            await jobs.run(False, blocked)
        self.assertEqual(jobs.poll(key, True)["state"], "cancellation_requested")
        wait.set()
        await jobs.task
        self.assertEqual(jobs.poll(key)["state"], "cancelled")

    async def test_local_io_error_redacted(self):
        def missing(monitor):
            raise FileNotFoundError("secret path")

        with self.assertRaises(ACAError) as exc:
            await Jobs().run(False, missing)
        self.assertNotIn("secret path", str(exc.exception))


@unittest.skipUnless(HAS_MCP, "Install the mcp extra for transport tests")
class StdioTest(unittest.TestCase):
    def test_live_sdk_client(self):
        asyncio.run(self.session())

    async def session(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        from pydantic import AnyUrl

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            src, out = base / "src", base / "out"
            src.mkdir()
            out.mkdir()
            (src / "data.txt").write_bytes(b"private-data" * 500)
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "aca", "mcp", "--input-root", str(src), "--output-root", str(out)],
            )
            async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as s:
                await s.initialize()
                by_name = {t.name: t for t in (await s.list_tools()).tools}
                self.assertEqual(len(by_name), 12)
                self.assertFalse(by_name["aca_fit"].annotations.readOnlyHint)
                proposal = {
                    "level": 3,
                    "ops": [
                        {
                            "op": "fields",
                            "fields": [
                                {"width": 1, "mode": "delta"},
                                {"width": 1, "mode": "xor", "base": 0},
                            ],
                        }
                    ],
                }
                check = await s.call_tool("aca_rule_check", {"program": proposal})
                self.assertTrue(check.structuredContent["round_trip"])
                mixed = await s.call_tool(
                    "aca_plan",
                    {
                        "sources": ["."],
                        "by_extension": True,
                        "infer_fields": True,
                        "infer_structures": True,
                        "cross_file": True,
                        "solid": True,
                        "deep": True,
                        "rules": {"ext.txt": [proposal]},
                    },
                )
                self.assertFalse(mixed.isError)
                self.assertTrue(
                    mixed.structuredContent["groups"]["ext.txt"]["cross_file"]["round_trip"]
                )
                self.assertIn("layout", mixed.structuredContent["groups"]["ext.txt"])
                self.assertIn("structure", mixed.structuredContent["groups"]["ext.txt"])
                self.assertTrue(mixed.structuredContent["groups"]["ext.txt"]["solid"]["round_trip"])
                self.assertIn(
                    "zstd-19",
                    [t["recipe"] for t in mixed.structuredContent["groups"]["ext.txt"]["trials"]],
                )
                rule = {"level": 3, "ops": [{"op": "predict", "taps": [[7, 2], [14, -1]]}]}
                self.assertIn(
                    "predict", (await s.read_resource(AnyUrl("aca://guide/rules"))).contents[0].text
                )
                checked = await s.call_tool("aca_rule_check", {"program": rule})
                self.assertTrue(checked.structuredContent["round_trip"])
                rule_plan = await s.call_tool(
                    "aca_plan", {"sources": ["."], "rules": {"text": [rule]}}
                )
                self.assertEqual(
                    rule_plan.structuredContent["groups"]["text"]["trials"][-1]["recipe"], "rule-1"
                )
                self.assertTrue(by_name["aca_plan"].annotations.readOnlyHint)
                self.assertFalse(by_name["aca_pack"].annotations.readOnlyHint)
                self.assertTrue(all(t.outputSchema for t in by_name.values()))
                doc = await s.read_resource(AnyUrl("aca://guide/skill"))
                self.assertIn("aca_restore", doc.contents[0].text)
                self.assertIn(
                    "compression_advisor", [p.name for p in (await s.list_prompts()).prompts]
                )
                for op in ("aca_analyze", "aca_benchmark", "aca_plan"):
                    reply = await s.call_tool(op, {"sources": ["."], "sample_mib": 1})
                    self.assertFalse(reply.isError)
                    self.assertNotIn("private-data", str(reply))
                    self.assertLessEqual(reply.structuredContent["sample_bytes"], 1048576)
                blocked = await s.call_tool(
                    "aca_pack",
                    {
                        "plan_id": reply.structuredContent["plan_id"],
                        "archive": "x.aca",
                        "background": False,
                    },
                )
                self.assertTrue(blocked.isError)
                outside = await s.call_tool("aca_plan", {"sources": ["../out"]})
                self.assertTrue(outside.isError)
                self.assertFalse(list(out.iterdir()))
