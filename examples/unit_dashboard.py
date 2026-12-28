"""Check the ACA 0.22 measurements and create a standalone offline comparison."""

import argparse
import json
import math
import re
from pathlib import Path

from . import compare_indexes as base
from . import compare_units as study
from . import direct_streams

ACA = study.PRIOR + study.CURRENT
PROFILES = ("units16_zstd", "units16_ans", "utf8_zstd", "utf8_ans", "phrases_ans")


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _identity(data, label, protocol, *, driver=study, ac20=False):
    cases, methods = protocol.cases, protocol.methods
    earlier = (
        label in ("prior", "macro", "utf8", "utf16", "arrays")
        if ac20
        else label in ("prior", "macro")
    )
    profiles = (*PROFILES, "surfaces_ans", "alphabets_zstd", "alphabets_ans") if ac20 else PROFILES
    reused = (
        (*driver.PRIOR, *base.EXTERNAL, *direct_streams.DIRECT)
        if ac20
        else (*driver.PRIOR, *base.EXTERNAL)
    )
    _check(
        tuple(data["cases"]) == cases
        and tuple(data["methods"]) == methods
        and data["previous_inputs"] is earlier
        and data["holdout"] is bool(protocol.holdout)
        and data["synthetic"] is (label == "arrays")
        and set(data["inputs"]) == set(data["packing"]) == set(cases)
        and ("same_archive" in data) == (label != "macro"),
        "Unexpected study design",
    )
    out = {}
    for case in cases:
        out[case] = {}
        records = data["packing"][case]
        _check(set(records) == set(methods), "Wrong methods")
        if label != "macro":
            name, digest = protocol.files[case]
            _check(
                data["inputs"][case]["sources"] == {name: digest},
                "Changed single-file input",
            )
        for key in methods:
            item = records[key]
            _check(
                (item["case"], item["key"]) == (case, key)
                and re.fullmatch(r"[0-9a-f]{64}", item["archive_sha256"])
                and type(item["archive_bytes"]) is int
                and item["archive_bytes"] > 0
                and math.isfinite(item["pack_s"])
                and item["pack_s"] > 0
                and item["existing"] is (earlier and key in reused),
                "Invalid archive identity",
            )
            if key not in (*driver.PRIOR, *driver.CURRENT):
                continue
            levels = item["solid_methods"]
            counts = [levels.get(k, 0) for k in profiles]
            _check(
                all(type(v) is int and v > 0 for v in levels.values())
                and sum(levels.values()) == item["solid_groups"]
                and (key not in driver.PRIOR or not any(counts[5:] if ac20 else counts[:2])),
                "Invalid group counts",
            )
            selected = [
                ("units16", sum(counts[:2])),
                ("utf8", sum(counts[2:4])),
                ("phrases", counts[4]),
            ]
            if ac20:
                selected.extend([("surfaces", counts[5]), ("alphabets", counts[6] + counts[7])])
            for name, count in selected:
                stats = item["optimization_trials"].get(name, {})
                _check(stats.get("selected_groups", 0) == count, "Wrong selected group count")
            out[case][key] = [*counts, item["solid_groups"]]
    return out


def _compatibility(data, cases, driver=study):
    controls = data["controls"]
    _check(
        [(r["case"], r["key"]) for r in controls]
        == [(c, k) for c in cases for k in (*driver.PRIOR, *driver.CURRENT)],
        "Missing or duplicate compatibility control",
    )
    for r in controls:
        c, k = r["case"], r["key"]
        saved = data["packing"][c][k]
        portable = k in driver.CURRENT
        current = driver.CURRENT[0]
        _check(
            r["verified"] is True
            and r["iteration"] == 0
            and r["reader"] == ("portable" + current[3:] if portable else current)
            and r["bytes_in"] == data["inputs"][c]["total"]
            and r["archive_bytes"] == saved["archive_bytes"]
            and r["archive_sha256"] == saved["archive_sha256"]
            and (not portable or not any(x.startswith("native_") for x in r["decoder_counts"])),
            "Invalid reader control",
        )


def _reader(key, mode, protocol):
    if key in direct_streams.DIRECT:
        return direct_streams.BASE[key]
    if key in base.EXTERNAL:
        if mode == "files":
            return "tar"
        return "xz" if key == "xz9e" else "zstd"
    return protocol.prior if key in protocol.prior_methods else protocol.current


def _results(data, label, protocol, mode, *, same=False, subsets=None):
    cases = protocol.cases
    methods = (protocol.prior, protocol.current) if same else protocol.methods
    run = (data["same_archive"] if same else data)[mode]
    rows = run["restore_runs"]
    rounds = 5 if label == "macro" else 9
    _check(run["rounds"] == rounds, "Wrong number of rounds")
    order = [(i, c, k) for i in range(1, rounds + 1) for c, k in base.schedule(i, cases, methods)]
    _check(
        [(r["iteration"], r["case"], r["key"]) for r in rows] == order,
        "Unexpected trial schedule",
    )
    times = {(c, k): [] for c in cases for k in methods}
    for row in rows:
        c, k = row["case"], row["key"]
        archive = protocol.prior if same else k
        saved = data["packing"][c][archive]
        raw = data["inputs"][c]["total"]
        elapsed = row["restore_s"]
        _check(
            row["verified"] is True
            and row["bytes_in"] == raw
            and row["archive_bytes"] == saved["archive_bytes"]
            and row["reader"] == _reader(k, mode, protocol)
            and math.isfinite(elapsed)
            and elapsed > 0
            and math.isclose(row["mib_s"], raw / (1 << 20) / elapsed, rel_tol=1e-10),
            "Invalid measurement",
        )
        if same:
            _check(
                row["archive_key"] == archive and row["archive_sha256"] == saved["archive_sha256"],
                "Reader comparison used a different archive",
            )
        if mode == "memory":
            expanded = (
                data["inputs"][c]["tar_bytes"]
                if k in base.EXTERNAL
                else raw
                if k in direct_streams.DIRECT
                else saved["unique_bytes"] + saved.get("predictions", {}).get("logical_bytes", 0)
            )
            _check(
                row["workers"] == 1 and row["decoded_bytes"] == expanded,
                "Incorrect preloaded measurement",
            )
        elif k not in base.EXTERNAL and k not in direct_streams.DIRECT:
            _check(row["workers"] == 4 and row["memory_mib"] == 512, "Wrong restore settings")
        elif k in direct_streams.DIRECT:
            _check(row["workers"] == 1 and row["decoded_bytes"] == raw, "Bad direct stream")
        times[c, k].append(elapsed)
    summary = base.combine(rows, cases, methods, rounds)
    _check(summary == run["summary"], "Inconsistent summary")
    groups = {"all": summary}
    if label == "macro":
        subset = base.subset(rows, cases[1:], methods, rounds)
        _check(subset == run["excluding_enwik9"], "Inconsistent subset")
        groups["excluding_enwik9"] = subset
    if subsets and not same:
        for tag, included in subsets.items():
            subset = base.subset(rows, included, methods, rounds)
            _check(subset == run[tag], "Invalid subset result")
            groups[tag] = subset
    out = {
        name: {
            k: [r["bytes_in"], r["archive_bytes"], r["sum_medians_s"], r["round_totals_s"]]
            for k, r in group.items()
        }
        for name, group in groups.items()
    }
    for c in cases:
        out[c] = {}
        for k in methods:
            x = summary[k]["cases"][c]
            out[c][k] = [x["bytes_in"], x["archive_bytes"], x["median_s"], times[c, k]]
    return out


def snapshot(report, *, driver=study, ac20=False):
    spec = driver.study("macro")
    _check(
        report["version"] == spec.version
        and report["reference"] == spec.reference_version
        and tuple(report["suites"]) == driver.SUITES,
        "Unexpected ACA comparison",
    )
    out = {}
    for label in driver.SUITES:
        data = report[label]
        protocol = driver.study(label)
        item = out[label] = dict(
            cases=protocol.cases,
            methods=protocol.methods,
            profiles=_identity(data, label, protocol, driver=driver, ac20=ac20),
        )
        _compatibility(data, protocol.cases, driver)
        for mode in ("files", "memory"):
            item[mode] = _results(data, label, protocol, mode)
            if label != "macro":
                item["same_" + mode] = _results(data, label, protocol, mode, same=True)
    return out


def page(report):
    template = Path(__file__).with_name("dashboard22.html").read_text(encoding="utf-8")
    _check(template.count("__AC22_DATA__") == 1, "Invalid dashboard template")
    blob = json.dumps(snapshot(report), separators=(",", ":"), allow_nan=False)
    return template.replace("__AC22_DATA__", blob.replace("<", "\\u003c"))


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
