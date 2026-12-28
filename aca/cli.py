"""Command line entry point. JSON reports on stdout, diagnostics on stderr."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from compression import zstd
from pathlib import Path

from . import __version__
from .archive import pack, read_archive
from .codecs import RECIPES
from .core import GROUP_SIZES, ACAError, outside, require, source_roots
from .distant import ALL_FEATURES
from .planner import GOALS, plan


def parser():
    cli = argparse.ArgumentParser(
        prog="aca", description="AI Compression Agent | local lossless archives"
    )
    cli.add_argument("--version", action="version", version=__version__)
    commands = cli.add_subparsers(required=True, dest="command")
    for name, description in [
        ("analyze", "Count files and inspect a bounded byte sample"),
        ("benchmark", "Compare reversible recipes with round-trip checks"),
        ("plan", "Choose per-family recipes and optionally save the plan"),
    ]:
        p = commands.add_parser(name, help=description)
        p.add_argument("sources", type=Path, nargs="+")
        p.add_argument("--sample-mib", type=int, default=16, help="Total data read limit, 1 to 128")
        p.add_argument(
            "--skip-links", action="store_true", help="Explicitly exclude links and junctions"
        )
        p.add_argument(
            "--by-extension",
            action="store_true",
            help="Separate known suffixes such as ext.f32 and ext.bgra8",
        )
        if name in ("plan", "benchmark"):
            p.add_argument(
                "--optimize",
                action="store_true",
                help="Try records, keys, block prediction, AC12 tables, AC13 indexes, AC14 integer columns, AC15 JSON dictionaries, AC16 exact decimals, AC17 grids, AC18 UTF-8 codes, AC19 16-bit units, AC20 sorted alphabets and fitted surfaces, AC21 edits across files, AC22 numeric arrays, AC23 DEFLATE streams, AC25 binary glTF arrays, AC26 MIDI event columns, plus phrases and AC24 translated byte copies for --goal smallest",
            )
            p.add_argument(
                "--structural",
                action="store_true",
                help="Try AC10 SQLite records, JSON schemas and cross-file prediction",
            )
            p.add_argument(
                "--structure-feature",
                dest="features",
                action="append",
                choices=ALL_FEATURES,
                help="Select structural features. Repeat to combine. Tables, indexes, integers, values, decimals, grids, utf8, units16, surfaces, alphabets, edits, precision, deflate, phrases and shifts enable optimized routing. Edits enables cross-file prediction. Edits, surfaces, precision, deflate, phrases and shifts require native encoders. With a current native module, phrase searches price a second parse including its table. Fast mode skips phrases and shifts. For shifts, the encoder checks constant byte offsets and may isolate large files.",
            )
            p.add_argument(
                "--compact",
                action="store_true",
                help="Enable ACA9 word coding and automatic routing",
            )
            p.add_argument(
                "--auto",
                action="store_true",
                help="Select layouts, codec candidates and group sizes from reversible trials. Uses ACA8",
            )
            p.add_argument(
                "--evolve",
                type=int,
                default=0,
                choices=range(7),
                help="Search measured rule variants on disjoint samples",
            )
            p.add_argument(
                "--shared-dict",
                action="store_true",
                help="Train ACA8 family dictionaries and keep net savings only",
            )
            p.add_argument(
                "--file-frames",
                action="store_true",
                help="Flush new group data at each file boundary",
            )
            p.add_argument(
                "--group-mib",
                type=int,
                choices=GROUP_SIZES,
                help="Set a wide group limit in MiB. Automatic routes choose per family if omitted.",
            )
            p.add_argument(
                "--solid",
                action="store_true",
                help="Use 8 MiB similarity groups and content-defined reuse. Add --deep for LZMA2 trials",
            )
            p.add_argument(
                "--long-range",
                action="store_true",
                help="Use ACA7 structure ordering and 128 MiB groups (implies --solid). Higher memory.",
            )
            p.add_argument(
                "--no-cdc",
                dest="cdc",
                action="store_false",
                help="Disable variable-length chunk reuse in solid mode",
            )
            p.add_argument(
                "--cross-file",
                action="store_true",
                help="Reuse prior file bytes and matching structure streams within each group",
            )
            p.add_argument(
                "--deep",
                action="store_true",
                help="Extend the search. Use --goal smallest with --optimize for optimized size trials",
            )
            p.add_argument(
                "--infer-structures",
                action="store_true",
                help="Test JSON property streams, SQLite pages and adaptive binary regions",
            )
            p.add_argument(
                "--infer-fields",
                action="store_true",
                help="Probe record strides and benchmark an inferred per-field program",
            )
            p.add_argument("--rules", type=Path, help="Agent-authored JSON program candidates")
            p.add_argument("--goal", choices=GOALS, default="balanced")
        if name == "plan":
            p.add_argument("--min-decode-mib-s", type=float, default=0, help="Codec-only target")
            p.add_argument(
                "--max-encode-seconds", type=float, default=0, help="Estimated serial codec time"
            )
            p.add_argument(
                "--override",
                action="append",
                default=[],
                metavar="FAMILY=RECIPE",
                help=", ".join(RECIPES),
            )
            p.add_argument("--save", type=Path, help="New plan JSON outside input directories")
    p = commands.add_parser("pack", help="Create an archive from a saved plan")
    p.add_argument("archive", type=Path)
    p.add_argument("sources", type=Path, nargs="+")
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("-j", "--workers", type=int, default=4)
    p.add_argument(
        "--pack-memory-mib",
        type=int,
        help="Soft target for pending solid groups (optimized default 2048, 0 disables, at least one group)",
    )
    p = commands.add_parser("fit", help="Combine compatible compact encodings within a byte limit")
    p.add_argument("--max-bytes", type=int, required=True)
    p.add_argument(
        "--group-workers",
        type=int,
        default=1,
        choices=range(1, 9),
        help="Estimate parallel restore scheduling above 1 worker",
    )
    p.add_argument(
        "--memory-mib",
        type=int,
        default=512,
        help="Restore workspace target for fit probes and scheduling",
    )
    p.add_argument(
        "--pair",
        action="append",
        type=Path,
        nargs=3,
        required=True,
        metavar=("FIRST", "SECOND", "OUTPUT"),
    )
    for cmd in ("verify", "list", "restore"):
        p = commands.add_parser(
            cmd,
            help={
                "verify": "Validate blocks and stream without writing",
                "list": "Show member names, without verification",
                "restore": "Verify and restore to a new directory",
            }[cmd],
        )
        p.add_argument("archive", type=Path)
        if cmd != "list":
            p.add_argument(
                "--decoder",
                choices=("auto", "stream", "native"),
                default="auto",
                help="Select the ACA7 through AC26 frame decoder. Native needs the extended C module",
            )
            p.add_argument(
                "--memory-mib",
                type=int,
                default=512,
                help="Soft solid decode workspace budget. 0 disables the budget",
            )
            p.add_argument(
                "--group-workers",
                type=int,
                choices=range(1, 9),
                default=4,
                help="Concurrent ACA6 through AC26 group limit, subject to the memory target",
            )
        if cmd == "restore":
            p.add_argument("destination", type=Path)
            p.add_argument("--member", help="Exact file or directory, using forward slashes")
            p.add_argument(
                "--receipt",
                help="With --member, check selected data only using a trusted member_receipt from verify",
            )
            p.add_argument(
                "--max-bytes",
                type=int,
                help="Abort before output if the selection exceeds this size",
            )
        elif cmd == "list":
            p.add_argument("--offset", type=int, default=0)
            p.add_argument("--limit", type=int, default=30)
    for name, description in (
        ("mcp", "Start a local stdio MCP server"),
        ("connect", "Print MCP config, without changing any client settings"),
    ):
        p = commands.add_parser(name, help=description)
        p.add_argument("--input-root", type=Path, required=True)
        p.add_argument("--output-root", type=Path, required=True)
        p.add_argument(
            "--allow-write", action="store_true", help="Enable packing and restoring under output"
        )
        p.add_argument("--max-restore-mib", type=int, default=8192)
        p.add_argument(
            "--allow-sampling",
            action="store_true",
            help="Allow an explicit agent_feedback call to request proposals through the MCP client",
        )
        if name == "connect":
            p.add_argument("--client", choices=["codex", "json"], default="codex")
    p = commands.add_parser("skill", help="Export the bundled SKILL.md into a new folder named aca")
    p.add_argument("destination", type=Path, help="New directory, e.g. .agents/skills/aca")
    commands.add_parser("demo", help="Run a self-contained synthetic round trip")
    return cli


def demo():
    from random import Random

    with tempfile.TemporaryDirectory(prefix="aca-demo-") as temp:
        work = Path(temp)
        src = work / "versions"
        src.mkdir()
        common = Random(7).randbytes(1024 * 1024)
        for i in range(3):
            folder = src / f"v{i}"
            folder.mkdir()
            changed = common[:100] + bytes([i]) + common[101:]
            (folder / "state.db").write_bytes(b"x" * i + changed + common)
            (folder / "events.jsonl").write_bytes(b'{"event":"open","ok":true}\n' * 3000)
        policy = plan(
            [src],
            sample_mib=12,
            goal="smallest",
            rules={"database": [{"level": 1, "ops": [{"op": "align", "radius": 64}]}]},
        )
        archive = work / "demo.aca"
        packed = pack([src], archive, policy)
        verified = read_archive(archive)
        recovered = work / "restored"
        read_archive(archive, mode="restore", destination=recovered)
        for f in src.rglob("*"):
            if f.is_file():
                require(
                    f.read_bytes() == (recovered / f.relative_to(work)).read_bytes(),
                    "Original file comparison failed",
                )
        return dict(
            synthetic=True,
            version=__version__,
            recipes=policy["recipes"],
            **packed,
            verified=verified["verified"],
            original_bytes_equal=True,
        )


def toml_argument(value):
    """Emit ASCII TOML even on Windows pipes using a legacy code page."""
    encoded = json.dumps(value, ensure_ascii=False)
    return "".join(
        ch if ord(ch) < 127 else (f"\\u{ord(ch):04X}" if ord(ch) <= 0xFFFF else f"\\U{ord(ch):08X}")
        for ch in encoded
    )


def dispatch(args):
    options = vars(args).copy()
    name = options.pop("command")
    if name == "demo":
        return demo()
    if name in {"plan", "analyze", "benchmark"}:
        output = options.pop("save", None)
        file = options.pop("rules", None)
        if file:
            require(file.stat().st_size <= 65536, "Rule file exceeds 64 KiB")
            options["rules"] = json.loads(file.read_text(encoding="utf-8-sig"))
        if output is not None:
            outside(output, source_roots(args.sources))
        overrides = {}
        for pair in options.pop("override", []):
            group, sep, recipe = pair.partition("=")
            require(sep and group not in overrides, "Use a single FAMILY=RECIPE per family")
            overrides[group] = recipe
        report = plan(mode=name, overrides=overrides, **options)
        if output:
            with output.open("x", encoding="utf-8") as f:
                json.dump(report, f, indent=2, allow_nan=False)
        return report
    if name == "pack":
        require(args.plan.stat().st_size <= 1024 * 1024, "Plan exceeds 1 MiB")
        policy = json.loads(args.plan.read_text(encoding="utf-8-sig"))
        return pack(
            args.sources,
            args.archive,
            policy,
            workers=args.workers,
            pack_memory_mib=args.pack_memory_mib,
        )
    if name == "fit":
        from .fit import fit

        return fit(
            args.pair, args.max_bytes, group_workers=args.group_workers, memory_mib=args.memory_mib
        )
    if name in ("verify", "list", "restore"):
        return read_archive(mode=name, **options)
    if name == "skill":
        src = Path(__file__).with_name("skill")
        if not src.is_dir():
            src = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "aca"
        require(args.destination.name == "aca", "Use a new folder called aca")
        require(
            not args.destination.resolve().is_relative_to(src.resolve()), "Outside the active skill"
        )
        shutil.copytree(src, args.destination)
        return dict(exported=True)
    from .service import Workspace

    client = options.pop("client", None)
    workspace = Workspace(**options)
    if name == "connect":
        argv = [
            "-I",
            "-B",
            "-m",
            "aca",
            "mcp",
            "--input-root",
            str(workspace.input),
            "--output-root",
            str(workspace.output),
            "--max-restore-mib",
            str(workspace.max_restore_mib),
        ]
        if workspace.allow_write:
            argv.append("--allow-write")
        if workspace.allow_sampling:
            argv.append("--allow-sampling")
        if client == "codex":
            return (
                "[mcp_servers.aca]\ncommand = "
                + toml_argument(sys.executable)
                + "\nargs = "
                + toml_argument(argv)
                + "\ntool_timeout_sec = 180"
            )
        return {"mcpServers": {"aca": {"command": sys.executable, "args": argv}}}
    try:
        from .server import create_server
    except ModuleNotFoundError as exc:
        raise ACAError(
            "Install the MCP extra in this Python environment: pip install '.[mcp]'"
        ) from exc
    create_server(workspace).run(transport="stdio")


def main():
    args = parser().parse_args()
    try:
        result = dispatch(args)
        if result is not None:
            print(
                result if isinstance(result, str) else json.dumps(result, indent=2, allow_nan=False)
            )
        return 0
    except (OSError, ValueError, zstd.ZstdError) as exc:
        print(f"aca: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("aca: interrupted", file=sys.stderr)
        return 130
