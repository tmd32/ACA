"""Exercise a sampling-capable MCP client in memory. No external model or API key."""

import asyncio
import importlib.util
import json
import unittest

from aca.service import Workspace

from .test_engine import Fixtures


@unittest.skipUnless(importlib.util.find_spec("mcp"), "MCP extra required")
class Feedback(Fixtures):
    def test_mcp_sampling(self):
        asyncio.run(self.exercise())

    async def exercise(self):
        from mcp import types
        from mcp.shared.memory import create_connected_server_and_client_session as connect

        from aca.server import create_server

        (self.src / "private-name.txt").write_bytes(b"private-content" * 200)
        self.dest.mkdir()
        calls = []
        replies = []

        async def model(context, params):
            calls.append(params.model_dump_json())
            return types.CreateMessageResult(
                role="assistant",
                model="synthetic",
                content=types.TextContent(type="text", text=replies.pop(0)),
            )

        args = dict(sources=["."], evolve=2, agent_feedback=True, sample_mib=1, auto=True)

        def host(allow):
            return create_server(Workspace(self.src, self.dest, allow_sampling=allow))

        async with connect(host(False), sampling_callback=model) as session:
            denied = await session.call_tool("aca_plan", args)
            self.assertTrue(denied.isError)
        async with connect(host(True)) as session:
            missing = await session.call_tool("aca_plan", args)
            self.assertTrue(missing.isError)
        async with connect(host(True), sampling_callback=model) as session:
            blocked = await session.call_tool("aca_plan", dict(args, background=True))
            self.assertTrue(blocked.isError)
            self.assertFalse(calls)
            for response in ("not json", '[{"ops":[{"op":"eval"}],"level":2}]'):
                replies.append(response)
                invalid = await session.call_tool("aca_benchmark", args)
                self.assertTrue(invalid.isError)
            replies.extend(
                [json.dumps([{"ops": [{"op": "lanes", "width": 4}], "level": 12}]), "[]"]
            )
            result = await session.call_tool("aca_plan", args)
            self.assertFalse(result.isError, str(result.content)[:200])
            self.assertIn("plan_id", result.structuredContent)
            self.assertEqual(len(calls), 4)
            self.assertNotIn("private-", str(calls))
            self.assertIn("trial_bytes", calls[-1])
            self.assertTrue(result.structuredContent["routes"])
            self.assertTrue(result.structuredContent["shared_dict"])
            self.assertEqual(result.structuredContent["evolve"], 2)
        self.assertFalse(list(self.dest.iterdir()))
