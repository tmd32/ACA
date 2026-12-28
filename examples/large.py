"""Measure a file larger than the restore cache, including verification and disk output."""

import json
import random
import statistics
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from aca.archive import pack, read_archive
from aca.core import BLOCK
from aca.planner import plan
from aca.rules import kernels

from .compare import tree
from .ruledata import fixtures


def main():
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        fixtures(work, 7963)
        d = work / "longtrace"
        d.mkdir()
        raw = (work / "motion" / "trace.bin").read_bytes()
        rng = random.Random(8)
        with (d / "trace.bin").open("wb") as f:
            for _ in range(16):
                part = bytearray(raw)
                for j in range(0, len(part), 65536):
                    part[j : j + 64] = rng.randbytes(64)
                f.write(part)
        rules = json.loads(Path(__file__).with_name("frozen.json").read_text(encoding="utf8"))
        p = plan([d], rules=rules["motion"], goal="smallest", sample_mib=2)
        q = work / "big.aca"
        info = pack([d], q, p)
        expected = tree(d)
        report = {k: info[k] for k in ("archive_bytes", "references", "program_blocks")}
        report.update(native_kernels=kernels is not None, input_bytes=len(raw) * 16)
        rows = {"serial": [], "parallel": []}
        for i in range(3):
            order = list(rows)
            if i % 2:
                order.reverse()
            for mode in order:
                dest = work / f"restore{i}-{mode}"
                threshold = 1024 * BLOCK if mode == "serial" else 32 * BLOCK
                with patch("aca.archive.PARALLEL_THRESHOLD", threshold):
                    result = read_archive(q, mode="restore", destination=dest)
                if tree(dest / d.name) != expected:
                    raise RuntimeError("File comparison failed")
                rows[mode].append(result["seconds"])
        for mode, times in rows.items():
            report[mode] = dict(
                seconds=times,
                median_mib_s=round(len(raw) * 16 / BLOCK / statistics.median(times), 1),
            )
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
