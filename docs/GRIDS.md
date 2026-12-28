# Reusing complete rows and exact decimal scales

ACA 0.20 adds two ways to compress repeated structures in JSON, GeoJSON and JSON Lines. A repeated array or object can refer to its first occurrence in the same group. A numeric field can share a decimal scale and use small corrections to reproduce its original digits. Both can be used in the same group. The decoder uses integer operations and data in the archive. No training or external AI is involved in either transform.

## Try it

Use ACA 0.20 or later at both ends. Keep an independent copy and plan on stable input. The paths below must be new and outside the source folder.

```sh
python -m aca plan copies --by-extension --optimize --goal balanced --sample-mib 3 --save grids.json
python -m aca pack archive.aca copies --plan grids.json
python -m aca verify archive.aca
python -m aca restore archive.aca restored
```

- `--optimize` allows all nine structural features. To limit the search to these JSON models, use `--structure-feature grids`. This includes [exact decimals](DECIMALS.md), schema extraction and optimized planning. Add `--structure-feature values` to also try [field dictionaries](VALUES.md).
- A route with `grids=true` sets AC17 for the entire archive, even if the packer later uses earlier group methods. For a 0.19 reader give the planner `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers --structure-feature values --structure-feature decimals`. See the [compatibility table](TABLES.md).
- Use `--goal fast` to limit field trials to Zstd. For a wider search, including LZMA2, choose `--goal smallest --deep`. The choice of group boundaries, candidates and measured restore costs can change the winner.

## Row references

Two counties often trace the same boundary in opposite directions. Whole-file matching can miss that overlap. ACA recognizes each exact coordinate pair independently. If the rows are A, B, C, C, B, A, the last three positions can store the IDs 2, 1, 0. A decreasing run of IDs is cheap to store as differences. Reordering the input is unnecessary.

The key spans the exact bytes emitted by the row template, including its punctuation. Equal numeric values with different spellings are distinct keys. Separators and other unmatched bytes keep their own positions. References can cross file boundaries within a solid group. A reference points directly to an earlier ordinary row. Gaps and copied rows never become sources. A selective restore decodes all required groups and verifies the archive, including unselected members.

The writer indexes rows with at least two fields and at most 4,096 bytes. It stores at most 262,144 keys or 12 MiB of key bytes per scan. It requires 16 or more duplicates covering at least one part in 128 of the group. With an existing decimal candidate, Balanced and Fast also require one part in 16 and check the estimated address cost. An address stream with scattered hits can lose to the original columns. These thresholds affect encoding only.

## Decimal scales and binary fractions

Suppose one column contains `1`, `1.125`, `-0` and `2.50`. A common scale of three fractional digits represents the first three with signed mantissas 1000, 1125 and 0 plus the negative-zero flag. The original text used the shortest of those decimal spellings, so the decoder can drop any new fractional zeros. The last token uses an explicit width to keep its trailing zero. Quotes, exponent spelling, nulls, exceptional tokens and whitespace are preserved. No number has to pass through a binary floating-point conversion.

A different option represents samples close to multiples of `1 / (10^P × 2^S)`. For example, exact eighths of a unit may recur in exported measurements. The encoder estimates the nearest integer grid index and writes an exact correction. The decoder uses the index and correction to recover the original signed digits before formatting. Ordinary decimal predictions and literal storage remain candidates.

## How the writer chooses

1. A bounded probe considers up to 192 KiB from the sample and checks the inverse against the source bytes. A new layout must improve on available controls by more than the larger of 48 bytes and one percent of the control size at Zstd level 6.
2. The group search can reuse an immutable AC16 column encoding when the row layout is identical. A layout that replaces rows with references always rebuilds its columns.
3. The writer requires at least 256 parsed numbers before testing new scales. It ranks candidate binary spacings over four separated runs of up to 64 values, retaining up to two that predict at least half the sample exactly. A shared precision must cover at least half the numeric uses. For columns over 4,096 numbers, Balanced and Fast first rank models on four runs of 384 numbers. Smallest evaluates more full columns.
4. Estimates include the tags, exceptions, reference vector and model parameters. [Full-group screening](DECIMALS.md) may skip expensive controls when a field layout wins at two Zstd levels. The selected field frame is checked against the original bytes. Planning a grid route does not guarantee an AC17 method or an improvement on the previous encoder.

## Inspect the result

| Field | Interpretation |
| --- | --- |
| `routes[family].grids` | Enables the search and sets the minimum reader version. |
| `solid_methods.grids_zstd` or `grids_lzma2` | Counts groups using AC17's new methods. |
| `optimization_trials.grids.row_references` and `copied_row_bytes` | Duplicate rows and the number of original bytes they reproduce. This is not a measure of compressed bytes saved. |
| `grid_columns`, `canonical_columns`, `dyadic_columns` under `optimization_trials.grids` | New numeric columns, columns using shared spelling widths, and columns using binary subdivisions. The latter categories can overlap. |
| `decimal_columns` and `decimal_tokens` in the same section | Includes both AC16 and AC17 numeric fields in selected grid groups. |
| `aca_status.native_grids` and `native_frame_decode` | Availability of the native inverse and direct frame decoding. |

See the [wire definition](FORMAT.md#ac17-grids-and-row-references), [MCP guide](MCP.md), [public experiments](PUBLIC-0.20.md) and [한국어 보고서](PUBLIC-0.20.ko.md). A new archive and a faster reader are separate changes. The fixed-archive comparison runs both readers against the same ACA 0.19 archives.
