"""Explicit opt-in for building the optional frame decoders. Never run during setup."""

import hashlib
import io
import tarfile
import urllib.request
from pathlib import Path, PurePosixPath

ARCHIVES = (
    (
        "https://github.com/facebook/zstd/releases/download/v1.5.7/zstd-1.5.7.tar.gz",
        "eb33e51f49a15e023950cd7825ca74a4a2b43db8354825ac24fc1b7ee09e6fa3",
    ),
    (
        "https://github.com/ip7z/7zip/releases/download/25.01/7z2501-src.tar.xz",
        "ed087f83ee789c1ea5f39c464c55a5c9d4008deb0efe900814f2df262b82c36e",
    ),
)
SDK = {
    "Compiler.h",
    "Precomp.h",
    "7zTypes.h",
    "CpuArch.h",
    "Lzma2Dec.h",
    "LzmaDec.h",
    "Lzma2Dec.c",
    "LzmaDec.c",
}


def selected(name):
    p = PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts:
        raise ValueError("Invalid source path")
    if p.as_posix() == "zstd-1.5.7/LICENSE":
        return "ZSTD-LICENSE.txt"
    if (
        p.parts[:2] == ("zstd-1.5.7", "lib")
        and p.suffix in {".c", ".h"}
        and (len(p.parts) == 3 or p.parts[2] in {"common", "decompress"})
    ):
        return Path("_vendor", "zstd", *p.parts[2:])
    if p.parent == PurePosixPath("C") and p.name in SDK:
        return Path("_vendor", "sdk", p.name)
    return None


def main():
    root = Path(__file__).resolve().parent
    for url, digest in ARCHIVES:
        with urllib.request.urlopen(url, timeout=90) as response:
            body = response.read(8 * 1024 * 1024)
        if hashlib.sha256(body).hexdigest() != digest:
            raise ValueError("Unexpected source archive")
        with tarfile.open(fileobj=io.BytesIO(body), mode="r:*") as archive:
            for m in archive:
                path = selected(m.name)
                if not path or not m.isfile():
                    continue
                out = root / path
                out.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(m) as source, out.open("xb") as dst:
                    dst.write(source.read())
        print("Verified", url, flush=True)


if __name__ == "__main__":
    main()
