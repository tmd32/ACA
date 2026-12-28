# Signed integer columns in ACA 0.17

AC14 targets runs of signed integers inside SQLite table and index pages. An index leaf may contain thousands of rows whose table records are in a different group. When direct index references are unavailable, an integer column can still predict the next value using only its previous value. Each group is independently decodable.

## Try a snapshot

Use a consistent, offline copy. A database actively receiving writes may need a database-aware snapshot first. ACA reads raw bytes and never executes stored SQL. Keep the original and restore into a fresh path.

```sh
python -m aca plan copies --by-extension --sample-mib 3 --optimize --goal fast --save fast.json
python -m aca pack fast.aca copies --plan fast.json -j 4 --pack-memory-mib 2048
python -m aca verify fast.aca
python -m aca restore fast.aca recovered --memory-mib 512 --group-workers 4
```

The default goal is balanced. For a size comparison, use `--goal smallest --deep` in a second plan. Use new output names for that plan and archive. Compare complete archive sizes and actual file restores. Planning and candidate search can take much longer than decoding.

## Compatibility

| Recipient | Planning features |
|---|---|
| 0.17 or later, all optimized families | `--optimize` |
| 0.17 or later, SQLite only | `--structure-feature integers --structure-feature indexes` |
| 0.17 or later, skip index projection | `--structure-feature integers` |
| 0.16, all 0.16 optimized features | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes` |
| 0.15, optimized records | `--optimize --structure-feature records` |

The feature `integers` implies `records` and optimized planning. A [grid route](GRIDS.md) selects AC17. Otherwise an [exact decimal route](DECIMALS.md) selects AC16. Otherwise, if a [JSON dictionary route](VALUES.md) is present, the archive requires AC15. Otherwise, if a route has `integers=true`, the archive will require an AC14 reader even if the search later selects older group methods. Version 0.17 still reads AC13 and earlier files.

## Selection and restore

1. Keep the usual page, record and [index alternatives](INDEXES.md). Only canonical, fully local cells on supported SQLite leaf pages can enter an integer column.
2. For eligible columns, resolve short values and verified history references. Decline nonminimal signed encodings, values wider than 32 bits and columns with ambiguous dependencies. Unmodeled cells and unsupported pages keep their bytes.
3. Compare a predictor starting at zero with the previous non-NULL value. Signed differences wrap in 32 bits so both extrema round-trip. Small differences use one byte. The two special codes handle NULL and extended differences. No value is rounded.
4. Score the column with Zstd, including its exception bytes. Keep the complete frame only if it beats the earlier record layouts with the same codec. Balanced selection can trade a few bytes across codecs for a faster measured inverse.
5. Both readers reconstruct the original serial types and cell bytes. The native loop keeps one previous integer per numeric column. No model server or SQLite runtime is involved in restoration.

For the exact representation see [AC14](FORMAT.md#ac14-sqlite-signed-integer-columns). See the [public study](PUBLIC-0.17.md) for separate development and holdout results.

## Interpreting the output

| Field | Meaning |
|---|---|
| `routes[family].integers` | The planner allowed integer trials for that SQLite route. |
| `optimization_trials.integers.integer_columns` | Sum of selected numeric columns across groups. |
| `optimization_trials.integers.integer_rows` | Count of coded field positions, including NULLs. A row may contribute several positions. |
| `optimization_trials.integers.direct_columns` | Number of columns using a zero predictor. |
| `solid_methods` | Actual selected methods. AC14 adds `integers_zstd` and `integers_lzma2`. |
| `decoder_counts` | Per-method native or stream counts from verification or restoration. |

Use `aca_status.native_integers` with `native_frame_decode` to check for the accelerated path. Portable restore uses the same format. File digests and frame checks must pass for both.
