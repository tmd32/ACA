# ACA 0.9 selection and frame decoders

## Scope

`--auto` writes an ACA8 archive. It implies wide groups and shared dictionary trials. It accepts the existing family overrides. With `--by-extension`, recognized extensions get separate plans. Without it, a general family can contain several formats. Classification uses the sampled bytes in a family, so heterogeneous files can receive the same route. No filename or executable model is needed by the decoder.

`--auto` without `--evolve` enables structure and field inference. With evolution it uses the trained and validated layout or falls back to the plain layout. An explicit store override remains uncompressed for new bytes. The encoder preserves shared chunks, checks the inventory and accounts for the full cost of any stored dictionary. See [ACA8](FORMAT.md#aca8-shared-dictionaries).

## Decisions and evidence

1. Sample up to 384 KiB across at most eight of the already sampled blocks for each family. The leading bytes identify SQLite, JSON, mostly printable text, high-density data or other binary. The default group limits are 32, 32, 128, 16 and 64 MiB respectively. `--group-mib` overrides these limits.
2. Compare Zstd 6, 19, 22 and raw LZMA2 9e. Text, JSON and SQLite also try LZMA2 with `lc=4` and `pb=0`. When a reversible layout applies, test it alongside the plain layout. A candidate must beat storing the input to enter the timed probe. Invert its complete frame three times, check the bytes, and use median inverse nanoseconds including integrity checks.
3. The `smallest` goal minimizes probe size. `fast` minimizes inverse time among probes within 12% of the smallest. `balanced` minimizes stored bytes multiplied by inverse nanoseconds to the power 0.14. This tunable heuristic treats approximately a 9.25% saving as sufficient to accept twice the inverse time. Measured timing and machine load can change a route. Planning speed excludes the initial search.
4. Save a bounded set of codec names in `routes`. Apart from fast mode, include Zstd 22 for compressible data. Balanced Zstd plans also retain level 19, with long-distance matching above 8 MiB. Deep or smallest plans include LZMA2 candidates. If no probe compresses, a full group may still benefit from Zstd 19. Every full group competes with storage. For a near tie between actual encoded candidates, repeat an inverse on the group and apply the objective within a 1% size band for balanced mode or 12% for fast mode. Dictionary trials also have to repay the dictionary record before commit. A sampled winner can lose on real input.
5. Report the actual winning levels and filters in `chosen_codecs`. The group tag and inverse tile descriptors are enough to recover the data. ACA 0.8 can read the result. The packer can need multiple GiB, especially for 128 MiB groups with level 22 and LZMA2. Use `-j 1` or smaller groups on constrained machines.

## Restore

- `--decoder auto` dispatches from the stored frame kind and the optional C module. Zstd frames have a checked window and must be exactly one stream. A bounded header scan determines raw LZMA2 output size before allocation. The decoder checks the end marker, exact input consumption and decoded byte count. Both codecs release the GIL during expansion.
- The direct path can reuse its output as decoder history. A mapped layout needs space for its intermediate representation. If that estimate exceeds the memory target and the stream path uses less space, automatic mode streams instead. Mapped Zstd frames of unknown content size also fall back to streaming. An invalid frame or digest raises an error. The reader never retries damaged content with a looser parser.
- `--decoder stream` uses incremental frame decoding. Available inverse kernels still apply. `--decoder native` requires ACA7 or ACA8 and the extended C module. It fails when a compressed group requires streaming. The original Python fallback can restore the entire archive without this module.
- Up to four groups are queued by default. ACA 0.10 supports a configurable limit of one to eight. Files covered by a single extent can use three additional write workers when a group has at least 96 such files. Version 0.11 permits seven additional writers for 384 single-extent files. Version 0.12 permits up to fifteen and can prepare directories while decoding. See the [compact cost model](COMPACT.md#cost-model-in-012) for the balanced ACA9 objective. File ranges with multiple owners stay on the normal path. Publication requires complete output, valid paths, verified group and archive digests and a stable archive stamp. The soft `memory_mib` limit is separate from an extracted byte limit or a measured peak process working set.

## Optional build

The core uses CPython 3.14+ with `compression.zstd` and `lzma`. A basic `python -m pip install ./native` builds the standalone layout kernels including byte lanes and binary regions. For the extended build, use a clean build checkout and a C compiler. The following explicit step downloads the two pinned upstream sources, checks their SHA-256 values, and extracts only the required decoder sources and headers. Package installation and restore never fetch source code.

```powershell
python native/fetch_sources.py
$env:ACA_FRAME_CODECS = "1"
python -m pip wheel ./native --no-deps --wheel-dir dist
```

On a POSIX shell run `ACA_FRAME_CODECS=1 python -m pip wheel ./native --no-deps --wheel-dir dist` after fetching. Install the resulting wheel in the ACA environment. Check `python -c "import aca_kernels_v1 as k; print(hasattr(k, 'frame_decode'))"` or `aca_status.native_frame_decode`. When a prebuilt extended wheel is available, no separate codec installation is required.

The extended wheel statically compiles the decompression portion of [Zstandard 1.5.7](https://github.com/facebook/zstd/releases/tag/v1.5.7) and includes its [BSD license](https://github.com/facebook/zstd/blob/v1.5.7/LICENSE). It also compiles Igor Pavlov's public-domain [LZMA2 decoder](https://github.com/ip7z/7zip/blob/25.01/C/Lzma2Dec.c) and [LZMA decoder](https://github.com/ip7z/7zip/blob/25.01/C/LzmaDec.c) from [7-Zip 25.01](https://github.com/ip7z/7zip/releases/tag/25.01). The ACA code remains MIT licensed. External decoder sources and public benchmark inputs are excluded from the source distribution.
