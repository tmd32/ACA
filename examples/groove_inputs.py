"""Prepare the Groove MIDI Dataset without inflating or loading audio.

The source is published by Google LLC under CC BY 4.0. See
https://magenta.tensorflow.org/datasets/groove and
https://creativecommons.org/licenses/by/4.0/ .
We select the original MIDI files in CSV order. The folder uses stable
numeric names. Each split also has a framed copy for single-stream tests.
The public source distribution contains no performances.
Gillick, Roberts, Engel, Eck, and Bamman (ICML 2019),
"Learning to Groove with Inverse Sequence Transformations."
"""

import argparse
import csv
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

from aca.core import require

from . import fetch_texts, text_inputs

URL = "https://storage.googleapis.com/magentadata/datasets/groove/groove-v1.0.0-midionly.zip"
NAME = "groove-v1.0.0-midionly.zip"
SIZE = 3260318
SHA256 = "651cbc524ffb891be1a3e46d89dc82a1cecb09a57c748c7b45b844c4841dcc1e"
SPLITS = ("test", "validation", "train")
PARTS = tuple("drum" + k for k in SPLITS)
GROUPS = {"drums": PARTS, "takes": ("sessions",)}
ALL = (*PARTS, "sessions")
MANIFEST = Path(__file__).with_name("groove_digests.json")


def name(case):
    if case not in PARTS:
        raise ValueError("Unknown GMD split")
    return case + ".bin"


def source():
    return dict(name=NAME, size=SIZE, url=URL, sha256=SHA256)


def _digest(s):
    return hashlib.sha256(s).hexdigest()


def _member(z, n, limit):
    info = z.getinfo(n)
    require(0 < info.file_size <= limit and not info.is_dir(), "Invalid GMD member")
    return z.read(info)


def prepare(raw):
    require(len(raw) == SIZE and _digest(raw) == SHA256, "Unexpected GMD archive")
    packed = {key: bytearray() for key in PARTS}
    tracks = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries = z.namelist()
        require(len(entries) == len(set(entries)), "Duplicate GMD names")
        names = [s for s in entries if s.endswith("/info.csv") or s == "info.csv"]
        require(len(names) == 1, "Expected GMD index")
        root = names[0][: -len("info.csv")]
        info = _member(z, names[0], 2 << 20)
        rows = csv.DictReader(io.StringIO(info.decode("utf-8-sig"), newline=""))
        seen = set()
        total = 0
        for i, row in enumerate(rows):
            ref = root + row["midi_filename"]
            group = row["split"]
            require(group in SPLITS and ref not in seen, "Unexpected GMD performance")
            seen.add(ref)
            take = _member(z, ref, 2 << 20)
            total += len(take)
            require(
                total <= 32 << 20 and i < 2000 and take.startswith(b"MThd"),
                "Invalid MIDI collection",
            )
            tracks[f"take{i:04}.mid"] = take
            stream = packed["drum" + group]
            stream.extend(len(take).to_bytes(4, "little"))
            stream.extend(take)
        require(
            seen
            == {
                s
                for s in entries
                if s.startswith(root)
                and not s.rsplit("/", 1)[-1].startswith("._")
                and s.casefold().endswith((".mid", ".midi"))
            },
            "Unexpected GMD files",
        )
        require(len(tracks) == 1150 and all(packed.values()), "Incomplete GMD collection")
    return {k: {name(k): bytes(v)} for k, v in packed.items()} | {"sessions": tracks}


def describe(parts):
    return {
        k: {n: [len(b), _digest(b)] for n, b in members.items()} for k, members in parts.items()
    }


def manifest():
    doc = json.loads(MANIFEST.read_bytes())
    require(set(doc) == set(ALL), "Incomplete GMD manifest")
    for k, members in doc.items():
        if k in PARTS:
            require(list(members) == [name(k)], "Incorrect GMD split")
        else:
            require(
                sorted(members) == [f"take{i:04}.mid" for i in range(1150)], "Incorrect GMD tracks"
            )
        for size, h in members.values():
            require(
                type(size) is int and 0 < size <= 32 << 20 and re.fullmatch("[0-9a-f]{64}", h),
                "Invalid GMD digest",
            )
    return doc


def members(case):
    if case not in ALL:
        raise ValueError("Unknown GMD case")
    return manifest()[case]


def files(suite):
    if suite != "drums":
        raise ValueError("Expected single-file GMD split")
    rows = manifest()
    return {k: (name(k), rows[k][name(k)][1]) for k in PARTS}


def collect(destination, *, fetch=False, downloads=None):
    if fetch == (downloads is not None):
        raise ValueError("Choose local files or --fetch")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    args = NAME, SIZE, SHA256
    raw = fetch_texts._download((URL,), *args) if fetch else text_inputs._read(downloads, *args)
    parts = prepare(raw)
    require(describe(parts) == manifest(), "Unexpected GMD content")
    destination.mkdir()
    for files in parts.values():
        for filename, b in files.items():
            with (destination / filename).open("xb") as out:
                out.write(b)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    g = parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--downloads", type=Path)
    g.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    collect(args.destination, fetch=args.fetch, downloads=args.downloads)


if __name__ == "__main__":
    main()
