"""Generate transparent controls for the AC23 comparative study.

The fixed-code bit writer below makes test inputs independently of ACA and
of zlib encoder heuristics. Every stream is checked with the system inflater.
These are engineered controls. The package collections contain real streams.
"""

import argparse
import gzip
import io
import random
import struct
import zipfile
import zlib
from pathlib import Path

from . import history_inputs

SEED = 965731
WIDTH = 256
HEIGHT = 384
FOLDER_BYTES = 2 << 20
COUNTS = (1, 7, 8, 24, 68, 96, 160)
WRAPPERS = ("plainz", "gzipset", "zipset", "pngset")
STREAMS = (*WRAPPERS, "independent", "duplicatez", "stored", "markers")
FOLDERS = tuple(f"batch{n}" for n in COUNTS)
GROUPS = {"streams": STREAMS, "folders": FOLDERS}


def reversed_code(value, width):
    return int(format(value, f"0{width}b")[::-1], 2)


def fixed_symbol(symbol):
    if symbol < 144:
        return reversed_code(48 + symbol, 8), 8
    if symbol < 256:
        return reversed_code(400 + symbol - 144, 9), 9
    if symbol < 280:
        return reversed_code(symbol - 256, 7), 7
    return reversed_code(192 + symbol - 280, 8), 8


FIXED = [fixed_symbol(i) for i in range(288)]


def fixed(seed, revision, *, height=HEIGHT):
    """Single fixed-code block. Sparse literal edits move all subsequent bit positions."""
    source = random.Random(seed)
    edits = random.Random(SEED * 4 + revision)
    raw = bytearray()
    packed = bytearray()
    accumulator, count = 3, 3

    def put(value, n):
        nonlocal accumulator, count
        accumulator |= value << count
        count += n
        while count >= 8:
            packed.append(accumulator & 255)
            accumulator >>= 8
            count -= 8

    def literal(value):
        raw.append(value)
        put(*FIXED[value])

    for y in range(height):
        literal(0)
        x = 0
        while x < WIDTH:
            if y > 1 and WIDTH - x >= 10 and source.randrange(5) == 0:
                # Lengths 3 to 10 have no extra bits. Pick a nonoverlapping source.
                n = source.randint(3, 10)
                step = source.randint(10, min(32768, len(raw)))
                delta = step - 1
                k = delta.bit_length() - 2
                symbol = 2 * k + (delta >> k)
                put(*FIXED[254 + n])
                put(reversed_code(symbol, 5), 5)
                put(delta & ((1 << k) - 1), k)
                start = len(raw) - step
                raw += raw[start : start + n]
                x += n
            else:
                b = source.randrange(256)
                if revision and edits.randrange(260) == 0:
                    b ^= 128
                literal(b)
                x += 1
    put(*FIXED[256])
    if count:
        packed.append(accumulator)
    if zlib.decompress(packed, -15) != raw:
        raise ValueError("Fixed-code input changed")
    return bytes(raw), bytes(packed)


def zipped(raw, compressed):
    name = b"object.dat"
    meta = struct.pack(
        "<5H3I2H", 20, 0, 8, 0, 33, zlib.crc32(raw), len(compressed), len(raw), len(name), 0
    )
    file = b"PK\x03\x04" + meta + name + compressed
    index = b"PK\x01\x02\x14\0" + meta + bytes(14) + name
    footer = struct.pack("<4s4H2IH", b"PK\x05\x06", 0, 0, 1, 1, len(index), len(file), 0)
    result = file + index + footer
    with zipfile.ZipFile(io.BytesIO(result)) as z:
        if z.read("object.dat") != raw:
            raise ValueError("Incorrect ZIP fixture")
    return result


def png_chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


def image(stream, revision):
    head = png_chunk(b"IHDR", struct.pack(">2I5B", WIDTH, HEIGHT, 8, 0, 0, 0, 0))
    n = (4096, 8191, 6144, 1024)[revision]
    rows = b"".join(png_chunk(b"IDAT", stream[i : i + n]) for i in range(0, len(stream), n))
    return b"\x89PNG\r\n\x1a\n" + head + rows + png_chunk(b"IEND", b"")


def wrap(label, raw, compressed, revision):
    if label == "zipset":
        return zipped(raw, compressed)
    if label == "gzipset":
        trailer = struct.pack("<II", zlib.crc32(raw), len(raw))
        result = b"\x1f\x8b\x08" + bytes(6) + b"\xff" + compressed + trailer
        if gzip.decompress(result) != raw:
            raise ValueError("Incorrect gzip fixture")
        return result
    stream = b"\x78\x01" + compressed + struct.pack(">I", zlib.adler32(raw))
    if zlib.decompress(stream) != raw:
        raise ValueError("Incorrect zlib fixture")
    return image(stream, revision) if label == "pngset" else stream


def stored(data):
    if not 0 < len(data) < 65536:
        raise ValueError("Invalid stored block")
    h = struct.pack("<BHH", 1, len(data), len(data) ^ 65535)
    return wrap("plainz", data, h + data, 0)


def streams():
    cases = {label: {} for label in STREAMS}
    rng = random.Random(SEED)
    suffixes = ("deflate", "gz", "zip", "png")
    for i in range(4):
        raw, codes = fixed(SEED, i)
        for label, suffix in zip(WRAPPERS, suffixes, strict=True):
            cases[label][f"r{i}/view.{suffix}"] = wrap(label, raw, codes, i)
        v = fixed(SEED + 100 + i, 0)
        cases["independent"][f"r{i}/separate.deflate"] = wrap("plainz", *v, i)
        cases["duplicatez"][f"r{i}/same.deflate"] = cases["plainz"]["r0/view.deflate"]
        cases["stored"][f"r{i}/stored.deflate"] = stored(rng.randbytes(57344))
        cases["markers"][f"r{i}/bogus.bin"] = (
            b"\x1f\x8b\x08" + bytes(7) + b"\x07" + rng.randbytes(57344)
        )
    return cases


def folders():
    # Hold the total byte count and concatenation fixed. Vary file count only.
    original = random.Random(SEED + 999).randbytes(FOLDER_BYTES)
    return {
        label: {
            f"record-{j:04d}.bin": original[j * FOLDER_BYTES // n : (j + 1) * FOLDER_BYTES // n]
            for j in range(n)
        }
        for label, n in zip(FOLDERS, COUNTS, strict=True)
    }


def prepare(root, suite):
    from .archive_digests import FILES

    if suite not in GROUPS:
        raise ValueError("Unknown generated suite")
    history_inputs.write(root, streams() if suite == "streams" else folders(), FILES)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=GROUPS)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    prepare(args.destination, args.suite)


if __name__ == "__main__":
    main()
