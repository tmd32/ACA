"""Build the offline ACA 0.20 grid and reader comparison from the complete trial record."""

import argparse
import json
import re
from dataclasses import replace
from pathlib import Path

from . import compare_indexes, index_dashboard
from .compare_grids import STUDY
from .same_archive import READERS


def fixed_snapshot(report):
    """Require the same earlier archive for every reader trial, then recompute rates."""
    suite = report["suite"]
    record = suite["fixed"]
    reference = STUDY.prior
    if tuple(record["methods"]) != READERS:
        raise ValueError("Unexpected readers")
    sources = {c: suite["packing"][c][reference] for c in STUDY.cases}
    expected = [
        c
        for c, item in sources.items()
        if any(k.startswith("decimals_") for k in item["solid_methods"])
    ]
    for mode in ("files", "memory"):
        section = record[mode]
        for row in section["restore_runs"]:
            digest = row["archive_sha256"]
            if (
                not row["verified"]
                or row["reader"] != row["key"]
                or row["archive_key"] != reference
                or not re.fullmatch("[a-f0-9]{64}", digest)
                or digest != sources[row["case"]]["archive_sha256"]
            ):
                raise ValueError("Fixed reader study changed archive or reader")
        if section["decimal_cases"] != expected:
            raise ValueError("Unexpected AC16 subset")
    same = {c: dict.fromkeys(READERS, item) for c, item in sources.items()}
    comparable = {**report, "suite": {**suite, **record, "packing": same}}
    data = index_dashboard.snapshot(comparable, replace(STUDY, methods=READERS))
    for mode, series in data.items():
        section = record[mode]
        totals = compare_indexes.subset(section["restore_runs"], tuple(expected), READERS, 9)
        if totals != section["decimals"]:
            raise ValueError("Unexpected AC16 timings")
        series["decimals"] = {
            k: dict(
                raw=s["bytes_in"],
                size=s["archive_bytes"],
                speed=s["mib_s"],
                seconds=s["sum_medians_s"],
                rounds=s["round_totals_s"],
            )
            for k, s in totals.items()
        }
    return data


def details(report):
    suite = report["suite"]
    groups = dict(all=STUDY.cases, holdout=STUDY.holdout, development=suite["development"])
    groups.update({case: (case,) for case in STUDY.cases})
    out = {}
    for label, cases in groups.items():
        out[label] = []
        for c in cases:
            pack = suite["packing"][c]
            current = pack[STUDY.current]
            methods = current["solid_methods"]
            new = sum(n for k, n in methods.items() if k.startswith("grids_"))
            counts = current["optimization_trials"].get("grids", {})
            columns = counts.get("grid_columns", 0)
            refs = counts.get("row_references", 0)
            if (
                any(type(value) is not int or value < 0 for value in (new, columns, refs))
                or new != counts.get("selected_groups", 0)
                or bool(new) != bool(columns or refs)
            ):
                raise ValueError("Inconsistent AC17 usage")
            out[label].append(
                dict(
                    case=c,
                    columns=columns,
                    refs=refs,
                    same=current["archive_sha256"] == pack["fast20"]["archive_sha256"],
                )
            )
    return out


def page(report):
    html = index_dashboard.page(report, STUDY, "dashboard20.html")
    extra = {"fixed": fixed_snapshot(report), "details": details(report)}
    encoded = json.dumps(extra, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    if html.count("__ACA_READERS__") != 1:
        raise ValueError("Missing reader data placeholder")
    return html.replace("__ACA_READERS__", encoded.replace("<", "\\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("docs/results/public-0.20.json"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    html = page(json.loads(args.input.read_bytes()))
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(html)


if __name__ == "__main__":
    main()
