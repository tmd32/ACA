"""Run the ACA 0.18 JSON comparison with fully verified, pinned public inputs.

Prepare the six sources in PUBLIC-0.18.md and a trusted ACA 0.17.0 install.
Only expanded CLDR JSON files count toward the logical size of its input.
"""

from . import compare_indexes as base

HOLDOUT = {
    "airports": (
        "airports.json",
        "a7754cbe722ea21f0f9ab1ef07f4f07ee1e85b9cc99191ebde0b49fabb3c149a",
    ),
    "canada": ("canada.json", "f83b3b354030d5dd58740c68ac4fecef64cb730a0d12a90362a7f23077f50d78"),
    "catalog": (
        "citm_catalog.json",
        "a73e7a883f6ea8de113dff59702975e60119b4b58d451d518a929f31c92e2059",
    ),
    "movies": ("movies.json", "e63c499759e3b07b49563e036f55290f87feb56def8703ec049ca305ab1523d3"),
}

PRIMARY = ("aca17", "aca18", "fast17", "fast18", "deep17", "deep18", "legacy18", *base.EXTERNAL)


def options(key):
    if key not in PRIMARY or key in base.EXTERNAL:
        raise ValueError("Expected an ACA method")
    opts = dict(by_extension=True, optimize=True, sample_mib=3)
    if key.startswith("deep"):
        opts.update(deep=True, goal="smallest")
    if key.startswith("fast"):
        opts["goal"] = "fast"
    if key == "legacy18":
        opts["features"] = ["records", "schema", "predict", "tables", "indexes", "integers"]
    return opts


STUDY = base.Comparison(
    "0.18.0",
    "0.17.0",
    "aca18",
    "aca17",
    ("aca17", "fast17", "deep17"),
    PRIMARY,
    {
        "flights": base.tools.FILES["flights"],
        "cldr": ("cldr.tgz", base.tools.bench.SOURCES["cldr"]["cldr.tgz"]),
        **HOLDOUT,
    },
    tuple(HOLDOUT),
    (*HOLDOUT, "flights", "cldr"),
    options,
    "unvalues",
    include_sqlite=False,
)


if __name__ == "__main__":
    base.run_suite(STUDY, __doc__)
