"""Prepare four published Pizza & Chili prefixes as byte-exact test files.

Use --fetch or a folder containing the four original .gz files. Source
archives and expanded prefixes are both checked. No remote file names are
used for local paths. See docs/PUBLIC-0.27.md for selection and provenance.
"""

import argparse
import json
import re
import zlib
from pathlib import Path

from aca.core import require

from . import fetch_texts, text_inputs

ROOT = "https://pizzachili.dcc.uchile.cl/texts/"
SOURCES = {
    "english": ("nlang", "english.50MB", 19672355),
    "sources": ("code", "sources.50MB", 12213188),
    "dblp": ("xml", "dblp.xml.50MB", 9034902),
    "pitches": ("music", "pitches.50MB", 16040370),
}
MAX_BYTES = 50 << 20
MANIFEST = Path(__file__).with_name("prefix_digests.json")


def source(case):
    folder, name, size = SOURCES[case]
    return name, size, ROOT + folder + "/" + name + ".gz"


def manifest():
    rows = json.loads(MANIFEST.read_bytes())
    require(set(rows) == set(SOURCES), "Incomplete prefix catalog")
    for case, row in rows.items():
        name, size, url = source(case)
        require(
            (row["name"], row["download_bytes"], row["url"]) == (name, size, url)
            and type(row["size"]) is int
            and 0 < row["size"] <= MAX_BYTES
            and all(
                re.fullmatch("[0-9a-f]{64}", row[field]) for field in ("sha256", "download_sha256")
            ),
            "Invalid prefix entry",
        )
    return rows


def files():
    return {case: (r["name"], r["sha256"]) for case, r in manifest().items()}


def inflate(raw, limit=MAX_BYTES):
    d = zlib.decompressobj(31)
    out = d.decompress(raw, limit + 1)
    require(
        0 < len(out) <= limit and d.eof and not d.unconsumed_tail and not d.unused_data,
        "Expected a single bounded gzip member",
    )
    return out


def collect(destination, *, fetch=False, downloads=None):
    if fetch == (downloads is not None):
        raise ValueError("Choose a download directory or --fetch")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    rows = manifest()
    destination.mkdir()
    for case in SOURCES:
        row = rows[case]
        name, size, url = source(case)
        filename = name + ".gz"
        args = filename, size, row["download_sha256"]
        raw = fetch_texts._download((url,), *args) if fetch else text_inputs._read(downloads, *args)
        data = text_inputs._check(inflate(raw, row["size"]), name, row["size"], row["sha256"])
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
