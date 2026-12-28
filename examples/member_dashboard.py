"""Validate and summarize the repeated member extraction study.

Every number used by the explorer can be reconstructed offline from the
published observations with the Python standard library and this source tree.
"""

import csv
import hashlib
import io
import json
import re
import statistics
from pathlib import Path

from aca.core import parts, require

from . import member_study as study

FORMAT = "aca.member.v1"


def digest(value):
    require(type(value) is str and re.fullmatch("[a-f0-9]{64}", value), "Invalid study digest")
    return value


def summarize(doc):
    """Validate raw records and compute per-target medians and crossover."""
    f = doc["frozen"]
    require(
        doc["format"] == FORMAT
        and doc["version"] == f["version"] == "0.33.0"
        and doc["machine"]["reader_kernel_sha256"] == f["native"]
        and doc["machine"]["reference_kernel_sha256"] == f["previous"]
        and f["cases"] == study.CASES
        and f["profiles"] == list(study.PROFILES)
        and f["checks"] == list(study.CHECKS)
        and f["readers"] == list(study.READERS)
        and f["rounds"] == study.ROUNDS
        and f["options"] == study.OPTIONS,
        "Wrong study version or protocol",
    )
    for key in (
        "registration_sha256",
        "previous_registration",
        "writer_registration",
        "native",
        "previous",
        "reference",
    ):
        digest(f[key])
    digest(doc["freeze_sha256"])
    require(set(f["inventory"]) == set(doc["observations"]) == set(study.CASES), "Wrong case set")
    rows = []
    seen = set()
    for c in study.CASES:
        v = f["inventory"][c]
        digest(v["manifest_sha256"])
        require(
            set(v["archives"]) == set(doc["observations"][c]) == set(study.PROFILES),
            "Wrong profiles",
        )
        require(
            1 <= len(v["targets"]) <= 12 and type(v["files"]) is int and v["files"] >= 1,
            "Bad inventory",
        )
        for k in study.PROFILES:
            a = doc["observations"][c][k]
            h = v["archives"][k]
            require(
                a["case"] == c
                and a["profile"] == k
                and a["rounds"] == study.ROUNDS
                and a["freeze_sha256"] == doc["freeze_sha256"]
                and a["registration_sha256"] == f["registration_sha256"]
                and a["files"] == v["files"]
                and a["manifest_sha256"] == v["manifest_sha256"]
                and a["targets"] == v["targets"]
                and list(a["targets"]) == list(v["targets"])
                and a["groups"] == h["solid_groups"]
                and a["input_bytes"] == h["logical_bytes"]
                and a["archive_bytes"] == h["archive_bytes"]
                and digest(a["archive_sha256"]) == h["archive_sha256"],
                "Incorrect archive",
            )
            require(
                0 < a["payload"] < a["archive_bytes"]
                and 0 < a["unique_bytes"] <= a["input_bytes"]
                and a["groups"] >= 1,
                "Bad study counts",
            )
            s = study.summarize(a)
            require(s == a["summary"], "Wrong medians")
            q = s["verification_ns"]["verify33"]
            for p, t in v["targets"].items():
                parts(p)
                r = s["members"][p]
                require(
                    1 <= t["files"] <= a["files"] and 0 <= t["bytes"] <= a["input_bytes"],
                    "Wrong target size",
                )
                require(
                    (r["groups"] == a["groups"]) == (r["payload"] == a["payload"])
                    and (r["groups"] == a["groups"]) == (r["decoded"] == a["unique_bytes"]),
                    "Wrong payload",
                )
                saved = r["full33_ns"] - r["member33_ns"]
                rows.append(
                    dict(
                        case=c,
                        profile=k,
                        target=p,
                        files=t["files"],
                        bytes=t["bytes"],
                        manifest_sha256=digest(t["sha256"]),
                        archive_sha256=a["archive_sha256"],
                        archive_bytes=a["archive_bytes"],
                        input_bytes=a["input_bytes"],
                        total_groups=a["groups"],
                        total_decoded=a["unique_bytes"],
                        total_payload=a["payload"],
                        verify32_ns=s["verification_ns"]["verify32"],
                        verify33_ns=s["verification_ns"]["verify33"],
                        **r,
                        crossover=(q // saved + 1 if saved > 0 else None),
                    )
                )
                seen.add((c, k, p))
    require(len(seen) == len(rows), "Repeated target")
    return rows


def breakdown(rows):
    if not rows:
        return None
    skip = [r for r in rows if r["groups"] < r["total_groups"]]

    def median_speed(values):
        return (
            statistics.median(r["full33_ns"] / r["member33_ns"] for r in values) if values else None
        )

    def saving(r, count):
        return count * r["full33_ns"] > r["verify33_ns"] + count * r["member33_ns"]

    return dict(
        cases=len(rows),
        skipped=len(skip),
        faster=sum(r["full33_ns"] > r["member33_ns"] for r in rows),
        median=median_speed(rows),
        skip_median=median_speed(skip),
        all_median=median_speed([r for r in rows if r["groups"] == r["total_groups"]]),
        full_median=statistics.median(r["full32_ns"] / r["full33_ns"] for r in rows),
        amortized={str(n): sum(saving(r, n) for r in rows) for n in (1, 2, 5, 10, 50)},
    )


def csv_bytes(doc):
    rows = summarize(doc)
    buf = io.StringIO()
    out = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    return buf.getvalue().encode()


def render(doc):
    rows = summarize(doc)
    data = dict(
        records=rows,
        rounds=study.ROUNDS,
        registration=doc["frozen"]["registration_sha256"],
        release=doc["version"],
        trials=sum(len(d["rows"]) for g in doc["observations"].values() for d in g.values()),
    )
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    template = Path(__file__).with_name("dashboard33.html").read_text(encoding="utf8")
    require(template.count("__DATA__") == 1, "Wrong dashboard template")
    return template.replace(
        "__DATA__", raw.replace("<", "\\u003c").replace("&", "\\u0026")
    ).encode()


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    raw = args.study.read_bytes()
    html = render(json.loads(raw))
    with args.output.open("xb") as f:
        f.write(html)
    print("Study SHA-256", hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
