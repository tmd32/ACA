"""Prepare the ten byte-exact public texts for the ACA 0.21 benchmark.

Only reads local downloads. See docs/PUBLIC-0.21.md for the source list,
attribution, licenses and the extraction rule for Universal Dependencies.
"""

import argparse
import hashlib
import io
import zipfile
from pathlib import Path, PurePosixPath

# Case, filename, length and SHA-256 of the bytes given to each compressor.
FILES = {
    "kaist": (
        "ko_kaist.txt",
        2698954,
        "b18e5ba0a717fe1e2fcbb302bdd57a023877976914cf7a9a1e723ac6a01026ad",
    ),
    "kgsd": (
        "ko_gsd.txt",
        496817,
        "5a1dc4a52997ad7b9241f1e4a9f7360ab5430fae557e8c17f405936e59735dd3",
    ),
    "jgsd": (
        "ja_gsd.txt",
        809626,
        "d531a421d2d569f0024dfbac285c6d101df547fa8d6a114dcfc9be8021d30590",
    ),
    "zgsd": (
        "zh_gsd.txt",
        446122,
        "47ccc28c797a18db5f4b45496debbe8bec3c793149672b7e1070fc2cf7adb17c",
    ),
    "rgsd": (
        "ru_gsd.txt",
        813539,
        "28feaf22be703d1ba16b532ac926d66030ba78a87649db9b89768100faa3a887",
    ),
    "ewt": (
        "en_ewt.txt",
        1008492,
        "d75d18baea692c866e58ed8c66ff0fd97d8f444c5bae905d8678dd54af46997e",
    ),
    "dgsd": (
        "de_gsd.txt",
        1614383,
        "3e0af4b2f5eeaa26aa17ea093ab0b668a6aa8f1975c4294afdf8636ac765784c",
    ),
    "vtb": (
        "vi_vtb.txt",
        132648,
        "bfc26555bf23c3d1b7664e33d00877dd47f2d8a9502fd8e34269e9a0e3402b5a",
    ),
    "bible": (
        "bible.txt",
        4047392,
        "4e0a7e8dff7d9c82dbded57305c0ca3cdd3c4ca014db27121782fe9710f4723f",
    ),
    "world": (
        "world192.txt",
        2473400,
        "1aebdc97d29904b25791da9aa32be90b69d7da6dc0ac9b95512ed27ed40d2112",
    ),
}
# Input file, bytes, digest and number of extracted sentences at r2.15.
TREEBANKS = {
    "kaist": (
        "ko_kaist-ud-train.conllu",
        34505277,
        "6f99de7e21b8119022831afda52643dd8ff60ea386f2679c938dd7f652725d94",
        23010,
    ),
    "kgsd": (
        "ko_gsd-ud-train.conllu",
        6431794,
        "0bd96ceae934d1089ece599b8904b43b0074df75e41a8e07e4b72264337b39f8",
        4400,
    ),
    "jgsd": (
        "ja_gsd-ud-train.conllu",
        40359618,
        "7a64ebfde23f48c334157682ad9bdbbd2d12b3a95d5976dff24788a38b90f734",
        7050,
    ),
    "zgsd": (
        "zh_gsd-ud-train.conllu",
        9182849,
        "4d1c91109b90deb44037387b67337683f3dd8372dd6e2e09a63eaceccfea6a7e",
        3997,
    ),
    "rgsd": (
        "ru_gsd-ud-train.conllu",
        6750960,
        "2e6aeb49f69455fdfa9ed948e21a3fb3783a653d5a6439268dc2cbcfcab70353",
        3850,
    ),
    "ewt": (
        "en_ewt-ud-train.conllu",
        14190227,
        "a049fc40822e21593ff89ccd0a4b081443f09fae71b61f813c624aa598f6c566",
        12544,
    ),
    "dgsd": (
        "de_gsd-ud-train.conllu",
        19630685,
        "cb1326edce0e4f61847416235611ae6a15d0fed9c8e403c355a1edd9a23b2c77",
        13814,
    ),
    "vtb": (
        "vi_vtb-ud-train.conllu",
        946835,
        "1df180722db99b724f7368aca50597133bee28606de3394cd8d12a57da89978d",
        1400,
    ),
}
LARGE = ("large.zip", 3256280, "767f3e07004af0dee6dda14b9653609b621fad051e7a80367fcdc4514ec1fc29")


def _check(data, name, size, digest):
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Size or SHA-256 mismatch for {name}")
    return data


def _read(root, name, size, digest):
    with (root / name).open("rb") as src:
        return _check(src.read(size + 1), name, size, digest)


def sentences(raw, count):
    """Keep the original spelling and punctuation. Skip one optional delimiter space."""
    lines = [s[8:].removeprefix(b" ") for s in raw.splitlines() if s.startswith(b"# text =")]
    if len(lines) != count:
        raise ValueError("Unexpected number of text lines")
    text = b"\n".join(lines) + b"\n"
    text.decode("utf-8")
    return text


def _member(archive, name, size, digest):
    # Never use archive filenames as filesystem paths.
    entries = [m for m in archive.infolist() if PurePosixPath(m.filename).name.lower() == name]
    if len(entries) != 1 or entries[0].is_dir() or entries[0].file_size != size:
        raise ValueError(f"Missing, duplicate or unexpected ZIP member for {name}")
    with archive.open(entries[0]) as stream:
        return _check(stream.read(size + 1), name, size, digest)


def prepare(downloads, destination):
    prepare_from(lambda *args: _read(downloads, *args), destination)


def prepare_from(read, destination):
    """Work on one checked download at a time. Keep only the resulting texts."""
    verified = {}
    for case, (name, n, digest, count) in TREEBANKS.items():
        data = sentences(read(name, n, digest), count)
        verified[case] = _check(data, *FILES[case])
    with zipfile.ZipFile(io.BytesIO(read(*LARGE))) as archive:
        for case in ("bible", "world"):
            verified[case] = _member(archive, *FILES[case])
    # Create only after all downloads and derived files have passed verification.
    destination.mkdir()
    for case, data in verified.items():
        with (destination / FILES[case][0]).open("xb") as target:
            target.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downloads", type=Path)
    parser.add_argument("destination", type=Path, help="New directory")
    args = parser.parse_args()
    prepare(args.downloads, args.destination)


if __name__ == "__main__":
    main()
