"""Compare two versions of ACA and three TAR baselines on seven pinned SQLite files.

No database connections or SQL execution. Download the inputs listed in
PUBLIC-0.17.md separately, then run this module with a trusted 0.16 install.
"""

from . import compare_indexes as base

HOLDOUT = {
    "sales": (
        "AdventureWorks-sqlite.db",
        "85fcfcf7fd8aca965b0bb02d3b33ced57152a612c77f391eb571d70361660a8c",
    ),
    "cities": (
        "worldcities.sqlite",
        "8eb73a7ff51eba47113210a2faef7c116e5f762c91745400ab99451596694c0c",
    ),
    "f1db": (
        "f1db.db",
        "09cd60bd6b70bd48fc265d21a1cfd4c7d527e0dded96b54a8c71106e39a1d8bd",
    ),
}

PRIMARY = ("aca16", "aca17", "fast16", "fast17", "deep16", "deep17", "legacy17", *base.EXTERNAL)


def options(key):
    if key not in PRIMARY or key in base.EXTERNAL:
        raise ValueError("Expected an ACA method")
    if key.startswith("deep"):
        return base.options("deep16")
    if key.startswith("fast"):
        return base.options("fast16")
    opts = base.options("aca16")
    if key == "legacy17":
        opts["features"] = ["records", "schema", "predict", "tables", "indexes"]
    return opts


STUDY = base.Comparison(
    "0.17.0",
    "0.16.0",
    "aca17",
    "aca16",
    ("aca16", "fast16", "deep16"),
    PRIMARY,
    {**base.FILES, **HOLDOUT},
    tuple(HOLDOUT),
    (*HOLDOUT, "lahman", "sqlite", "sakila"),
    options,
    "unintegers",
)


if __name__ == "__main__":
    base.run_suite(STUDY, __doc__)
