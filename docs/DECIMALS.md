# Exact decimals in ACA 0.19

AC16 models numbers as signed integers and a record of how each value was written. It can help with sensor exports, long lists of measurements, mixed arrays of dates and prices, and coordinates that repeat at a coarser precision. A reader reconstructs the original bytes locally using the archive alone.

## Try a stable copy

Use matching 0.19 readers and writers or follow the [compatibility table](TABLES.md) for newer versions. In 0.20 an eligible [grid route](GRIDS.md) requires AC17. Keep separate originals and choose fresh paths outside the input tree.

```sh
python -m aca plan copies --by-extension --optimize --goal fast --sample-mib 3 --save plan.json
python -m aca pack points.aca copies --plan plan.json
python -m aca verify points.aca
python -m aca restore points.aca restored
```

- `--structure-feature decimals` activates optimized schema search and exact decimals. Add `--structure-feature values` for [token dictionaries](VALUES.md) in the same group. The full `--optimize` search enables both by default.
- For a 0.18 reader, supply `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers --structure-feature values`.
- In the absence of a grid route, when any route sets `decimals=true`, the entire archive gets the AC16 header. The reader checks that header before decoding groups. Some or all of the groups may ultimately use older methods.

## What is preserved

```json
[
  ["time-A", 43.125000000000003, "17.50", -0.00],
  ["time-B", 43.125000000000010, "16.500", 1.20E-003]
]
```

At a scale of six decimal places the first column of measurements can use the same coarse value, 43,125,000, with corrections 3 and 10 in the original units. The example illustrates the arithmetic. Real encoders wait for repeated rows and a measured size advantage.

For numbers that originated on a binary grid, ACA can try a 24-bit prediction or a decimal rounding step followed by a 53-bit prediction. A correction in the chosen units preserves every last digit. Outside the prediction range the column can carry literal exceptions, or the encoder can keep the original layout. No floating-point conversion is required on either side. A lexeme may include quotes, a signed zero, an exponent with its original capitalization and leading zeros, or a literal such as `null`. The algorithm also keeps whitespace, member order, separators and unmatched text. The format is not a JSON validator.

## How ACA chooses

1. The planner probes up to 192 KiB. The transformed Zstd level 6 sample must beat the available raw, template, table and dictionary controls by more than the larger of 48 bytes or 2% rounded down.
2. For an eligible group, ACA checks object schemas and can regroup matching members, mixed scalar arrays or runs within a flat vector. A candidate lane needs at least 128 usable numbers and 75% numeric coverage. Each modeled mantissa has at most 18 digits and at most 17 fractional places. The optional exponent has at most nine digits.
3. Up to 768 numbers sampled in four runs rank the precision choices. The encoder tries the two best scales on the column. The head and correction can each use direct or differenced codes, unsigned variable lengths, byte planes or a compact code with overflow. Metadata and exceptions count toward the cost.
4. On suitable JSON groups of at least 1 MiB, Fast and adaptive Balanced compare full-group Zstd levels 6 and 12. The field candidates must cover at least 80% of the group and beat every available plain, mapped, template and key control by at least 10% at both levels. Only then can the encoder skip the expensive full-strength control trials. It still verifies the chosen inverse. This screen is a heuristic and can miss a stronger codec choice. A shared dictionary, a custom non-JSON mapping or the Smallest goal keeps the full search.
5. Fast compares close Zstd choices using measured inverse times. Adaptive Balanced measures verified inverses within 12% of the smallest frame. Field comparisons score bytes times relative duration raised to 0.20, including setup and an 8% threshold for timing noise. A quicker frame can be slightly larger. For minimum size, select `--goal smallest --deep`.

## Read a result

| Signal | Interpretation |
|---|---|
| `routes[family].decimals` | The sample justified the search and AC16 or later is required. |
| `solid_methods.decimals_zstd` or `decimals_lzma2` | Groups stored with exact decimal lanes. |
| `optimization_trials.decimals.decimal_columns` and `decimal_tokens` | Columns and numeric uses in selected transformations. |
| `member_layout`, `array_layout`, `vector_layout` | Selected groups that used a fallback scan. |
| `screened_groups` | Real groups for which ACA did skip the expensive controls. A skipped control contributes no estimate of savings against the missing full-strength result. |
| `extra_for_speed_bytes` | Extra bytes accepted over an actual previous frame in a measured comparison. |
| `aca_status.native_decimals` and `native_frame_decode` | C arithmetic support and direct frame decoding support. |

See the [wire definition](FORMAT.md#ac16-exact-json-decimals), [MCP guide](MCP.md) and [public comparison](PUBLIC-0.19.md). Verify your own archives on stable copies. High entropy, very short rows and already-compressed inputs can give little benefit. Costly number formatting may reduce restore throughput even when the archive is much smaller.
