"""Generate versioned fixtures without project files or network access."""

import random
import sqlite3
import struct
from pathlib import Path

from aca.core import MIB

CASES = ("snapshots", "shifted", "arrays", "motion", "sqlite", "independent")


def fixtures(root: Path, seed=2027):
    rng = random.Random(seed)
    page = rng.randbytes(4 * MIB)
    for i in range(4):
        folder = root / "snapshots" / f"v{i}"
        folder.mkdir(parents=True)
        image = bytearray(page)
        image[3200:7296] = rng.randbytes(4096)
        (folder / "sample.db").write_bytes(image)
        (folder / "samples.f32").write_bytes(bytes(range(256)) * 4096)
        (folder / "events.jsonl").write_bytes(b'{"event":"ok"}\n' * 16384)
        noise = root / "independent" / f"v{i}"
        noise.mkdir(parents=True)
        (noise / "noise.bin").write_bytes(rng.randbytes(4 * MIB))
        shifted = root / "shifted" / f"v{i}"
        shifted.mkdir(parents=True)
        for f in folder.iterdir():
            (shifted / f.name).write_bytes(
                (b"x" * i if f.suffix == ".db" else b"") + f.read_bytes()
            )
    (root / "arrays").mkdir()
    rng = random.Random(seed - 1207)
    values = bytearray(16 * MIB)
    values[::4] = rng.randbytes(4 * MIB)
    values[1::4] = rng.randbytes(4 * MIB)
    (root / "arrays" / "signals.bin").write_bytes(values)
    # Six slowly changing integer channels with independent velocity and jitter.
    (root / "motion").mkdir()
    record = struct.Struct("<6H")
    buf = bytearray(6 * MIB)
    state = [rng.randrange(65536) for _ in range(6)]
    velocity = [rng.randint(-60, 60) for _ in range(6)]
    for pos in range(0, len(buf), record.size):
        if not pos % 3072:
            velocity = [rng.randint(-60, 60) for _ in range(6)]
        noise = rng.getrandbits(12)
        for j, v in enumerate(velocity):
            state[j] = (state[j] + v + (noise & 3) - 2) & 65535
            noise >>= 2
        record.pack_into(buf, pos, *state)
    (root / "motion" / "trace.bin").write_bytes(buf)
    # Real SQLite storage, synthetic row content. Close before archiving.
    (root / "sqlite").mkdir()
    latest = root / "sqlite" / "v0.db"
    db = sqlite3.connect(latest)
    try:
        db.execute("CREATE TABLE events(id INTEGER PRIMARY KEY, category TEXT, packet BLOB)")
        db.executemany(
            "INSERT INTO events VALUES(?,?,?)",
            ((i, f"channel_{i % 73}", rng.randbytes(180)) for i in range(16384)),
        )
        db.commit()
        for i in range(1, 4):
            db.execute(
                "UPDATE events SET packet=? WHERE id BETWEEN ? AND ?",
                (rng.randbytes(180), i * 1200, i * 1200 + 3),
            )
            db.commit()
            dest = sqlite3.connect(root / "sqlite" / f"v{i}.db")
            try:
                db.backup(dest)
            finally:
                dest.close()
    finally:
        db.close()
