"""Generated revision controls with fixed seeds, independent of compression choices."""

from __future__ import annotations

import json
import random
import sqlite3
import struct

NAMES = (
    "records",
    "ledger",
    "catalog",
    "database",
    "blocks",
    "insertions",
    "distinct",
    "duplicate",
)
STRIDE = struct.Struct("<IIIHHQ16s")
SEED = 1729183
SIZE = 768 * 1024
COPIES = 5


def rows(rng, n):
    return [
        (
            i,
            500000 + 7 * i,
            rng.randrange(1 << 29),
            i % 89,
            640 + (i % 90),
            rng.getrandbits(41),
            rng.randbytes(16),
        )
        for i in range(n)
    ]


def revise(base, rng, rev, variable):
    body = bytearray()
    for i, cost, count, kind, scale, mixed, label in base:
        if rev and variable:
            extra = rng.randrange(700)
            if extra == 0:
                continue
            if extra == 1:
                body.extend(rng.randbytes(STRIDE.size))
        if rev and (variable or rng.randrange(5) == 0):
            cost += 2 * rev
            count += rng.randrange(-4, 5)
            scale += rev
        body += STRIDE.pack(i, cost, count & 0xFFFFFFFF, kind, scale, mixed, label)
    return bytes(body)


def documents(rng, labels, rev):
    fields = []
    for i, label in enumerate(labels):
        if rev and (i + 91 * rev) % 263 == 0:
            continue
        record = dict(
            code=label.hex(),
            number=i,
            cost=i * 11 + (rev if i % 7 == 0 else 0),
            tag=f"series/{i % 37:03d}/{i}.dat",
            active=i % 4 != 0,
        )
        fields.append(json.dumps(record, separators=(",", ":")).encode() + b"\n")
    if rev:
        rng.shuffle(fields)
    return b"".join(fields)


def databases(labels, versions):
    con = sqlite3.connect(":memory:")
    try:
        con.execute("PRAGMA page_size=4096")
        con.execute("CREATE TABLE object(id INTEGER PRIMARY KEY,name TEXT,x INTEGER,y INTEGER)")
        con.executemany(
            "INSERT INTO object VALUES(?,?,?,?)",
            ((i, label.hex(), i * 13, i % 89) for i, label in enumerate(labels)),
        )
        con.execute("CREATE INDEX tags ON object(name)")
        for rev in range(versions):
            if rev:
                con.execute("UPDATE object SET x=x+?,y=y-1 WHERE (id+?)%17=0", (rev, rev))
            con.commit()
            yield con.serialize()
    finally:
        con.close()


def binary(base, rng, rev, shuffle):
    if not rev:
        return base
    chunks = []
    for i in range(0, len(base), 2048):
        fragment = bytearray(base[i : i + 2048])
        for _ in range(rng.randint(1, 6)):
            at = rng.randrange(len(fragment) - 3)
            fragment[at : at + 2] = rng.randbytes(2)
        if not shuffle:
            op = rng.randrange(6)
            if op == 0:
                fragment = fragment[rng.randint(1, 16) :]
            elif op == 1:
                fragment += rng.randbytes(rng.randint(1, 16))
        chunks.append(fragment)
    if shuffle:
        rng.shuffle(chunks)
    return b"".join(chunks)


def generate(size=SIZE, versions=COPIES, seed=SEED):
    """Only the defaults form the published controls. Smaller inputs serve unit tests."""
    assert 24576 <= size <= 4 * SIZE and 2 <= versions <= 8
    main = random.Random(seed)
    records = rows(main, size // STRIDE.size)
    labels = [main.randbytes(14) for _ in range(size // 112)]
    base = main.randbytes(size)
    trees = {k: {} for k in NAMES}
    for rev, db in enumerate(databases(labels, versions)):

        def rng(salt, version=rev):
            return random.Random(seed + version * 100 + salt)

        prefix = f"r{rev}/"
        trees["records"][prefix + "data.bin"] = revise(records, rng(3), rev, False)
        trees["ledger"][prefix + "data.bin"] = revise(records, rng(5), rev, True)
        trees["catalog"][prefix + "items.jsonl"] = documents(rng(7), labels, rev)
        trees["database"][prefix + "catalog.db"] = db
        trees["blocks"][prefix + "history.bin"] = binary(base, rng(11), rev, True)
        trees["insertions"][prefix + "history.bin"] = binary(base, rng(13), rev, False)
        trees["distinct"][prefix + "stream.bin"] = rng(17).randbytes(size)
        trees["duplicate"][prefix + "stream.bin"] = base
    return trees
