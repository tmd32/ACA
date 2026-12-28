"""Build the offline ACA 0.19 decimal comparison from the complete trial record."""

import argparse
import json
from pathlib import Path

from . import index_dashboard
from .compare_decimals import STUDY


def page(report):
    html = index_dashboard.page(report, STUDY, "dashboard19.html")
    packing = report["suite"]["packing"]
    same = all(
        packing[c]["aca19"]["archive_sha256"] == packing[c]["fast19"]["archive_sha256"]
        for c in STUDY.cases
    )
    return html.replace("__ACA_SAME__", "true" if same else "false")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("docs/results/public-0.19.json"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    html = page(json.loads(args.input.read_bytes()))
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(html)


if __name__ == "__main__":
    main()
