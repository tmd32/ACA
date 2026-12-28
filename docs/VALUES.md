# JSON token dictionaries in ACA 0.18

A [grid route](GRIDS.md) requires AC17. Otherwise a route with [exact decimal fields](DECIMALS.md) requires AC16 and may also include AC15 dictionaries. To request AC15 compatibility on a newer release, exclude `grids` and `decimals` from an explicit list of features.

An AC15 group can store recurring field values once, then refer to them with short codes. The decoder needs the archive and a compatible reader. It never calls an agent, parses a JSON tree or infers a type.

Use this on a stable folder of exports or related JSON records. Keep a separate original and a copy of the reader.

```sh
python -m aca plan copies --by-extension --optimize --goal fast --sample-mib 3 --save plan.json
python -m aca pack exports.aca copies --plan plan.json
python -m aca verify exports.aca
python -m aca restore exports.aca restored
```

Use `--structure-feature values` to request only this search and its required schema and optimization features. To target ACA 0.17, explicitly select `--structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers` with `--optimize`.

## What the encoder compares

Consider the following records. The stored bytes include both spellings of the same numeric value.

```json
[
  {"route":"east","cost":1.00},
  {"route":"west","cost":1e0},
  {"route":"east","cost":1.00}
]
```

This small example illustrates the distinction. The encoder waits for larger runs before spending bytes on a dictionary.

1. A sample of up to 192 KiB tests an entire token layout with Zstd level 6. It must save more than 16 bytes over the active sample controls. They include the raw sample, an available AC10 schema and an applicable table probe. The table probe can itself include structured JSON controls.
2. The encoder scans scalar object templates and retains the original prefixes, values and intervening bytes. For a single repeated schema with uniform separators it may include the separator in the template and store the final object with the literal suffix.
3. If object dictionaries miss or cover less than three quarters of the group, the encoder can regroup individual fields across different key orders or nested objects. Short runs of 2–16 numeric slots inside brackets may share a pattern too. Tokens are treated as byte slices. A match never authorizes reformatting the source.
4. For a column with enough repetition, the encoder tries first-seen order, frequency order and lexicographic order. A code occupies one byte, two separate byte planes, or one byte with an escape and two extra planes for uncommon values. The encoder charges the dictionary, lengths, escapes and code stream before accepting a column. Other columns can keep their earlier representations.
5. The full layout then competes with the previous winning group, including its frame. The fast goal permits only Zstd for a new value layout. The smallest goal can also use LZMA2. The balanced goal considers measured restore cost for closely sized frames. In 0.18 the new frame must be strictly smaller than the selected earlier frame. In 0.19 an eligible JSON group can skip expensive trials after two full-group screens. A smaller field frame can also qualify a slightly larger, faster alternative for a measured comparison. Different plans can still lead to different boundaries and timing decisions.

## Interpreting a result

| Field | Meaning |
|---|---|
| `routes[family].values` | The sampled route can try a token dictionary. This sets AC15 unless a decimal or grid route selects AC16 or AC17. An individual group can still use an earlier method. |
| `solid_methods.values_zstd`, `solid_methods.values_lzma2` | Number of groups actually stored with token dictionaries. |
| `optimization_trials.values.value_columns` | Number of selected dictionary lanes. |
| `optimization_trials.values.dictionary_entries` | Sum of distinct tokens in those lanes. The same token can occur in several dictionaries. |
| `optimization_trials.values.coded_tokens` | Total number of references to those entries. |
| `optimization_trials.values.member_layout` | Groups encoded by individual member or numeric array position, when used. |

The native reader can combine common tokens with their literal prefixes and suffixes in a bounded local cache. The Python path uses offsets inside the same dictionary. Both readers enforce the [wire bounds](FORMAT.md#ac15-json-token-dictionaries). Inspect `aca_status.native_values` and `aca_status.native_frame_decode` over [MCP](MCP.md). The [public study](PUBLIC-0.18.md) separates existing development data from new public inputs.

Nearly unique strings, new identifiers and very short files can gain little. A field can also be predictable from another column. In that case an [AC12 table](TABLES.md) can win. Always check the complete archive size, restore throughput and a byte comparison for your inputs.
