"""Read-only sampling, reversible trials and policy selection."""

from __future__ import annotations

import hashlib
import heapq
import math
import random
import time
from collections import Counter

from . import distant, routing
from . import solid as solid_codec
from .codecs import (
    ALL_RECIPES,
    ANCHORED,
    PROGRAM_CODECS,
    RECIPES,
    STRUCTURE_RULE,
    decode,
    encode_block,
    make_parent,
)
from .core import (
    BLOCK,
    EXTENSION_GROUPS,
    FAMILIES,
    GROUP_SIZES,
    MIB,
    Inventory,
    Monitor,
    require,
    source_roots,
    walk,
)
from .evolution import MAX_ROUNDS, search
from .inference import infer_layout
from .rules import signals, uses_base, validate_program, validate_rules
from .sharing import CROSS_CODECS, MIN_BYTES, SHARED, Index, signature
from .structures import inspect_structure, structure_name

GOALS = ("balanced", "smallest", "fast")
PLAN_FORMAT = "aca-plan-1"
STRUCTURE_NAMES = ("auto-json", "auto-sqlite", "auto-regions")
INFERRED = {"auto-fields": "candidate", "auto-lag": "lag_candidate"}


def inventory(roots, skip_links, monitor, by_extension=False):
    inv = Inventory()
    sizes, counts = Counter(), Counter()
    pools = {g: [] for g in (EXTENSION_GROUPS if by_extension else FAMILIES)}
    rng = random.Random(2027)
    for e in walk(roots, skip_links):
        monitor.tick("inventory", files=inv.files, bytes=inv.logical_bytes)
        inv.add(e)
        if e.kind != "F":
            continue
        group = e.plan_group(by_extension)
        sizes[group] += e.size
        counts[group] += 1
        if e.size:
            # Weighted priority reservoir, bounded independently of the tree size.
            key = -rng.expovariate(1) / e.size
            pool = pools[group]
            record = key, inv.files, e
            if len(pool) < 512:
                heapq.heappush(pool, record)
            else:
                heapq.heappushpop(pool, record)
    return inv, sizes, counts, pools


def samples(pool, budget, monitor, origins=None, reads=None):
    files = [e for _, _, e in sorted(pool, reverse=True)]
    if not files:
        return [], 0, 0
    # When several roots have related snapshots, consider a file from
    # each represented root before returning to the largest family member.
    heads, tail = {}, []
    for e in files:
        root = e.name.partition("/")[0]
        if root in heads:
            tail.append(e)
        else:
            heads[root] = e
    files = [*heads.values(), *tail]
    spread = min(len(files), max(2, len(heads)))
    split = budget < spread * BLOCK
    # Choose common offsets across snapshots and rotate beyond file headers.
    rng = random.Random(41)
    blocks = []
    picked = set()
    remaining = budget
    for turn in range(128):
        progress = False
        for idx, e in enumerate(files):
            monitor.tick("sample", bytes=budget - remaining)
            chunks = (e.size + BLOCK - 1) // BLOCK
            if turn >= chunks:
                continue
            first = rng.randrange(chunks) if turn == 0 and idx >= spread and idx % 2 else 0
            ordinal = (turn + first) % chunks
            if (idx, ordinal) in picked:
                ordinal = 0
            if (idx, ordinal) in picked:
                continue
            cap = remaining
            if split and turn == 0 and idx < spread:
                cap = max(1, remaining // (spread - idx))
            n = min(BLOCK, cap, e.size - ordinal * BLOCK)
            if not n:
                break
            if reads is not None and ordinal == 0 and e.size <= BLOCK // 8:
                start = time.perf_counter_ns()
                data = e.read(0, n)
                reads.append(max(1, time.perf_counter_ns() - start))
            else:
                data = e.read(ordinal * BLOCK, n)
            blocks.append((ordinal, data))
            if origins is not None:
                origins.append((idx, e.name.rpartition("/")[0]))
            picked.add((idx, ordinal))
            remaining -= len(data)
            progress = True
            if not remaining or len(blocks) >= 1024:
                break
        if not remaining or not progress or len(blocks) >= 1024:
            break
    picked_files = {k for k, _ in picked}
    picked_roots = {files[i].name.partition("/")[0] for i in picked_files}
    return blocks, len(picked_files), len(picked_roots)


def summarize(blocks):
    total = sum(len(b) for _, b in blocks)
    seen, symbols = set(), Counter()
    repeats = 0
    for _, data in blocks:
        digest = hashlib.sha256(data).digest()
        if digest in seen:
            repeats += len(data)
        seen.add(digest)
        symbols.update(data)
    entropy = -sum((n / total) * math.log2(n / total) for n in symbols.values())
    return dict(
        sample_bytes=total,
        sample_blocks=len(blocks),
        repeated_sample_bytes=repeats,
        entropy_bits_per_byte=round(entropy, 3),
    )


def trial(blocks, recipe, monitor, program=None, origins=None):
    """Every timed candidate must first round-trip all its bytes."""
    encoded = decoded = stored = total = delta_blocks = pairs = 0
    anchors = {}
    cross = recipe == "snapshot" or (program is not None and uses_base(program))
    program_blocks = 0
    structures = Counter()
    sharing = origins is not None and recipe != "store"
    index = Index()
    independent = {}
    seen = set()
    tried = shared = saved = streams = stream_bytes = structured = 0
    for i, (ordinal, data) in enumerate(blocks):
        monitor.tick("benchmark", recipe=recipe, bytes=total)
        key = (ordinal, len(data))
        anchor = anchors.get(key) if cross and len(data) == BLOCK else None
        pairs += anchor is not None
        t = time.perf_counter_ns()
        sketch = parent = None
        if sharing and len(data) >= MIN_BYTES:
            digest = hashlib.sha256(data).digest()
            if digest not in seen:
                seen.add(digest)
                sketch = signature(data)
                prior = index.find(None, origins[i], sketch)
                if prior is not None:
                    parent = make_parent(*independent[prior])
                    tried += 1
        seed = sharing and not index.local(None, origins[i])
        codec, payload, gain, omitted = encode_block(data, recipe, anchor, program, parent, seed)
        if sketch is not None and codec not in ANCHORED:
            index.add(i, None, origins[i], sketch)
            independent[i] = (data, codec, payload)
        encoded += time.perf_counter_ns() - t
        base = anchor if codec in ANCHORED else None
        if gain:
            shared += 1
            saved += gain
            base = parent.structure if codec == SHARED else parent.data
            if codec == SHARED:
                structured += 1
                streams += payload[1 + payload[0]]
                stream_bytes += omitted
        t = time.perf_counter_ns()
        restored = decode(codec, payload, len(data), base)
        decoded += time.perf_counter_ns() - t
        require(restored == data, "Codec round trip failed")
        if cross and len(data) == BLOCK and codec not in ANCHORED:
            anchors.setdefault(key, data)
        total += len(data)
        stored += len(payload)
        # Exact copies are already shared under every recipe. Do not select
        # snapshot mode solely on the strength of zero-valued XOR residuals.
        delta_blocks += codec in ANCHORED and codec not in CROSS_CODECS and anchor != data
        program_blocks += codec in PROGRAM_CODECS
        if codec in (STRUCTURE_RULE, SHARED):
            structures[structure_name(payload)] += 1
    report = dict(
        recipe=recipe,
        payload_bytes=stored,
        ratio=round(stored / total, 6),
        encode_mib_s=round(total * 1e9 / MIB / max(1, encoded), 3),
        decode_mib_s=round(total * 1e9 / MIB / max(1, decoded), 3),
        delta_blocks=delta_blocks,
        snapshot_pairs=pairs,
        program_blocks=program_blocks,
        structure_blocks=dict(structures),
        anchor_candidate=cross,
        round_trip=True,
    )
    if origins is not None:
        report.update(
            cross_trials=tried,
            cross_blocks=shared,
            cross_saved_bytes=saved,
            cross_structures=structured,
            cross_streams=streams,
            cross_stream_bytes=stream_bytes,
        )
    return report


def choose(trials, goal, min_decode, min_encode, override=None):
    def passes(t):
        return t["decode_mib_s"] >= min_decode and t["encode_mib_s"] >= min_encode

    candidates = [
        t
        for t in trials
        if (not t["anchor_candidate"] or t["delta_blocks"])
        and (t["recipe"] in ALL_RECIPES or t["program_blocks"])
    ]
    feasible = [t for t in candidates if passes(t)]
    options = feasible or candidates
    if override:
        selected = next(t for t in trials if t["recipe"] == override)
    elif goal == "smallest":
        selected = min(options, key=lambda t: (t["payload_bytes"], -t["encode_mib_s"]))
    elif goal == "fast":
        # Prefer faster encoders within 10 percentage points of the best ratio.
        floor = min(t["ratio"] for t in options)
        selected = max(
            (t for t in options if t["ratio"] <= floor + 0.10), key=lambda t: t["encode_mib_s"]
        )
    else:
        # A modest latency penalty breaks marginal size wins by slow transforms.
        selected = min(
            options,
            key=lambda t: (
                t["ratio"] + 2 / max(t["encode_mib_s"], 0.001) + 8 / max(t["decode_mib_s"], 0.001)
            ),
        )
    return selected, passes(selected)


def plan(
    sources,
    *,
    mode="plan",
    sample_mib=16,
    goal="balanced",
    min_decode_mib_s=0,
    max_encode_seconds=0,
    overrides=None,
    rules=None,
    infer_fields=False,
    infer_structures=False,
    cross_file=False,
    solid=False,
    long_range=False,
    shared_dict=False,
    auto=False,
    compact=False,
    structural=False,
    optimize=False,
    features=None,
    file_frames=False,
    group_mib=None,
    evolve=0,
    propose=None,
    cdc=True,
    deep=False,
    by_extension=False,
    skip_links=False,
    monitor=None,
):
    require(mode in ("analyze", "benchmark", "plan"), "Invalid mode")
    require(isinstance(sample_mib, int) and 1 <= sample_mib <= 128, "Sample must be 1 to 128 MiB")
    require(goal in GOALS, "Unknown objective")
    require(
        all(math.isfinite(x) and x >= 0 for x in [min_decode_mib_s, max_encode_seconds]),
        "Targets must be non-negative finite numbers",
    )
    rules = {} if rules is None else rules
    require(type(deep) is bool, "Expected a boolean for deep")
    require(type(solid) is bool and type(cdc) is bool, "Expected boolean solid and cdc options")
    require(type(long_range) is bool, "Expected a boolean for long_range")
    require(type(evolve) is int and 0 <= evolve <= MAX_ROUNDS, "Choose 0 to 6 search rounds")
    require(propose is None or (evolve and callable(propose)), "Proposer needs search rounds")
    require(type(shared_dict) is bool and type(file_frames) is bool, "Invalid dictionary options")
    require(
        group_mib is None or type(group_mib) is int and group_mib in GROUP_SIZES,
        "Invalid group size",
    )
    require(type(auto) is bool, "Expected boolean auto")
    require(type(compact) is bool, "Expected boolean compact")
    require(type(structural) is bool, "Expected boolean structural")
    require(type(optimize) is bool, "Expected boolean optimize")
    if features is None:
        features = (
            list(distant.ALL_FEATURES if goal == "smallest" else distant.FEATURES)
            if optimize
            else list(distant.STRUCTURAL)
            if structural
            else []
        )
    distant.validate(features)
    if "edits" in features and "predict" not in features:
        features = ["predict", *features]
    if "alphabets" in features and not ("utf8" in features or "units16" in features):
        features = ["utf8", "units16", *features]
    if ("indexes" in features or "integers" in features) and "records" not in features:
        features = ["records", *features]
    if "grids" in features and "decimals" not in features:
        features = ["decimals", *features]
    if ("values" in features or "decimals" in features) and "schema" not in features:
        features = ["schema", *features]
    optimize = optimize or any(
        name in features
        for name in (
            "tables",
            "indexes",
            "integers",
            "values",
            "decimals",
            "grids",
            "phrases",
            "shifts",
            "utf8",
            "units16",
            "surfaces",
            "alphabets",
            "edits",
            "precision",
            "deflate",
            "mesh",
            "midi",
        )
    )
    require(not (structural or optimize) or features, "Choose one or more structure features")
    compact = compact or bool(features)
    auto = auto or compact
    require(not auto or mode != "analyze", "Use plan or benchmark to choose routes")
    group_limit = group_mib
    if auto:
        shared_dict = True
        if not evolve:
            infer_structures = True
            infer_fields = True
    long_range = bool(long_range or shared_dict or file_frames or group_mib is not None or evolve)
    solid = solid or long_range
    group_mib = group_mib or (64 if shared_dict else 128 if long_range else 8)
    require(type(cross_file) is bool, "Expected a boolean for cross_file")
    require(type(infer_structures) is bool, "Expected a boolean for infer_structures")
    require(type(infer_fields) is bool, "Expected a boolean for infer_fields")
    require(type(by_extension) is bool, "Expected a boolean for by_extension")
    groups = EXTENSION_GROUPS if by_extension else FAMILIES
    validate_rules(rules, by_extension)
    require(not rules or mode != "analyze", "Use benchmark or plan for candidate programs")
    menu = {g: {f"rule-{i}": p for i, p in enumerate(options, 1)} for g, options in rules.items()}
    overrides = overrides or {}
    require(
        isinstance(overrides, dict)
        and all(
            g in groups
            and isinstance(r, str)
            and (
                r in RECIPES
                or (r == "zstd-19" and deep)
                or r in menu.get(g, {})
                or (infer_fields and r in INFERRED)
                or (infer_structures and r in STRUCTURE_NAMES)
            )
            for g, r in overrides.items()
        ),
        "Invalid recipe override",
    )
    monitor = monitor or Monitor()
    roots = source_roots(sources)
    inv, sizes, counts, pools = inventory(roots, skip_links, monitor, by_extension)
    require(all(sizes[g] for g in overrides), "Override targets an absent or empty family")
    require(all(sizes[g] for g in rules), "Rule targets an absent or empty family")
    targets = dict(
        goal=goal, min_decode_mib_s=min_decode_mib_s, max_encode_seconds=max_encode_seconds
    )
    result = dict(
        mode=mode,
        inventory=inv.report(),
        sample_limit_bytes=sample_mib * MIB,
        sample_bytes=0,
        groups={},
        cross_file=cross_file,
        solid=solid,
        long_range=long_range,
        shared_dict=shared_dict,
        auto=auto,
        compact=compact,
        features=list(features),
        optimize=optimize,
        routes={},
        file_frames=file_frames,
        group_mib=group_mib,
        evolve=evolve,
        cdc=cdc,
        deep=deep,
        by_extension=by_extension,
        skip_links=skip_links,
        warnings=[],
    )
    warnings = result["warnings"]
    if solid and cross_file:
        warnings.append("Solid groups replace the ACA5 parent policy during packing.")
    if shared_dict:
        warnings.append(
            "Estimates exclude dictionary training and savings. Full packing measures both."
        )
    if evolve:
        warnings.append(
            "Rule search uses Zstd 6 and a disjoint validation sample. Search cost is excluded from codec speed."
        )
    if inv.skipped_links:
        warnings.append("Links excluded. Their targets and relationships are not in the archive.")
    nonempty = [g for g in sizes if sizes[g]]
    # Guarantee minority families a share before distributing by size.
    budget = sample_mib * MIB
    selected, projected, seconds, slowest = {}, 0, 0, []
    min_encode = inv.logical_bytes / MIB / max_encode_seconds if max_encode_seconds else 0
    for group in sorted(counts):
        n = sizes[group]
        stats = dict(logical_bytes=n, files=counts[group])
        result["groups"][group] = stats
        if not n:
            continue
        quota = int(budget * (0.4 / len(nonempty) + 0.6 * n / inv.logical_bytes))
        origins = [] if cross_file or evolve or file_frames else None
        reads = [] if compact else None
        blocks, picked, roots_picked = samples(pools[group], quota, monitor, origins, reads)
        stats.update(summarize(blocks), sampled_files=picked, sampled_roots=roots_picked)
        result["sample_bytes"] += stats["sample_bytes"]
        if stats["sample_bytes"] < n / 100:
            warnings.append(f"{group}: less than 1% byte coverage")
        if mode == "analyze" or infer_fields:
            stats["layout"] = infer_layout(blocks)
        if mode == "analyze" or infer_structures:
            stats["structure"] = inspect_structure(blocks, group)
        if mode == "analyze":
            stats["signals"] = signals(blocks)
            continue
        if evolve and group not in overrides:
            winner, stats["evolution"] = search(
                group, blocks, origins, rules.get(group, []), evolve, monitor, propose
            )
            if winner:
                menu.setdefault(group, {})["evolved"] = winner
        if infer_fields:
            for label, option in INFERRED.items():
                if candidate := stats["layout"].get(option):
                    menu.setdefault(group, {})[label] = candidate
        if infer_structures:
            if deep:
                for inferred in stats["structure"]["candidates"].values():
                    inferred["level"] = 19
            menu.setdefault(group, {}).update(stats["structure"]["candidates"])
        if overrides.get(group) in INFERRED or overrides.get(group) in STRUCTURE_NAMES:
            require(overrides[group] in menu.get(group, {}), "No stable layout found for override")
        strong = deep or any(p["level"] > 12 for p in menu.get(group, {}).values())
        stats["trials"] = [trial(blocks, r, monitor) for r in (ALL_RECIPES if strong else RECIPES)]
        if group in menu:
            stats["submitted"] = menu[group]
            for label, program in menu[group].items():
                stats["trials"].append(trial(blocks, label, monitor, program))
        if (
            counts[group] > 1
            and n >= 2 * BLOCK
            and not any(t["snapshot_pairs"] for t in stats["trials"])
        ):
            warnings.append(f"{group}: no aligned full-block pair sampled. Snapshot gains unknown.")
        if mode == "benchmark" and not (cross_file or solid):
            continue
        best, ok = choose(stats["trials"], goal, min_decode_mib_s, min_encode, overrides.get(group))
        if cross_file:
            label = best["recipe"]
            best = trial(blocks, label, monitor, menu.get(group, {}).get(label), origins)
            stats["cross_file"] = best
            if counts[group] > 1 and not best["cross_trials"]:
                warnings.append(
                    f"{group}: no distinct cross-file pair tested for the selected recipe."
                )
            ok = best["decode_mib_s"] >= min_decode_mib_s and best["encode_mib_s"] >= min_encode
        if solid:
            label = best["recipe"]
            if evolve and group not in overrides:
                label = "evolved" if "evolved" in menu.get(group, {}) else "zstd-12"
            elif group not in overrides and label not in menu.get(group, {}) and menu.get(group):
                # An independent block may lose yet provide a useful layout when pooled.
                layout = min(
                    (t for t in stats["trials"] if t["recipe"] in menu[group]),
                    key=lambda t: t["payload_bytes"],
                )
                label = layout["recipe"]
            route = None
            if auto:
                route, stats["route_trial"] = routing.select(
                    blocks,
                    menu.get(group, {}).get(label),
                    goal,
                    deep,
                    group_limit,
                    monitor,
                    overrides.get(group) == "store",
                    compact=compact,
                    features=features,
                    optimize=optimize,
                    total=n,
                    files=counts[group],
                    reads=reads,
                    file_frames=file_frames,
                )
                result["routes"][group] = route
            pooling = solid_codec.trial(
                blocks,
                menu.get(group, {}).get(label),
                deep,
                cdc,
                monitor,
                overrides.get(group) == "store",
                wide=long_range,
                group_mib=route["group_mib"] if route else group_mib,
                route=route,
                frame_ids=[x[0] for x in origins] if file_frames else None,
            )
            if shared_dict:
                pooling["dictionary_trial"] = "deferred to full pack"
            best = dict(pooling, recipe=label)
            stats["solid"] = best
            ok = best["decode_mib_s"] >= min_decode_mib_s and best["encode_mib_s"] >= min_encode
        if mode == "benchmark":
            continue
        selected[group] = best["recipe"]
        stats.update(chosen=best["recipe"], target_met=ok, forced=group in overrides)
        if not ok:
            warnings.append(f"{group}: measured codec targets unmet")
        projected += round(n * best["ratio"])
        seconds += n / MIB / max(0.001, best["encode_mib_s"])
        slowest.append(best["decode_mib_s"])
    if auto and result["routes"]:
        result["group_mib"] = max(route["group_mib"] for route in result["routes"].values())
    if mode == "plan":
        result.update(
            format=PLAN_FORMAT,
            solid_store=[g for g, label in overrides.items() if label == "store"] if solid else [],
            targets=targets,
            recipes=selected,
            programs={g: menu[g][key] for g, key in selected.items() if key not in ALL_RECIPES},
            targets_met=all(g.get("target_met", True) for g in result["groups"].values()),
            estimates=dict(
                payload_bytes_before_exact_dedup=projected,
                serial_codec_seconds=round(seconds, 3),
                slowest_sample_decode_mib_s=min(slowest, default=None),
            ),
        )
    if mode != "analyze":
        result["measurement"] = (
            "In-memory codec only. Excludes filesystem, hashing, index, "
            "archive framing and delta-base reads. No wall-time guarantee."
        )
        if solid:
            result["measurement"] = (
                "In-memory solid trials include sample deduplication, group headers and extent estimates. Excludes filesystem I/O and compressed path pages. Older recipe labels identify layout candidates. The solid engine selects the final codec for each group."
            )
            if mode == "plan":
                estimates = result["estimates"]
                estimates["solid_payload_bytes"] = estimates.pop("payload_bytes_before_exact_dedup")
    return result


def check_plan(value):
    require(isinstance(value, dict) and value.get("format") == PLAN_FORMAT, "Expected aca-plan-1")
    require(isinstance(value.get("skip_links"), bool), "Invalid link policy")
    require(type(value.get("cross_file", False)) is bool, "Invalid cross-file option")
    require(
        type(value.get("evolve", 0)) is int and 0 <= value.get("evolve", 0) <= MAX_ROUNDS,
        "Bad search rounds",
    )
    require(
        type(value.get("shared_dict", False)) is bool
        and type(value.get("file_frames", False)) is bool,
        "Bad dictionary options",
    )
    require(
        not (value.get("shared_dict") or value.get("file_frames") or value.get("evolve"))
        or value.get("long_range"),
        "Expected long range",
    )
    group = value.get("group_mib", 128 if value.get("long_range") else 8)
    require(
        type(group) is int and group in GROUP_SIZES and (group == 8 or value.get("long_range")),
        "Bad group size",
    )
    require(
        all(type(value.get(k, False)) is bool for k in ("solid", "deep", "cdc", "long_range")),
        "Invalid solid options",
    )
    require("solid_programs" not in value, "Use validated plan programs")
    require(not value.get("long_range") or value.get("solid"), "Long range requires solid mode")
    inv = value.get("inventory")
    require(
        isinstance(inv, dict)
        and isinstance(inv.get("inventory_sha256"), str)
        and len(inv["inventory_sha256"]) == 64,
        "Invalid inventory binding",
    )
    require(type(value.get("by_extension", False)) is bool, "Invalid grouping option")
    groups = EXTENSION_GROUPS if value.get("by_extension") else FAMILIES
    recipes = value.get("recipes")
    require(
        isinstance(recipes, dict)
        and all(
            k in groups
            and isinstance(v, str)
            and (
                v in ALL_RECIPES
                or v in INFERRED
                or v in STRUCTURE_NAMES
                or v in ("rule-1", "rule-2", "rule-3", "rule-4", "evolved")
            )
            for k, v in recipes.items()
        ),
        "Invalid recipe map",
    )
    require(
        type(value.get("programs", {})) is dict
        and set(value.get("programs", {}))
        == {g for g, k in recipes.items() if k not in ALL_RECIPES},
        "Missing or inconsistent program",
    )
    for p in value.get("programs", {}).values():
        validate_program(p)
    store = value.get("solid_store", [])
    require(type(store) is list, "Invalid solid store overrides")
    routes = value.get("routes", {})
    auto = value.get("auto", False)
    require(type(auto) is bool and type(routes) is dict, "Invalid route map")
    require(
        not auto or (value.get("shared_dict") and routes.keys() == recipes.keys()),
        "Missing automatic routes",
    )
    require(auto or not routes, "Unexpected routes")
    compact = value.get("compact", False)
    require(type(compact) is bool and (not compact or auto), "Invalid compact plan")
    features = value.get("features", [])
    distant.validate(features)
    require(not features or compact, "Structural plans require compact mode")
    optimize = value.get("optimize", False)
    require(type(optimize) is bool and (not optimize or features), "Invalid optimization mode")
    require(optimize or "tables" not in features, "Tables require optimized routing")
    require(optimize or "units16" not in features, "16-bit units require optimized routing")
    require(optimize or "midi" not in features, "MIDI requires optimized routing")
    require(optimize or "mesh" not in features, "Geometry requires optimized routing")
    require(optimize or "deflate" not in features, "DEFLATE requires optimized routing")
    require(optimize or "precision" not in features, "Precision requires optimized routing")
    require(optimize or "surfaces" not in features, "Surfaces require optimized routing")
    require(
        "alphabets" not in features or (optimize and ("utf8" in features or "units16" in features)),
        "Sorted alphabets require optimized UTF-8 or 16-bit routes",
    )
    require(optimize or "utf8" not in features, "UTF-8 requires optimized routing")
    require(
        "edits" not in features or (optimize and "predict" in features),
        "Edit prediction requires optimized block prediction",
    )
    require(optimize or "phrases" not in features, "Phrases require optimized routing")
    require(optimize or "shifts" not in features, "Shifted copies require optimized routing")
    require(
        "indexes" not in features or (optimize and "records" in features),
        "Index projection requires optimized records",
    )
    require(
        "integers" not in features or (optimize and "records" in features),
        "Integer columns require optimized records",
    )
    require(
        "values" not in features or (optimize and "schema" in features),
        "Token dictionaries require optimized JSON schemas",
    )
    require(
        "decimals" not in features or (optimize and "schema" in features),
        "Decimal fields require optimized JSON schemas",
    )
    require(
        "grids" not in features or "decimals" in features,
        "Grid prediction requires decimal fields",
    )
    for k, route in routes.items():
        routing.validate(route, k in store, compact=compact, features=features, optimize=optimize)
        require(route["group_mib"] <= group, "Route exceeds group limit")
    require(
        all(type(k) is str and recipes.get(k) == "store" for k in store),
        "Invalid solid store overrides",
    )
    require(
        value.get("targets_met") is True, "Plan misses targets. Revise the plan before packing."
    )
