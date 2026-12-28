"""Prepare new ACA 0.23 samples in a fresh directory.

Read the pinned source files offline or opt into downloading with --fetch.
No sources ship with ACA. See docs/PUBLIC-0.23.md for credits and terms.
"""

import argparse
import codecs
import gzip
import io
from pathlib import Path

from . import fetch_texts as online
from . import text_inputs as checks

VERSION = "r2.15"
TILES = (
    "N37E126",
    "N35E138",
    "N46E008",
    "N36W113",
    "N52E013",
    "S28E153",
)
# UTF-8 ceiling in KiB. Preserve whole scalars. The paired view includes a BOM.
TEXTS = {
    "kak": ("Korean-Kaist", "ko_kaist", "le", 16),
    "kog": ("Korean-GSD", "ko_gsd", "be", 24),
    "jag": ("Japanese-GSD", "ja_gsd", "le", 32),
    "zhg": ("Chinese-GSD", "zh_gsd", "be", 40),
    "rug": ("Russian-GSD", "ru_gsd", "le", 48),
    "hin": ("Hindi-HDTB", "hi_hdtb", "be", 16),
    "ara": ("Arabic-PADT", "ar_padt", "le", 24),
    "heb": ("Hebrew-HTB", "he_htb", "be", 32),
    "ell": ("Greek-GDT", "el_gdt", "le", 40),
    "ukr": ("Ukrainian-IU", "uk_iu", "be", 48),
}
HGT_BYTES = 2 * 3601 * 3601
GROUPS = ("terrain", "short8", "short16")
TILE_BASE = "https://elevation-tiles-prod.s3.amazonaws.com/skadi/"


def cases(suite):
    if suite == "terrain":
        return TILES
    if suite in ("short8", "short16"):
        return tuple(TEXTS)
    raise ValueError("Unknown sample suite")


def name(key, suite):
    if key not in cases(suite):
        raise ValueError("Unknown sample")
    if suite == "terrain":
        return key + ".hgt"
    return key + (".txt" if suite == "short8" else "-" + TEXTS[key][2] + ".txt")


def case(key, suite):
    return {"terrain": "h", "short8": "s", "short16": "p"}[suite] + key.lower()


def sources():
    """Fixed public URLs. The caller cannot supply an arbitrary destination URL."""
    links = {}
    for project, code, _, _ in TEXTS.values():
        filename = f"{code}-ud-dev.conllu"
        links[filename] = (f"{online.BASE}{project}/{VERSION}/{filename}",)
    for tile in TILES:
        filename = tile + ".hgt.gz"
        links[filename] = (f"{TILE_BASE}{tile[:3]}/{filename}",)
    return links


def views(raw, count, order, kib):
    """Take a prefix on a UTF-8 boundary, then encode the same text in UTF-16."""
    if order not in ("le", "be") or not 1 <= kib <= 64:
        raise ValueError("Unexpected text view")
    text = checks.sentences(raw, count)
    # sentences() has already strictly validated the complete source. Only
    # the last scalar can be incomplete. Never normalize or split a scalar.
    prefix = text[: kib * 1024]
    try:
        s = prefix.decode("utf-8")
    except UnicodeDecodeError as exc:
        if exc.end != len(prefix) or len(prefix) - exc.start > 3:
            raise
        s = prefix[: exc.start].decode("utf-8")
    bom = codecs.BOM_UTF16_LE if order == "le" else codecs.BOM_UTF16_BE
    return {"short8": s.encode("utf-8"), "short16": bom + s.encode("utf-16-" + order)}


def tile_bytes(raw):
    """Bound even the last read. The caller also verifies the gzip and image hashes."""
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
        data = stream.read(HGT_BYTES + 1)
    if len(data) != HGT_BYTES:
        raise ValueError("Unexpected Skadi tile length")
    return data


def files(suite):
    from .plane_digests import FILES

    return {case(k, suite): (name(k, suite), FILES[suite][k][1]) for k in cases(suite)}


def prepare(destination, *, downloads=None, fetch=False, select="all"):
    from .plane_digests import FILES, GZIP, TREEBANKS

    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    if (downloads is not None) == bool(fetch):
        raise ValueError("Choose offline inputs or an explicit download")
    if select not in ("all", "text", "terrain"):
        raise ValueError("Invalid sample selection")
    links = sources()

    def read(filename, size, digest):
        if fetch:
            return online._download(links[filename], filename, size, digest)
        return checks._read(downloads, filename, size, digest)

    items = {}

    def add(key, suite, payload):
        file = name(key, suite)
        items[file] = checks._check(payload, file, *FILES[suite][key])

    if select in ("all", "text"):
        for key, (_, code, order, kib) in TEXTS.items():
            n, sha, count = TREEBANKS[key]
            raw = read(f"{code}-ud-dev.conllu", n, sha)
            for suite, data in views(raw, count, order, kib).items():
                add(key, suite, data)
    if select in ("all", "terrain"):
        for key in TILES:
            source = read(key + ".hgt.gz", *GZIP[key])
            add(key, "terrain", tile_bytes(source))

    # Finish source validation before creating any user-facing sample files.
    destination.mkdir()
    for file, data in items.items():
        with (destination / file).open("xb") as stream:
            stream.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--downloads", type=Path, help="Directory containing the original inputs")
    source.add_argument("--fetch", action="store_true", help="Fetch selected public inputs")
    parser.add_argument("--select", choices=("all", "terrain", "text"), default="all")
    args = parser.parse_args()
    prepare(args.destination, downloads=args.downloads, fetch=args.fetch, select=args.select)


if __name__ == "__main__":
    main()
