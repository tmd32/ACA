"""Choose faster independent ACA9 through AC26 groups within a combined archive byte budget."""

import hashlib
import os
import statistics
import tempfile
import time
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path

from . import solid
from .archive import read_archive
from .core import BLOCK, Monitor, linked, outside, require, stamp

MAX_STATES = 2048


@dataclass(frozen=True)
class Group:
    number: int
    raw: int
    stored: int
    kind: int
    digest: bytes
    start: int


def _index(path, monitor, *, group_workers=1, memory_mib=512):
    require(path.is_file() and not linked(path.lstat()), "Expected regular fit input")
    before = stamp(path.stat())
    checked = read_archive(
        path, monitor=monitor, group_workers=group_workers, memory_mib=memory_mib
    )
    pages = []
    page_offsets = []
    patches = set()
    groups = []
    with path.open("rb") as src:
        require(stamp(os.fstat(src.fileno())) == before, "Fit input changed")

        def take(n):
            return solid._exact(src, n)

        magic = take(8)
        version = solid.VERSION.get(magic, 0)
        require(version >= 9, "Fit needs a supported ACA9 or later archive")
        while True:
            monitor.tick("fit_index", groups=len(groups))
            at = src.tell()
            tag = take(1)
            if tag == b"E":
                require(
                    take(32).hex() == checked["stream_sha256"] and not src.read(1),
                    "Fit archive changed",
                )
                break
            if tag == b"M":
                raw, n = solid.PAGE_HEAD.unpack(take(solid.PAGE_HEAD.size))
                require(
                    0 < raw <= solid.PAGE and 0 < n <= solid.PAGE + 4096, "Invalid fit metadata"
                )
                if group_workers > 1 and checked.get("predicted_blocks"):
                    page_offsets.append((src.tell(), n, raw))
                pages.append((raw, n, hashlib.sha256(take(n)).digest()))
            else:
                require(tag == b"G", "Fit requires groups without shared K records")
                number, raw, n, kind, digest = solid.GHEAD.unpack(take(solid.GHEAD.size))
                require(
                    0 < n <= raw <= solid.LONG_GROUP
                    and 0 <= kind <= solid.METHOD_LIMIT[magic]
                    and kind not in (solid.DICT_ZSTD, solid.DICT_MAPPED),
                    "Invalid fit group",
                )
                groups.append(Group(number, raw, n, kind, digest, at))
                src.seek(n, os.SEEK_CUR)
        if page_offsets:
            for tag, record in solid._records(
                src,
                page_offsets,
                True,
                version >= 11,
                edits_allowed=version >= 21,
            ):
                if tag in (b"X", b"Y", b"Z"):
                    patches.add(record[0])
        require(stamp(os.fstat(src.fileno())) == before, "Fit input changed")
    return groups, pages, before, magic, patches


def _record(f, g):
    f.seek(g.start)
    raw = solid._exact(f, 1 + solid.GHEAD.size)
    require(
        raw[:1] == b"G"
        and solid.GHEAD.unpack(raw[1:]) == (g.number, g.raw, g.stored, g.kind, g.digest),
        "Changed group",
    )
    return raw, solid._exact(f, g.stored)


def _choice(
    pair, groups, frames, monitor, *, parallel=False, budget=0, patches=False, allowance=(0, 0)
):
    # Timed probes never read the published benchmark latencies or original corpus.
    samples = [[], []]
    same = groups[0].kind == groups[1].kind and frames[0] == frames[1]
    charges = []
    pipeline = [False, False]
    direct = [True, True]
    if parallel:
        for i, g in enumerate(groups):
            direct[i], charge = solid._dispatch(g.raw, g.stored, g.kind, True, budget, "auto")
            charge += solid._frame_extra(g.kind, frames[i], g.raw, direct[i])
            charge += 12 * BLOCK * int(patches)
            if allowance[i] and (not budget or charge + allowance[i] <= budget):
                charge += allowance[i]
                pipeline[i] = True
            charges.append(charge)
    for j in range(3 if not same or parallel else 0):
        for i in (0,) if same else (0, 1) if j % 2 == 0 else (1, 0):
            monitor.tick("fit_probe", groups=groups[i].number)
            g = groups[i]
            start = time.perf_counter_ns()
            data = solid.expand(
                g.kind,
                frames[i],
                g.raw,
                g.digest,
                wide=True,
                sliced=True,
                direct=direct[i],
                pipeline=pipeline[i],
            )
            samples[i].append(max(1, time.perf_counter_ns() - start))
            del data
    if same:
        samples[1] = samples[0]
    return dict(
        pair=pair,
        **(dict(workspace_bytes=charges, identical=same) if parallel else {}),
        group=groups[0].number,
        raw=groups[0].raw,
        sizes=[g.stored for g in groups],
        kinds=[solid.METHODS[g.kind] for g in groups],
        ns=[statistics.median(s) if s else 0 for s in samples],
    )


def _select(rows, limit):
    """Keep a Pareto frontier. Preserve the minimum-size state even when thinning."""
    low = sum(min(r["sizes"]) for r in rows)
    require(low <= limit, "Even the smallest combination exceeds the byte budget")
    free = limit - low
    states = [(0, 0, 0)]
    pruned = False
    for bit, row in enumerate(rows):
        minimum = min(row["sizes"])
        pool = []
        for extra, cost, mask in states:
            for i in (0, 1):
                weight = extra + row["sizes"][i] - minimum
                if weight <= free:
                    pool.append((weight, cost + row["ns"][i], mask | (i << bit)))
        states = []
        for step in sorted(pool):
            if not states or step[1] < states[-1][1]:
                states.append(step)
        if len(states) > MAX_STATES:
            pruned = True
            states = [states[i * (len(states) - 1) // (MAX_STATES - 1)] for i in range(MAX_STATES)]
    mask = states[-1][2]
    for i, row in enumerate(rows):
        row["picked"] = (mask >> i) & 1
    return pruned


def _enqueue(now, active, duration, charge, workers, budget):
    """Model the reader's in-order dispatch, allowing at least one active group."""
    held = sum(c for _, c in active)
    while active and (len(active) >= workers or budget and held + charge > budget):
        now = active[0][0]
        while active and active[0][0] <= now:
            held -= active[0][1]
            active = active[1:]
    return now, tuple(sorted((*active, (now + duration, charge))))


def _estimate(rows, workers, budget):
    now = 0
    active = ()
    previous = None
    for row in rows:
        if active and row["pair"] != previous:
            now, active = active[-1][0], ()
        i = row["picked"]
        now, active = _enqueue(
            now, active, row["ns"][i], row["workspace_bytes"][i], workers, budget
        )
        previous = row["pair"]
    return active[-1][0] if active else 0


def _reduce(pool, width, boundary):
    # A pair ends at a synchronization point. Earlier finishing states there
    # dominate later states at equal or greater size. Inside a pair, different
    # lane workloads can change the next dispatch, so defer pruning if possible.
    if not boundary and len(pool) <= width:
        return pool, False
    if boundary:
        keep = []
        for step in sorted(pool):
            if not keep or step[1] < keep[-1][1]:
                keep.append(step)
        if len(keep) <= width:
            return keep, False
        return [keep[i * (len(keep) - 1) // (width - 1)] for i in range(width)], True
    # Preserve capacity choices across the whole size range. Rank nearby
    # schedules by the latest finish, then by the remaining active lanes.
    pool.sort(key=lambda state: state[0])
    keep = [pool[0]]
    for i in range(1, width):
        start = 1 + (i - 1) * (len(pool) - 1) // (width - 1)
        stop = 1 + i * (len(pool) - 1) // (width - 1)
        keep.append(min(pool[start:stop], key=lambda s: (s[2][-1][0], s[1], s[0])))
    return keep, True


def _parallel(rows, limit, workers, budget, monitor):
    """Search alternate group encodings under the same hard byte cap."""
    before = _estimate(rows, workers, budget)
    free = limit - sum(min(r["sizes"]) for r in rows)
    require(free >= 0, "Even the smallest combination exceeds the byte budget")
    states = [(0, 0, (), 0)]  # extra bytes, next dispatch, active jobs, second-source mask
    width = min(MAX_STATES, max(16, 524288 // max(1, len(rows))))
    thinned = False
    for bit, row in enumerate(rows):
        monitor.tick("fit_schedule", groups=bit)
        boundary = bit + 1 == len(rows) or rows[bit + 1]["pair"] != row["pair"]
        minimum = min(row["sizes"])
        pool = []
        for extra, now, active, mask in states:
            for i in (0,) if row["identical"] else (0, 1):
                weight = extra + row["sizes"][i] - minimum
                if weight > free:
                    continue
                start, jobs = _enqueue(
                    now, active, row["ns"][i], row["workspace_bytes"][i], workers, budget
                )
                if boundary:
                    start, jobs = jobs[-1][0], ()
                pool.append((weight, start, jobs, mask | (i << bit)))
        states, trimmed = _reduce(pool, width, boundary)
        thinned |= trimmed
    weight, best, _, mask = min(states, key=lambda s: (s[1], s[0]))
    original = sum(r["sizes"][r["picked"]] - min(r["sizes"]) for r in rows)
    changes = 0
    if (best, weight) < (before, original):
        for j, row in enumerate(rows):
            picked = (mask >> j) & 1
            changes += int(picked != row["picked"])
            row["picked"] = picked
    after = _estimate(rows, workers, budget)
    require(after <= before, "Parallel fit estimate increased")
    return dict(
        serial_choice_estimate_ns=before,
        scheduled_estimate_ns=after,
        changed_groups=changes,
        schedule_thinned=thinned,
    )


def _rewrite(paths, indices, choices, out, monitor, options):
    with paths[0].open("rb") as a, paths[1].open("rb") as b, out.open("xb") as f:
        inputs = (a, b)
        sha = hashlib.sha256()

        def emit(data):
            require(f.write(data) == len(data), "Short fit write")
            sha.update(data)

        def copy_until(end):
            require(a.tell() <= end, "Invalid fit layout")
            while a.tell() < end:
                emit(solid._exact(a, min(BLOCK, end - a.tell())))

        # These inputs share byte-identical metadata pages. When one input
        # enables a newer method, retain the older version if it covers every pick.
        if indices[0][3] != indices[1][3]:
            older = min((item[3] for item in indices), key=solid.METHOD_LIMIT.__getitem__)
            compatible = all(
                indices[row["picked"]][0][i].kind <= solid.METHOD_LIMIT[older]
                for i, row in enumerate(choices)
            )
            require(solid._exact(a, 8) == indices[0][3], "Changed fit header")
            newer = max((item[3] for item in indices), key=solid.METHOD_LIMIT.__getitem__)
            emit(older if compatible else newer)
        for i, row in enumerate(choices):
            monitor.tick("fit_write", groups=i)
            left = indices[0][0][i]
            copy_until(left.start)
            src = row["picked"]
            header, payload = _record(inputs[src], indices[src][0][i])
            emit(header)
            emit(payload)
            a.seek(left.start + 1 + solid.GHEAD.size + left.stored)
        copy_until(indices[0][2][2] - 32)
        for file, index in zip(inputs, indices, strict=True):
            require(stamp(os.fstat(file.fileno())) == index[2], "Fit input changed")
        require(f.write(sha.digest()) == 32, "Short fit footer")
    check = read_archive(out, monitor=monitor, **options)
    require(check["verified"], "Fit verification failed")
    return dict(
        archive_bytes=out.stat().st_size,
        logical_bytes=check["logical_bytes"],
        solid_groups=check["decoded_groups"],
        unique_bytes=check["decoded_bytes"],
        verified=True,
    )


def fit(pairs, max_bytes, monitor=None, *, group_workers=1, memory_mib=512):
    """Each triple is an ordinary archive, a second encoding and a new output path."""
    require(type(max_bytes) is int and max_bytes > 0, "Choose a positive archive byte limit")
    require(1 <= len(pairs) <= 64, "Choose 1 to 64 pairs")
    require(type(group_workers) is int and 1 <= group_workers <= 8, "Choose 1 to 8 group workers")
    require(type(memory_mib) is int and 0 <= memory_mib <= 65536, "Invalid memory target")
    options = dict(group_workers=group_workers, memory_mib=memory_mib)
    parallel = group_workers > 1
    budget = memory_mib * BLOCK
    monitor = monitor or Monitor()
    paths = [tuple(Path(x) for x in triple) for triple in pairs]
    targets = set()
    for triple in paths:
        require(len(triple) == 3, "Expected two inputs and one output")
        target = triple[2]
        outside(target, [])
        require(target.resolve() not in targets, "Repeated fit target")
        targets.add(target.resolve())
    rows = []
    jobs = []
    fixed = 0
    for pair, (first, second, target) in enumerate(paths):
        a, b = _index(first, monitor, **options), _index(second, monitor, **options)
        require(
            a[3] == b[3]
            or max(solid.VERSION[a[3]], solid.VERSION[b[3]]) >= 18
            and min(solid.VERSION[a[3]], solid.VERSION[b[3]]) >= 11,
            "Fit formats differ",
        )
        require(a[1] == b[1] and len(a[0]) == len(b[0]), "Fit manifests differ")
        fixed += a[2][2] - sum(g.stored for g in a[0])
        local = []
        assisted = []
        for groups in (a[0], b[0]):
            # The two archives may use different methods even at the same offset.
            hints = {}
            if len(groups) < group_workers:
                meta = {g.number: (g.start, g.stored, g.raw, g.kind, g.digest) for g in groups}
                hints = solid._pipeline_slots(meta, group_workers, budget, "auto")
            assisted.append(hints)
        with first.open("rb") as f, second.open("rb") as h:
            for x, y in zip(a[0], b[0], strict=True):
                require(
                    (x.number, x.raw, x.digest) == (y.number, y.raw, y.digest),
                    "Fit group content differs",
                )
                local.append(
                    _choice(
                        pair,
                        (x, y),
                        (_record(f, x)[1], _record(h, y)[1]),
                        monitor,
                        parallel=parallel,
                        budget=budget,
                        patches=x.number in a[4],
                        allowance=tuple(hints.get(x.number, 0) for hints in assisted),
                    )
                )
        jobs.append(((first, second), (a, b), local, target))
        rows.extend(local)
    pruned = _select(rows, max_bytes - fixed)
    schedule = (
        _parallel(rows, max_bytes - fixed, group_workers, budget, monitor) if parallel else {}
    )
    results = []
    with ExitStack() as stack:
        staged = []
        for sources, indices, choices, target in jobs:
            folder = stack.enter_context(
                tempfile.TemporaryDirectory(dir=target.parent, prefix=".aca-fit-")
            )
            tmp = Path(folder) / "out"
            results.append(_rewrite(sources, indices, choices, tmp, monitor, options))
            staged.append((tmp, target))
        total = sum(r["archive_bytes"] for r in results)
        require(
            total == fixed + sum(row["sizes"][row["picked"]] for row in rows)
            and total <= max_bytes,
            "Fit size check failed",
        )
        monitor.tick("fit_publish", bytes=total)
        published = []
        try:
            for tmp, target in staged:
                os.link(tmp, target)
                published.append((tmp, target))
        except BaseException:
            for tmp, target in published:
                if not linked(target.lstat()) and target.samefile(tmp):
                    target.unlink()
            raise
    return dict(
        archive_bytes=total,
        max_bytes=max_bytes,
        fixed_bytes=fixed,
        frontier_thinned=pruned,
        **options,
        **schedule,
        archives=results,
        choices=rows,
        verified=True,
    )
