# Compressing short alphabets and ranked streams

A short text can spend a large fraction of its compressed size listing the characters it uses. ACA 0.23 keeps short codes for common characters, orders the dictionary within equal-width bands, and codes the gaps between adjacent entries. A separate stream carries the remapped ranks. No trained model, encoding declaration or external dictionary is needed to restore this layout.

## A small example

Suppose the frequency order of three UTF-8 scalars is `한`, `가`, `각`. Sorting the band produces `가` (U+AC00), `각` (U+AC01), `한` (U+D55C). The old ranks 0, 1, 2 become 2, 0, 1. The first gap is 44,032, the next is 0 and the last is 10,586. Every original rank still uses one byte. When a larger dictionary spans multiple code lengths, sorting restarts at each width boundary. Each band holds at most 512 entries.

For two-byte units, the writer also measures both byte orders of the side table. It records the cheaper order. Both directions preserve arbitrary units, unpaired UTF-16 surrogates, zeroes, byte-order marks and the last unmatched byte. For UTF-8, the scalar route requires valid UTF-8. No Unicode normalization takes place.

## Run a comparison

Use new archive and destination paths. Keep the original files intact throughout the run.

```sh
python -m aca plan sample --optimize --goal smallest --deep --by-extension --save ranks.json
python -m aca pack ranks.aca sample --plan ranks.json -j 4 --pack-memory-mib 2048
python -m aca verify ranks.aca
python -m aca restore ranks.aca decoded --memory-mib 512 --group-workers 4
```

For a speed check, compare a separate plan using `--goal fast`. Keep the same source and count the archive header and file metadata in both measurements. See [public results](PUBLIC-0.23.md) for separate UTF-8 and UTF-16 comparisons on paired text.

## How the writer chooses

- The default optimized search considers ranked streams from 8 KiB through 64 MiB. A UTF-8 probe has priority over a two-byte probe. On two-byte data the probe can also price a gap table and compressed rank stream when an ordinary table looks too costly.
- With at least 32 symbols, the sorted candidate competes against the original [AC18](PHRASES.md) or [AC19](UNITS.md) dictionary. For token streams over 8 MiB, require at least one symbol per 2,048 bytes using integer division. Without the native permutation kernel the trial is limited to token streams of at most 1 MiB or at most 240 distinct symbols.
- The packing cost includes the entire side table, either raw or compressed with Zstd level 17. The writer compares the same Zstd variants as [the original ranked layout](UNITS.md#how-a-frame-wins). A tie keeps the older ranking. Balanced, Fast and Smallest retain the same acceptance rules against the ordinary candidate.
- Smallest with `phrases` can also try a rank-specific model. The route needs at least 96 KiB of input and the rank stream needs at least 48 KiB. The model can pool rare contexts and split frequent preceding rank pairs. The compressed map and probability tables count toward its size. This trial can save bytes at the cost of a slower inverse.
- A short ASCII file, already compressed data or a nearly uniform distribution of pairs may see no gain. An AC20 header can appear even if all groups use earlier methods.

## Compatibility

A planned `alphabets` route requires an ACA 0.23 reader. For ACA 0.22 compatibility omit both `alphabets` and `surfaces` from the explicit [feature list](TABLES.md#try-a-stable-snapshot). Selecting `--structure-feature alphabets` alone enables both `utf8` and `units16`. Include one of the two to constrain the search. Explicit feature lists replace defaults.

In MCP, read `aca_status.native_remap_ranks` for fast permutations, `native_ranked_encoder` for the specialized phrase encoder and `native_alphabets` for full-frame decoding. The [wire format](FORMAT.md#ac20-fitted-grids-and-sorted-alphabets) calls methods 39 and 40 `alphabets_zstd` and `alphabets_ans`. Read `solid_methods` for actual winners and `optimization_trials` for the candidates. Both methods have portable readers. The extended native decoder checks lengths and places the tokens at the end of the output buffer and expands them toward the front without overwriting unread bytes.
