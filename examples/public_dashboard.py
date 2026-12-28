"""Build a standalone ACA 0.15 dashboard from the verified measurement file."""

import argparse
import json
from pathlib import Path

from .compare_optimized import combine


def snapshot(report):
    if report.get("version") != "0.15.0":
        raise ValueError("Expected the ACA 0.15.0 evidence file")
    result = {}
    for key in ("tables", "classic"):
        suite = report[key]
        datasets = {"all": suite["cases"]}
        if key == "classic":
            datasets["excluding_enwik9"] = [c for c in suite["cases"] if c != "enwik9"]
        else:
            datasets.update(development=suite["development"], holdout=suite["holdout"])
        datasets.update({c: [c] for c in suite["cases"]})
        series = {}
        for mode in ("files", "memory"):
            if mode not in suite:
                continue
            run = suite[mode]
            cases = {}
            for name, values in datasets.items():
                rows = [r for r in run["restore_runs"] if r["case"] in values]
                current = combine(rows, values, suite["methods"], run["rounds"])
                if name == "all" and current != run["summary"]:
                    raise ValueError("The summary does not match the trials")
                cases[name] = {
                    k: dict(
                        raw=s["bytes_in"],
                        size=s["archive_bytes"],
                        speed=s["mib_s"],
                        seconds=s["sum_medians_s"],
                        rounds=s["round_totals_s"],
                    )
                    for k, s in current.items()
                }
            series[mode] = cases
        result[key] = series
    result["study"] = {
        c: [record["fixed_bytes"] + record["payloads"][step] for step in report["tables"]["stages"]]
        for c, record in report["tables"]["study"].items()
    }
    return result


def page(report):
    template = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")
    encoded = json.dumps(
        snapshot(report), ensure_ascii=True, separators=(",", ":"), allow_nan=False
    )
    if template.count("__ACA_REPORT__") != 1:
        raise ValueError("Missing report placeholder")
    return template.replace("__ACA_REPORT__", encoded.replace("<", "\\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("docs/results/public-0.15.json"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    html = page(json.loads(args.input.read_bytes()))
    with args.output.open("x", encoding="utf8", newline="\n") as f:
        f.write(html)


if __name__ == "__main__":
    main()
