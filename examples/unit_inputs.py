"""Create the ACA 0.22 fixtures in a new directory. No source text is bundled.

By default read pinned, previously downloaded .conllu files. Only --fetch can
make requests. For sources and attribution see docs/PUBLIC-0.22.md.
"""

import argparse
import codecs
from pathlib import Path

from . import fetch_texts as online
from . import text_inputs as checks
from .unit_arrays import SYNTHETIC, sample

# Case, Universal Dependencies project, code, r2.15 split, UTF-16 byte order.
CORPORA = {
    "kkt": ("Korean-Kaist", "ko_kaist", "test", "le"),
    "kgt": ("Korean-GSD", "ko_gsd", "test", "be"),
    "jgt": ("Japanese-GSD", "ja_gsd", "test", "le"),
    "zgt": ("Chinese-GSD", "zh_gsd", "test", "be"),
    "kpt": ("Korean-PUD", "ko_pud", "test", "le"),
    "tpt": ("Thai-PUD", "th_pud", "test", "be"),
    "fin": ("Finnish-TDT", "fi_tdt", "train", "le"),
    "esp": ("Spanish-AnCora", "es_ancora", "train", "be"),
    "cze": ("Czech-CAC", "cs_cac", "train", "le"),
    "ind": ("Indonesian-GSD", "id_gsd", "train", "be"),
}

VERSION = "r2.15"
GROUPS = ("utf16", "utf8", "arrays")
PAIRS = {
    key: (f"{code}-ud-{split}.conllu", project, order)
    for key, (project, code, split, order) in CORPORA.items()
}


def name(key, suite):
    if suite == "arrays" and key in SYNTHETIC:
        return key + ".bin"
    if suite in ("utf8", "utf16") and key in PAIRS:
        return key + (".txt" if suite == "utf8" else "-" + PAIRS[key][-1] + ".txt")
    raise ValueError("Unknown input")


def case(key, suite):
    return ("u" if suite == "utf8" else "w" if suite == "utf16" else "b") + key


def views(raw, count, order):
    text = checks.sentences(raw, count)
    if order not in ("be", "le"):
        raise ValueError("Invalid byte order")
    bom = codecs.BOM_UTF16_LE if order == "le" else codecs.BOM_UTF16_BE
    return {"utf8": text, "utf16": bom + text.decode("utf-8").encode("utf-16-" + order)}


def cases(suite):
    if suite not in GROUPS:
        raise ValueError("Unknown suite")
    return SYNTHETIC if suite == "arrays" else tuple(PAIRS)


def sources():
    return {
        filename: (f"{online.BASE}{project}/{VERSION}/{filename}",)
        for filename, project, _ in PAIRS.values()
    }


def files(suite):
    from .unit_digests import FILES

    return {case(key, suite): (name(key, suite), FILES[suite][key][1]) for key in cases(suite)}


def prepare(destination, *, downloads=None, fetch=False, arrays_only=False):
    from .unit_digests import FILES, TREEBANKS

    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    if sum((downloads is not None, fetch, arrays_only)) != 1:
        raise ValueError("Set one input mode")
    checked = {}
    if not arrays_only:
        links = sources()
        for key, (filename, _, order) in PAIRS.items():
            n, digest, count = TREEBANKS[key]
            raw = (
                online._download(links[filename], filename, n, digest)
                if fetch
                else checks._read(downloads, filename, n, digest)
            )
            for suite, data in views(raw, count, order).items():
                filename_out = name(key, suite)
                checked[filename_out] = checks._check(data, filename_out, *FILES[suite][key])
            del raw
    for key in SYNTHETIC:
        file = name(key, "arrays")
        checked[file] = checks._check(sample(key), file, *FILES["arrays"][key])
    destination.mkdir()
    for file, data in checked.items():
        with (destination / file).open("xb") as stream:
            stream.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--downloads", type=Path, help="Local directory of pinned .conllu files")
    group.add_argument(
        "--fetch", action="store_true", help="Fetch ten verified treebanks via HTTPS"
    )
    group.add_argument("--arrays-only", action="store_true", help="Generate just the five arrays")
    args = parser.parse_args()
    prepare(**vars(args))


if __name__ == "__main__":
    main()
