"""Compare archive sizes and checked restores. Run with python -m examples.rulebench."""

import argparse
import hashlib
import io
import json
import lzma
import platform
import random
import shutil
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time
from compression import zstd
from pathlib import Path

from aca import __version__
from aca.archive import pack, read_archive
from aca.planner import plan
from aca.rules import kernels

from .compare import measure, tree
from .ruledata import CASES, fixtures

C = zstd.CompressionParameter


def solid(src, method):
    memory = io.BytesIO()
    with tarfile.open(fileobj=memory, mode="w", format=tarfile.USTAR_FORMAT) as tf:
        tf.add(src, arcname=src.name)
    buf = memory.getvalue()
    if method == "xz":
        return lzma.compress(buf, preset=6)
    level = {"tar": 6, "long": 6, "long12": 12, "long19": 19}[method]
    options = {C.compression_level: level, C.checksum_flag: 1}
    if method.startswith("long"):
        options.update({C.window_log: 26, C.enable_long_distance_matching: 1})
    return zstd.compress(buf, options=options)


def experiment(root, src, method, rules, budget=32):
    name = src.name
    if method in ("zip", "deflate"):
        row = measure(root, name, "zstd" if method == "zip" else "deflate")
        return {
            "archive_bytes": row["archive_bytes"],
            "pack_s": row["create_s"],
            "restore_s": row["restore_s"],
        }
    before = tree(src)
    out = root / (name + "-" + method + ".dat")
    dest = root / (name + "-" + method)
    info = {}
    t = time.perf_counter()
    if method in ("agent", "control"):
        policy = plan(
            [src], sample_mib=budget, goal="smallest", rules=rules if method == "agent" else None
        )
        info["plan_s"] = time.perf_counter() - t
        info["recipes"] = policy["recipes"]
        details = pack([src], out, policy)
        for k in ("program_bytes", "program_blocks", "delta_blocks", "references"):
            info[k] = details[k]
    else:
        out.write_bytes(solid(src, method))
    info["pack_s"] = time.perf_counter() - t
    info["archive_bytes"] = out.stat().st_size
    t = time.perf_counter()
    if method in ("agent", "control"):
        read_archive(out, mode="restore", destination=dest)
    else:
        data = (lzma.decompress if method == "xz" else zstd.decompress)(out.read_bytes())
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as tf:
            tf.extractall(dest, filter="data")
    info["restore_s"] = time.perf_counter() - t
    if tree(dest / name) != before:
        raise RuntimeError("File comparison failed")
    return info


def legacy(root, name, checkout, budget=32):
    # Launch the archived v0.1 checkout in an isolated process, excluding startup from timing.
    script = """from examples import compare
from pathlib import Path
import json,sys
from aca import __version__
if __version__!='0.1.0': raise RuntimeError('Expected v0.1.0')
real=compare.plan
compare.plan=lambda sources,**kw: real(sources,**dict(kw,sample_mib=int(sys.argv[3])))
print(json.dumps(compare.measure(Path(sys.argv[1]),sys.argv[2],'aca')))"""
    old = json.loads(
        subprocess.check_output(
            [sys.executable, "-B", "-S", "-c", script, str(root), name, str(budget)],
            cwd=checkout,
            text=True,
        )
    )
    return dict(
        archive_bytes=old["archive_bytes"],
        pack_s=old["create_s"],
        restore_s=old["restore_s"],
        plan_s=old["planning_s"],
        recipes=old["recipes"],
    )


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--repeats", type=int, default=3)
    cli.add_argument("--legacy", type=Path, help="Trusted, extracted source directory of v0.1.0")
    cli.add_argument("--cases", nargs="+", choices=CASES, default=CASES)
    cli.add_argument("--save", type=Path)
    cli.add_argument(
        "--public", type=Path, help="Directory containing the three uncompressed Silesia files"
    )
    args = cli.parse_args()
    if not 1 <= args.repeats <= 10:
        cli.error("Use 1–10 repeats")
    if args.save and args.save.exists():
        cli.error("Choose a fresh output path")
    frozen = json.loads(Path(__file__).with_name("frozen.json").read_text(encoding="utf-8"))
    report = {
        "python": platform.python_version(),
        "os": platform.system(),
        "zstd": zstd.zstd_version,
        "aca": __version__,
        "native_kernels": kernels is not None,
        "repeats": args.repeats,
        "design_seed": 8119,
        "evaluation_seed": 2027,
        "results": [],
    }
    budget = 32
    if args.public:
        frozen = json.loads(
            Path(__file__).with_name("public_rules.json").read_text(encoding="utf-8")
        )
        args.cases = list(frozen)
        budget = 1
        report.pop("design_seed")
        report.pop("evaluation_seed")
        report["corpus"] = "Silesia subset"
        report["files_sha256"] = {}
    report["sample_mib"] = budget
    methods = ["deflate", "zip", "tar", "long", "long12", "long19", "xz", "control", "agent"]
    if args.legacy:
        methods.append("legacy")
    results = {}
    for repeat in range(args.repeats):
        with tempfile.TemporaryDirectory(prefix="aca-eval-") as tmp:
            root = Path(tmp).resolve()
            if args.public:
                for item in args.cases:
                    source = args.public / item
                    if source.is_dir():
                        source = source / item
                    (root / item).mkdir()
                    shutil.copyfile(source, root / item / item)
                    report["files_sha256"][item] = hashlib.sha256(source.read_bytes()).hexdigest()
            else:
                fixtures(root, 2027)
            for name in args.cases:
                src = root / name
                size = sum(p.stat().st_size for p in src.rglob("*") if p.is_file())
                order = methods[:]
                random.Random(101 + repeat).shuffle(order)
                for method in order:
                    row = (
                        legacy(root, name, args.legacy, budget)
                        if method == "legacy"
                        else experiment(root, src, method, frozen[name], budget)
                    )
                    entry = results.setdefault(
                        (name, method), dict(case=name, method=method, input_bytes=size, runs=[])
                    )
                    entry["runs"].append(row)
                    print(
                        repeat + 1,
                        name,
                        method,
                        row["archive_bytes"],
                        round(row["restore_s"], 4),
                        flush=True,
                    )
    for key in sorted(results):
        entry = results[key]
        entry["median"] = {
            k: statistics.median(r[k] for r in entry["runs"])
            for k in ("archive_bytes", "pack_s", "restore_s")
        }
        entry["all_restores_matched"] = True
        report["results"].append(entry)
    if args.save:
        with args.save.open("x", encoding="utf-8") as dest:
            json.dump(report, dest, indent=2)
    else:
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
