"""Rebuild the self-contained ACA 0.26 comparison from verified evidence."""

import argparse
import json
import math
import re
from pathlib import Path

from . import archive_digests, archive_synthetic, field_dashboard, package_inputs, plane_digests
from . import compare_optimized as optimized
from . import compare_packages as study
from . import unit_dashboard as shared
from .unit_dashboard import _check

ACA = study.PRIOR + study.CURRENT


def _sizes(item, prior):
    field_dashboard._sizes(item, False)
    levels = item["solid_methods"]
    stats = item["optimization_trials"].get("deflate", {})
    counts = [levels.get(k, 0) for k in ("deflate_zstd", "deflate_lzma2")]
    selected = sum(counts)
    tried = stats.get("tried_groups", 0)
    total = item["solid_groups"]
    details = [
        stats.get(v, 0)
        for v in (
            "blocks",
            "joins",
            "matches",
            "payload_bits",
            "transformed_bytes",
            "saved_vs_previous_bytes",
        )
    ]
    blocks, joins, _, payload, transformed, saved = details
    _check(
        all(type(n) is int and n >= 0 for n in [*counts, *details, tried, total])
        and selected == stats.get("selected_groups", 0)
        and selected <= tried <= total
        and (not prior or not (stats or selected))
        and selected <= blocks <= 32768 * selected
        and joins <= 65535 * selected
        and 256 * blocks <= payload <= 8 * item["unique_bytes"]
        and transformed <= min(3 * item["unique_bytes"], selected * (128 << 20))
        and (not selected and not any(details) or 0 < selected <= saved and transformed > 0),
        "Invalid DEFLATE accounting",
    )
    return [*counts, total, tried, *details]


def _manifest(label, case):
    if label in study.FRESH:
        return package_inputs.manifests(label)[case]
    if label in archive_synthetic.GROUPS:
        return archive_digests.FILES[case]
    if label == "short":
        group = "short8" if case.startswith("s") else "short16"
        name, digest = study.study(label).files[case]
        size, h = plane_digests.FILES[group][case[1:]]
        _check(h == digest, "Unexpected short file")
        return {name: [size, digest]}
    return field_dashboard._manifest("generated" if label == "numeric" else label, case)


def subsets(label, cases):
    if label == "streams":
        return {"aligned_tokens": archive_synthetic.WRAPPERS, "other_streams": cases[4:]}
    if label == "history":
        return {"excluding_gzipzones": tuple(c for c in cases if c != "gzipzones")}
    if label == "numeric":
        return {"numeric_only": tuple(c for c in cases if c not in ("unrelated", "zeros"))}
    if label == "short":
        return {
            g: tuple(c for c in cases if c.startswith(prefix))
            for g, prefix in zip(study.SHORT, ("s", "p"), strict=True)
        }
    if label == "individual":
        return {"apart_" + g: tuple(package_inputs.distributions(g)) for g in study.GROUPED}
    if label == "folders":
        return {"small_count": cases[:2], "mid_count": cases[2:5], "large_count": cases[5:]}
    return {}


def _identity(data, label, protocol):
    cases, methods = protocol.cases, protocol.methods
    _check(
        tuple(data["cases"]) == cases
        and tuple(data["methods"]) == methods
        and data["previous_inputs"] is (label in ("macro", "history", "short", "numeric"))
        and data["holdout"] is bool(protocol.holdout)
        and data["synthetic"] is (label in (*archive_synthetic.GROUPS, "numeric"))
        and set(data["inputs"]) == set(data["packing"]) == set(cases)
        and ("same_archive" in data) == (label != "macro"),
        "Unexpected package study",
    )
    out = {}
    for case in cases:
        records = data["packing"][case]
        src = data["inputs"][case]
        out[case] = {}
        _check(set(records) == set(methods), "Wrong methods")
        if label != "macro":
            expected = _manifest(label, case)
            _check(
                src["case"] == case
                and src["files"] == len(expected)
                and src["total"] == sum(t[0] for t in expected.values())
                and src["sources"] == {k: v[1] for k, v in expected.items()}
                and src["manifest_hash"] == optimized.manifest_digest(expected),
                "Source manifest mismatch",
            )
        for k, p in records.items():
            prior = k in study.PRIOR
            reused = (
                label in ("macro", "history", "numeric")
                and k not in study.CURRENT
                or label == "short"
                and k not in ACA
            )
            _check(
                (p["case"], p["key"]) == (case, k)
                and re.fullmatch(r"[0-9a-f]{64}", p["archive_sha256"])
                and type(p["archive_bytes"]) is int
                and p["archive_bytes"] > 0
                and math.isfinite(p["pack_s"])
                and p["pack_s"] > 0
                and p["existing"] is reused,
                "Invalid archive identity",
            )
            if k in ACA:
                _check(p["logical_bytes"] == src["total"], "Wrong source size")
                out[case][k] = _sizes(p, prior)
    return out


def snapshot(report):
    spec = study.study("macro")
    _check(
        report["version"] == spec.version
        and report["reference"] == spec.reference_version
        and tuple(report["suites"]) == study.SUITES,
        "Unexpected comparison",
    )
    out = {}
    for label in study.SUITES:
        data = report[label]
        protocol = study.study(label)
        extra = subsets(label, protocol.cases)
        item = out[label] = dict(
            cases=protocol.cases,
            methods=protocol.methods,
            profiles=_identity(data, label, protocol),
        )
        shared._compatibility(data, protocol.cases, study)
        for mode in ("files", "memory"):
            item[mode] = shared._results(data, label, protocol, mode, subsets=extra)
            if label != "macro":
                same = item["same_" + mode] = shared._results(
                    data, label, protocol, mode, same=True
                )
                run = data["same_archive"][mode]
                for group, cases in extra.items():
                    value = study.base.subset(
                        run["restore_runs"],
                        cases,
                        (protocol.prior, protocol.current),
                        run["rounds"],
                    )
                    _check(value == run[group], "Mismatched reader subset")
                    same[group] = {
                        k: [
                            r["bytes_in"],
                            r["archive_bytes"],
                            r["sum_medians_s"],
                            r["round_totals_s"],
                        ]
                        for k, r in value.items()
                    }
    return out


def page(report):
    template = Path(__file__).with_name("dashboard26.html").read_text(encoding="utf-8")
    shared._check(template.count("__AC26_DATA__") == 1, "Invalid dashboard template")
    blob = json.dumps(snapshot(report), separators=(",", ":"), allow_nan=False)
    return template.replace("__AC26_DATA__", blob.replace("<", "\\u003c"))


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
