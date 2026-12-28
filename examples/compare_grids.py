"""Compare decimal grids and exact backward row copies on sixteen public documents.

Use the pinned inputs in PUBLIC-0.20.md with an ACA 0.19.0 installation.
The nine earlier documents and the seven held-out sources are separate.
"""

from . import compare_indexes as base
from .compare_decimals import STUDY as prior

DEVELOPMENT = dict(prior.files)
HOLDOUT = {
    "counties": (
        "geojson-counties-fips.json",
        "e540149b7525e71ee6b6cab6dea2a95205f11e0c3e7374d27a7c9c47ea96e8c0",
    ),
    "amsterdam": (
        "amsterdam.geojson",
        "1a46521edb8c624661daf7b616cc6e992c63476c8394effa1424186105eeeb9f",
    ),
    "tour": (
        "tour_de_france_2023_mountain_stages.json",
        "b9290d14b4f83ee199e1c4371fe6e098846ee0e3fb8f0d65b181b773ad150be8",
    ),
    "tiles": ("tileset.json", "f8aa32d3181ea26d388805464fff05331071c42a14b5c039c0bfa47e5a4fea75"),
    "ribbon": (
        "3d-ribbon.json",
        "fd0aeda5c6c567d3149cf4e6fa1ea71a2cf10c884f55df45a1c269f00eb88cdd",
    ),
    "meteorites": (
        "meteorites.json",
        "ed83647c889ff9b985ab1dab806f6fd58cd41211ee6868574f095d1f686fb282",
    ),
    "budget": ("budget.json", "13eeecc0993fc767df37eac8e151522a5bdaee78adcd3e7e37fe10c9ca71ea96"),
}

PRIMARY = ("aca19", "aca20", "fast19", "fast20", "deep19", "deep20", "legacy20", *base.EXTERNAL)


def options(key):
    if key not in PRIMARY or key in base.EXTERNAL:
        raise ValueError("Expected an ACA method")
    opts = dict(by_extension=True, optimize=True, sample_mib=3)
    if key.startswith("deep"):
        opts.update(deep=True, goal="smallest")
    if key.startswith("fast"):
        opts["goal"] = "fast"
    if key == "legacy20":
        opts["features"] = [
            "records",
            "schema",
            "predict",
            "tables",
            "indexes",
            "integers",
            "values",
            "decimals",
        ]
    return opts


STUDY = base.Comparison(
    "0.20.0",
    "0.19.0",
    "aca20",
    "aca19",
    ("aca19", "fast19", "deep19"),
    PRIMARY,
    {**DEVELOPMENT, **HOLDOUT},
    tuple(HOLDOUT),
    (*HOLDOUT, *DEVELOPMENT),
    options,
    "ungrids",
    include_sqlite=False,
)


if __name__ == "__main__":
    base.run_suite(STUDY, __doc__)
