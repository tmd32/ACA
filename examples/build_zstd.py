"""Build an optional direct Zstd benchmark reader in a separate working copy.

Copy this file and bench_zstd.c next to a verified _vendor/zstd tree from
native/fetch_sources.py. Run python build_zstd.py build_ext --inplace there.
"""

from pathlib import Path

from setuptools import Extension, setup


def main():
    codecs = Path("_vendor/zstd")
    if not (codecs / "zstd.h").is_file() or not Path("bench_zstd.c").is_file():
        raise RuntimeError("Use a build copy containing bench_zstd.c and _vendor/zstd")
    sources = [
        str(path)
        for folder in ("common", "decompress")
        for path in sorted((codecs / folder).glob("*.c"))
        if path.stem not in ("pool", "threading")
    ]
    setup(
        name="aca-bench-zstd",
        version="1.0",
        packages=[],
        ext_modules=[
            Extension(
                "aca_bench_zstd",
                ["bench_zstd.c", *sources],
                define_macros=[("ZSTD_DISABLE_ASM", "1"), ("ZSTD_LEGACY_SUPPORT", "0")],
            )
        ],
    )


if __name__ == "__main__":
    main()
