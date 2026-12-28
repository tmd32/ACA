# 16-bit data and multilingual text

ACA 0.22 adds an archive-local dictionary for two-byte units and a faster inverse for ACA 0.21 UTF-8 codes. A compatible decoder needs only the archive. It never trains a model or looks up the source data.

This page describes the 0.22 policy. From 0.23, see [sorted alphabets and shorter groups](ALPHABETS.md) and [16-bit grid prediction](SURFACES.md). A reader still accepts existing AC19 frames.

## Run on a stable sample

Use Python 3.14 or later with `compression.zstd`. Keep independent originals and use fresh paths outside `sample`. For a mix of text and binary files, let the planner compare each extension separately.

```sh
python -m aca plan sample --optimize --by-extension --sample-mib 3 --save plan22.json
python -m aca pack sample.aca sample --plan plan22.json -j 4 --pack-memory-mib 2048
python -m aca verify sample.aca
python -m aca restore sample.aca restored --memory-mib 512 --group-workers 4
```

Choose the default balanced goal first. If reading speed matters most, add `--goal fast` to the plan. To spend more time packing, try `--goal smallest --deep` on the same sample. Compare verified restores and total bytes for each complete archive.

## What changes on disk

A sorted array of the byte pairs appears once per selected group. Common pairs get a single byte. Less frequent pairs get two. This can represent both UTF-16 byte orders, unpaired surrogates, embedded zeroes, binary IDs and a final unpaired byte. No byte is converted from one text encoding to another. For a 256-entry alphabet every index takes one byte. For a 1,234-entry alphabet 252 entries take one byte and the others take two. The format specifies [exact bounds and examples](FORMAT.md#ac19-ranked-16-bit-units).

If the sample qualifies for UTF-8, the automatic policy tries the scalar layout first and skips pair ranking. Otherwise a text or binary family of at least 64 KiB may qualify for `units16`. Its probe uses up to 64 KiB of input. It requires at least 4 KiB, a plain level-4 Zstd frame of at least 256 bytes and at least 3% estimated savings on that frame. An ASCII text sample without NULs keeps its existing text codecs. This screen can miss a useful transform when the file starts with a large header. Use a representative sample. A family marked for storage skips the trial.

## How a frame wins

The writer tests each eligible group independently. It keeps the ordinary frame while measuring the dictionary, token stream and compressed payload together. For both `utf8` and `units16` it compares Zstd levels 22, 17 and 16 and a level-6 candidate with minimum match length 6. Fast starts at level 19 in place of 22. Smallest also checks level 19.

| Goal | Acceptance against the ordinary frame |
| --- | --- |
| Balanced | At least 2% smaller, or strictly smaller with a measured decode time at most 90% of the ordinary time |
| Fast | Strictly smaller and measured decode time at most 104% of the ordinary time. If needed, retry level 19 with minimum match length 5, then level 16 |
| Smallest | Strictly smaller. With `phrases` and a native encoder, the writer also compares a full phrase stream including its model |

The timing gate uses three alternating pairs of complete group decodes including SHA-256. The medians reflect current CPU and memory load. Small timing differences can change a plan's winner. They do not guarantee identical speed on other machines or for a full disk restore. A shared dictionary or later global selection can change the final choice. Read `solid_methods` to see what was written.

Automatic ranked groups stay at or below 64 MiB. If you request a larger group explicitly, an oversized group skips ranking. For eligible UTF-8 input the writer moves the 1 MiB read boundary by up to three bytes to keep a character intact. The chunk reuse scanner also respects UTF-8 and two-byte boundaries inside each block. It still preserves truncated or invalid bytes. Exact copies are tested before smaller chunks. A prediction records the actual source offset. Contiguous extents are coalesced within the original file and group, stopping at every patch and at the 1 MiB extent limit. Binary data with an odd header or mixed record widths can be a poor fit for byte-pair ranking.

## Compatibility and telemetry

- A planned `units16` route requires an AC19 header even if the original frame later wins. Use a 0.22 or newer reader. Without this route, [the existing AC18 and earlier rules](TABLES.md#try-a-stable-snapshot) still apply. To target 0.21, pass only its features. Explicit feature lists replace defaults.
- For a narrow test, select `--structure-feature units16`. To try the 16-bit phrase stream too, include `--structure-feature phrases --goal smallest`. To keep SQLite, JSON and distant prediction enabled, use the default list instead.
- In MCP, check `aca_status.structure_features` for `units16`. Check `native_units16_encoder` for fast rank assignment and `native_units16` for direct frame restoration. The latter requires the extended build. The basic build accelerates the inner expansion too. Without either build, Python handles both frame formats. Phrase encoding needs `native_phrase_encoder`.
- Read `routes` for attempts, `optimization_trials` for the measured candidates and `solid_methods` for actual selections. Method 36 appears as `units16_zstd` and 37 as `units16_ans`.
- `fit` accepts AC19 paired with AC11 through AC19 when the metadata and ordered groups agree and no shared dictionary is involved. It keeps the earlier header if all selected methods fit. Aligned and legacy inputs can have different groups. Always verify the output and its header.
