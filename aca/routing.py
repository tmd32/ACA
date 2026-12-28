"""Content-aware routing for ACA8 through AC26. Routes are encoder hints, never decoder programs."""

from __future__ import annotations

import hashlib
import lzma
import statistics
import time
from compression import zstd

from . import cost, lexicon, markup, notation, relational, signals, tabular, tagged, templates
from .core import BLOCK, GROUP_SIZES, require
from .structures import PAIR

KINDS = ("sqlite", "json", "text", "dense", "binary", "table")
CODECS = ("zstd-6", "zstd-19", "zstd-22", "lzma2", "lzma2-text", "lzma2-page", "lzma2-page64")
CAP = 384 * 1024


def _sample(blocks):
    # Use a bounded subset of the planner's bytes. Keep a leading block for magic detection.
    n = min(len(blocks), 8)
    return b"".join(blocks[i * (len(blocks) - 1) // max(n - 1, 1)][1][: CAP // n] for i in range(n))


def classify(data):
    sample = data[:65536]
    if sample.startswith(b"SQLite format 3\0"):
        return "sqlite"
    if sample.lstrip().startswith((b"{", b"[")) and PAIR.search(sample):
        return "json"
    if len(sample) >= 4096 and len(zstd.compress(sample, level=1)) > len(sample) * 0.985:
        return "dense"
    if sample and sum(32 <= x < 127 or x in (9, 10, 13) for x in sample) >= 0.9 * len(sample):
        return "text"
    return "binary"


def frame(data, codec):
    from .solid import GROUP, LONG_DICT, _long_frame

    if codec == "zstd-19" and len(data) > GROUP:
        return _long_frame(data)
    if codec.startswith("zstd-"):
        return zstd.compress(data, level=int(codec[5:]))
    opts = dict(
        id=lzma.FILTER_LZMA2,
        preset=9 | lzma.PRESET_EXTREME,
        dict_size=min(LONG_DICT, max(GROUP, len(data))),
    )
    if codec == "lzma2-text":
        opts.update(lc=4, pb=0)
    elif codec == "lzma2-page":
        opts.update(lc=4, pb=1)
    elif codec == "lzma2-page64":
        opts.update(lc=4, pb=1, nice_len=64)
    return lzma.compress(data, format=lzma.FORMAT_RAW, filters=[opts])


def codec_kind(codec, mapped):
    return 1 + int(codec.startswith("lzma2")) + 2 * int(mapped)


def _choose(rows, goal):
    smallest = min(r["bytes"] for r in rows)
    if goal == "smallest":
        return min(rows, key=lambda r: (r["bytes"], r["ns"]))
    if goal == "fast":
        return min(
            (r for r in rows if r["bytes"] <= smallest * 1.12), key=lambda r: (r["ns"], r["bytes"])
        )
    # Allow a 2x inverse time penalty only for a meaningful reduction in bytes.
    return min(rows, key=lambda r: (r["bytes"] * (r["ns"] ** 0.14), r["bytes"]))


def _table_probe(data):
    """Require a clear sample win before trading long text groups for 8 MiB columns."""
    from . import rules

    sample = data[: 192 * 1024]
    control = len(zstd.compress(sample, level=6))
    best = None
    for body, _ in tabular.propose(sample):
        size = len(zstd.compress(body, level=6))
        if best is None or size < best[0]:
            best = size, body
    if best is None:
        return None
    size, body = best
    require(tabular.inverse(body, len(sample), rules.kernels) == sample, "Invalid table probe")
    if body[0] == 0:
        # Repeated JSON keys are already strong controls for numeric objects.
        if schemas := templates.transform(sample, "json"):
            control = min(control, len(zstd.compress(schemas[0], level=6)))
        if keys := markup.transform(sample):
            for prefix, payload, _ in markup.alternatives(*keys):
                control = min(control, len(prefix) + len(zstd.compress(payload, level=6)))
    elif size * 10 <= 9 * control and (words := lexicon.transform(sample)):
        control = min(control, len(zstd.compress(words, level=6)))
        for _, _, head, content, _ in _text_layouts(sample):
            if tokens := lexicon.transform(content):
                control = min(control, len(head) + len(zstd.compress(tokens, level=6)))
    return dict(
        sample_bytes=len(sample),
        control_bytes=control,
        table_bytes=size,
        selected=size * 10 <= 9 * control,
    )


def select(
    blocks,
    program,
    goal,
    deep,
    limit,
    monitor,
    store=False,
    *,
    compact=False,
    features=(),
    optimize=False,
    total=None,
    files=0,
    reads=None,
    file_frames=False,
):
    from .solid import _map, expand

    data = _sample(blocks)
    kind = classify(data)
    numeric_probe = surface_probe = shift_probe = None
    table = None
    json_table = False
    if (
        optimize
        and not store
        and "tables" in features
        and kind in ("text", "binary", "json")
        and limit in (None, 8)
        and (layout := tabular.detect(data))
        and (kind != "json" or layout[0] == tabular.JOIN)
    ):
        table = _table_probe(data)
        if table and table["selected"]:
            kind = "table"
            json_table = layout[0] == tabular.JOIN
    token_probe = decimal_probe = grid_probe = None
    if (
        optimize
        and compact
        and not store
        and ("values" in features or "decimals" in features)
        and "schema" in features
        and (not limit or limit <= 64)
        and (
            json_table
            or (
                kind in ("json", "binary", "text")
                and data.removeprefix(b"\xef\xbb\xbf").lstrip().startswith((b"{", b"["))
            )
        )
    ):
        if "values" in features:
            from . import values

            token_probe = values.probe(data, table)
        if "decimals" in features:
            from . import decimals

            decimal_probe = decimals.probe(
                data, table, token_probe, dictionaries="values" in features
            )
        if "grids" in features:
            from . import grids

            grid_probe = grids.probe(
                data, table, token_probe, decimal_probe, dictionaries="values" in features
            )
        if not json_table and any(
            p and p["selected"] for p in (token_probe, decimal_probe, grid_probe)
        ):
            kind = "json"
    digest = hashlib.sha256(data).digest()
    layout = _map(data, program, wide=True)
    inputs = [(False, data)]
    if layout:
        inputs.append((True, layout[0]))
    options = ["zstd-6", "zstd-19", "zstd-22", "lzma2"]
    if kind in ("text", "json", "sqlite"):
        options.append("lzma2-text")
    adaptive = compact and total is not None and goal == "balanced" and not deep and not store
    setup = cost.setup_cost(total, files, reads or []) if adaptive else 0
    if adaptive and kind == "sqlite":
        options.extend(("lzma2-page", "lzma2-page64"))
    fast_codecs = None
    if optimize and goal == "fast" and not deep and not store:
        # Only probe codecs eligible for this route. In particular an
        # LZMA2 sample win cannot contribute to a fast AC11 group.
        fast_codecs = ["zstd-19", "zstd-22"] if kind == "binary" else ["zstd-22"]
        options = fast_codecs
    trials = []
    for mapped, body in inputs:
        for codec in [] if store else options:
            monitor.tick("route", trials=len(trials))
            packed = frame(body, codec)
            if len(packed) >= len(data):
                continue
            elapsed = []
            for _ in range(3):
                start = time.perf_counter_ns()
                plain = expand(codec_kind(codec, mapped), packed, len(data), digest, wide=True)
                elapsed.append(max(1, time.perf_counter_ns() - start))
                require(plain == data, "Route inverse failed")
            trials.append(
                dict(codec=codec, mapped=mapped, bytes=len(packed), ns=statistics.median(elapsed))
            )
    codecs = []
    if trials:
        if adaptive:
            cost.estimate(trials, len(data), total, setup)
            winner = cost.choose(trials, 0, sample=True)
        else:
            winner = _choose(trials, goal)
        codecs = [winner["codec"]]
        # Keep a strong Zstd path even when LZMA2 wins on the probe. Deep
        # plans also evaluate a strong LZMA2 path on the complete group.
        if goal != "fast" or deep:
            if "zstd-22" not in codecs and kind != "dense":
                codecs.append("zstd-22")
            if deep or goal == "smallest":
                codecs.append("lzma2")
                if kind in ("text", "json", "sqlite"):
                    codecs.append("lzma2-text")
        if goal == "balanced" and not deep and winner["codec"].startswith("zstd"):
            # The fast candidate on a small prefix may not see distant repeats.
            codecs.append("zstd-19")
    else:
        winner = None
        if not store:
            codecs = ["zstd-19"]
    # Binary, database and JSON groups keep more independent decode tasks.
    group = (
        limit
        or {"text": 128, "binary": 64, "sqlite": 32, "json": 32, "dense": 16, "table": 8}[kind]
    )
    if (
        compact
        and kind == "sqlite"
        and not store
        and (goal != "fast" or optimize and "records" in features)
    ):
        # AC11's row/index inverse is limited to 8 MiB. Keeping that
        # layout available also allows parallel decoding with the fast preset.
        # Keep matching boundaries for regular and Deep so the resulting files
        # remain compatible with fit. Never override an explicit group size.
        group = limit or 8
        if group == 8 and goal == "balanced" and not deep:
            codecs = ["zstd-22", "lzma2-page", "lzma2-text"]
        elif deep or goal == "smallest":
            codecs.append("lzma2-page")
    route = dict(kind=kind, group_mib=group, codecs=list(dict.fromkeys(codecs)), goal=goal)
    if adaptive:
        route["setup_ns_mib"] = setup
        if kind == "sqlite" and group == 8:
            route["codecs"].append("lzma2-page64")
        if kind == "json" and "zstd-22" in route["codecs"] and setup:
            # A slow transform can pay for itself when file creation dominates.
            route["codecs"] = list(dict.fromkeys([*route["codecs"], "lzma2-text"]))
    if (
        compact
        and kind == "sqlite"
        and not store
        and not limit
        and not file_frames
        and group == 8
        and total is not None
    ):
        split = cost.sqlite_split(total)
        if split:
            route["split_kib"] = split
    if compact and kind == "text" and not store and goal != "fast":
        # Short samples understate vocabulary reuse on a complete text group.
        # Keep a strong plain candidate as a fallback on every group.
        route["words"] = True
        route["codecs"] = ["zstd-22", "lzma2-text"] if deep or goal == "smallest" else ["zstd-22"]
    if compact and not store:
        if kind == "sqlite" and "records" in features:
            width = int.from_bytes(data[16:18], "big")
            width = 65536 if width == 1 else width
            if width in templates.PAGES:
                route.update(template="records", page_bytes=width)
                if optimize and "indexes" in features:
                    route["indexes"] = True
                if optimize and "integers" in features:
                    route["integers"] = True
        elif kind == "json" and "schema" in features:
            route["template"] = "schema"
    if grid_probe and grid_probe["selected"]:
        route["grids"] = True
    if route.get("grids") or (decimal_probe and decimal_probe["selected"]):
        route["decimals"] = True
    if "values" in features and (route.get("decimals") or token_probe and token_probe["selected"]):
        route["values"] = True
    if optimize:
        route["optimize"] = True
        if "edits" in features and files > 1 and not store:
            from . import rules

            if hasattr(rules.kernels, "edit_anchors"):
                route["edits"] = True
        rank_minimum = 8192 if "alphabets" in features else 65536
        if "utf8" in features and kind in ("text", "binary") and not store:
            from . import utf8

            if (total is None or total >= rank_minimum) and utf8.probe(data):
                route["utf8"] = True
        if (
            "units16" in features
            and not route.get("utf8")
            and kind in ("text", "binary")
            and not store
            and (total is None or total >= rank_minimum)
        ):
            from . import rules, units16

            if units16.probe(
                data, rules.kernels, text=kind == "text", allow_alphabets="alphabets" in features
            ):
                route["units16"] = True
        if "alphabets" in features and (route.get("utf8") or route.get("units16")):
            route["alphabets"] = True
        if (
            "phrases" in features
            and (total is None or total >= (96 << 10 if route.get("alphabets") else 256 << 10))
            and not store
            and goal != "fast"
            and (kind == "binary" or kind == "text" and route.get("words"))
        ):
            route["phrases"] = True
        if kind == "text" and not store and not limit:
            # Leave room for four independent word inverses in a 512 MiB reader.
            # Keep matching cuts for balanced and deep plans used by fit.
            route["group_mib"] = 80 if goal == "fast" and not deep else 96
        if kind == "table":
            route["codecs"] = (
                ["zstd-22", "lzma2-text"] if deep or goal == "smallest" else ["zstd-22"]
            )
        elif fast_codecs is not None:
            route["codecs"] = fast_codecs
            if kind == "text":
                route["words"] = True
            elif (
                kind == "binary"
                and not file_frames
                and not limit
                and files > 1
                and total is not None
                and total >= 128 * BLOCK
            ):
                # Keep several independent searches and inverses in flight on
                # heterogeneous trees. A stable surface can still request 8 MiB.
                route["group_mib"] = 24
        elif not store and kind == "binary" and not file_frames:
            # More independent groups limit the longest serial LZMA2 inverse.
            mixed = files > 1 and total is not None and total >= 128 * BLOCK
            route["group_mib"] = limit or (16 if mixed else 24)
            if route["group_mib"] <= 32:
                route["codecs"] = ["zstd-22", "lzma2"]
        if (route.get("utf8") or route.get("units16")) and not limit:
            # Both ranked layouts have the same 64 MiB group limit.
            from . import utf8

            route["group_mib"] = min(route["group_mib"], utf8.MAX_GROUP // BLOCK)
        if (
            "surfaces" in features
            and not store
            and kind in ("binary", "dense")
            and not route.get("utf8")
            and (total is None or total >= 65536)
        ):
            from . import rules, surfaces

            if hasattr(rules.kernels, "encode_surface"):
                surface_probe = surfaces.support(data, quick=True)
            if surface_probe:
                route["surfaces"] = True
                # One local match can justify testing the predictor. Keep longer
                # dictionary windows until independent samples agree on the layout.
                n = surface_probe["windows"]
                stable = surface_probe["agreeing"] * 3 >= 2 * n and (n > 1 or files <= 1)
                surface_probe["stable"] = stable
                if not limit and stable:
                    route["group_mib"] = 8
                    if not file_frames and total and 4 * BLOCK <= total < 32 * BLOCK:
                        lanes = cost.LANES
                        split = (total + lanes * 65536 - 1) // (lanes * 65536) * 64
                        if 1024 <= split < 8192:
                            route["split_kib"] = split
        if (
            "precision" in features
            and not store
            and kind in ("binary", "dense")
            and not route.get("utf8")
            and (limit is None or limit <= 64)
            and (total is None or total >= 16384)
        ):
            from . import precision, rules

            numeric_probe = precision.probe(data, rules.kernels)
            if numeric_probe:
                route["precision"] = True
                route["group_mib"] = min(route["group_mib"], precision.MAX_GROUP // BLOCK)
                if not limit and files == 1 and numeric_probe["stable"]:
                    route["group_mib"] = 8
                    if not file_frames and total and 4 * BLOCK <= total < 32 * BLOCK:
                        lanes = cost.LANES
                        split = (total + lanes * 65536 - 1) // (lanes * 65536) * 64
                        if 1024 <= split < 8192:
                            # Avoid cutting a dictionary-backed representation into
                            # pieces estimated to contain less than 512 KiB each.
                            # Plain rANS has no cross-record match window.
                            retain = (
                                numeric_probe["coding"] in ("heads", "zstd")
                                and numeric_probe["trial_bytes"] * split
                                < 512 * numeric_probe["sample_bytes"]
                            )
                            numeric_probe["retain_window"] = retain
                            if retain:
                                route.pop("split_kib", None)
                            else:
                                route["split_kib"] = split
        if (
            "deflate" in features
            and not store
            and kind in ("dense", "binary")
            and (limit is None or limit <= 64)
            and (total is None or total >= 1024)
        ):
            from . import deflate, rules

            if hasattr(rules.kernels, "deflate_tokens") and deflate.probe(data):
                route["deflate"] = True
                route["group_mib"] = min(route["group_mib"], deflate.MAX_GROUP // BLOCK)
        if (
            "shifts" in features
            and not store
            and goal != "fast"
            and kind in ("text", "binary", "dense")
        ):
            from . import rules, shifts

            if (total is None or total >= shifts.MIN_GROUP) and hasattr(
                rules.kernels, "shift_candidates"
            ):
                shift_probe = shifts.probe(data, windows=8, kernels=rules.kernels)
                if shift_probe:
                    route["shifts"] = True
                elif files > 1 and total and total >= shifts.SPLIT_MIN and total > len(data):
                    # The sampled blocks may have missed a large, different member.
                    # Examine windows in blocks already being read at pack time.
                    shift_probe = dict(deferred=True, sample_bytes=len(data))
                    route["shifts"] = True
        if (
            "mesh" in features
            and not store
            and kind in ("text", "binary", "dense")
            and (limit is None or limit <= 64)
        ):
            from . import geometry, rules

            if hasattr(rules.kernels, "mesh_filter") and geometry.probe(data):
                route["mesh"] = True
                route["group_mib"] = min(route["group_mib"], 64)
                # Keep a complete bounded scene available for topology hints.
                if not limit and total and route["group_mib"] * BLOCK < total <= 64 * BLOCK:
                    route.pop("split_kib", None)
                    route["group_mib"] = 64
        if (
            "midi" in features
            and not store
            and kind in ("text", "binary", "dense")
            and (limit is None or limit <= 64)
            and (total is None or total >= 1024)
        ):
            from . import midi, rules

            if hasattr(rules.kernels, "midi_split") and midi.probe(data):
                route["midi"] = True
                route["group_mib"] = min(route["group_mib"], midi.MAX_GROUP // BLOCK)
                if not limit and total and route["group_mib"] * BLOCK < total <= midi.MAX_GROUP:
                    route.pop("split_kib", None)
                    route["group_mib"] = 64
    probe = dict(probe_bytes=len(data), winner=winner, trials=trials, round_trip=True)
    if shift_probe:
        probe["shifts"] = shift_probe
    if route.get("midi"):
        probe["midi"] = dict(track_hint=True)
    if route.get("mesh"):
        probe["mesh"] = dict(glb_hint=True)
    if route.get("deflate"):
        probe["deflate"] = dict(wrapper_hint=True)
    if numeric_probe:
        probe["precision"] = numeric_probe
    if surface_probe:
        probe["surfaces"] = surface_probe
    if table:
        probe["table"] = table
    if token_probe:
        probe["values"] = token_probe
    if decimal_probe:
        probe["decimals"] = decimal_probe
    if grid_probe:
        probe["grids"] = grid_probe
    return route, probe


def validate(route, store, *, compact=False, features=(), optimize=False):
    fields = {"kind", "group_mib", "codecs", "goal"}
    require(type(route) is dict, "Invalid route")
    if optimize:
        require(
            route.get("optimize") is True and compact and features, "Unexpected optimized route"
        )
        fields.add("optimize")
    if "template" in route:
        name = route["template"]
        require(compact and not store and name in features, "Unexpected template")
        fields.add("template")
        if name == "records":
            fields.add("page_bytes")
            require(
                route.get("kind") == "sqlite"
                and type(route.get("page_bytes")) is int
                and route["page_bytes"] in templates.PAGES,
                "Invalid record route",
            )
        else:
            require(name == "schema" and route.get("kind") == "json", "Invalid schema route")
    if "indexes" in route:
        require(
            optimize
            and "indexes" in features
            and route["indexes"] is True
            and route.get("template") == "records",
            "Invalid index projection route",
        )
        fields.add("indexes")
    if "integers" in route:
        require(
            optimize
            and "integers" in features
            and route["integers"] is True
            and route.get("template") == "records",
            "Invalid integer column route",
        )
        fields.add("integers")
    if "utf8" in route:
        require(
            optimize
            and "utf8" in features
            and not store
            and route["utf8"] is True
            and route.get("kind") in ("binary", "text"),
            "Invalid UTF-8 route",
        )
        fields.add("utf8")
    if "units16" in route:
        require(
            optimize
            and "units16" in features
            and not store
            and "utf8" not in route
            and route["units16"] is True
            and route.get("kind") in ("binary", "text"),
            "Invalid 16-bit unit route",
        )
        fields.add("units16")
    if "edits" in route:
        require(
            optimize
            and "edits" in features
            and "predict" in features
            and not store
            and route["edits"] is True,
            "Invalid edit route",
        )
        fields.add("edits")
    if "alphabets" in route:
        require(
            "alphabets" in features
            and route["alphabets"] is True
            and (route.get("utf8") or route.get("units16")),
            "Invalid alphabet route",
        )
        fields.add("alphabets")
    if "shifts" in route:
        require(
            optimize
            and "shifts" in features
            and not store
            and route["shifts"] is True
            and route.get("kind") in ("text", "binary", "dense")
            and route.get("goal") in ("balanced", "smallest"),
            "Invalid shifted copy route",
        )
        fields.add("shifts")
    if "mesh" in route:
        require(
            optimize
            and "mesh" in features
            and not store
            and route["mesh"] is True
            and route.get("kind") in ("text", "binary", "dense")
            and type(route.get("group_mib")) is int
            and route["group_mib"] <= 64,
            "Invalid geometry route",
        )
        fields.add("mesh")
    if "midi" in route:
        require(
            optimize
            and "midi" in features
            and not store
            and route["midi"] is True
            and route.get("kind") in ("text", "binary", "dense")
            and type(route.get("group_mib")) is int
            and route["group_mib"] <= 64,
            "Invalid MIDI route",
        )
        fields.add("midi")
    if "deflate" in route:
        require(
            optimize
            and "deflate" in features
            and not store
            and route["deflate"] is True
            and route.get("kind") in ("binary", "dense")
            and type(route.get("group_mib")) is int
            and route["group_mib"] <= 64,
            "Invalid DEFLATE route",
        )
        fields.add("deflate")
    if "precision" in route:
        require(
            optimize
            and "precision" in features
            and not store
            and "utf8" not in route
            and route["precision"] is True
            and route.get("kind") in ("binary", "dense")
            and type(route.get("group_mib")) is int
            and route["group_mib"] <= 64,
            "Invalid numeric route",
        )
        fields.add("precision")
    if "surfaces" in route:
        require(
            optimize
            and "surfaces" in features
            and not store
            and "utf8" not in route
            and route["surfaces"] is True
            and route.get("kind") in ("binary", "dense"),
            "Invalid surface route",
        )
        fields.add("surfaces")
    if "phrases" in route:
        require(
            optimize
            and "phrases" in features
            and not store
            and route["phrases"] is True
            and route.get("goal") in ("balanced", "smallest")
            and (
                route.get("kind") == "binary"
                or route.get("kind") == "text"
                and route.get("words") is True
            ),
            "Invalid phrase route",
        )
        fields.add("phrases")
    if "grids" in route:
        require(route.get("decimals") is True, "Grids require a decimal route")
    for feature in ("values", "decimals", "grids"):
        if feature in route:
            require(
                optimize
                and feature in features
                and "schema" in features
                and route[feature] is True
                and (route.get("template") == "schema" or route.get("kind") == "table")
                and type(route.get("group_mib")) is int
                and route["group_mib"] <= 64,
                "Invalid JSON field route",
            )
            fields.add(feature)
    if "setup_ns_mib" in route:
        setup = route["setup_ns_mib"]
        require(
            compact
            and not store
            and route.get("goal") == "balanced"
            and type(setup) is int
            and 0 <= setup <= cost.MAX_SETUP,
            "Invalid setup cost",
        )
        fields.add("setup_ns_mib")
    if "split_kib" in route:
        split = route["split_kib"]
        require(
            compact
            and not store
            and route.get("group_mib") == 8
            and type(split) is int
            and split % 64 == 0
            and (
                route.get("kind") == "sqlite"
                and 3072 <= split <= 7168
                or (route.get("surfaces") or route.get("precision"))
                and 1024 <= split < 8192
            ),
            "Invalid group split",
        )
        fields.add("split_kib")
    if "words" in route:
        require(
            compact and route["words"] is True and route.get("kind") == "text" and not store,
            "Unexpected word filter",
        )
        fields.add("words")
    require(
        set(route) == fields,
        "Invalid route",
    )
    require(
        route["kind"] in KINDS and route["goal"] in ("fast", "balanced", "smallest"),
        "Unknown content route",
    )
    require(
        type(route["group_mib"]) is int and route["group_mib"] in GROUP_SIZES,
        "Bad route capacity",
    )
    if route["kind"] == "table":
        require(
            optimize and "tables" in features and not store and route["group_mib"] == 8,
            "Invalid table route",
        )
    choices = route["codecs"]
    require(
        type(choices) is list
        and len(choices) <= len(CODECS)
        and bool(choices) != store
        and all(type(c) is str and c in CODECS for c in choices)
        and len(set(choices)) == len(choices),
        "Invalid route codecs",
    )


def _word_probe(data):
    """Check three disjoint parts of a large group before skipping the expensive plain trial."""
    span = 1 << 20
    at = (len(data) - span) // 2
    sample = data[:span] + data[at : at + span] + data[-span:]
    coded = lexicon.transform(sample)
    if not coded:
        return False
    plain_bytes = len(zstd.compress(sample, level=6))
    return 100 * len(zstd.compress(coded, level=6)) <= 98 * plain_bytes


def _binary_balance(route):
    return (
        route.get("optimize")
        and route["kind"] == "binary"
        and route["group_mib"] <= 32
        and "setup_ns_mib" in route
    )


def _binary_choice(candidates):
    """Pay for a serial LZMA2 inverse only for at least 1/16 fewer complete bytes."""
    from .solid import MAPPED_XZ, SIGNAL_LZMA, XZ

    best = min(candidates, key=lambda c: len(c[1]))
    quick = min(
        (c for c in candidates if c[0] not in (XZ, MAPPED_XZ, SIGNAL_LZMA)),
        key=lambda c: len(c[1]),
        default=None,
    )
    if quick is not None and 16 * len(best[1]) > 15 * len(quick[1]):
        return quick
    return best


def _balanced(regular, data, route, decision, *, fields=False):
    """Compare complete verified inverses, reversing trial order between passes."""
    from .solid import expand

    if _binary_balance(route):
        return _binary_choice(regular)
    ranked = sorted(regular, key=lambda c: len(c[1]))
    baseline = ranked[0]
    # Keep only the shortest frame per inverse. A longer frame using the
    # same inverse rarely repays its size through small timing differences.
    band = 112 if route["kind"] in ("sqlite", "json", "table") else 102
    choices = {}
    for candidate in ranked:
        if 100 * len(candidate[1]) <= band * len(baseline[1]):
            choices.setdefault(candidate[0], candidate)
    if len(choices) == 1:
        return baseline
    digest = hashlib.sha256(data).digest()
    timings = {k: [] for k in choices}
    for turn in range(3):
        for kind in reversed(choices) if turn % 2 else choices:
            packed = choices[kind][1]
            start = time.perf_counter_ns()
            inverse = expand(kind, packed, len(data), digest, wide=True, sliced=True)
            timings[kind].append(max(1, time.perf_counter_ns() - start))
            del inverse
    costs = [
        dict(kind=k, bytes=len(frame), ns=statistics.median(timings[k]))
        for k, frame, _ in choices.values()
    ]
    overhead = route["setup_ns_mib"] * len(data) // BLOCK
    if fields and route["goal"] == "fast":
        best = _choose(costs, "fast")
    elif fields:
        # A token lookup, decimal formatting and ordinary Zstd have different
        # inverse costs. Prefer the quicker field representation on close sizes.
        best = cost.choose(costs, overhead, weight=0.20)
    else:
        best = cost.choose(costs, overhead)
    if decision is not None:
        if "_batch_key" in decision:
            from .solid import INDEX_ZSTD, INTEGER_ZSTD, ROWS_ZSTD

            for base in (ROWS_ZSTD, INDEX_ZSTD, INTEGER_ZSTD):
                pair = (base, base + 1)
                if best["kind"] in pair and all(k in choices for k in pair):
                    # Only interchange verified frames of the same row layout.
                    # The group's row descriptors and coverage stay the same.
                    decision["_options"] = [
                        dict(
                            choice=choices[r["kind"]],
                            bytes=r["bytes"],
                            ns=r["ns"] + overhead,
                            setup=overhead,
                            extra_bytes=r["bytes"] - len(baseline[1]),
                            inverse_saved_ns=costs[0]["ns"] - r["ns"],
                        )
                        for r in costs
                        if r["kind"] in pair
                    ]
        decision.update(
            timed=len(choices),
            extra_bytes=best["bytes"] - len(baseline[1]),
            inverse_saved_ns=costs[0]["ns"] - best["ns"],
        )
    return choices[best["kind"]]


def _template_trial(data, route, best, decision, names, layout=None, *, encoded=None):
    """Charge the entire template and all column lengths before considering a win."""
    from .solid import TEMPLATE_LZMA, TEMPLATE_ZSTD, expand

    trial = encoded or (
        templates.encode(layout)
        if layout
        else templates.transform(data, route["kind"], route.get("page_bytes", 4096))
    )
    if trial is None:
        return best
    transformed, stats = trial
    candidates = []
    for codec, kind in [("zstd-22", TEMPLATE_ZSTD), ("lzma2-text", TEMPLATE_LZMA)]:
        if kind == TEMPLATE_LZMA and route["goal"] == "fast":
            continue
        packed = frame(transformed, codec)
        if len(packed) < len(best[1]):
            candidates.append((kind, packed, 0))
            names[id(packed)] = route["template"] + "-" + codec
    stats.update(
        feature=route["template"], baseline_bytes=len(best[1]), transformed_bytes=len(transformed)
    )
    if decision is not None:
        decision["template_trial"] = stats
    if not candidates:
        return best
    chosen = min(candidates, key=lambda c: len(c[1]))
    if "setup_ns_mib" in route:
        chosen = _balanced([best, *candidates], data, route, decision)
    if chosen[0] in (TEMPLATE_ZSTD, TEMPLATE_LZMA):
        require(
            expand(chosen[0], chosen[1], len(data), hashlib.sha256(data).digest(), wide=True)
            == data,
            "Template trial mismatch",
        )
    return chosen


def _text_layouts(data):
    """Yield the header and the exact bytes which the word inverse must recreate."""
    from .solid import NOTATION_ZSTD, TAGGED_ZSTD

    result = tagged.transform(data)
    source, fields = result if result else (data, {})
    if result:
        yield TAGGED_ZSTD, "tagged", tagged.LENGTH.pack(len(source)), source, fields
    numeric = notation.transform(source, tagged_layout=bool(result))
    if numeric:
        body, column, mark, stats = numeric
        packed = frame(column, "zstd-22") if column else b""
        head = notation.prefix(len(body), len(source), stats["numbers"], mark, packed)
        yield NOTATION_ZSTD, "notation", head, body, {**fields, **stats}


def _verified_text(data, winner):
    from .solid import expand

    require(
        expand(winner[0], winner[1], len(data), hashlib.sha256(data).digest(), wide=True) == data,
        "Layout inverse mismatch",
    )
    return winner


def _screen_text(data, tokens, decision):
    """Rank complete word streams cheaply before one expensive level-22 search."""
    champion = None
    base = None
    for kind, label, head, body, metrics in _text_layouts(data):
        candidate = lexicon.transform(body)
        if not candidate:
            continue
        if base is None:
            base = len(frame(tokens, "zstd-6"))
        control = len(head) + len(frame(candidate, "zstd-6"))
        if 1000 * control > 995 * base:
            continue
        if champion is None or control < champion[0]:
            champion = control, kind, label, head, candidate, metrics
    if champion is None:
        return None
    control, kind, label, head, candidate, metrics = champion
    packed = head + frame(candidate, "zstd-22")
    if len(packed) >= len(data) or 100 * len(packed) > 90 * len(frame(data, "zstd-6")):
        return None
    if decision is not None:
        decision.update(
            skipped_plain=True,
            codec=label + "-zstd-22",
            refinement=dict(
                metrics,
                feature=label,
                transformed_bytes=len(head) + len(candidate),
                screened_groups=1,
                control_bytes=control,
                word_control_bytes=base,
            ),
        )
    return _verified_text(data, (kind, packed, 0))


def _text_trial(data, route, best, decision, names):
    """With small, dictionary, mixed or deep inputs compare strong full encodings."""
    winner = best
    report = None
    for first, label, head, body, stats in _text_layouts(data):
        tokens = lexicon.transform(body)
        if not tokens:
            continue
        for codec in ["zstd-22"] + (["lzma2-text"] if "lzma2-text" in route["codecs"] else []):
            packed = head + frame(tokens, codec)
            if len(packed) >= len(winner[1]):
                continue
            if "setup_ns_mib" in route and len(packed) * 400 > len(best[1]) * 399:
                continue
            winner = first + int(codec.startswith("lzma2")), packed, 0
            names[id(packed)] = label + "-" + codec
            report = dict(
                stats,
                feature=label,
                baseline_bytes=len(best[1]),
                transformed_bytes=len(tokens) + len(head),
            )
    if report is None:
        return best
    if decision is not None:
        decision["refinement"] = report
    return _verified_text(data, winner)


def _mixed_text(data, route, best, decision, names):
    """Recheck a text-dominated group in an otherwise binary family."""
    from .solid import WORD_ZSTD

    if (
        route["goal"] == "fast"
        or not 4 * BLOCK <= len(data) <= signals.MAX_GROUP
        or "zstd-22" not in route["codecs"]
        or len(data.translate(None, signals.PRINTABLE)) * 100 > len(data)
        or not _word_probe(data)
    ):
        return best
    tokens = lexicon.transform(data)
    if not tokens:
        return best
    base = len(frame(data, "zstd-6"))
    leader = (len(frame(tokens, "zstd-6")), WORD_ZSTD, "word", b"", tokens, {})
    del tokens
    for kind, label, head, body, metrics in _text_layouts(data):
        candidate = lexicon.transform(body)
        if candidate:
            control = len(head) + len(frame(candidate, "zstd-6"))
            if control < leader[0]:
                leader = (control, kind, label, head, candidate, metrics)
    score, kind, label, head, content, metrics = leader
    if 100 * score > 98 * base:
        return best
    packed = head + frame(content, "zstd-22")
    threshold = 97 if route["goal"] == "balanced" else 100
    if len(packed) >= len(best[1]) or 100 * len(packed) > threshold * len(best[1]):
        return best
    names[id(packed)] = label + "-zstd-22"
    if decision is not None:
        decision["refinement"] = dict(
            metrics,
            feature=label,
            mixed_groups=1,
            transformed_bytes=len(head) + len(content),
            baseline_bytes=len(best[1]),
        )
    return _verified_text(data, (kind, packed, 0))


def _table_trial(data, route, best, decision, names):
    """Charge the control stream, exceptional lines and column tables in every candidate."""
    from .solid import TABLE_ZSTD, expand

    candidates = []
    records = {}
    for body, stats in tabular.propose(data):
        for codec in route["codecs"]:
            packed = frame(body, codec)
            if len(packed) >= len(best[1]):
                continue
            candidates.append((TABLE_ZSTD + int(codec.startswith("lzma2")), packed, 0))
            names[id(packed)] = "table-" + codec
            records[id(packed)] = dict(
                stats, feature="table", baseline_bytes=len(best[1]), transformed_bytes=len(body)
            )
        if decision is not None:
            decision["refinement"] = dict(feature="table")
    if not candidates:
        return best
    if "setup_ns_mib" in route:
        winner = _balanced([best, *candidates], data, route, decision)
    else:
        winner = min(candidates, key=lambda c: len(c[1]))
    if winner is not best:
        if decision is not None:
            decision["refinement"] = records[id(winner[1])]
        require(
            expand(winner[0], winner[1], len(data), hashlib.sha256(data).digest(), wide=True)
            == data,
            "Table inverse mismatch",
        )
    return winner


def _value_trial(data, route, best, decision, names, trial, *, label="values"):
    """Measure a near-tie only when a full field representation reduces the size."""
    from .solid import DECIMAL_ZSTD, GRID_ZSTD, VALUE_ZSTD, expand

    first = {"values": VALUE_ZSTD, "decimals": DECIMAL_ZSTD, "grids": GRID_ZSTD}[label]

    body, stats = trial
    codecs = ("zstd-22",) if route["goal"] == "fast" else ("zstd-22", "lzma2-text")
    candidates = []
    for codec in codecs:
        packed = frame(body, codec)
        if len(packed) < len(best[1]) or (
            "setup_ns_mib" in route and 100 * len(packed) <= 112 * len(best[1])
        ):
            candidates.append((first + int(codec == "lzma2-text"), packed, 0))
            names[id(packed)] = label + "-" + codec
    if not any(len(c[1]) < len(best[1]) for c in candidates):
        return best
    if "setup_ns_mib" in route:
        winner = _balanced([best, *candidates], data, route, decision, fields=True)
    elif route["goal"] == "fast" and best[0]:
        # Preserve the quicker previous inverse on close Zstd alternatives.
        winner = _balanced(
            [best, *candidates], data, {**route, "setup_ns_mib": 0}, decision, fields=True
        )
    else:
        winner = min(candidates, key=lambda c: len(c[1]))
    if winner is not best:
        if decision is not None:
            decision["refinement"] = dict(stats, feature=label, transformed_bytes=len(body))
            if len(winner[1]) <= len(best[1]):
                decision["refinement"]["baseline_bytes"] = len(best[1])
            else:
                decision["refinement"]["extra_for_speed_bytes"] = len(winner[1]) - len(best[1])
        require(
            expand(winner[0], winner[1], len(data), hashlib.sha256(data).digest(), wide=True)
            == data,
            "JSON field inverse mismatch",
        )
    return winner


def _refine(data, route, best, decision, names):
    """Compare complete frames with the previous winning transform, including its overhead."""
    from .solid import INDEX_ZSTD, INTEGER_ZSTD, KEYS_ZSTD, ROWS_ZSTD, SIGNAL_ZSTD, expand

    kind = route["kind"]
    if kind == "table":
        return _table_trial(data, route, best, decision, names)
    choices = ["zstd-22"]
    if "template" in route:
        sql = route["template"] == "records"
        first, label = (ROWS_ZSTD, "rows") if sql else (KEYS_ZSTD, "keys")
        if sql:
            models = relational.variants(
                data,
                route["page_bytes"],
                ranked=route.get("indexes", False),
                integer_columns=route.get("integers", False),
            )
            result = next(models, None)
        else:
            result = markup.transform(data)
        if route["goal"] != "fast":
            choices.append("lzma2-text")
    elif kind == "text" and route.get("words"):
        return _text_trial(data, route, best, decision, names)
    elif kind in ("binary", "dense"):
        first, label = SIGNAL_ZSTD, "signal"
        result = signals.transform(data)
        choices = [c for c in route["codecs"] if c.startswith("zstd")] or choices
        if route["goal"] == "smallest" or (route["goal"] != "fast" and "lzma2" in route["codecs"]):
            choices.append("lzma2")
    else:
        return best
    if not result:
        return best
    body, stats = result
    del result
    if first == SIGNAL_ZSTD:
        variants = signals.alternatives(data, body, stats)
    elif first == KEYS_ZSTD:
        variants = markup.alternatives(body, stats)
    elif first == ROWS_ZSTD:
        variants = [(b"", body, stats)]
        variants.extend((b"", buf, meta) for buf, meta in models)
    else:
        variants = [(b"", body, stats)]
    if decision is not None:
        decision["refinement"] = dict(stats, feature=label)
    candidates = []
    records = {}
    for prefix, content, details in variants:
        if "integer_columns" in details:
            method, feature = INTEGER_ZSTD, "integers"
        elif "ranked_pages" in details:
            method, feature = INDEX_ZSTD, "indexes"
        else:
            method, feature = first, label
        for codec in choices:
            packed = prefix + frame(content, codec)
            if len(packed) < len(data) and (len(packed) < len(best[1]) or _binary_balance(route)):
                candidates.append((method + int(codec.startswith("lzma2")), packed, 0))
                names[id(packed)] = feature + "-" + codec
                records[id(packed)] = dict(
                    details,
                    feature=feature,
                    baseline_bytes=len(best[1]),
                    transformed_bytes=len(content) + len(prefix),
                )
    del body, content, variants
    if first == ROWS_ZSTD and route.get("integers"):
        # Require an actual size win over every earlier row layout using
        # the same codec. Fast and Deep also retain the original alternatives.
        ceilings = [len(best[1]), len(best[1])]
        for method, payload, _ in candidates:
            if method < INTEGER_ZSTD:
                slot = (method - ROWS_ZSTD) & 1
                ceilings[slot] = min(ceilings[slot], len(payload))
        candidates = [
            row
            for row in candidates
            if row[0] < INTEGER_ZSTD or len(row[1]) < ceilings[row[0] - INTEGER_ZSTD]
        ]
    if not candidates:
        return best
    if "setup_ns_mib" in route:
        chosen = _balanced([best, *candidates], data, route, decision)
    else:
        chosen = min(candidates, key=lambda c: len(c[1]))
    if chosen is not best:
        if decision is not None:
            decision["refinement"] = records[id(chosen[1])]
        require(
            expand(chosen[0], chosen[1], len(data), hashlib.sha256(data).digest(), wide=True)
            == data,
            "Optimized inverse mismatch",
        )
    return chosen


def _field_models(data, route):
    """Share the JSON scan and serialize AC10 before folding uniform gaps."""
    from . import decimals, grids, values

    layout = templates.collect(data, "json")
    plain = templates.encode(layout) if layout and "template" in route else None
    tokens = values.prepare(data, layout) if route.get("values") else None
    saved = decimals.EncodedColumns() if route.get("grids") else None
    numeric = (
        decimals.prepare(data, layout, bool(route.get("values")), saved=saved)
        if route.get("decimals")
        else None
    )
    grid = (
        grids.prepare(
            data,
            layout,
            bool(route.get("values")),
            numeric,
            saved=saved,
            thorough=route["goal"] == "smallest",
        )
        if saved is not None
        else None
    )
    return plain, tokens, numeric, grid


def _screen_fields(data, layouts, route, models, decision):
    """Screen complete groups at two levels. Never infer a win from a prefix alone."""
    plain, *proposals = models
    trials = [
        (label, result)
        for label, result in zip(("values", "decimals", "grids"), proposals, strict=False)
        if result
    ]
    if not trials:
        return None
    # An isolated field inside a large literal gap rarely represents the group.
    viable = [r for r in trials if r[1][1]["covered_bytes"] * 5 >= len(data) * 4]
    if not viable:
        return None
    controls = [b for b, count in layouts]
    if plain:
        controls.append(plain[0])
    keys = markup.transform(data)
    if keys:
        controls.extend(prefix + content for prefix, content, _ in markup.alternatives(*keys))
    # All field layouts compete at full strength. Only screen the more
    # expensive alternatives if they clearly trail a well-covered proposal
    # in two independent full-group trials.
    checks = {}
    for level in (6, 12):
        size = min(len(zstd.compress(result[0], level=level)) for _, result in viable)
        ceiling = min([len(data), *(len(zstd.compress(c, level=level)) for c in controls)])
        if size * 100 > ceiling * 90:
            return None
        checks[level] = ceiling
    local = {}
    names = {}
    choice = (0, data, 0)
    for label, trial in trials:
        choice = _value_trial(data, route, choice, local, names, trial, label=label)
    if not choice[0] or len(choice[1]) * 100 > checks[12] * 90:
        return None
    if decision is not None:
        # There was no exhaustive predecessor, so there is no measured saving
        # versus a previous full-strength winner.
        opt = local["refinement"]
        opt.pop("baseline_bytes", None)
        opt.update(
            screened_groups=1, control_zstd6_bytes=checks[6], control_zstd12_bytes=checks[12]
        )
        decision.update(local, codec=names[id(choice[1])])
    return choice


def _fast_utf8(data, first, second, *, ratio=1.04):
    """Compare three checked inverses in alternating order, including SHA-256."""
    from .solid import expand

    timings = [[], []]
    digest = hashlib.sha256(data).digest()
    for order in ((0, 1), (1, 0), (0, 1)):
        for i in order:
            kind, packed, _ = (first, second)[i]
            started = time.perf_counter_ns()
            output = expand(kind, packed, len(data), digest, wide=True)
            timings[i].append(time.perf_counter_ns() - started)
            require(output == data, "Frame trial mismatch")
            del output
    return statistics.median(timings[1]) <= ratio * statistics.median(timings[0])


def _screen_surface(data, route, surface, decision, program=None):
    """Screen a fitted plane against complete independent controls."""
    from . import alphabets, rules, units16
    from .solid import SURFACE_ANS, _map

    payload, details = surface
    if len(payload) * 2 >= len(data):
        return None
    transformed = signals.transform(data)
    if not transformed or not transformed[1].get("grid_tiles"):
        return None
    controls = [data, transformed[0]]
    if program and (mapped := _map(data, program, wide=True)):
        controls.append(mapped[0])
    rank = None
    if route.get("units16"):
        tokens = units16.transform(data, rules.kernels, allow_short=route.get("alphabets", False))
        if tokens:
            controls.append(tokens)
            if route.get("alphabets"):
                header, stream, _ = alphabets.project(tokens, "units16", len(data), rules.kernels)
                rank = len(header), stream
    ceiling = len(data)
    for level in (6, 12):
        ceiling = min(ceiling, *(len(zstd.compress(buf, level=level)) for buf in controls))
        if rank:
            ceiling = min(ceiling, rank[0] + len(zstd.compress(rank[1], level=level)))
        if 100 * len(payload) > 87 * ceiling:
            return None
    if decision is not None:
        decision.update(
            codec="surfaces-ans",
            surface_trial=dict(
                details,
                feature="surfaces",
                screened_groups=1,
                control_bytes=ceiling,
                saved_vs_control_bytes=ceiling - len(payload),
            ),
        )
    return _verified_text(data, (SURFACE_ANS, payload, 0))


def _wrapped(data, control, route, decision):
    """Try the entire reversible token layout against the ordinary winner."""
    from . import deflate, rules
    from .solid import DEFLATE_ZSTD, METHODS

    proposed = deflate.transform(data, rules.kernels)
    if not proposed:
        return control
    body, stats = proposed
    goal = route["goal"]
    previous = len(control[1])
    if decision is not None:
        decision["deflate_trial"] = dict(stats, baseline_bytes=previous)
    # Closed streams can already be near optimum. Use a fast full-size
    # control before investing in the expensive match finders.
    payload = frame(body, "zstd-6")
    if len(payload) * 100 > previous * (136 if goal == "smallest" else 119):
        return control
    kind = DEFLATE_ZSTD
    extra = ("zstd-19", "zstd-22", "lzma2", "lzma2-text") if goal == "smallest" else ("zstd-19",)
    for codec in extra:
        encoded = frame(body, codec)
        if len(encoded) < len(payload):
            payload = encoded
            kind = DEFLATE_ZSTD + int(codec.startswith("lzma2"))
        del encoded
    del proposed, body
    if len(payload) >= previous:
        return control
    trial = kind, payload, 0
    if goal == "smallest" or goal == "balanced" and 100 * len(payload) <= 93 * previous:
        _verified_text(data, trial)
    elif not _fast_utf8(data, control, trial, ratio=1.02 if goal == "fast" else 1.08):
        return control
    if decision is not None:
        decision.pop("_options", None)
        decision.pop("timed", None)
        decision["codec"] = METHODS[kind].replace("_", "-")
    return trial


def _geometry(data, control, route, decision):
    """Price the full frame. The most detailed estimate may miss a cheaper layout."""
    from . import geometry, mesh_wrap, rules
    from .solid import DEFLATE_LZMA, DEFLATE_ZSTD, MESH_WRAP_ZSTD, MESH_ZSTD, METHODS

    goal = route["goal"]
    deep = goal == "smallest"
    previous = len(control[1])
    candidates = ["zstd-6", "zstd-19", "zstd-22"]
    if deep:
        candidates.extend(("lzma2", "lzma2-text"))
    stages = ("all", "quick", "records", "indices") if deep else ("all", "records", "indices")
    seen = set()
    best = control
    selected = None
    wrap_trials = 0
    for stage in stages:
        proposed = geometry.transform(
            data,
            rules.kernels,
            quick=stage != "all" or goal == "fast",
            projection=route.get("_mesh_map"),
            strategy="all" if stage == "quick" else stage,
        )
        if not proposed:
            if stage == "all":
                break
            continue
        body, stats = proposed
        probe = hashlib.sha256(body).digest()
        if probe in seen:
            del proposed, body
            continue
        seen.add(probe)
        trial = dict(
            stats,
            feature="mesh",
            baseline_bytes=previous,
            index_only=int(stage == "indices"),
            records_only=int(stage == "records"),
            quick_only=int(stage == "quick"),
        )
        winner = best
        for codec in candidates:
            payload = frame(body, codec)
            if len(payload) < len(winner[1]):
                winner = MESH_ZSTD + int(codec.startswith("lzma2")), payload, 0
            del payload
        if (
            route.get("_mesh_deflate")
            and stage == "all"
            and (deep or control[0] in (DEFLATE_ZSTD, DEFLATE_LZMA))
        ):
            wrapped = mesh_wrap.transform(body, len(data), rules.kernels)
            if wrapped:
                raw, report = wrapped
                wrap_trials += 1
                for codec in candidates:
                    payload = frame(raw, codec)
                    if len(payload) < len(winner[1]):
                        winner = MESH_WRAP_ZSTD + int(codec.startswith("lzma2")), payload, 0
                    del payload
                if winner[0] in (MESH_WRAP_ZSTD, MESH_WRAP_ZSTD + 1):
                    trial.update(
                        wrapped_groups=1,
                        wrapped_blocks=report["blocks"],
                        wrapped_bytes=len(raw),
                        wrapped_joins=report["joins"],
                    )
                del wrapped, raw
        del proposed, body
        if winner is best:
            continue
        if not deep and not _fast_utf8(
            data, control, winner, ratio=1.02 if goal == "fast" else 1.08
        ):
            continue
        best, selected = winner, trial
        if not deep:
            break
    if decision is not None and seen:
        decision["mesh_trial"] = dict(
            selected or {"feature": "mesh"}, layouts=len(seen), wrap_trials=wrap_trials
        )
    if best is control:
        return control
    if deep:
        _verified_text(data, best)
    if decision is not None:
        decision.pop("_options", None)
        decision.pop("timed", None)
        decision["codec"] = METHODS[best[0]].replace("_", "-")
    return best


def _events(data, control, route, decision):
    """Price complete frames. Give the low-cost inverse its own speed trial."""
    from . import midi, rules
    from .solid import METHODS, MIDI_ZSTD

    goal = route["goal"]
    modes = (3, 0) if goal == "fast" else (3, 1, 7, 0)
    best = control
    seen = set()
    winner = None
    plain = None
    plain_stats = None
    for mode in modes:
        proposed = midi.transform(data, rules.kernels, mode)
        if not proposed:
            break
        body, stats = proposed
        identity = hashlib.sha256(memoryview(body)[1:]).digest()
        if identity in seen:
            del proposed, body
            continue
        seen.add(identity)
        codecs = ("zstd-6", "zstd-19", "zstd-22")
        if goal == "smallest":
            codecs += ("lzma2", "lzma2-text")
        for codec in codecs:
            packed = frame(body, codec)
            if len(packed) < len(control[1]):
                choice = MIDI_ZSTD + int(codec.startswith("lzma2")), packed, 0
                if len(packed) < len(best[1]):
                    best, winner = choice, stats
                if not mode and (plain is None or len(packed) < len(plain[1])):
                    plain, plain_stats = choice, stats
                del choice
            del packed
        del proposed, body
    if decision is not None and seen:
        decision["midi_trial"] = dict(
            winner or {"feature": "midi"}, layouts=len(seen), baseline_bytes=len(control[1])
        )
    if best is control:
        return control
    if goal == "smallest":
        _verified_text(data, best)
    else:
        ratio = 1.02 if goal == "fast" else 1.08
        if not _fast_utf8(data, control, best, ratio=ratio):
            # A plain split has no note queue or per-channel prediction.
            if plain is None or plain is best or not _fast_utf8(data, control, plain, ratio=ratio):
                return control
            best = plain
            if decision is not None:
                decision["midi_trial"] = dict(
                    plain_stats, layouts=len(seen), baseline_bytes=len(control[1]), simpler_groups=1
                )
    if decision is not None:
        decision.pop("_options", None)
        decision.pop("timed", None)
        decision["codec"] = METHODS[best[0]].replace("_", "-")
    return best


def _shifted(data, control, route, decision):
    """Include both probability tables and the entire rank order in the price."""
    from . import rules, shifts
    from .solid import METHODS, SHIFTS_ANS

    proposal = shifts.propose(data, rules.kernels)
    if not proposal:
        return control
    payload, metrics = proposal
    previous = len(control[1])
    if decision is not None:
        decision["shift_trial"] = dict(metrics, baseline_bytes=previous)
    if len(payload) >= previous:
        return control
    candidate = SHIFTS_ANS, payload, 0
    if route["goal"] == "smallest" or len(payload) * 100 <= 93 * previous:
        _verified_text(data, candidate)
    elif not _fast_utf8(data, control, candidate, ratio=1.08):
        return control
    if decision is not None:
        decision.pop("_options", None)
        decision.pop("timed", None)
        decision["codec"] = METHODS[SHIFTS_ANS].replace("_", "-")
    return candidate


def _word_order(data, control, route, decision):
    """Keep the complete original frame on ties or a failed speed check."""
    from . import phrases, rules, solid

    goal = route["goal"]
    proposal = phrases.reorder(control, len(data), goal, rules.kernels)
    if proposal is None:
        return control
    payload, count, details = proposal
    kind, previous, used = control
    trial = dict(kind=kind, baseline_bytes=len(previous), candidate_bytes=len(payload), words=count)
    if decision is not None:
        decision["order_trial"] = trial
    if len(payload) >= len(previous):
        return control
    winner = (kind, payload, used)
    if goal == "smallest":
        _verified_text(data, winner)
    elif not _fast_utf8(data, control, winner, ratio=1.05):
        trial["speed_rejected"] = 1
        return control
    if decision is not None:
        trial["selected"] = True
        if details is not None and (metrics := decision.get("phrase_trial")):
            metrics.update(details, candidate_bytes=len(payload))
        # The discarded frame's measurements cannot be replayed on the new one.
        decision.pop("_options", None)
        decision.pop("timed", None)
        decision["codec"] = solid.METHODS[kind].replace("_", "-") + "-reordered"
    return winner


def compress(data, program, store, dictionary, route, decision=None, hints=()):
    """Compare edit groups with the full ordinary winner, including its inverse."""
    result = _regular(data, program, store, dictionary, route, decision)
    for feature, transform in (
        ("deflate", _wrapped),
        ("shifts", _shifted),
        ("mesh", _geometry),
        ("midi", _events),
        ("optimize", _word_order),
    ):
        if store or not route.get(feature):
            continue
        current, alt = result if dictionary else (result, None)
        candidate = transform(data, current, route, decision)
        if candidate is not current:
            result = (
                (candidate, alt if alt and len(alt[1]) < len(candidate[1]) else None)
                if dictionary
                else candidate
            )
    if not hints or not route.get("edits") or store:
        return result
    from . import edit_search, rules
    from .solid import EDITS, METHODS

    best, alt = result if dictionary else (result, None)
    goal = route["goal"]
    proposal = edit_search.propose(
        data,
        hints,
        goal,
        len(best[1]),
        # AC21 literal streams retain the AC20 method ceiling in all later versions.
        lambda base: _regular(base, program, False, None, dict(route, precision=False)),
        rules.kernels,
    )
    if not proposal:
        return result
    payload, used, stats = proposal
    winner = (EDITS, payload, used)
    if decision is not None:
        decision["edit_trial"] = stats
    if goal == "smallest" or goal == "balanced" and len(payload) * 100 <= len(best[1]) * 97:
        _verified_text(data, winner)
    elif not _fast_utf8(data, best, winner, ratio=1.02 if goal == "fast" else 1.05):
        return result
    if decision is not None:
        decision["codec"] = METHODS[EDITS].replace("_", "-")
        # Pending regular alternatives belong to a different byte stream.
        decision.pop("_options", None)
        decision.pop("timed", None)
    if dictionary:
        return winner, alt if alt and len(alt[1]) < len(payload) else None
    return winner


def _numeric(data, control, goal, decision):
    """Challenge the current complete winner with reversible numeric layouts."""
    from . import precision, rules

    winner = control
    trial = None
    for kind, payload, metrics in precision.trials(data, goal, rules.kernels):
        candidate = (kind, payload, 0)
        if trial is None:
            trial = metrics
        if len(payload) >= len(winner[1]):
            continue
        if (
            goal == "smallest"
            or goal == "balanced"
            and len(payload) * 100 <= len(winner[1]) * 97
            or _fast_utf8(data, winner, candidate, ratio=1.02 if goal == "fast" else 1.08)
        ):
            winner = candidate
            trial = metrics
    if decision is not None and trial is not None:
        decision["precision_trial"] = dict(trial, baseline_bytes=len(control[1]))
        if winner is not control:
            decision.pop("_options", None)
            decision.pop("timed", None)
    return winner


def _regular(data, program, store, dictionary, route, decision=None):
    """Compare full alternative frames against the winning ordinary layout."""
    from . import phrases, ranked, rules, surfaces
    from .solid import METHODS, PHRASES, SURFACE_ANS

    if (
        not store
        and not dictionary
        and not program
        and route.get("optimize")
        and route.get("phrases")
    ):
        screened = phrases.screen(data, route, rules.kernels, decision)
        if screened:
            return screened

    surface = (
        surfaces.propose(data, route["goal"], rules.kernels)
        if not store and route.get("surfaces")
        else None
    )
    if (
        surface
        and not dictionary
        and not route.get("phrases")
        and route["goal"] == "balanced"
        and len(data) >= BLOCK
    ):
        screened = _screen_surface(data, route, surface, decision, program)
        if screened:
            if route.get("precision"):
                # A 16-bit surface can also be a strided stream of wider words.
                # Keep the cheap screen, then compare the complete numeric frame.
                candidate = _numeric(data, screened, route["goal"], decision)
                if candidate is not screened:
                    if decision is not None:
                        decision["codec"] = METHODS[candidate[0]].replace("_", "-")
                    return _verified_text(data, candidate)
            return screened
    result = _ordinary(data, program, store, dictionary, route, decision)
    if store or not any(
        route.get(key) for key in ("phrases", "utf8", "units16", "surfaces", "precision")
    ):
        return result
    best, alt = result if dictionary else (result, None)
    winner = best
    goal = route["goal"]
    if route.get("utf8") or route.get("units16"):
        feature = "utf8" if route.get("utf8") else "units16"
        trials = ranked.trials(
            data,
            feature,
            goal,
            rules.kernels,
            allow_phrases=route.get("phrases", False),
            allow_alphabets=route.get("alphabets", False),
        )
        metrics = None
        for retry, (kind, payload, metrics) in enumerate(trials):
            metrics.update(
                feature="alphabets" if metrics.get("alphabet_bytes") else feature,
                baseline_bytes=len(best[1]),
            )
            candidate = (kind, payload, 0)
            if len(payload) >= len(best[1]):
                if not retry:
                    break
                continue
            if (
                goal == "smallest"
                or goal == "balanced"
                and (
                    100 * len(payload) <= 98 * len(best[1])
                    or _fast_utf8(data, best, candidate, ratio=0.9)
                )
                or goal == "fast"
                and _fast_utf8(data, best, candidate)
            ):
                winner = candidate
                break
        trials.close()
        if decision is not None and metrics is not None:
            # A ranked frame can challenge an already refined ordinary stream.
            # Preserve both trials. Keep the winning refinement first.
            previous = decision.get("refinement")
            if previous is None:
                decision["refinement"] = metrics
            elif winner is best:
                decision["other_refinement"] = metrics
            else:
                decision["other_refinement"] = previous
                decision["refinement"] = metrics
    if route.get("phrases") and winner is best:
        trial = phrases.propose(best, len(data), goal, rules.kernels, data=data)
        if trial is not None:
            frame, stats = trial
            if decision is not None:
                decision["phrase_trial"] = stats
            if len(frame) < len(best[1]) and (
                goal == "smallest" or 100 * len(frame) <= 97 * len(best[1])
            ):
                winner = PHRASES, frame, 0
    if surface:
        frame, details = surface
        if decision is not None:
            decision["surface_trial"] = dict(
                details, feature="surfaces", baseline_bytes=len(winner[1])
            )
        if len(frame) < len(winner[1]):
            candidate = (SURFACE_ANS, frame, 0)
            if (
                goal == "smallest"
                or goal == "balanced"
                and len(frame) * 100 <= len(winner[1]) * 95
                or _fast_utf8(data, winner, candidate, ratio=1.02 if goal == "fast" else 1.1)
            ):
                winner = candidate
    if route.get("precision"):
        winner = _numeric(data, winner, goal, decision)
    if winner is best:
        return result
    _verified_text(data, winner)
    if decision is not None:
        decision["codec"] = METHODS[winner[0]].replace("_", "-")
    if dictionary:
        return winner, alt if alt and len(alt[1]) < len(winner[1]) else None
    return winner


def _ordinary(data, program, store, dictionary, route, decision=None):
    """Compete using complete frames and both reversible layouts. Include inverse costs in fast modes."""
    from .solid import DICT_MAPPED, DICT_ZSTD, LONG_GROUP, U32, _map, expand

    if store:
        return ((0, data, 0), None) if dictionary else (0, data, 0)
    if dictionary:
        bank = zstd.ZstdDict(dictionary[1])
    # Only balanced plain-vs-word Zstd can take the shortcut. A cheap
    # full-group control protects mixed data if the sample was misleading.
    measured = None
    if (
        route.get("words")
        and (route["goal"] == "balanced" or route.get("optimize") and route["goal"] == "fast")
        and route["codecs"] == ["zstd-22"]
        and not dictionary
        and not program
        and len(data) >= 16 << 20
        and _word_probe(data)
    ):
        from .solid import WORD_ZSTD

        tokens = lexicon.transform(data)
        if tokens:
            if route.get("optimize"):
                winner = _screen_text(data, tokens, decision)
                if winner:
                    return winner
            measured = frame(tokens, "zstd-22")
            del tokens
            if len(measured) < len(data) and len(measured) * 100 <= 90 * len(
                zstd.compress(data, level=6)
            ):
                if decision is not None:
                    decision.update(codec="word-zstd-22", skipped_plain=True)
                best = (WORD_ZSTD, measured, 0)
                if route.get("optimize"):
                    names = {id(measured): "word-zstd-22"}
                    best = _refine(data, route, best, decision, names)
                    if decision is not None:
                        decision["codec"] = names[id(best[1])]
                return best
    layouts = [(data, 0)]
    mapped = _map(data, program, wide=True)
    if mapped:
        layouts.append(mapped)
    models = None
    if (
        route.get("optimize")
        and route.get("template") == "schema"
        and (route.get("values") or route.get("decimals"))
        and not dictionary
        and len(data) >= BLOCK
        and (not program or len(program["ops"]) == 1 and program["ops"][0].get("op") == "json")
        and (route["goal"] == "fast" or "setup_ns_mib" in route)
    ):
        models = _field_models(data, route)
        screened = _screen_fields(data, layouts, route, models, decision)
        if screened:
            return screened
    candidates = []
    names = {}
    shortest = len(data)
    for body, count in layouts:
        original = not count
        for codec in route["codecs"]:
            packed = frame(body, codec)
            if len(packed) >= len(data):
                continue
            if len(packed) < shortest:
                shortest = len(packed)
            if len(packed) <= shortest * 1.12:
                candidates.append((codec_kind(codec, not original), packed, count))
                names[id(packed)] = codec
        if dictionary:
            # The dictionary alternative is accounted for independently by Selection.
            compressed = zstd.compress(body, level=19, zstd_dict=bank.as_undigested_dict)
            if len(compressed) + 4 < shortest:
                candidates.append(
                    (
                        DICT_ZSTD if original else DICT_MAPPED,
                        U32.pack(dictionary[0]) + compressed,
                        count,
                    )
                )
    if route.get("words"):
        from .solid import WORD_LZMA, WORD_ZSTD

        codec = "lzma2-text" if "lzma2-text" in route["codecs"] else "zstd-22"
        if measured is None:
            tokens = lexicon.transform(data)
            if tokens:
                measured = frame(tokens, codec)
        if measured is not None:
            packed = measured
            if len(packed) < shortest:
                kind = WORD_LZMA if codec == "lzma2-text" else WORD_ZSTD
                candidates.append((kind, packed, 0))
                names[id(packed)] = "word-" + codec
    regular = [c for c in candidates if c[0] not in (DICT_ZSTD, DICT_MAPPED)]
    best = min(regular, key=lambda c: len(c[1]), default=(0, data, 0))
    adaptive = "setup_ns_mib" in route
    if (
        not adaptive
        and route["kind"] == "sqlite"
        and route["goal"] == "balanced"
        and route["group_mib"] == 8
        and best[0] in (2, 4)
    ):
        # Pay for a slower inverse only if the complete group saves at least
        # 12% over the fastest codec family. Groups decode independently.
        quick = [row for row in regular if row[0] in (1, 3)]
        if quick and len(best[1]) * 100 > 88 * min(len(row[1]) for row in quick):
            regular = quick
            best = min(regular, key=lambda c: len(c[1]))
    if adaptive and len(regular) > 1:
        best = _balanced(regular, data, route, decision)
    elif route["goal"] != "smallest" and len(regular) > 1:
        # Compare the actual inverse on near ties. Bound the extra encode-time work.
        close = [
            c
            for c in regular
            if len(c[1]) <= len(best[1]) * (1.12 if route["goal"] == "fast" else 1.01)
        ]
        if len(close) > 1 and len(data) <= LONG_GROUP:
            digest = hashlib.sha256(data).digest()
            tests = []
            for c in close:
                start = time.perf_counter_ns()
                expand(c[0], c[1], len(data), digest, wide=True, sliced=True)
                tests.append(
                    dict(bytes=len(c[1]), ns=max(1, time.perf_counter_ns() - start), choice=c)
                )
            best = _choose(tests, route["goal"])["choice"]
    proposal = numeric = grid = None
    if route.get("values") or route.get("decimals"):
        plain, proposal, numeric, grid = models or _field_models(data, route)
        if plain:
            best = _template_trial(data, route, best, decision, names, encoded=plain)
        del models, plain
    elif "template" in route:
        best = _template_trial(data, route, best, decision, names)
    if route.get("optimize"):
        best = _refine(data, route, best, decision, names)
        if proposal:
            best = _value_trial(data, route, best, decision, names, proposal)
        if numeric:
            best = _value_trial(data, route, best, decision, names, numeric, label="decimals")
        if grid:
            best = _value_trial(data, route, best, decision, names, grid, label="grids")
        if route["kind"] == "binary":
            best = _mixed_text(data, route, best, decision, names)
    if decision is not None:
        decision["codec"] = names.get(id(best[1]), "store")
        for option in decision.get("_options", ()):
            option["codec"] = names[id(option["choice"][1])]
    if not dictionary:
        return best
    alt = min(
        (c for c in candidates if c[0] in (DICT_ZSTD, DICT_MAPPED) and len(c[1]) < len(best[1])),
        key=lambda c: len(c[1]),
        default=None,
    )
    return best, alt
