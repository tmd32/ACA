# Structural compression in ACA 0.13

`--structural` is opt-in. It enables the compact planner and writes AC10, even when every new candidate loses. Restore and verification work with the archive and a compatible reader. A model, a live database and a reference tree are unnecessary. Keep originals separately and use an offline, stable source. ACA does not capture a consistent online database snapshot.

Use `--structure-feature records`, `--structure-feature schema` or `--structure-feature predict` to constrain a run. Repeat the option to combine features. Plans with `features` unset or empty keep the older formats. Options and their descriptions are also available through [MCP](MCP.md). Existing ACA9 archives are readable. Keep the same format, manifest and group boundaries on both sides of `fit`. As before, archives with active K dictionaries cannot be fitted.

## SQLite leaf cells

The encoder reads the [SQLite on-disk format](https://www.sqlite.org/fileformat2.html#b_tree_pages) directly. Detection starts with the file marker and a supported page width. For table and index leaf pages the encoder walks cell pointers in physical order. It decodes bounded varints, accounts for the rowid where present and checks each [record header and serial type](https://www.sqlite.org/fileformat2.html#record_format) against the available span. Compatible cells share a template keyed by leaf type, column count and rowid width. Each slot contains original bytes from a length, rowid, header, serial type or field. Some short fixed-width columns use reversible modular differences.

A target record must fit on the page and have at most 60 fields. Unrecognized pages, gaps, interior cells, overflow tails, free space and unsuccessful parses stay in literal runs. This is a byte transform. It neither runs SQL nor follows page pointers into other files. Mixed page sizes, partial blocks, reserved tails, or earlier deduplication can reduce coverage. Always verify the original bytes.

## JSON shape sharing

The scanner recognizes innermost objects with 2–128 scalar properties. It skips quoted braces, honors escapes and retains the exact key order, punctuation, whitespace, duplicates and original value spelling. A shape consists of the literal fragments around the values. Three occurrences in the same group are needed. Multiple files in one group can use a single shape. A template does not span group boundaries.

The dictionary considers up to 8,192 shapes using a bounded candidate key budget. At most 255 templates and 4,096 lanes, including the gap lane, enter a stream. The literal part of a JSON shape is at most 16 KiB. Objects above 1 MiB, unmatched content and rare shapes stay literal. An unsigned decimal lane can use differences only when every token has the canonical 32-bit spelling and a probe saves bytes. Signed, padded, floating-point and exponent spellings retain the original bytes.

## Full group competition

SQLite and JSON candidates are limited to 64 MiB input per group and two million selected rows. A minimum of three rows and 5% byte coverage is required by the encoder. Templates, sizes, gaps and values are compressed together. The encoder compares the complete result with the current regular candidate. It times close alternatives in balanced mode, checks the selected template inverse against the original and still considers a shared Zstd dictionary. `template_trials` distinguishes detected rows from rows in selected groups. `saved_vs_regular_bytes` compares selected payloads to the local regular candidates. Actual archive savings require a separate control.

The C module implements the same bounded reconstruction as Python. It is strongly recommended for dense tables. `decoder_counts` distinguishes native and portable paths. The normal decoder checks the group hash before writing.

## Matching distant files

For each independently represented block of at least 8 KiB the encoder indexes 16 staggered eight-byte anchors, family and length. The index keeps at most 16,384 recent entries, each referring to an input range. The encoder considers at most two candidates with three matching anchors from other files and closed groups. It re-reads those original ranges and checks their hashes. There is no residual chain. The decoder uses the existing group while it is in memory.

The encoder XORs aligned bytes, probes 15 stripe widths on up to 32 KiB and compares the best sampled transpose with the untransposed residual on the complete block. The selected Zstd record with metadata must cost at most 70% of a standalone Zstd 6 probe. The reference and residual must reproduce the current input hash. This proxy cannot guarantee a smaller whole archive. Near matches within an open group stay with the regular codec. Unequal lengths, shifts that break the anchors, multi-span bases and blocks beyond the bounded index can miss the optimization.

`predictions.max_distance_bytes` is the distance between logical input block starts in encoder order, before compression. `predictions.metadata_bytes` counts complete X records before page compression. Predictions consume up to 32 MiB of metadata or 8,192 patches per archive. After either cap, other blocks use regular storage. Selective restore verifies all groups and predicted outputs while creating only selected members.

See the [format](FORMAT.md), [measurements](PUBLIC-0.13.md) and [reproduction script](../examples/compare_structural.py).
