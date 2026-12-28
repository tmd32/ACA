"""Rebuild the self-contained ACA 0.23 comparison from verified evidence."""

import argparse
import json
from pathlib import Path

from . import compare_planes as study
from . import unit_dashboard as shared

ACA = study.PRIOR + study.CURRENT


def snapshot(report):
    return shared.snapshot(report, driver=study, ac20=True)


def page(report):
    template = Path(__file__).with_name("dashboard23.html").read_text(encoding="utf-8")
    shared._check(template.count("__AC23_DATA__") == 1, "Invalid dashboard template")
    blob = json.dumps(snapshot(report), separators=(",", ":"), allow_nan=False)
    return template.replace("__AC23_DATA__", blob.replace("<", "\\u003c"))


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
