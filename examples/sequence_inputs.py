"""Make independent public byte sequences and four deterministic controls.

Install pyarrow and mido only for this preparation step. No network access
or optional packages are needed to benchmark already prepared input, to
compress data with ACA, or to restore it. See docs/PUBLIC-0.28.md.
"""

import argparse
import hashlib
import io
import json
import random
import re
import struct
from pathlib import Path

from aca.core import require

from . import fetch_texts, text_inputs

REVISION = "703e983510885d9833dd1c534900e0eb258b69af"
ROOT = "https://huggingface.co/datasets/TiMauzi/imslp-midi-cc0-1.0/resolve/"
SOURCES = {
    "test": (112, 4982411, "bb8bb5a313554091172e4138c4d2a54dca80268d32791f864e09d40f5ebc0f5b"),
    "validation": (
        111,
        4646013,
        "344b9f438d470e87e7be22ba751714093eee83648b2288810941970b482955f7",
    ),
    "train": (890, 40891079, "548d312b7781703ca8533e04300fa0bf028aab67914e21b92d853a89a899106e"),
}
VIEWS = ("pitch", "velocity", "midi")
SYNTHETIC = ("translated", "warped", "noise64", "noise256")
GROUPS = {g: tuple(g + k for k in SOURCES) for g in VIEWS}
GROUPS["generated"] = SYNTHETIC
ALL = tuple(k for cases in GROUPS.values() for k in cases)
MANIFEST = Path(__file__).with_name("sequence_digests.json")
WIDTH = 1 << 20
SEED = 3284150


def source(split):
    name = split + "-00000-of-00001.parquet"
    rows, n, digest = SOURCES[split]
    return dict(
        rows=rows,
        download=name,
        url=ROOT + REVISION + "/data/" + name,
        download_bytes=n,
        download_sha256=digest,
    )


def name(case):
    if case not in ALL:
        raise ValueError("Unknown sequence case")
    return case + ".bin"


def manifest():
    rows = json.loads(MANIFEST.read_bytes())
    require(set(rows) == set(ALL), "Incomplete sequence input catalog")
    for k, row in rows.items():
        require(
            row["name"] == name(k)
            and type(row["size"]) is int
            and 0 < row["size"] <= 128 << 20
            and re.fullmatch("[0-9a-f]{64}", row["sha256"]),
            "Invalid sequence input",
        )
    return rows


def files(suite):
    data = manifest()
    return {k: (name(k), data[k]["sha256"]) for k in GROUPS[suite]}


def synthetic(case, size=WIDTH):
    """Public seeded controls, with two negative controls from uniform alphabets."""
    if case not in SYNTHETIC or not 0 < size <= WIDTH:
        raise ValueError("Bad control parameters")
    rng = random.Random(SEED)
    if case in ("noise64", "noise256"):
        # Generate full little-endian words so shorter requests are exact prefixes.
        raw = rng.randbytes((size + 3) & ~3)[:size]
        return raw if case == "noise256" else raw.translate(bytes(i // 4 for i in range(256)))
    out = bytearray()
    # 96 profiles of unequal lengths. Each occurrence has a new DC offset.
    templates = [rng.randbytes(15 + i) for i in range(96)]
    tables = [bytes((j + i) % 256 for j in range(256)) for i in range(256)]
    while len(out) < size:
        x = rng.choice(templates).translate(rng.choice(tables))
        if case == "warped":
            # Disturb one value in every eight full samples.
            b = bytearray(x)
            for p in range(0, len(b) - 7, 8):
                b[p + rng.randrange(8)] ^= rng.randrange(1, 256)
            x = b
        out.extend(x)
    return bytes(out[:size])


def projection(items, expected, parse):
    """Preserve all original files. Project positive note-on events in storage order."""
    data = {key: bytearray() for key in VIEWS}
    count = 0
    for raw in items:
        if not isinstance(raw, bytes) or not raw:
            raise ValueError("Expected original MIDI bytes")
        data["midi"].extend(struct.pack("<I", len(raw)))
        data["midi"].extend(raw)
        for track in parse(raw).tracks:
            for event in track:
                if event.type == "note_on" and event.velocity:
                    data["pitch"].append(event.note)
                    data["velocity"].append(event.velocity)
        count += 1
    if count != expected or not data["pitch"]:
        raise ValueError("Unexpected sequence input count")
    return {key: bytes(b) for key, b in data.items()}


def partition(raw, split):
    """Only the well-known, verified Parquet member is parsed. Read just one column."""
    row = source(split)
    text_inputs._check(raw, row["download"], row["download_bytes"], row["download_sha256"])
    import mido
    import pyarrow.parquet as pq

    column = pq.read_table(io.BytesIO(raw), columns=["midi"], use_threads=False).column(0)
    data = projection(
        (v.as_py() for v in column),
        row["rows"],
        lambda b: mido.MidiFile(file=io.BytesIO(b), clip=False),
    )
    return {key + split: b for key, b in data.items()}


def generate(read):
    for split in SOURCES:
        row = source(split)
        raw = read(row["url"], row["download"], row["download_bytes"], row["download_sha256"])
        yield from partition(raw, split).items()
        del raw
    for case in SYNTHETIC:
        yield case, synthetic(case)


def describe(case, data):
    return dict(name=name(case), size=len(data), sha256=hashlib.sha256(data).hexdigest())


def collect(destination, *, fetch=False, downloads=None):
    if fetch == (downloads is not None):
        raise ValueError("Choose a download directory or --fetch")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    rows = manifest()
    destination.mkdir()

    def read(url, *args):
        return (
            fetch_texts._download((url,), *args) if fetch else text_inputs._read(downloads, *args)
        )

    for case, raw in generate(read):
        if rows[case] != describe(case, raw):
            raise ValueError("Incorrect sequence projection")
        with (destination / name(case)).open("xb") as f:
            f.write(raw)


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
