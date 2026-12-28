# Predicting 16-bit grids

An elevation tile often holds smooth slopes interrupted by cliffs, water and missing samples. Repeating a single difference rule over the whole file leaves patterns in the prediction errors. ACA 0.23 fits a local predictor during packing. It stores ten signed bytes of coefficients in each winning group. The reader performs integer operations and restores all bits, including sentinel values, the byte order and incomplete words.

## Try a stable copy

Use a local copy of raw two-byte samples with unchanged row order. Keep the input outside any output path. Set up [the native kernels](../CONTRIBUTING.md#extended-decoder-build) to enable the writer.

```sh
python -m aca plan sample --optimize --sample-mib 3 --by-extension --save terrain.json
python -m aca pack terrain.aca sample --plan terrain.json -j 4 --pack-memory-mib 2048
python -m aca verify terrain.aca
python -m aca restore terrain.aca restored --group-workers 4 --memory-mib 512
```

Find `surfaces=true` in the plan's route and `surfaces_ans` in the archive's `solid_methods`. A route permits the attempt. The method count indicates which groups the writer kept. The [public trials](PUBLIC-0.23.md) compare complete archives, file output and in-memory restoration.

For an isolated trial, use `--structure-feature surfaces`. An explicit feature list replaces the default list. Keep `--optimize` alone when also testing tables, text and cross-file reuse. Add `--goal smallest --deep` to explore more predictors. For a speed-sensitive reader, compare the fast goal on the actual target.

## Detection and fitting

1. The planner looks for two-dimensional mean, gradient or median predictions in up to three independent windows. It tests byte order, one-byte input phase and widths from 16 through 4,096 samples. A binary or dense family must contain at least 64 KiB, permit compression and pass the screen.
2. The writer checks up to seven windows per group. The winning width and phase need at least one third of the votes from all windows. Groups are independent, so a wrong width can only affect compression. Automatic groups are at most 8 MiB. For ordinary inputs from 4 to under 32 MiB the planner aims for four similar cuts at multiples of 64 KiB. Explicit group limits and file boundaries take precedence.
3. At most 4,096 interior positions suggest a signed or centered representation. A weighted least-squares fit downweights outliers over six steps. Nine free coefficients are rounded to units of 1/64. The tenth makes their sum exactly one in that scale, so a constant interior predicts itself. The fit is dropped when the sample has too few usable differences or a coefficient needs more than a signed byte.
4. The writer predicts from the two preceding rows and two samples to the left. Groups of eight errors share a probability table chosen from earlier error magnitudes. Four interleaved rANS states carry common errors. Large errors also store the low bits directly. [Method 38](FORMAT.md#ac20-fitted-grids-and-sorted-alphabets) specifies the exact arithmetic.

## Selection and limitations

All ordinary trials include the complete surface header and frequency tables. Smallest also checks fixed stencils and keeps a smaller payload. Fast needs a smaller payload with a median inverse time no more than 102% of its competitor. Balanced accepts savings of at least 5% or a smaller result within 110% of the competitor's time. Timed trials alternate two checked decodes three times each. A short timing check is sensitive to load.

Balanced has one early exit for groups of at least 1 MiB with grid evidence, no shared dictionary and no phrase route. The fitted frame must be smaller than half the source. It must also save at least 13% over full-group Zstd controls at levels 6 and 12, including the applicable grid, mapping and ranking alternatives. This can skip a more expensive candidate that would compress further. Check `screened_groups` in the optimization results and compare Smallest when storage matters more than pack time.

The planner can miss layouts with a long header, varying stride, three-byte samples, interleaved channels or too much noise. ACA does not decode an image format or discard low bits. A different family boundary can change the winning group size. Use the final byte count and hash-checked restore rate.

## Portability

- A surface route with a native encoder selects AC20 before any groups are written. Use ACA 0.23 or later to read it. A Python-only reader can restore all groups. A Python-only writer skips this feature. In MCP check `aca_status.native_surfaces_encoder` and `native_surfaces`.
- The native reader uses SSE2 where available and a scalar path elsewhere. A portable implementation is in [surfaces.py](../aca/surfaces.py). Neither reader needs model weights, training data or an external service.
- The hard group maximum is 64 MiB. The restore scheduler counts two source-sized buffers for the direct path or three for the portable path, twice the stored size and 4 MiB of scratch space. This is an admission estimate. Track resident memory separately when testing a machine with a strict limit.
