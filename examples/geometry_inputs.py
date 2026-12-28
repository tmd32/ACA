"""Verify unmodified binary glTF samples for the AC25 study.

The public release contains hashes and preparation code only. Fetching is
explicit. All seven published metadata files contain only CC0-1.0 legal
entries. The .bin sizes from the parallel glTF exports define the strata.
No GLB parser or imported object code is used during preparation.
"""

import argparse
import hashlib
import json
import re
from pathlib import Path

from aca.core import require

from . import fetch_texts, text_inputs

REVISION = "6927e3f720516e33929f0361d564a2c075f4b3d2"
ROOT = "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/" + REVISION + "/Models/"
# Exact GLB size, Git blob ID, metadata SHA-256, metadata size and .bin total.
SOURCES = {
    "IORTestGrid": (
        2628524,
        "d5122831c0754a3ed2fdfad47d75e01a400bdbc5",
        "79b71a0b94ab93e9b26a9ae806a38a7ffa6ff23e0bbf492954a50fbd8e7557d3",
        652,
        2599860,
    ),
    "TransmissionOrderTest": (
        2312512,
        "bd86e21daa3f25ab4f127ebd2af735f8f13893e3",
        "74837b0df5dee9589ee000acd5bad79ee2150ea57653e03f431efe9fa8e68e63",
        1086,
        2291932,
    ),
    "ScatteringSkull": (
        8959408,
        "e5344c0c60742db7b1ca2b2146fdb746fd12ee68",
        "381db1cbb2a4513ff20e3ef379851599f62ad9fc9cff6a4ec041f3033668fa44",
        633,
        6964692,
    ),
    "ToyCar": (
        5422412,
        "6b3eaab83218894ab27bcf48fcc9a0f7a04be45e",
        "4ccccf4f019521aea50d462a8b20b876478aca456ab6adde17cd8e4a53110b73",
        1070,
        3664368,
    ),
    "SheenChair": (
        4125648,
        "6652347f769f090f76688b727134aef92a9213b9",
        "a47e16c7cfaad0411769163dafcd4eeba8bd5327772d468e67d0e398a6965b65",
        662,
        1137976,
    ),
    "WaterBottle": (
        8966700,
        "27894ec0ce010ba689e04e4801520ebb5ccc849f",
        "f7d3aa4783d4e81f135855e0ece0b45bf4e529dca5ba60b3878d3115c2773a35",
        645,
        149412,
    ),
    "BarramundiFish": (
        12488144,
        "145f6e0fa39dbd0393e3002edb49907943f176d4",
        "db907404aa5f14b0276a8a3b7c0748b4b58788313866246bfab89b9208c9e64e",
        634,
        128208,
    ),
}
MANIFEST = Path(__file__).with_name("geometry_digests.json")
SCENES = tuple(SOURCES)
GEOMETRY = tuple(k for k in SCENES if SOURCES[k][4] * 2 >= SOURCES[k][0])
TEXTURES = tuple(k for k in SCENES if k not in GEOMETRY)
GROUPS = {"models": GEOMETRY, "textures": TEXTURES, "gallery": ("combined",)}
ALL = (*SCENES, "combined")


def name(case):
    if case not in SOURCES:
        raise ValueError("Unknown GLB case")
    return case + ".glb"


def source(case):
    filename = name(case)
    size, blob, meta, n, geometry = SOURCES[case]
    base = ROOT + case + "/"
    return dict(
        name=filename,
        size=size,
        url=base + "glTF-Binary/" + filename,
        git_blob=blob,
        metadata_sha256=meta,
        metadata_url=base + "metadata.json",
        metadata_bytes=n,
        bin_bytes=geometry,
    )


def check(case, data):
    ref = source(case)
    require(len(data) == ref["size"], "Wrong GLB length")
    blob = b"blob " + str(len(data)).encode() + b"\0" + data
    require(
        hashlib.sha1(blob, usedforsecurity=False).hexdigest() == ref["git_blob"], "Wrong Git object"
    )
    return dict(name=ref["name"], size=len(data), sha256=hashlib.sha256(data).hexdigest())


def manifest():
    rows = json.loads(MANIFEST.read_bytes())
    require(set(rows) == set(SOURCES), "Incomplete GLB manifest")
    for key, row in rows.items():
        require(
            set(row) == {"name", "size", "sha256"}
            and row["name"] == name(key)
            and row["size"] == SOURCES[key][0]
            and re.fullmatch("[0-9a-f]{64}", row["sha256"]),
            "Invalid GLB manifest entry",
        )
    return rows


def members(case):
    if case not in ALL:
        raise ValueError("Unknown study case")
    rows = manifest()
    return {
        row["name"]: [row["size"], row["sha256"]]
        for k, row in rows.items()
        if case == k or case == "combined"
    }


def files(suite):
    if suite not in ("models", "textures"):
        raise ValueError("Expected a single-file GLB suite")
    rows = manifest()
    return {k: (name(k), rows[k]["sha256"]) for k in GROUPS[suite]}


def collect(destination, *, fetch=False, downloads=None):
    if fetch == (downloads is not None):
        raise ValueError("Choose local files or --fetch")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    rows = manifest()
    destination.mkdir()
    for k in SCENES:
        ref = source(k)
        args = ref["name"], ref["size"], rows[k]["sha256"]
        data = (
            fetch_texts._download((ref["url"],), *args)
            if fetch
            else text_inputs._read(downloads, *args)
        )
        require(rows[k] == check(k, data), "GLB does not match the published bytes")
        with (destination / name(k)).open("xb") as out:
            out.write(data)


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
