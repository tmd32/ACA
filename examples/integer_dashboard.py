"""Build the offline ACA 0.17 SQLite comparison from the complete trial record."""

import argparse
import json
from pathlib import Path

from . import index_dashboard
from .compare_integers import STUDY


def page(report):
    return index_dashboard.page(report, STUDY, "dashboard17.html")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("docs/results/public-0.17.json"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    html = page(json.loads(args.input.read_bytes()))
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(html)


if __name__ == "__main__":
    main()
