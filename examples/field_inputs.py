"""Fetch or validate complete SDRBench fields into a new directory.

The fixed input set is defined by the published manifests. No data is bundled.
See docs/PUBLIC-0.25.md for provenance, licensing links and the selection rule.
"""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from . import fetch_texts as online
from . import text_inputs as checks

SOURCES = {
    "fp32": (
        "cesm-atm",
        "461ce06b8ae6e00a3192b3c1d523d3e4c8668901",
        "6622f47089ff7f277143078c57a34fe83cb73c287b5582300c14ce7612af22d4",
    ),
    "fp64": (
        "xgc",
        "03a6aba01a93db8eab3fc2f41c9c17672b78f6d4",
        "abb4a02f3ded1ab0f6a5f20397a33d62b17a40b928157fb45a086fd7e0ba4db4",
    ),
}

# Take every sixteenth entry (starting at zero) among the two-dimensional
# CESM-ATM fields. Include all four XGC raw fields at the first step 08100.
FIELDS = {
    "fp32": {
        "aerodv": (
            "1800x3600/AEROD_v_1_1800_3600.f32",
            [1800, 3600],
            25920000,
            "472f169e668049fa46b69698d8a47ce7d74c557e830344fced47b55c0a3829a4",
        ),
        "fsds": (
            "1800x3600/FSDS_1_1800_3600.f32",
            [1800, 3600],
            25920000,
            "4b89af52db1a06f17de49275c4520374ad48385f5e95c7c1ad1060aed02b494d",
        ),
        "odvbcar1": (
            "1800x3600/ODV_bcar1_1_1800_3600.f32",
            [1800, 3600],
            25920000,
            "420159cb156ec12a287e97eb976aac2614f83e90ce379f5879c2b2a1b587aaee",
        ),
        "precsc": (
            "1800x3600/PRECSC_1_1800_3600.f32",
            [1800, 3600],
            25920000,
            "b119c24e214d39d1c26c0bc47c6a6cc7528066533bf991ea03a99e6ba1ec70b1",
        ),
        "swcf": (
            "1800x3600/SWCF_1_1800_3600.f32",
            [1800, 3600],
            25920000,
            "8b51dfa2e9ae91e45ddde1db646f366c3b64057c2ea606c77d103da18c5feff3",
        ),
    },
    "fp64": {
        "dpot": (
            "xgc/xgc.3d.08100.bp_dpot_20694x512_double",
            [20694, 512],
            84762624,
            "f79c98f380218737c94dfd1d435bf718920f5c1ed6c3c9e2ecef8b2c0662895f",
        ),
        "iden": (
            "xgc/xgc.3d.08100.bp_iden_20694x512_double",
            [20694, 512],
            84762624,
            "b194bfbc623981f43afc451fd6c38a705f14820bd93d1130b0e639c2caeec226",
        ),
        "pot0": (
            "xgc/xgc.3d.08100.bp_pot0_20694_double",
            [20694],
            165552,
            "180532c89b2c2a80b9b2f8a769d1e685860b0dc2c1688c05dab1face7afa7b80",
        ),
        "potm0": (
            "xgc/xgc.3d.08100.bp_potm0_20694_double",
            [20694],
            165552,
            "a2ead1e25a3a1ca2ec9ad4e7a33eeeb5f5150dba51f1d58c4ae4df45bdf711a3",
        ),
    },
}


def location(suite, key):
    if suite not in SOURCES or key not in FIELDS[suite]:
        raise ValueError("Unknown numeric field")
    project, revision, _ = SOURCES[suite]
    path = FIELDS[suite][key][0]
    root = f"https://huggingface.co/datasets/sdrbench/{project}/resolve/{revision}/"
    return root + path, root + path + "?download=true"


def files(suite):
    if suite not in FIELDS:
        raise ValueError("Unknown field collection")
    return {key: (Path(path).name, sha) for key, (path, _, _, sha) in FIELDS[suite].items()}


def prepare(destination, *, downloads=None, fetch=False, select="all"):
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    if (downloads is not None) == bool(fetch):
        raise ValueError("Choose offline inputs or an explicit download")
    if select != "all" and select not in FIELDS:
        raise ValueError("Unknown field selection")
    # Stage locally and publish only once all files pass the pinned size and hash.
    # Limit peak memory to one field at a time.
    with TemporaryDirectory(dir=destination.parent, prefix="aca-fields-") as stage:
        target = Path(stage) / "checked"
        target.mkdir()
        for suite in FIELDS if select == "all" else (select,):
            for key, (name, sha) in files(suite).items():
                size = FIELDS[suite][key][2]
                if fetch:
                    blob = online._download(location(suite, key), name, size, sha)
                else:
                    blob = checks._read(downloads, name, size, sha)
                with (target / name).open("xb") as stream:
                    stream.write(blob)
                del blob
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)
        target.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--downloads", type=Path, help="Directory containing the named raw fields")
    source.add_argument("--fetch", action="store_true", help="Download the selected public fields")
    parser.add_argument("--select", choices=("all", *FIELDS), default="all")
    args = parser.parse_args()
    prepare(args.destination, downloads=args.downloads, fetch=args.fetch, select=args.select)


if __name__ == "__main__":
    main()
