"""Fixed public version histories for the AC21 comparison.

Only pinned, bounded inputs are opened. The unpackers return data bytes, never
execute upstream code and never use extractall or archive-supplied output paths.
"""

import argparse
import gzip
import hashlib
import io
import re
import tarfile
import zipfile
from pathlib import Path

from aca.core import parts, require

from . import fetch_texts, public_bench, text_inputs

M = 1 << 20
RELEASES = {
    "amalgamation": ("3450000", "3450300", "3460100", "3470200"),
    "cldrcore": ("43.1.0", "44.1.0", "45.0.0", "46.0.0"),
    "icudata": ("72.1", "73.2", "74.2", "75.1"),
    "ucd": ("14.0.0", "15.0.0", "15.1.0", "16.0.0"),
    "zones": ("2023a", "2023d", "2024a", "2024b"),
}
PUBLIC = (*RELEASES, "gzipzones")
TEXT = {
    "africa",
    "antarctica",
    "asia",
    "australasia",
    "backward",
    "etcetera",
    "europe",
    "northamerica",
    "southamerica",
    "zone.tab",
    "zone1970.tab",
}
LOCALES = {"ar", "de", "en", "es", "fr", "hi", "ja", "ko", "root", "th", "zh"}
SQLITE = {"sqlite3.c", "sqlite3.h", "sqlite3ext.h", "shell.c"}
BINARY = {"unames.icu", "ucadata.icu", "nfc.nrm", "nfkc.nrm", "nfkc_cf.nrm"}


def location(case, version):
    require(case in RELEASES and version in RELEASES[case], "Unknown upstream release")
    match case:
        case "amalgamation":
            name = f"sqlite-amalgamation-{version}.zip"
            return name, (f"https://www.sqlite.org/2024/{name}", f"https://sqlite.org/2024/{name}")
        case "cldrcore":
            name = f"cldr-core-{version}.tgz"
            return name, (f"https://registry.npmjs.org/cldr-core/-/{name}",)
        case "icudata":
            name = f"icu4j-{version}.jar"
            path = f"com/ibm/icu/icu4j/{version}/{name}"
            return name, (
                f"https://repo.maven.apache.org/maven2/{path}",
                f"https://repo1.maven.org/maven2/{path}",
            )
        case "ucd":
            variant = version + "-Update" if version.startswith("14.") else version
            return f"UnicodeData-{version}.txt", (
                f"https://www.unicode.org/Public/{version}/ucd/UnicodeData.txt",
                f"https://raw.githubusercontent.com/unicode-org/unicodetools/main/unicodetools/data/ucd/{variant}/UnicodeData.txt",
            )
        case "zones":
            name = f"tzdata{version}.tar.gz"
            return name, (
                f"https://data.iana.org/time-zones/releases/{name}",
                f"https://www.iana.org/time-zones/repository/releases/{name}",
            )


def split(case, version, raw):
    """Extract only selected regular members after checking the download digest."""
    require(case in PUBLIC and 0 < len(raw) <= 32 * M, "Invalid version input")
    out = {}
    seen = set()
    total = 0

    def put(rel, blob):
        nonlocal total
        total += len(blob)
        require(
            re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", rel)
            and len(rel) <= 200
            and 0 < len(blob) <= 16 * M
            and total <= 32 * M
            and rel.casefold() not in seen
            and len(out) < 512,
            "Unexpected release member",
        )
        parts(rel)
        seen.add(rel.casefold())
        out[rel] = blob

    if case == "ucd":
        put("UnicodeData.txt", raw)
    elif case == "gzipzones":
        put("zones.tar.gz", raw)
    elif case in ("zones", "cldrcore"):
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
            unpacked = stream.read(32 * M + 1)
        require(len(unpacked) <= 32 * M, "Release TAR too large")
        with tarfile.open(fileobj=io.BytesIO(unpacked), mode="r:") as bundle:
            for member in bundle:
                name = member.name
                if case == "zones":
                    if name not in TEXT:
                        continue
                else:
                    if not (name.startswith("package/") and name.endswith(".json")):
                        continue
                    name = name.removeprefix("package/")
                require(member.isfile() and 0 < member.size <= 8 * M, "Unusable release text")
                with bundle.extractfile(member) as stream:
                    put(name, stream.read(member.size + 1))
        require(
            set(out) == TEXT if case == "zones" else "package.json" in out and len(out) >= 10,
            "Incomplete upstream text set",
        )
    else:
        head = (
            f"sqlite-amalgamation-{version}/"
            if case == "amalgamation"
            else f"com/ibm/icu/impl/data/icudt{version.split('.')[0]}b/"
        )
        with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
            for member in bundle.infolist():
                if not member.filename.startswith(head):
                    continue
                name = member.filename.removeprefix(head)
                if case == "amalgamation":
                    if name not in SQLITE:
                        continue
                elif name not in BINARY and name not in {x + ".res" for x in LOCALES}:
                    continue
                require(
                    not member.is_dir()
                    and not member.flag_bits & 1
                    and 0 < member.file_size <= 16 * M
                    and (member.external_attr >> 16) & 0o170000 in (0, 0o100000),
                    "Unexpected release ZIP member",
                )
                with bundle.open(member) as stream:
                    put(name, stream.read(member.file_size + 1))
        require(
            set(out) == SQLITE
            if case == "amalgamation"
            else {"en.res", "root.res", "ko.res"} <= set(out) and len(out) >= 10,
            "Incomplete ZIP selection",
        )
    return out


def read_sources(load, selection):
    """The loader checks size and SHA-256 before any release container is parsed."""
    trees = {case: {} for case in selection}
    for case, versions in RELEASES.items():
        active = tuple(k for k in selection if k == case or (case == "zones" and k == "gzipzones"))
        if not active:
            continue
        for i, version in enumerate(versions):
            name, urls = location(case, version)
            raw = load(name, urls)
            for key in active:
                for path, data in split(key, version, raw).items():
                    trees[key][f"r{i}/{path}"] = data
    return trees


def describe(files):
    return {
        name: [len(data), hashlib.sha256(data).hexdigest()] for name, data in sorted(files.items())
    }


def write(root, trees, expected):
    require(
        trees and all(describe(files) == expected[case] for case, files in trees.items()),
        "Revision checksums differ",
    )
    if root.exists() or root.is_symlink():
        raise FileExistsError(root)
    root.mkdir()
    for case, files in trees.items():
        for rel, value in sorted(files.items()):
            target = root.joinpath(*parts(case + "/" + rel))
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as out:
                out.write(value)


def collect(root, *, downloads=None, fetch=False, suite="history"):
    if root.exists() or root.is_symlink():
        raise FileExistsError(root)
    if suite == "generated":
        if downloads is not None or fetch:
            raise ValueError("Generated inputs require no download")
        from .history_digests import FILES
        from .history_synthetic import generate

        trees = generate()
    else:
        if (downloads is not None) == bool(fetch) or suite not in ("history", "frames"):
            raise ValueError("Choose a public suite and one source")

        from .history_digests import DOWNLOADS, FILES

        def load(filename, urls):
            size, digest = DOWNLOADS[filename]
            return (
                fetch_texts._download(urls, filename, size, digest)
                if fetch
                else text_inputs._read(downloads, filename, size, digest)
            )

        trees = read_sources(load, PUBLIC)
    write(root, trees, FILES)


def prepare(path, case, expected):
    public_bench.validate(path / case, expected)
    with tarfile.open(public_bench.tarpath(path, case), "x", format=tarfile.PAX_FORMAT) as tar:
        for name in sorted(expected):
            public_bench.newtar(path, tar, path / case / name)
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--suite", choices=("history", "frames", "generated"), default="history")
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--downloads", type=Path)
    sources.add_argument("--fetch", action="store_true")
    options = parser.parse_args()
    collect(
        options.destination, downloads=options.downloads, fetch=options.fetch, suite=options.suite
    )


if __name__ == "__main__":
    main()
