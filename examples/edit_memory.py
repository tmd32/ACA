"""Preload verified version archives, including shared dictionaries and predicted blocks.

This benchmark helper takes trusted local fixtures only. The production reader verifies
the entire stream first. Parsing, metadata and dictionary setup precede timing.
Every measured pass performs the full group and patch inverses with SHA-256 checks.
File extents, including exact reuse, are rehashed independently afterwards.
"""

import hashlib
from compression import zstd

from aca.core import BLOCK, require

from . import index_memory


def _preload(reader, source, logical, *, files, layout):
    info = reader.read_archive(source)
    require(
        info["verified"] and info["files"] == files and info["logical_bytes"] == logical,
        "Unexpected version corpus",
    )
    solid = reader.solid
    distant = solid.distant
    banks = {}
    frames = []
    ids = []
    pages = []
    patches = []
    table = solid.dictionaries
    checksum = hashlib.sha256()

    with source.open("rb") as stream:

        def take(n):
            block = solid._exact(stream, n)
            checksum.update(block)
            return block

        magic = take(8)
        require(
            magic in solid.METHOD_LIMIT and solid.METHOD_LIMIT[magic] >= solid.NOTATION_LZMA,
            "Expected an optimized archive",
        )
        while (tag := take(1)) != b"E":
            if tag == b"K":
                number, n, digest = table.HEADER.unpack(take(table.HEADER.size))
                require(
                    number < table.MAX_COUNT and number not in banks and 0 < n <= table.MAX_BYTES,
                    "Unexpected dictionary",
                )
                data = take(n)
                require(hashlib.sha256(data).digest() == digest, "Dictionary changed")
                banks[number] = zstd.ZstdDict(data)
            elif tag == b"M":
                raw, n = solid.PAGE_HEAD.unpack(take(solid.PAGE_HEAD.size))
                require(0 < n <= solid.PAGE + 4096 and 0 < raw <= solid.PAGE, "Unexpected metadata")
                pages.append((stream.tell(), n, raw))
                take(n)
            else:
                require(tag == b"G", "Expected a group")
                idx, n, length, kind, digest = solid.GHEAD.unpack(take(solid.GHEAD.size))
                require(
                    kind <= solid.METHOD_LIMIT[magic] and 0 < length <= n <= solid.LONG_GROUP,
                    "Unexpected group size or method",
                )
                ids.append(idx)
                frames.append((kind, take(length), n, digest))
        require(
            solid._exact(stream, 32) == checksum.digest()
            and not stream.read(1)
            and checksum.hexdigest() == info["stream_sha256"],
            "Changed benchmark file",
        )
        positions = {key: i for i, key in enumerate(ids)}
        require(
            len(banks) == info["dictionary_count"]
            and len(positions) == len(ids) == info["solid_groups"]
            and sum(row[2] for row in frames) == info["decoded_bytes"],
            "Unexpected groups",
        )
        versions = (
            getattr(solid, "MAGIC21", None),
            getattr(solid, "MAGIC22", None),
            getattr(solid, "MAGIC23", None),
            getattr(solid, "MAGIC24", None),
            getattr(solid, "MAGIC25", None),
            getattr(solid, "MAGIC26", None),
        )
        options = {"edits_allowed": True} if magic in versions else {}
        records = []
        for tag, row in solid._records(stream, pages, True, True, **options):
            if tag not in (b"X", b"Y", b"Z"):
                records.append((tag, row))
                continue
            if tag == b"X":
                idx, start, n, width, digest, body = row
                base_size = n
            else:
                idx, start, base_size, n, width, digest, body = row
            require(
                idx in positions
                and 0 < base_size <= BLOCK
                and 0 < n <= BLOCK
                and start + base_size <= frames[positions[idx]][2],
                "Invalid benchmark patch",
            )
            patches.append((tag, positions[idx], start, start + base_size, n, width, digest, body))
            # Negative identifiers are local to this benchmark, never archive IDs.
            ids.append(-len(patches))
            records.append((b"S", (-len(patches), 0, n)))
        require(
            len(patches) == info["predicted_blocks"]
            and sum(p[4] for p in patches) == info["predicted_bytes"],
            "Unexpected patch counts",
        )
        layout(ids, records)

    def decode():
        blocks = [solid.expand(*frame, wide=True, banks=banks) for frame in frames]
        for tag, index, start, stop, n, width, digest, body in patches:
            base = memoryview(blocks[index])[start:stop]
            if tag == b"X":
                target = distant.inverse(base, width, body, digest)
            elif tag == b"Y":
                target = distant.restore_prefix(base, n, body, digest)
            else:
                target = distant.restore_edit(base, n, body, digest)
            blocks.append(target)
        return blocks

    return decode


def prepare(folder, case, key, manifest, old, *, reader_choice):
    return index_memory.prepare(
        folder, case, key, manifest, old, reader_choice=reader_choice, preload=_preload
    )
