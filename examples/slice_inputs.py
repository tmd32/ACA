"""Prepare three disjoint 50 MiB slices of published Pizza & Chili prefixes.

The earlier prefix study used [0, 50 MiB). Here only [50 MiB, 100 MiB)
enters the archives. Check the download, the previous prefix and the new
slice before writing a single file. See docs/PUBLIC-0.31.md.
"""

import argparse
import json
import re
from pathlib import Path

from aca.core import require

from . import fetch_texts, prefix_inputs, text_inputs

LENGTH = 50 << 20
SOURCE_BYTES = {"english": 39437704, "sources": 23951756, "dblp": 17765502}
CASES = {f"late{name}": name for name in SOURCE_BYTES}
GROUPS = {"slices": tuple(CASES), "volume": ("library",)}
MANIFEST = Path(__file__).with_name("slice_digests.json")


def source(case):
    kind = CASES[case]
    name, _, url = prefix_inputs.source(kind)
    return {
        "name": name.replace(".50MB", ".second.50MB"),
        "url": url.replace(".50MB.gz", ".100MB.gz"),
        "download_bytes": SOURCE_BYTES[kind],
        "start": LENGTH,
        "size": LENGTH,
    }


def manifest():
    rows = json.loads(MANIFEST.read_bytes())
    require(set(rows) == set(CASES), "Incomplete slice catalog")
    for case, row in rows.items():
        expected = source(case)
        require(
            set(row) == set(expected) | {"sha256", "download_sha256"}
            and all(row[k] == v for k, v in expected.items())
            and all(re.fullmatch("[0-9a-f]{64}", row[k]) for k in ("sha256", "download_sha256")),
            "Invalid slice entry",
        )
    return rows


def files(suite="slices"):
    if suite != "slices":
        raise ValueError("Expected the three separate slices")
    return {case: (row["name"], row["sha256"]) for case, row in manifest().items()}


def members(case):
    if case in CASES:
        row = manifest()[case]
        return {row["name"]: [LENGTH, row["sha256"]]}
    if case != "library":
        raise ValueError("Expected a library of three slices")
    return {row["name"]: [LENGTH, row["sha256"]] for row in manifest().values()}


def split(raw, case):
    full = prefix_inputs.inflate(raw, 2 * LENGTH)
    require(len(full) == 2 * LENGTH, "Unexpected 100 MiB source length")
    old = prefix_inputs.manifest()[CASES[case]]
    text_inputs._check(memoryview(full)[:LENGTH], old["name"], LENGTH, old["sha256"])
    return full[LENGTH:]


def collect(destination, *, fetch=False, downloads=None):
    if fetch == (downloads is not None):
        raise ValueError("Choose a download directory or --fetch")
    rows = manifest()
    destination.mkdir(exist_ok=False)
    for case in CASES:
        row = rows[case]
        url, name = row["url"], row["name"]
        filename = url.rsplit("/", 1)[1]
        args = filename, row["download_bytes"], row["download_sha256"]
        raw = fetch_texts._download((url,), *args) if fetch else text_inputs._read(downloads, *args)
        data = text_inputs._check(split(raw, case), name, LENGTH, row["sha256"])
        with (destination / name).open("xb") as out:
            out.write(data)
        del data, raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--downloads", type=Path)
    group.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    collect(args.destination, fetch=args.fetch, downloads=args.downloads)


if __name__ == "__main__":
    main()
