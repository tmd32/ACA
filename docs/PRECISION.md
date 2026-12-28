# Exact numeric arrays

ACA 0.25 adds the `precision` feature for binary arrays. The encoder tests 32-bit and 64-bit layouts, including both byte orders and interleaved channels. All arithmetic uses the input bits. Decimal and binary scale transforms are reversible even if a guess about the data type is wrong. No tolerance, floating-point normalization or learned weights enter the decoder.

## Try a stable sample

Choose an input directory called `fields` and keep the plan, archive and restore destination outside it. Use the matching ACA native extension when packing. The basic and extended editions both provide the search.

```sh
python -m aca plan fields --optimize --deep --goal smallest --sample-mib 3 --save fields.json
python -m aca pack fields.aca fields --plan fields.json -j 4
python -m aca verify fields.aca
python -m aca restore fields.aca recovered --group-workers 4 --memory-mib 512
```

The sample budget applies to planning. Packing still reads every selected file. To isolate numeric search, set `--structure-feature precision` on the plan command. For a comparison on the same input, use the [0.24 feature list](TABLES.md#try-a-stable-snapshot) and different output names. Compare complete archive sizes, then time restoration to fresh destinations. Keep originals until a byte comparison has succeeded.

With MCP, check `aca_status.native_precision_encoder` and `aca_status.native_precision`. Set `optimize=true` or pass `features=["precision"]` to request the search. The packer derives the coefficients and tables. An agent can choose the feature set and goal using plan evidence without sending a file to a model or supplying executable code. See [MCP](MCP.md) and the [ACA skill](../.agents/skills/aca/SKILL.md).

## Read a plan

A numeric trial requires at least 16 KiB. The planner checks eligible binary or dense groups, subject to the UTF-8 and explicit size choices. It examines the beginning and, for larger inputs, an interior window. If neither suggests a transform, a third window near the end can reveal data behind padding. A missing `precision` route can also indicate a missing native extension.

Inspect `groups[group].route_trial.precision`. The leading sample records the word width, byte order, phase, predicted lag, channel count and coding. A scale may appear as `decimal_places` or `binary_exponent`. These are hypotheses about the bits. For example, binary exponent −13 means the encoder can pair selected integer patterns with their exact multiples of 1/8192. The inverse restores unaligned bytes and every exceptional bit pattern, including signed zeros and NaN payloads.

On stable single-file input the default group limit falls to 8 MiB. For inputs from 4 MiB up to 32 MiB the planner can create smaller groups for parallel recovery. It keeps the longer window when a dictionary-based candidate would store less than an estimated 512 KiB per piece. A caller's explicit group limit takes precedence. Numeric groups cannot exceed 64 MiB. Splitting a stream changes context and can change both size and the best method.

## How prediction works

1. Rank candidate widths, alignments and scales. A frequent raw pattern can be factored into a bitmap and the remaining active words.
2. Predict active words with XOR, modular differences, separable grid differences, a fixed center or a line fitted to each channel. A rotation can expose low-order zeros. The search uses bounded samples and tests selected models on the whole group.
3. Compare byte planes compressed with Zstd, a four-state rANS model over leading bits, and Zstd over leading symbols. The latter two preserve every remaining bit in a separate suffix. The writer can separate interleaved channels before Zstd.
4. Challenge the current complete group winner. Smallest keeps a smaller payload. Balanced can accept a saving of at least 3% or check a smaller change against timed recovery. Fast requires a measured inverse within 2% of the incumbent. These local tests include a digest. They do not guarantee an end-to-end speed or size improvement.

The reader reverses the stored steps without repeating the search. The C reader uses SSE2 where available and a scalar fallback. The portable Python reader shares the format and has a different cost, especially for large rANS groups. Use the extended build for measurements of production throughput.

## What was actually stored

| Location in pack results | Interpretation |
| --- | --- |
| `solid_methods.precision_zstd` | Groups using byte planes, method 42 |
| `solid_methods.precision_ans` | Groups using the frequency table, method 43 |
| `solid_methods.precision_heads` | Groups using compressed upper symbols, method 44 |
| `optimization_trials.precision.tried_groups` | Groups with at least one complete candidate |
| `selected_groups` | Numeric groups retained in the archive |
| `saved_vs_previous_bytes` | Sum of improvements over the incumbent within winning groups |
| `binary_groups` and `decimal_groups` | Selected groups using a reversible scale |
| `masked_groups` and `channel_groups` | Selected groups with a frequent pattern or separated lanes |
| `linear_groups`, `strided_groups` and `grid_groups` | Selected prediction families |

The shorter names in the last five rows belong to `optimization_trials.precision`. A missing counter means zero. Several properties can apply to the same group. `saved_vs_previous_bytes` excludes changes in grouping and metadata. It cannot replace a comparison of full archives.

An eligible `precision` route and the native encoder select AC22 before any group winner is known. Readers need ACA 0.25 or newer even if all numeric trials lose. For older readers, use a nonempty explicit feature list that excludes `precision` and any other unsupported feature. Ordinary AC21 and earlier archives remain readable. See the [wire format](FORMAT.md#ac22-exact-numeric-fields), [field study](PUBLIC-0.25.md) and [raw results](results/public-0.25.json).
