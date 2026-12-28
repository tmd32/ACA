"""Shared input policy and bounded, local-only I/O."""

from __future__ import annotations

import hashlib
import os
import stat
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from threading import Event

MIB = 1024 * 1024
BLOCK = MIB
GROUP_SIZES = (8, 16, 24, 32, 64, 80, 96, 128)
MAX_NAME = 32_768
FAMILIES = {
    "database": "sqlite sqlite3 db db3",
    "text": "json jsonl ndjson log txt csv tsv md xml yaml yml toml sql css html ini js ts py cpp h rs",
    "packed": "zip zst gz xz 7z rar jpg jpeg png webp gif mp3 mp4 mkv ogg flac pdf ucas",
    "numeric": "f32 f64 bin raw rgba32f bgra8 pcm",
    "binary": "",
}
BY_EXT = {e: group for group, words in FAMILIES.items() for e in words.split()}
EXTENSION_GROUPS = frozenset("ext." + ext for ext in BY_EXT) | {"binary"}


class ACAError(ValueError):
    """Expected validation or data-integrity failure."""


class Cancelled(ACAError):
    pass


def require(ok, reason):
    if not ok:
        raise ACAError(reason)


class Monitor:
    def __init__(self, callback: Callable | None = None):
        self.stop = Event()
        self.callback = callback
        self.last = 0.0

    def tick(self, phase, **counts):
        if self.stop.is_set():
            raise Cancelled("Cancelled")
        now = time.monotonic()
        if self.callback and now - self.last >= 0.2:
            self.callback(dict(phase=phase, **counts))
            self.last = now


def parts(name: str) -> list[str]:
    """Require portable relative archive names, including on non-Windows hosts."""
    items = name.split("/")
    for part in items:
        require(
            part
            and part[-1] not in ". "
            and not any(c in '\\:<>"|?*' or ord(c) < 32 for c in part)
            and part.split(".", 1)[0].rstrip(" ").upper() not in _RESERVED,
            "Expected a portable relative path with no traversal or reserved names",
        )
    require(len(name.encode()) <= MAX_NAME, "Path too long")
    return items


_RESERVED = {"CON", "NUL", "AUX", "PRN", "CONIN$", "CONOUT$"} | {
    p + d for p in ["LPT", "COM"] for d in "0123456789¹²³"
}


def linked(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 1024)


def source_roots(sources: list[Path]) -> list[Path]:
    require(0 < len(sources) <= 64, "Select 1 to 64 source directories")
    result = []
    names = set()
    for raw in sources:
        raw = Path(raw)
        require(not linked(raw.lstat()) and raw.is_dir(), "Expected a real directory")
        root = raw.resolve(strict=True)
        parts(root.name)
        require(root.name.casefold() not in names, "Use distinct root folder names")
        require(
            all(not root.is_relative_to(p) and not p.is_relative_to(root) for p in result),
            "Overlapping input roots",
        )
        names.add(root.name.casefold())
        result.append(root)
    return sorted(result, key=lambda r: r.name)


def outside(target: Path, roots: list[Path]):
    require(not os.path.lexists(target), "Destination already exists")
    require(target.parent.is_dir(), "Destination parent must exist")
    dest = target.resolve()
    require(
        not any(dest.is_relative_to(root) for root in roots),
        "Destination must be outside every source",
    )


def stamp(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns


@dataclass(slots=True)
class Entry:
    name: str
    path: Path
    kind: str
    size: int
    mtime: int
    inode: int

    @property
    def group(self):
        return BY_EXT.get(self.path.suffix[1:].lower(), "binary")

    def plan_group(self, by_extension):
        if not by_extension:
            return self.group
        ext = self.path.suffix[1:].lower()
        return "ext." + ext if ext in BY_EXT else "binary"

    def check(self, f):
        current = os.fstat(f.fileno())
        require(
            stat.S_ISREG(current.st_mode)
            and self.size == current.st_size
            and self.mtime == current.st_mtime_ns
            and (not self.inode or current.st_ino == self.inode),
            "Input changed during operation",
        )
        return stamp(current)

    def read(self, offset, count):
        with self.path.open("rb", buffering=0) as f:
            before = self.check(f)
            f.seek(offset)
            data = f.read(count)
            require(len(data) == count and before == self.check(f), "Sample changed during read")
            return data

    def chunks(self):
        with self.path.open("rb") as f:
            before = self.check(f)
            for pos in range(0, self.size, BLOCK):
                n = min(BLOCK, self.size - pos)
                b = f.read(n)
                require(len(b) == n, "Short read")
                yield pos // BLOCK, b
            require(
                before == self.check(f) == stamp(self.path.lstat()), "Input changed during pack"
            )


def walk(roots: list[Path], skip_links: bool) -> Iterator[Entry]:
    stack = [(p, p.name) for p in reversed(roots)]
    while stack:
        directory, prefix = stack.pop()
        st = directory.lstat()
        require(stat.S_ISDIR(st.st_mode) and not linked(st), "Input directory changed")
        yield Entry(prefix, directory, "D", 0, st.st_mtime_ns, st.st_ino)
        with os.scandir(directory) as it:
            siblings = set()
            for item in sorted(it, key=lambda f: f.name):
                folded = item.name.casefold()
                require(folded not in siblings, "Case-insensitive path collision")
                siblings.add(folded)
                name = prefix + "/" + item.name
                parts(name)
                s = item.stat(follow_symlinks=False)
                if linked(s):
                    require(skip_links, "Link or reparse point found. Choose exclusion explicitly.")
                    yield Entry(name, Path(item.path), "L", 0, s.st_mtime_ns, s.st_ino)
                elif stat.S_ISDIR(s.st_mode):
                    stack.append((Path(item.path), name))
                else:
                    require(stat.S_ISREG(s.st_mode), "Special files are unsupported")
                    yield Entry(name, Path(item.path), "F", s.st_size, s.st_mtime_ns, s.st_ino)


class Inventory:
    """The fingerprint binds the plan to sorted names, sizes and modification times."""

    def __init__(self):
        self.digest = hashlib.sha256()
        self.files = self.directories = self.skipped_links = self.logical_bytes = 0

    def add(self, e):
        self.digest.update(f"{e.kind}\0{e.name}\0{e.size}\0{e.mtime}\0".encode())
        if e.kind == "F":
            self.files += 1
            self.logical_bytes += e.size
        elif e.kind == "D":
            self.directories += 1
        else:
            self.skipped_links += 1

    def report(self):
        return dict(
            files=self.files,
            directories=self.directories,
            skipped_links=self.skipped_links,
            logical_bytes=self.logical_bytes,
            inventory_sha256=self.digest.hexdigest(),
        )
