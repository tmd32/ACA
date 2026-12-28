# Context-based word ordering in ACA 0.31

ACA can assign two-byte codes to words that occur in similar surroundings. The dictionary in the archive already determines what a code means. Reordering it can make the prefix bytes easier to predict without changing a single instruction in the reader. It does cost extra encoding time.

## Run it

Use an offline copy of your files. Build the [native extension](../CONTRIBUTING.md) to enable the word order trial. The basic and extended builds both provide it. Give each run fresh output paths outside the input directory.

```powershell
python -m aca --version
python -m aca plan articles --optimize --goal smallest --deep --save plan31.json
python -m aca pack articles.aca articles --plan plan31.json -j 4 --pack-memory-mib 2048
python -m aca verify articles.aca
python -m aca restore articles.aca recovered --group-workers 4 --memory-mib 512
```

For the same sample, try `--goal balanced` and a separate plan with `--goal fast`. Balanced measures both candidates locally. Fast skips the vocabulary trial. All three goals can consider a file boundary when grouping optimized long-range text. Time extraction and compare the actual archive sizes before choosing a plan for a larger collection. No reader calls an AI service or needs a model file.

## Two decisions

### A boundary between unrelated files

A long-range group can end partway through the next file. That cuts the file between two dictionaries. At the first block of a large file, the writer may close an open group while retaining the global deduplication index.

This check applies only to optimized, long-range text routes with word processing. It respects explicit file frames and sub-group split settings. A candidate must fit in a fresh group. Its first block must fit in the open group while the complete file would exceed the space left. Both the existing buffer and the next file must be at least one quarter of the group capacity and at least 2 MiB. The writer compares the new block's content signature with equal-sized samples at both ends of the existing buffer. If both scores fall below 2, it closes the group.

A split is a heuristic. It can lose matches or add another frame header. No full second archive is built to evaluate this decision. `boundary_splits` counts these early boundaries separately from normal capacity limits. It does not estimate savings.

### Word codes inside an existing frame

This comparison follows the ordinary transforms and precedes the final cross-file edit comparison. It operates on the leading candidate only. Supported layouts are a word stream, tagged text, notation and their existing AC18 phrase representations.

1. Skip a group under 1 MiB, a frame under 8 KiB, a vocabulary under 512 words or a token stream under 256 KiB. An unavailable native encoder also skips the trial.
2. Read the bounded intermediate stream. Preserve codes 0–63 and all words using a three-byte code. Reassign at most 22,528 dictionary entries. Every remapped word still takes exactly two bytes.
3. Count the preceding and following tokens independently, using 128 categories for each side. Common single-byte word IDs have individual categories. Less frequent codes share bins. Other categories describe punctuation, case markers, digits, spaces and literal escapes.
4. Recursively split the vocabulary on a multiple of 256. At each split, estimate smoothed left and right context distributions, score each word by their log likelihood ratio and sort three times. Within one code prefix, prefer frequent words and break ties by old ID.
5. Rewrite dictionary entries and code references together. Preserve literal bytes, case markers and the outer layout. Re-encode with the same codec, including the complete phrase model if present. Compare actual payload lengths. Keep the incumbent on ties.
6. Smallest verifies the inverse before retaining a smaller frame. Balanced also checks three alternating timed pairs that include SHA-256. The new median must be at most 1.05 times the previous median. Scheduler load affects this guard. It cannot promise the same speed on another machine.

The native ranking tables occupy less than 24 MiB. For a possible trial the pack scheduler adds 24 MiB plus a group-sized token buffer to its estimate. Other transforms, file caches, thread stacks and the interpreter also consume memory. `--pack-memory-mib` is a scheduling target.

## Interpreting results

In the MCP status, `native_word_order` reports encoder support. Pass `optimize=true` for planning. There is no new entry in `features`. Look in `optimization_trials.word_order` after packing.

| Field | Meaning |
| --- | --- |
| `tried_groups` | Groups with an actual alternative payload |
| `selected_groups` | Groups that retain the reordered payload after selection |
| `speed_rejected` | Smaller alternatives rejected by the speed check |
| `phrase_groups` | Retained alternatives stored with the phrase codec |
| `words` | Sum of complete vocabulary sizes across retained groups |
| `saved_vs_original_order_bytes` | Bytes saved against the same groups with their original word order |

An absent counter represents zero. Phrase savings and word order savings can cover the same bytes. Do not add them. Use final archive lengths for comparisons across versions.

A different word order is valid in all supported versions of each method. The highest format remains AC26. A 0.30 reader can open output from 0.31 directly. Older readers still require compatible methods. See [format limits](FORMAT.md), [feature selection](TABLES.md) and the [measurement protocol](PUBLIC-0.31.md).
