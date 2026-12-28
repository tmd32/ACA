"""Pack over MCP. Shut the server down and restore in isolated Python processes."""

import argparse
import asyncio
import json
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .compare import tree
from .mcp_roundtrip import call
from .ruledata import fixtures

# The child imports the reader from the source distribution. With -I -S, only
# this checkout and the standard library are available. No plan or SDK is passed.
CHILD = """
import json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from aca.archive import read_archive
from aca.rules import kernels
archive = Path(sys.argv[2])
root = Path(sys.argv[3])
times=[]
for i in range(3):
    action=read_archive(archive, mode='restore', destination=root/str(i))
    times.append(action['seconds'])
if 'mcp' in sys.modules:
    raise RuntimeError('Unexpected SDK dependency')
print(json.dumps(dict(native=kernels is not None, seconds=times)))
"""


async def build(source, output, programs):
    params = StdioServerParameters(
        command=sys.executable,
        args=[
            "-m",
            "aca",
            "mcp",
            "--input-root",
            str(source),
            "--output-root",
            str(output),
            "--allow-write",
        ],
    )
    report = {}
    async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
        await client.initialize()
        for name in ("motion", "shifted"):
            for group in programs[name].values():
                for program in group:
                    check = await call(client, "aca_rule_check", program=program)
                    if not check["round_trip"]:
                        raise RuntimeError("Inverse test failed")
            plan = await call(
                client,
                "aca_plan",
                sources=[name],
                sample_mib=16,
                rules=programs[name],
                goal="smallest",
            )
            info = await call(client, "aca_pack", plan_id=plan["plan_id"], archive=name + ".aca")
            if not info["program_blocks"]:
                raise RuntimeError("Fixture failed to exercise custom programs")
            report[name] = {
                k: info[k]
                for k in ("program_blocks", "program_bytes", "logical_bytes", "archive_bytes")
            }
    return report


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--save", type=Path, help="Write a new JSON file")
    args = cli.parse_args()
    if args.save and args.save.exists():
        cli.error("Choose a fresh output path")
    here = Path(__file__).resolve().parent
    rules = json.loads((here / "frozen.json").read_text(encoding="utf8"))
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        source = work / "input"
        output = work / "out"
        output.mkdir()
        fixtures(source, 7963)
        report = asyncio.run(build(source, output, rules))
        for name, case in report.items():
            original = tree(source / name)
            for mode in ("installed", "stdlib"):
                dest = work / (name + "-" + mode)
                dest.mkdir()
                cmd = [sys.executable, "-I", "-B"]
                if mode == "stdlib":
                    cmd.append("-S")
                cmd.extend(
                    ["-c", CHILD, str(here.parent), str(output / (name + ".aca")), str(dest)]
                )
                row = json.loads(subprocess.check_output(cmd, cwd=work, text=True))
                if mode == "stdlib" and row["native"]:
                    raise RuntimeError("Unexpected native module on the source path")
                for i in range(3):
                    if original != tree(dest / str(i) / name):
                        raise RuntimeError("Recovered files differ")
                row["median_mib_s"] = round(
                    case["logical_bytes"] / 2**20 / statistics.median(row["seconds"]), 1
                )
                row["all_restores_matched"] = True
                case[mode] = row
        result = json.dumps(
            {"python": sys.version.split()[0], "seed": 7963, "cases": report}, indent=2
        )
        print(result)
        if args.save:
            with args.save.open("x", encoding="utf8", newline="\n") as fp:
                fp.write(result + "\n")


if __name__ == "__main__":
    main()
