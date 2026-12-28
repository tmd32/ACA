# ACA 0.15 column selection

ACA can compress repeated delimited rows and JSON objects as columns. Every selected group carries the field streams and the numbers needed to reverse its predictors. Extraction is local and independent of the plan, source files, network and AI.

## Try a stable snapshot

Use separate paths for data, plans, archives and restored output. Keep an independent copy of the original.

```sh
python -m aca plan copies --structure-feature tables --by-extension --sample-mib 3 --save plan15.json
python -m aca pack project.aca copies --plan plan15.json -j 4 --pack-memory-mib 2048
python -m aca verify project.aca
python -m aca restore project.aca recovered --memory-mib 512 --group-workers 4
```

Start with the default Balanced goal. For a Zstd-only table search, Fast also works. To try LZMA2 at extra encode and decode cost, add `--deep --goal smallest` when planning. A plan's sample limit applies to planning. Packing scans the entire supplied input. The memory options limit concurrent work using estimates. Leave room for the source inventory, dictionaries, temporary objects and OS caches.

| Recipient | Plan options |
| --- | --- |
| 0.30 or later | `--optimize` for eighteen features including [binary glTF](MESH.md) and [MIDI](MIDI.md), plus native phrase and [translated copy](SHIFTS.md) search with `--goal smallest` |
| 0.29 | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers --structure-feature values --structure-feature decimals --structure-feature grids --structure-feature utf8 --structure-feature units16 --structure-feature surfaces --structure-feature alphabets --structure-feature edits --structure-feature precision --structure-feature deflate --structure-feature mesh`. Add `--structure-feature phrases` for native phrase search and `--structure-feature shifts` for translated copies. |
| 0.28 | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers --structure-feature values --structure-feature decimals --structure-feature grids --structure-feature utf8 --structure-feature units16 --structure-feature surfaces --structure-feature alphabets --structure-feature edits --structure-feature precision --structure-feature deflate`. Add `--structure-feature phrases` for native phrase search and `--structure-feature shifts` for translated copies. |
| 0.26 or 0.27 | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers --structure-feature values --structure-feature decimals --structure-feature grids --structure-feature utf8 --structure-feature units16 --structure-feature surfaces --structure-feature alphabets --structure-feature edits --structure-feature precision --structure-feature deflate`. Add `--structure-feature phrases` for native phrase search. |
| 0.25 or later | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers --structure-feature values --structure-feature decimals --structure-feature grids --structure-feature utf8 --structure-feature units16 --structure-feature surfaces --structure-feature alphabets --structure-feature edits --structure-feature precision`. Add `--structure-feature phrases` for native phrase search. |
| 0.24 or later | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers --structure-feature values --structure-feature decimals --structure-feature grids --structure-feature utf8 --structure-feature units16 --structure-feature surfaces --structure-feature alphabets --structure-feature edits`. Add `--structure-feature phrases` for native phrase search. |
| 0.23 or later | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers --structure-feature values --structure-feature decimals --structure-feature grids --structure-feature utf8 --structure-feature units16 --structure-feature surfaces --structure-feature alphabets`. Add `--structure-feature phrases` for native phrase search. |
| 0.22 or later | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers --structure-feature values --structure-feature decimals --structure-feature grids --structure-feature utf8 --structure-feature units16`. Add `--structure-feature phrases` for native phrase search. |
| 0.21 or later | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers --structure-feature values --structure-feature decimals --structure-feature grids --structure-feature utf8`. Add `--structure-feature phrases` for native phrase search. |
| 0.20 or later | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers --structure-feature values --structure-feature decimals --structure-feature grids` |
| 0.19 or later | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers --structure-feature values --structure-feature decimals` |
| 0.18 or later | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers --structure-feature values` |
| 0.17 or later | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers` |
| 0.16 or later | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes` |
| 0.15 or later | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables` |
| 0.15 or later, only the new structural feature | `--structure-feature tables` |
| 0.14 or later, keep AC11 | `--optimize --structure-feature records --structure-feature schema --structure-feature predict` |
| 0.13 or later, keep AC10 | `--structural` |

The [0.27 phrase search](PHRASES.md#search-changes-in-027) does not raise the reader requirement. Choose the earliest reader that supports the archive signature.

The extended 0.32 decoder can use [a second worker inside a group](PIPELINES.md). This works with existing word, phrase, UTF-8, 16-bit and sorted alphabet layouts. The reader selects the path at restore time. Inspect `pipelined_groups` in the result.

With an ACA 0.31 writer, [word ordering](WORD-ORDER.md) and automatic text group boundaries work with the same reader versions as the original groups. A reader at 0.30 or later accepts all methods selected by 0.31.

With regular file output a selected [MIDI group](MIDI.md) promotes the archive to AC26. Otherwise a selected [geometry group](MESH.md) promotes the archive to AC25. Otherwise the first `shifts_ans` group promotes the archive to AC24. A planned route by itself can leave an earlier signature. Without a selected MIDI, geometry or shift group, a [DEFLATE route with native search](DEFLATE.md) selects AC23. Otherwise a [numeric route with native search](PRECISION.md) selects AC22. Otherwise an [edit route with native search](EDITS.md) selects AC21. Otherwise an [alphabet route](ALPHABETS.md) or a [surface route with a native encoder](SURFACES.md) selects AC20. Otherwise a [16-bit unit route](UNITS.md) selects AC19. Otherwise a [UTF-8 route or a phrase route with a native encoder](PHRASES.md) selects AC18. Otherwise a [grid route](GRIDS.md) selects AC17. Otherwise an [exact decimal route](DECIMALS.md) selects AC16. Otherwise a [JSON dictionary route](VALUES.md) selects AC15. Otherwise a [SQLite integer route](INTEGERS.md) selects AC14. Without one, a [SQLite index route](INDEXES.md) selects AC13. Otherwise a table route selects the AC12 archive header, even when its individual groups end up using conventional codecs. Other optimized plans still emit AC11. ACA 0.15 reads older formats. For fast native table decoding use the matching extension with the optional frame codecs enabled. A missing extension selects a portable inverse with the same bounds. The performance difference can be large. Verify reader support with [MCP](MCP.md#optimized-archives).

## How the encoder decides

1. **Detect a record layout.** Use at most 128 KiB of the routing sample for detection. The detector considers comma, tab, semicolon, vertical bar and unit separator, with LF or CRLF. Quoted fields can include the separator or doubled quotes. Repeated scalar leaf objects with 2–31 values can occur in JSONL, an array or a larger document. Objects are recognized by lexical spans. The detector can start after a clipped token.
2. **Measure a bounded trial.** Compare at most 192 KiB using the same Zstd level 6. For JSON, include the existing template and key transforms. For other eligible inputs, also try applicable vocabulary and text layouts before selecting columns. Require at least 10% fewer bytes than the best measured control. The routing sample can join nonadjacent blocks. Its result can differ from the file prefix. SQLite, dense data, forced store, a larger explicit group size or missing `tables` bypass this route.
3. **Make independent groups.** Each table group is at most 8 MiB. Detect its layout again. At least 24 usable rows have to cover 75% of the bytes for delimited data or 60% for JSON. A NUL anywhere in the full group disables this transform. Preserve partial lines, headers, inconsistent records and unmatched punctuation as literal spans. No text decoding or JSON serialization occurs. The method does not validate source syntax.
4. **Try field encodings.** Compare literals, constants, fixed widths, up to 256 distinct byte strings and fixed-point numbers. A second arrangement can separate interleaved categories into at most 32 partitions. A row-order stream puts the original rows and literal gaps back in place. JSON uses alternating literal keys and scalar spans, including unmodified escape sequences.
5. **Compare complete frames.** Compress each viable arrangement, including order information, model descriptors and exceptions. Keep the conventional candidate available. Balanced can measure verified inverses on close candidates. A selected table frame is expanded and compared to its original bytes before use. The archive pays for its full set of headers and hashes. A local win does not guarantee the smallest archive across different grouping strategies.

## Exact numeric models

A representable column has a fixed decimal convention, up to 18 digits and at most one exceptional spelling of up to 128 bytes. The encoder can retain double quotes, decimal commas and fixed leading zeros. Inconsistent formatting, exponents and negative zero can be stored through exceptions or literal layouts. No floating-point conversion is required.

- Divide representable integers by a shared exact factor. Try values, first differences and second differences with byte planes.
- For related numeric columns, fit a bounded integer slope and offset from earlier columns. The decoder adds an exact residual to each fixed-point prediction. Negative predictions round toward minus infinity.
- A prior text column can identify a device, station or another category. Use its bytes to select a bounded history slot. Predict the last value in that slot and store the difference. Collisions affect compression only. All state starts fresh at each partition.
- For rare wide values, saturate the main byte stream at 255 and write excesses in two short byte planes. Other columns retain ordinary byte planes.

Only models that reduce the local measured cost are offered to the final full-group competition. The integer predictor never reads future fields. A missing value emits exactly its saved spelling and leaves its difference history unchanged. See the [wire format](FORMAT.md#ac12-columns) for the complete decoder contract and bounds.

## Check the evidence

In the plan inspect `groups[family].route_trial.table` and `routes[family].kind`. In the pack result, `optimization_trials.table` reports `tried_groups`, `selected_groups`, `rows`, `object_rows`, `partitioned_rows` and the counts of field modes actually selected. Column counts are summed over groups and partitions. A sparse column can also use another predictor. JSON `fields` includes literal spans. `saved_vs_previous_bytes` compares group payloads with the local fallback and excludes changes to group boundaries.

Check `decoder_counts` on restore and compare all names, lengths and SHA-256 values against the originals. The [public comparison](PUBLIC-0.15.md) separates development inputs from two additional fixtures, includes disk and in-memory timings and shows the effect of the individual transforms. See also the [Korean report](PUBLIC-0.15.ko.md).
