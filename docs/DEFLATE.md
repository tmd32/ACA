# Preserving compressed DEFLATE streams

Two versions of a compressed file may share long sequences of literal bytes and match choices even when their Huffman codes and bit alignment differ. ACA 0.26 can compare those sequences across files in a solid group. This is most useful for related builds, archived exports and repackaged resources. A single unrelated package may give little or no saving.

The input to ACA is the **original package**. Recovery recreates every byte of that package, including timestamps, padding, unusual Huffman choices, checksums, extra fields and bytes after the stream. No AI service, original compressor, matching compression settings, archive extractor or package installer is needed for recovery. Keep the ACA reader and any dependencies needed for the outer codec.

## Try a related set

Use a stable copy of your data. In this example `releases` is a directory of existing package files. Choose fresh output paths outside it.

```sh
aca plan releases --optimize --goal balanced --save balanced.json
aca pack balanced.aca releases --plan balanced.json
aca verify balanced.aca
aca restore balanced.aca restored
```

For a focused size trial run the following with an AC23-capable reader and the native encoder installed.

```sh
aca plan releases --structure-feature deflate --deep --goal smallest --save tokens.json
aca pack tokens.aca releases --plan tokens.json
aca verify tokens.aca --decoder stream
```

An explicit feature list restricts the search. To keep the other default trials, use `--optimize --deep --goal smallest`. For independent file frames, `--file-frames` ends a group at a file boundary. This can lose most of the benefit of comparing releases. Compare whole archives with the same file set and measure restoration on the intended reader. Whole-file deduplication, grouping and control codecs can also change the result.

## What to look for

* In MCP check `aca_status.native_deflate_encoder` and `aca_status.native_deflate`. The first enables search, the second speeds up reconstruction. The Python reader also supports both new methods. Native outer frame acceleration depends on the build.
* A sampled binary or dense family can produce `groups[group].route_trial.deflate.wrapper_hint`. The hint only starts a trial. A route marked `deflate` with the native encoder selects AC23 **even if the final archive contains no token-coded group**. For ACA 0.25 or earlier, specify only the [features the recipient can read](TABLES.md).
* Check `optimization_trials.deflate.tried_groups` for layouts proposed to the frame comparison and `selected_groups` for wins. Missing counters mean zero. Winning groups also report aggregate `blocks`, `payload_bits`, `matches`, `joins`, `transformed_bytes` and `saved_vs_previous_bytes`. This last count is relative to the local control. Use the final archive size for a comparison with a different run.
* `solid_methods.deflate_zstd` counts method 45, and `deflate_lzma2` counts method 46. A group that used ordinary storage, Zstd or an earlier transform can still be part of an AC23 archive.

## How it works

The encoder searches bounded regions for [gzip members](https://www.rfc-editor.org/rfc/rfc1952.html#section-2.3), unencrypted method 8 [ZIP local headers](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT), selected [zlib headers](https://www.rfc-editor.org/rfc/rfc1950.html#section-2.2) and [PNG IDAT chunks](https://www.w3.org/TR/png-3/#11IDAT). For adjacent IDAT chunks it can temporarily move the previous CRC, next length and next marker to the end, preserving all 12 bytes per boundary. The locator can miss streams that straddle groups, use unsupported wrappers or fall outside a probe. A coincidental signature can trigger an unsuccessful trial.

For eligible [DEFLATE blocks](https://www.rfc-editor.org/rfc/rfc1951.html#section-3.2) the native parser reads codes and counts represented bytes to check match distances. It keeps the original headers and exact code lengths. It separates literals, runs, match lengths and distance bytes and records each body's bit interval. Stored blocks and any unselected data remain opaque. The inverse writes original codes directly into these intervals. Neither side needs the expanded payload or an inner file tree. See the [AC23 byte layout](FORMAT.md#ac23-deflate-block-bodies).

Groups are 1 KiB to 64 MiB for this search, with at most 32,768 selected bodies and 65,535 joins. Each selected body spans at least 256 bits. Total selected bits must cover at least 512 bytes and at least the input byte count divided by 40, rounded down. The layout is bounded by three times the group size and 128 MiB. These are layout limits. Temporary buffers and codec workspaces can cost more. Limit concurrent packing with `--pack-memory-mib` and `-j`, and restore work with `--memory-mib` and `--group-workers`. These memory targets are estimates.

The encoder screens the complete layout with Zstd 6, then may try Zstd 19. The smallest goal can also try Zstd 22 and two raw LZMA2 configurations. The candidate must shrink the chosen payload and reproduce the group exactly. Balanced accepts savings of at least 7% directly. For narrower savings it allows up to 8% more measured inverse time. Fast allows up to 2%. The timed tests alternate both decoders and use three checked trials per candidate. Local timings vary and exclude file creation.

## Limits

The token parser is a compression aid. It does not validate a package, its checksums, an embedded signature or any enclosed content. It never uses an inner name as an output path. The reader bounds the layout, checks its structure and verifies every group's SHA-256 before publishing restored files. Handle them with the same care as the originals. See [security and recovery](../SECURITY.md).
