"""Public benchmark fixtures. These five synthetic cases are reported separately."""

import sys
from array import array

SYNTHETIC = ("palette", "narrow", "walk", "uniform", "odd")


def numbers(n, seed):
    """Portable deterministic 32-bit sequence for the fixtures."""
    x = seed
    for _ in range(n):
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= x >> 17
        x ^= (x << 5) & 0xFFFFFFFF
        yield x


def sample(case):
    """Include negative controls and incomplete final pairs."""
    if case not in SYNTHETIC:
        raise ValueError("Unknown array")
    items = array("H")
    state = 31200
    for x in numbers(1 << 20, 0xC813B6 + SYNTHETIC.index(case)):
        if case == "palette":
            # Three frequency bands over 2048 distinct, non-consecutive IDs.
            mask = 31 if x & 1 else 255 if x & 2 else 2047
            value = 97 + 40503 * ((x >> 12) & mask)
        elif case == "narrow":
            value = x % 117
        elif case == "walk":
            state += ((x >> 8) % 11) - 5
            value = state
        elif case == "uniform":
            value = x >> 16
        else:
            value = (x >> 16) if x & 15 == 0 else 17 + 23149 * (x % 91)
        items.append(value & 65535)
    if (sys.byteorder == "big") != (case == "narrow"):
        items.byteswap()
    return items.tobytes() + (b"\xdc" if case == "odd" else b"")
