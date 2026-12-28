"""Read-only MCP experiment. Run as python -m examples.probe [--rules FILE]."""

import argparse
import asyncio
import json
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .mcp_roundtrip import call
from .ruledata import CASES, fixtures


async def run(rules=None):
    with tempfile.TemporaryDirectory(prefix="aca-lab-") as tmp:
        root = Path(tmp)
        src = root / "input"
        output = root / "output"
        output.mkdir()
        fixtures(src, seed=8119)
        args = ["-m", "aca", "mcp", "--input-root", str(src), "--output-root", str(output)]
        async with (
            stdio_client(StdioServerParameters(command=sys.executable, args=args)) as (r, w),
            ClientSession(r, w) as session,
        ):
            await session.initialize()
            s = await call(session, "aca_status")
            print("server", s["version"], "native", s["native_kernels"])
            assert not s["allow_write"]
            for name in CASES:
                if rules is None:
                    res = await call(session, "aca_analyze", sources=[name], sample_mib=16)
                    for group, stats in res["groups"].items():
                        print(name, group, stats["signals"])
                else:
                    res = await call(
                        session,
                        "aca_plan",
                        sources=[name],
                        sample_mib=16,
                        rules=rules.get(name, {}),
                        goal="smallest",
                    )
                    for group, stats in res["groups"].items():
                        best = min(
                            t["ratio"]
                            for t in stats["trials"]
                            if not t["recipe"].startswith("rule-")
                        )
                        print(
                            name,
                            group,
                            res["recipes"][group],
                            "baseline",
                            best,
                            [
                                (t["recipe"], t["ratio"], t["decode_mib_s"])
                                for t in stats["trials"]
                                if t["recipe"].startswith("rule-")
                            ],
                        )
            assert not list(output.iterdir())


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--rules", type=Path)
    p = cli.parse_args().rules
    asyncio.run(run(json.loads(p.read_text(encoding="utf-8")) if p else None))
