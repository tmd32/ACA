"""Exact AC26 event columns. The inverse never opens or plays a MIDI file.

A tag stores both the channel code and whether the status byte was present.
Durations are copied in their original variable-width spelling. Anything
outside the selected messages, including meta events, stays in literal gaps.
"""

from __future__ import annotations

import struct

from .core import BLOCK, ACAError, require

MAX_GROUP = 64 * BLOCK
MAX_RUNS = 65536
HEADER = struct.Struct("<B8I")
RUN = struct.Struct("<II")
QUEUE = 1
PITCH = 2
VELOCITY = 4
FLAGS = QUEUE | PITCH | VELOCITY


def limit(size):
    return min(96 * BLOCK, 2 * size + HEADER.size)


def probe(data):
    return b"MTrk" in data or b"MThd" in data


def transform(data, kernels, mode):
    if not 1024 <= len(data) <= MAX_GROUP or not hasattr(kernels, "midi_split"):
        return
    body = kernels.midi_split(bytes(data), mode)
    if body:
        flags, events, times, notes, releases, other, velocities, explicit, values = (
            HEADER.unpack_from(body)
        )
        return body, dict(
            feature="midi",
            events=events,
            timing_bytes=times,
            notes=notes,
            releases=releases,
            other_events=other,
            predicted_keys=notes if flags & PITCH else 0,
            predicted_velocities=notes if flags & VELOCITY else 0,
            queued_groups=int(bool(flags & QUEUE)),
            transformed_bytes=len(body),
        )


def _split(data, size):
    flags, *counts = HEADER.unpack_from(data)
    events, times, on, off, other, velocity, release, values = counts
    require(
        flags <= FLAGS
        and 1 <= events <= size // 2
        and events <= times <= 4 * events
        and on + off + other == events
        and velocity == on
        and release <= off
        and values <= other
        and sum(counts) + HEADER.size + RUN.size <= len(data),
        "Invalid MIDI columns",
    )
    view = memoryview(data)
    at = HEADER.size
    streams = []
    for length in counts:
        streams.append(iter(view[at : at + length]))
        at += length
    return flags, streams, view[at:]


def _restore(data, size):
    flags, columns, gaps = _split(data, size)
    tags, times, keys, releases, misc, velocities, levels, values = columns
    p = left = runs = 0
    out = bytearray()
    for tag in tags:
        if not left:
            runs += 1
            require(runs <= MAX_RUNS and p + RUN.size <= len(gaps), "Missing MIDI run")
            left, n = RUN.unpack_from(gaps, p)
            p += RUN.size
            require(
                0 < left <= size // 2 and n <= len(gaps) - p and n <= size - len(out),
                "Invalid MIDI run",
            )
            out.extend(gaps[p : p + n])
            p += n
            live = [[] for _ in range(16)]
            pitch = [0] * 16
            velocity = [0] * 16
        left -= 1
        for _ in range(4):
            v = next(times)
            out.append(v)
            if v < 128:
                break
        else:
            raise ACAError("Overlong MIDI time")
        ch = tag & 15
        op = tag >> 4 & 7
        if tag >= 128:
            out.append(144 + ch if op == 7 else tag)
        if op == 1:
            a, b = next(keys), next(velocities)
            require(a < 128 and b < 128, "Invalid note")
            if flags & PITCH:
                a = pitch[ch] = (pitch[ch] + a) & 127
            if flags & VELOCITY:
                b = velocity[ch] = (velocity[ch] + b) & 127
            require(b, "Unexpected silent onset")
            if flags & QUEUE and len(live[ch]) < 128:
                live[ch].append(a)
        elif op in (0, 7):
            a, b = next(releases), 0 if op == 7 else next(levels)
            if a >= 128:
                require(flags & QUEUE and a - 128 < len(live[ch]), "Missing MIDI key")
                a = live[ch].pop(a - 128)
        else:
            a = next(misc)
            b = -1 if op in (4, 5) else next(values)
        require(a < 128 and b < 128, "Invalid MIDI channel value")
        out.append(a)
        if b >= 0:
            out.append(b)
        require(len(out) <= size, "MIDI range exceeded")
    require(
        not left
        and all(next(q, None) is None for q in columns)
        and len(out) + len(gaps) - p == size,
        "Incorrect MIDI stream size",
    )
    out.extend(gaps[p:])
    return bytes(out)


def inverse(data, size, kernels=None):
    require(
        1 <= size <= MAX_GROUP and HEADER.size + RUN.size <= len(data) <= limit(size),
        "Invalid MIDI group size",
    )
    if hasattr(kernels, "unmidi"):
        try:
            return kernels.unmidi(bytes(data), size)
        except ValueError as exc:
            raise ACAError("Invalid MIDI group") from exc
    try:
        return _restore(data, size)
    except StopIteration as exc:
        raise ACAError("Truncated MIDI column") from exc
