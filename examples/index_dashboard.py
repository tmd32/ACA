"""Build a standalone ACA 0.16 dashboard from the verified measurement file."""

import argparse
import json
from pathlib import Path

from .compare_indexes import STUDY, schedule, subset


def snapshot(report, study=STUDY):
    """Only emit numeric measurements recomputed from verified restore trials."""
    if report.get("version") != study.version or report.get("reference") != study.reference_version:
        raise ValueError(f"Expected the ACA {study.version} evidence file")
    suite = report["suite"]
    development = [c for c in study.cases if c not in study.holdout]
    if (
        tuple(suite["cases"]) != study.cases
        or tuple(suite["methods"]) != study.methods
        or tuple(suite["holdout"]) != study.holdout
        or suite["development"] != development
    ):
        raise ValueError("Unexpected comparison")
    datasets = {"all": study.cases, "holdout": study.holdout}
    if len(development) > 1:
        datasets["development"] = tuple(development)
    datasets.update({case: (case,) for case in study.cases})
    result = {}
    for mode in ("files", "memory"):
        run = suite[mode]
        rows = run["restore_runs"]
        rounds = run["rounds"]
        if rounds != 9:
            raise ValueError("Expected nine rounds")
        order = [
            (i, c, k)
            for i in range(1, rounds + 1)
            for c, k in schedule(i, study.cases, study.methods)
        ]
        if [(r["iteration"], r["case"], r["key"]) for r in rows] != order:
            raise ValueError("Unexpected trial order")
        for row in rows:
            case, method = row["case"], row["key"]
            if (
                row["archive_bytes"] != suite["packing"][case][method]["archive_bytes"]
                or row["bytes_in"] != suite["inputs"][case]["total"]
            ):
                raise ValueError("Archive or original size changed")
        series = {}
        for name, values in datasets.items():
            current = subset(rows, values, study.methods, rounds)
            if (
                name in ("all", "holdout", "development")
                and current != run["summary" if name == "all" else name]
            ):
                raise ValueError("The summary does not match the trials")
            series[name] = {
                k: dict(
                    raw=s["bytes_in"],
                    size=s["archive_bytes"],
                    speed=s["mib_s"],
                    seconds=s["sum_medians_s"],
                    rounds=s["round_totals_s"],
                )
                for k, s in current.items()
            }
        result[mode] = series
    return result


def page(report, study=STUDY, template_name="dashboard16.html"):
    template = Path(__file__).with_name(template_name).read_text(encoding="utf-8")
    encoded = json.dumps(
        snapshot(report, study), ensure_ascii=True, separators=(",", ":"), allow_nan=False
    )
    if template.count("__ACA_REPORT__") != 1:
        raise ValueError("Missing report placeholder")
    return template.replace("__ACA_REPORT__", encoded.replace("<", "\\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("docs/results/public-0.16.json"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    html = page(json.loads(args.input.read_bytes()))
    with args.output.open("x", encoding="utf8", newline="\n") as f:
        f.write(html)


if __name__ == "__main__":
    main()
