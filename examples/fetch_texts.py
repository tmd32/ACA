"""Fetch the nine pinned public source files and save only the ten verified texts.

Explicit online alternative to examples.text_inputs. See docs/PUBLIC-0.21.md
for the source list, licenses and extraction rule. No archive or project paths
are uploaded. This tool is separate from ACA and never runs during restoration.
"""

import argparse
import sys
import time
from http.client import HTTPException
from pathlib import Path
from urllib.request import urlopen

from . import text_inputs as inputs

TREEBANKS = {
    "kaist": "Korean-Kaist",
    "kgsd": "Korean-GSD",
    "jgsd": "Japanese-GSD",
    "zgsd": "Chinese-GSD",
    "rgsd": "Russian-GSD",
    "ewt": "English-EWT",
    "dgsd": "German-GSD",
    "vtb": "Vietnamese-VTB",
}
BASE = "https://raw.githubusercontent.com/UniversalDependencies/UD_"
LARGE = (
    "https://isy.gitlab-pages.liu.se/icg/courses/TSBK08/large.zip",
    "https://www.data-compression.info/files/corpora/largecanterburycorpus.zip",
)


def sources():
    table = {
        name: (f"{BASE}{TREEBANKS[key]}/r2.15/{name}",)
        for key, (name, *_) in inputs.TREEBANKS.items()
    }
    table[inputs.LARGE[0]] = LARGE
    return table


def _download(urls, name, size, digest):
    """Bound every read. Check the original bytes before parsing or opening the ZIP."""
    for i in range(3):
        try:
            with urlopen(urls[i % len(urls)], timeout=90) as src:
                if not src.geturl().startswith("https://"):
                    raise ValueError("Expected an HTTPS download")
                return inputs._check(src.read(size + 1), name, size, digest)
        except OSError, HTTPException:
            if i == 2:
                raise
            time.sleep(1 << i)


def prepare(destination):
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    links = sources()

    def read(name, size, digest):
        print(f"Checking {name} ({size:,} bytes)", file=sys.stderr)
        return _download(links[name], name, size, digest)

    inputs.prepare_from(read, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="New directory for the ten texts")
    prepare(parser.parse_args().destination)


if __name__ == "__main__":
    main()
