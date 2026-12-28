"""Search the checked rule language. Never execute a candidate as code."""

from __future__ import annotations

import copy
import json
from compression import zstd

from . import rules, solid
from .core import require
from .inference import infer_layout
from .structures import inspect_structure

FOLD = 384 * 1024
MAX_ROUNDS = 6
WIDTH = 8


def _folds(blocks, origins):
    """Split files first, then blocks, falling back to two disjoint byte ranges."""
    ids = list(dict.fromkeys(x[0] for x in origins))
    if len(ids) > 1:
        chosen = set(ids[::2])
        a, b = [], []
        for pair, origin in zip(blocks, origins, strict=True):
            (a if origin[0] in chosen else b).append(pair)
        kind = "files"
    elif len(blocks) > 1:
        a, b = blocks[::2], blocks[1::2]
        kind = "blocks"
    else:
        i, data = blocks[0]
        half = len(data) // 2
        a, b = [(i, data[:half])], [(i, data[half:])]
        kind = "ranges"

    def trim(items):
        left = FOLD
        for i, data in items[:32]:
            chunk = data[: min(left, max(32768, FOLD // min(4, len(items))))]
            if chunk:
                yield i, chunk
                left -= len(chunk)
            if left == 0:
                break

    return list(trim(a)), list(trim(b)), kind


def _program(op):
    return dict(level=12, ops=[op])


def _mutations(parent, lag):
    op = parent["ops"][0]
    name = op["op"]
    if name == "json":
        for mode in ("varying", "numbers", "scalars", "strings"):
            yield _program(dict(op, values=mode))
        for n in (16, 128):
            yield _program(dict(op, columns=n, min_count=2 if n == 128 else 8))
    if name == "sqlite":
        yield _program(dict(op, json=dict(op="json", values="varying", columns=64)))
        yield _program(dict(op="sqlite", page_size=op["page_size"]))
    if name == "regions":
        for width in (2, 4, 8, 16):
            yield _program(dict(op, widths=[width], delta=False))
            yield _program(dict(op, widths=[width], kib=16, delta=True))
    if name == "fields":
        for mode in ("delta", "xor", "word", "delta2", "raw"):
            candidate = copy.deepcopy(op)
            for field in candidate["fields"]:
                field.pop("lag", None)
                field["mode"] = mode
            yield _program(candidate)
    if name in ("predict", "lanes"):
        dist = op["taps"][0][0] if name == "predict" else op["width"]
        for step in (dist, lag):
            if step <= 32767:
                yield _program(dict(op="predict", taps=[[step, 2], [step * 2, -1]]))
            if 2 <= step <= 64:
                yield dict(
                    level=12,
                    ops=[dict(op="predict", taps=[[step, 1]]), dict(op="lanes", width=step)],
                )


def _measure(blocks, program, monitor):
    """Use a fixed cheap proxy. Score the complete layout, including inverse descriptors."""
    parts = []
    used = 0
    for _, block in blocks:
        monitor.tick("evolve")
        if program is None:
            parts.append(block)
            continue
        code, body = solid._layout(block, program)
        tile = solid.TILE.pack(0, len(code), len(body)) + code + body
        require(solid._unmap(tile, len(block)) == block, "Evolution inverse failed")
        used += bool(code)
        parts.append(tile)
    plain = b"".join(parts)
    packed = zstd.compress(plain, level=6)
    require(zstd.decompress(packed) == plain, "Evolution frame failed")
    return len(packed), used


def search(group, blocks, origins, seeds, rounds, monitor, propose=None):
    train, test, split = _folds(blocks, origins)
    report = dict(
        split=split,
        train_bytes=sum(len(b) for _, b in train),
        holdout_bytes=sum(len(b) for _, b in test),
        generations=[],
        accepted=False,
    )
    if min(report["train_bytes"], report["holdout_bytes"]) < 512:
        report["reason"] = "insufficient bytes"
        return None, report
    layout = infer_layout(train)
    structure = inspect_structure(train, group)
    hints = rules.signals(train)["top_lags"]
    lags = list(dict.fromkeys([x["lag"] for x in hints[:4]] + [1, 2, 4, 8, 16, 32]))
    baseline, _ = _measure(train, None, monitor)
    report["train_raw"] = baseline
    bank = list(seeds) + list(structure["candidates"].values())
    bank.extend(layout[k] for k in ("candidate", "lag_candidate") if layout.get(k))
    for lag in lags:
        bank.append(_program(dict(op="predict", taps=[[lag, 1]])))
        if 1 < lag <= 64:
            bank.append(_program(dict(op="lanes", width=lag)))
    seen = set()
    ranking = []
    for generation in range(rounds):
        monitor.tick("evolve", generation=generation + 1)
        pool = []
        if propose is not None:
            feedback = dict(
                group=group,
                generation=generation + 1,
                raw_bytes=baseline,
                lags=lags[:4],
                previous=report["generations"][-1:] or [],
                observed=list(structure["candidates"]),
            )
            supplied = propose(copy.deepcopy(feedback))
            require(type(supplied) is list and len(supplied) <= 4, "Invalid proposer response")
            for p in supplied:
                rules.validate_program(p)
            pool += supplied
        if ranking:
            pool.extend(_mutations(ranking[0][2], lags[generation % len(lags)]))
            if len(ranking) > 1:
                pool.extend(_mutations(ranking[1][2], lags[generation % len(lags)]))
        pool += bank
        tried = []
        for program in pool:
            rules.validate_program(program)
            # Solid codecs choose their own level. Never key the same layout twice.
            key = json.dumps(program["ops"], sort_keys=True)
            if key in seen or rules.uses_base(program):
                continue
            seen.add(key)
            cost, used = _measure(train, program, monitor)
            tried.append((program, cost))
            if used:
                ranking.append((cost, key, program))
            if len(tried) >= WIDTH:
                break
        if not tried:
            break
        ranking.sort(key=lambda r: r[:2])
        report["generations"].append(
            dict(
                tried=len(tried),
                best_bytes=ranking[0][0] if ranking else baseline,
                leader=ranking[0][2] if ranking else None,
                trial_bytes=[c for _, c in tried],
            )
        )
    report["evaluated"] = len(seen)
    if not ranking or ranking[0][0] >= baseline:
        report["reason"] = "no training gain"
        return None, report
    leader = ranking[0][2]
    before, _ = _measure(test, None, monitor)
    after, count = _measure(test, leader, monitor)
    report.update(holdout_raw=before, holdout_candidate=after)
    if not count or after >= before:
        report["reason"] = "no holdout gain"
        return None, report
    report["accepted"] = True
    return leader, report
