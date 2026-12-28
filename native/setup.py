"""Optional fixed kernels. No rule compiles or loads code."""

import os
from pathlib import Path

from setuptools import Extension, setup

sources = [
    "kernels.c",
    "word_encode.c",
    "word_order.c",
    "phrases.c",
    "shifts.c",
    "mesh.c",
    "midi.c",
    "utf8.c",
    "units16.c",
    "surfaces.c",
    "edits.c",
    "precision.c",
    "deflate.c",
    "alphabets.c",
    "phrase_encode.c",
    "template.c",
    "keys.c",
    "rows.c",
    "signals.c",
    "notation.c",
    "table.c",
]
macros = [("Py_LIMITED_API", "0x030E0000")]
licenses = ["LICENSE"]
thread_flags = []
if os.environ.get("ACA_FRAME_CODECS") == "1":
    sources.append("word_pipe.c")
    if os.name == "posix":
        thread_flags = ["-pthread"]
    zstd = Path("_vendor/zstd")
    sdk = Path("_vendor/sdk")
    if not (zstd / "zstd.h").is_file() or not (sdk / "Lzma2Dec.c").is_file():
        raise RuntimeError("Run native/fetch_sources.py in a clean build copy first.")
    sources.extend(
        str(p)
        for sub in ("common", "decompress")
        for p in sorted((zstd / sub).glob("*.c"))
        if p.stem not in ("pool", "threading")
    )
    sources.extend(str(sdk / name) for name in ("LzmaDec.c", "Lzma2Dec.c"))
    macros.extend(
        [("ACA_FRAME_CODECS", "1"), ("ZSTD_DISABLE_ASM", "1"), ("ZSTD_LEGACY_SUPPORT", "0")]
    )
    licenses.append("ZSTD-LICENSE.txt")

setup(
    name="aca-kernels",
    version="0.33.0",
    python_requires=">=3.14",
    license="MIT",
    license_files=licenses,
    ext_modules=[
        Extension(
            "aca_kernels_v1",
            sources,
            depends=[
                "number_cursor.h",
                "decimal.h",
                "phrase.h",
                "word_pipe.h",
                "rank_reader.h",
                "pair_codes.h",
                "phrase_reader.h",
                "phrase_step.h",
                "shifts.h",
                "mesh_group.h",
                "shift_encode.h",
                "shift_search.h",
                "shift_loop.h",
                "surface_wave.h",
                "x86.h",
            ],
            py_limited_api=True,
            define_macros=macros,
            extra_compile_args=thread_flags,
            extra_link_args=thread_flags,
        )
    ],
    options={"bdist_wheel": {"py_limited_api": "cp314"}},
)
