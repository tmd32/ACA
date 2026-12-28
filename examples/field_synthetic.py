"""Reproducible numeric controls. These are synthetic, separate from SDRBench."""

import argparse
import hashlib
import random
import struct
from pathlib import Path

SEED = 7781045
SIZE = 1 << 20
NAMES = (
    "meter32",
    "meter64",
    "voids32",
    "voids64",
    "vector32",
    "sequence64",
    "unrelated",
    "zeros",
    "binary32",
    "binary64",
)


def generate(case, *, size=SIZE):
    if case not in NAMES or size < 1024 or size > SIZE or size % 8:
        raise ValueError("Unknown numeric control or invalid size")
    rng = random.Random(SEED + NAMES.index(case))
    if case == "unrelated":
        return rng.randbytes(size)
    if case == "zeros":
        return bytes(size)
    w = 4 if case.endswith("32") else 8
    value = struct.Struct("<f" if w == 4 else "<d")
    raw = bytearray()
    reading = 0
    for i in range(size // w):
        x, y = i % 193, i // 193
        if case.startswith("meter"):
            reading += rng.randrange(-25, 27)
            if i % 4099 == 17:
                # Signed zeros and noncanonical bit patterns must survive the predictor.
                raw.extend((1 << (8 * w - 1)).to_bytes(w, "little"))
            elif i % 4523 == 46:
                raw.extend(rng.randbytes(w))
            else:
                raw.extend(
                    value.pack((x * 57 + y * 11 + reading - 7382) / (1000 if w == 4 else 10000))
                )
        elif case.startswith("voids"):
            hole = (x // 8 + 3 * (y // 7)) % 7 < 5
            if hole:
                raw.extend(value.pack(0 if w == 4 else -9999.0))
            else:
                raw.extend(value.pack(39 + 0.01 * x + 0.32 * y + rng.random() / 9))
        elif case.startswith("binary"):
            # Dyadic ADC ticks with intermittent bad samples. Keep this control
            # distinct from decimal measurements and from homogeneous zeros.
            reading = (reading + 17 + rng.randrange(9)) % 48373
            count = (x - 96) * (y % 241 - 120) + reading - 19053
            if w == 8:
                count = (count << 17) + rng.randrange(512)
            if i % 7309 == 531:
                raw.extend(rng.randbytes(w))
            else:
                raw.extend(value.pack(count / (1 << (17 if w == 4 else 31))))
        elif case == "vector32":
            t, c = divmod(i, 3)
            level = (2097, 52373, 0.75)[c] + ((t + 17 * c) % 977) * 0.03125
            raw.extend(struct.pack(">f", level + rng.random() / 32))
        else:
            reading += rng.randint(100, 123)
            raw.extend((0x8791230000000000 + reading).to_bytes(8, "big"))
    if case == "sequence64":
        return b"head\0" + bytes(raw) + b"\r\n"
    return bytes(raw)


def files():
    from .field_digests import GENERATED

    return {case: (case + ".bin", GENERATED[case][1]) for case in NAMES}


def prepare(destination):
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    items = {}
    for case, (name, digest) in files().items():
        raw = generate(case)
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Unexpected generated control hash")
        items[name] = raw
    destination.mkdir()
    for name, raw in items.items():
        with (destination / name).open("xb") as out:
            out.write(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    prepare(parser.parse_args().destination)


if __name__ == "__main__":
    main()
