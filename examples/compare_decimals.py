"""Compare the exact decimal layouts using nine verified public documents.

Run with pinned downloads from PUBLIC-0.19.md and ACA 0.18.0 as reference.
The four development inputs form a separate subset from the five new sources.
"""

from . import compare_indexes as base
from .compare_values import STUDY as prior

DEVELOPMENT = {key: prior.files[key] for key in ("canada", "airports", "flights", "movies")}
HOLDOUT = {
    "countries": (
        "ne_50m_admin_0_countries.geojson",
        "3e458fc036ad0a66411f2c1e6cac49c5d7bfb81cb1123bc513b22511a2b7fdeb",
    ),
    "quakes": (
        "earthquakes.json",
        "a42702a83ffbae679f95d1fa53e2cae0bae13b21e599a68cdd50a44fc52129f7",
    ),
    "winds": ("winds.json", "4698360142cde148ecb14f4a4aacfc6f355301d49568c23824d551ee1567182c"),
    "market": (
        "stock-DJI.json",
        "04b669ab66e218641963078db8c70fc7496dddfff1dd2f7fbdd64fd1939c5f51",
    ),
    "football": (
        "football.json",
        "89db986ec1fe0c2ef88cc56f6c7bfb22a4928735c4d6fc0055fc2745af316f3a",
    ),
}

PRIMARY = ("aca18", "aca19", "fast18", "fast19", "deep18", "deep19", "legacy19", *base.EXTERNAL)


def options(key):
    if key not in PRIMARY or key in base.EXTERNAL:
        raise ValueError("Expected an ACA method")
    opts = dict(by_extension=True, optimize=True, sample_mib=3)
    if key.startswith("deep"):
        opts.update(deep=True, goal="smallest")
    if key.startswith("fast"):
        opts["goal"] = "fast"
    if key == "legacy19":
        opts["features"] = [
            "records",
            "schema",
            "predict",
            "tables",
            "indexes",
            "integers",
            "values",
        ]
    return opts


STUDY = base.Comparison(
    "0.19.0",
    "0.18.0",
    "aca19",
    "aca18",
    ("aca18", "fast18", "deep18"),
    PRIMARY,
    {**DEVELOPMENT, **HOLDOUT},
    tuple(HOLDOUT),
    (*HOLDOUT, *DEVELOPMENT),
    options,
    "undecimals",
    include_sqlite=False,
)


if __name__ == "__main__":
    base.run_suite(STUDY, __doc__)
