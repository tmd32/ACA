"""Validate both ACA 0.21 comparisons and render a self-contained offline report."""

import argparse
import json
import math
import re
from pathlib import Path

from . import compare_indexes as base
from .compare_phrases import CORPORA, DEVELOPMENT, HOLDOUT, PRIMARY, STUDY

NATIVE = ("aca20", "aca21", "fast20", "fast21", "deep20", "deep21", "pair21")
PROFILES = ("utf8_zstd", "utf8_ans", "phrases_ans")


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _results(data, label, mode):
    expected = STUDY.cases if label == "text" else CORPORA
    rounds = 9 if label == "text" else 5
    run = data[mode]
    rows = run["restore_runs"]
    _check(run["rounds"] == rounds, "Unexpected round count")
    order = [
        (i, c, k) for i in range(1, rounds + 1) for c, k in base.schedule(i, expected, PRIMARY)
    ]
    actual = [(r["iteration"], r["case"], r["key"]) for r in rows]
    _check(actual == order, "Invalid trial schedule")
    times = {(c, k): [] for c in expected for k in PRIMARY}
    for row in rows:
        c, k = row["case"], row["key"]
        raw = data["inputs"][c]["total"]
        size = data["packing"][c][k]["archive_bytes"]
        elapsed = row["restore_s"]
        _check(
            row["verified"] is True
            and row["bytes_in"] == raw
            and row["archive_bytes"] == size
            and math.isfinite(elapsed)
            and elapsed > 0
            and math.isclose(row["mib_s"], raw / (1 << 20) / elapsed, rel_tol=1e-10),
            "Invalid measurement",
        )
        reader = STUDY.prior if k in STUDY.prior_methods else STUDY.current
        if k in base.EXTERNAL:
            if mode == "files":
                reader = "tar"
            else:
                reader = "xz" if k == "xz9e" else "zstd"
        _check(reader == row["reader"], "Unexpected reader")
        if mode == "memory":
            expanded = (
                data["inputs"][c]["tar_bytes"]
                if k in base.EXTERNAL
                else data["packing"][c][k]["unique_bytes"]
            )
            _check(
                row["workers"] == 1 and row["decoded_bytes"] == expanded,
                "Invalid preloaded control",
            )
        elif k in NATIVE:
            _check(row["workers"] == 4 and row["memory_mib"] == 512, "Wrong restore settings")
        times[c, k].append(elapsed)
    computed = base.combine(rows, expected, PRIMARY, rounds)
    _check(computed == run["summary"], "Inconsistent aggregate")
    result = {}
    sets = {"all": expected}
    if label == "text":
        sets.update(holdout=HOLDOUT, development=DEVELOPMENT)
    else:
        sets.update(excluding_enwik9=CORPORA[1:])
    for name, group in sets.items():
        section = base.subset(rows, group, PRIMARY, rounds)
        if name != "all":
            _check(section == run[name], "Inconsistent subset")
        result[name] = {
            k: [r["bytes_in"], r["archive_bytes"], r["sum_medians_s"], r["round_totals_s"]]
            for k, r in section.items()
        }
    for c in expected:
        result[c] = {}
        for k in PRIMARY:
            case = computed[k]["cases"][c]
            result[c][k] = [
                case["bytes_in"],
                case["archive_bytes"],
                case["median_s"],
                times[c, k],
            ]
    return result


def _profiles(data, cases):
    out = {}
    for c in cases:
        _check(set(data["packing"][c]) == set(PRIMARY), "Wrong packing methods")
        out[c] = {}
        for k in PRIMARY:
            stats = data["packing"][c][k]
            _check(
                (stats["case"], stats["key"]) == (c, k)
                and re.fullmatch("[0-9a-f]{64}", stats["archive_sha256"])
                and type(stats["archive_bytes"]) is int
                and stats["archive_bytes"] > 0,
                "Invalid archive identity",
            )
            if k in base.EXTERNAL:
                continue
            levels = stats["solid_methods"]
            selected = [levels.get(p, 0) for p in PROFILES]
            trials = stats["optimization_trials"]
            _check(
                all(type(n) is int and n > 0 for n in levels.values())
                and sum(levels.values()) == stats["solid_groups"]
                and sum(selected[:2]) == trials.get("utf8", {}).get("selected_groups", 0)
                and selected[2] == trials.get("phrases", {}).get("selected_groups", 0)
                and (k not in STUDY.prior_methods or not any(selected)),
                "Wrong AC18 group counts",
            )
            out[c][k] = [*selected, stats["solid_groups"]]
    return out


def _compatibility(data, cases):
    controls = data["controls"]
    _check(
        [(r["case"], r["key"]) for r in controls] == [(c, k) for k in NATIVE for c in cases],
        "Missing or duplicate control",
    )
    for row in controls:
        c, k = row["case"], row["key"]
        portable = k not in STUDY.prior_methods
        saved = data["packing"][c][k]
        _check(
            row["reader"] == ("portable21" if portable else STUDY.current)
            and row["verified"] is True
            and row["archive_sha256"] == saved["archive_sha256"]
            and row["archive_bytes"] == saved["archive_bytes"]
            and row["bytes_in"] == data["inputs"][c]["total"]
            and row["iteration"] == 0
            and (not portable or not any(n.startswith("native_") for n in row["decoder_counts"])),
            "Wrong compatibility control",
        )


def snapshot(report):
    _check(
        report["version"] == STUDY.version and report["reference"] == STUDY.reference_version,
        "Wrong report version",
    )
    out = {}
    for label, cases in (("text", STUDY.cases), ("macro", CORPORA)):
        data = report[label]
        _check(
            tuple(data["methods"]) == PRIMARY
            and tuple(data["cases"]) == cases
            and tuple(data["holdout"]) == (HOLDOUT if label == "text" else ())
            and tuple(data["development"]) == (DEVELOPMENT if label == "text" else CORPORA)
            and set(data["inputs"]) == set(cases)
            and set(data["packing"]) == set(cases),
            "Unexpected study inputs",
        )
        _compatibility(data, cases)
        out[label] = dict(
            cases=cases,
            profiles=_profiles(data, cases),
            files=_results(data, label, "files"),
            memory=_results(data, label, "memory"),
        )
    return out


def page(report):
    template = Path(__file__).with_name("dashboard21.html").read_text(encoding="utf-8")
    _check(template.count("__AC21_DATA__") == 1, "Invalid dashboard template")
    blob = json.dumps(snapshot(report), separators=(",", ":"), allow_nan=False)
    return template.replace("__AC21_DATA__", blob.replace("<", "\\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    html = page(json.loads(args.report.read_bytes()))
    with args.output.open("x", encoding="utf-8", newline="\n") as f:
        f.write(html)


if __name__ == "__main__":
    main()
