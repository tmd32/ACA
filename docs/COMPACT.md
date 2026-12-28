# ACA 0.12 compact archives

[Format](FORMAT.md#aca9-word-groups) · [Native build](AUTO.md#optional-build) · [0.12 benchmark](PUBLIC-0.12.md) · [0.11 benchmark](PUBLIC-0.11.md) · [0.10 benchmark](PUBLIC-0.10.md)

## Choose a profile

`--compact` enables automatic routing and writes ACA9. The decoder needs ACA 0.10 or newer and no training data. Keep using `--auto` alone for ACA8 readers. ACA9 accepts ordinary group types in addition to the word frames.

1. Plan on a stable copy. For text the balanced route normally tests a plain Zstd 22 frame and a competing frame with the vocabulary inside. The early decision below can skip the plain level 22 trial. When `--deep` or `--goal smallest` is active, it tests plain Zstd 22 and LZMA2 with text settings, and tries the word representation with the latter. Structural alternatives and dictionary repayment still apply. The fast objective skips word trials.
2. Count recurring ASCII words in the actual group. Only the first 524,288 distinct spellings enter the bounded frequency table. Up to 48,000 common entries receive short codes. Within each band below the top 64 words, spelling order clusters related words. Each vocabulary is stored once inside its own compressed frame. Capitalization and single spaces between words are reversible. Other scripts, punctuation and binary tails remain lossless.
3. Keep a word candidate only when it saves bytes including the table. A short sample may pick a different winner from a full group. The method targets repeated ASCII vocabulary. On mixed languages, source code and small files it may provide little benefit. File names and corpus-specific vocabulary are never built into the decoder.
4. Check `chosen_codecs` and `decoder_counts` for the actual path. In the extended module, frame expansion writes into the end of the output allocation and the inverse proceeds from the front. A short-prefix table accelerates common sequences on groups of at least 1 MiB. A checked scalar path handles long terms, escapes and the tail. An unread suffix is copied if needed to prevent overlap. The standard Python path can restore the same data using more time and workspace.

```sh
python -m aca plan copies --compact --by-extension --evolve 3 --sample-mib 3 --save a.json
python -m aca pack a.aca copies --plan a.json
python -m aca plan copies --compact --by-extension --evolve 3 --sample-mib 3 --deep --goal smallest --save b.json
python -m aca pack b.aca copies --plan b.json
python -m aca fit --pair a.aca b.aca chosen.aca --max-bytes 300000000
python -m aca verify chosen.aca
python -m aca restore chosen.aca recovered --memory-mib 512
```

## Cost model in 0.12

The default `--compact --goal balanced` path estimates candidate sizes and inverse costs on each family. Existing plans without `setup_ns_mib` keep the earlier selection behavior. New plans require 0.12, while the emitted ACA9 archives remain readable by 0.10 and 0.11.

1. Measure the median of three verified inverse times per sampled frame. For a probe of P bytes in a family of N bytes, `estimated_bytes` extrapolates payload bytes by N/P. `estimated_ns` scales the inverse time by the same factor and adds a file handling estimate. These values rank individual candidates. They exclude final deduplication, path metadata, cache effects and the actual parallel schedule. The bounded sample can miss long-distance structure. The solid trial includes more of the sample and can choose another codec.
2. Reuse timings of the first checked read from at least eight files of 128 KiB or less, when the family average is also at most 128 KiB. The median is capped at 10 ms. Multiply by the file count and divide by a conservative concurrency estimate of 1, 4 or 8 at thresholds of 96 and 384 files. Store the result per MiB in `setup_ns_mib` with a cap of 10^12. With insufficient data the term is zero. The planner writes no calibration files. Opening a source file is only a proxy for creating an output file.
3. At pack time compare the shortest actual frame per distinct inverse within 12% of the minimum for SQLite and JSON, or 2% elsewhere. Time three verified expansions in alternating order when at least two survive. Minimize bytes times relative estimated time raised to 0.10. A larger frame needs at least an 8% predicted time advantage before it can win. A dictionary still has to repay its own storage. The word shortcut still applies. Inspect `cost_trials` for groups timed, distinct candidates, extra bytes and the sum of median inverse time saved against the smallest eligible frame. An empty object means no timed comparison was needed.
4. SQLite keeps an 8 MiB ceiling. With N bytes above 8 MiB, divide the family across 4 × ceil(N / 32 MiB) groups and round each target up to a 64 KiB boundary. Use the target only from 3 through 7 MiB. A block crossing the chosen `split_kib` boundary can use two spans. Full block reuse is tested first. The aligned layout stays independent of timing for matching balanced and Deep plans. A forced group limit or `--file-frames` disables splitting. Deduplication and heterogeneous input can shift the final distribution. The `lzma2-page64` candidate uses a page-tuned LZMA2 encoder with a 64-byte nice match length.
5. When there are at least 32 directories or files needing pre-creation in total, a restore with multiple group workers and at least one group can schedule preparation alongside expansion. `parallel_setup` records that scheduling choice. Validate all members first, create parents before children and wait for the complete staged layout before writing any ranges. The shared I/O pool permits up to 15 extra workers for large batches of single-extent files, or 11 when setup work exceeds one quarter of those files. Other eligible batches use three. Pending jobs finish before cleanup, including on cancellation or an I/O error.

See [the public comparison](PUBLIC-0.12.md) for the actual sizes and full restore times. The following section records the earlier policy for comparison.

## Encoder decisions in 0.11

- The optional native word encoder duplicates the Python tokenizer, folding, frequency order and tie rules. It releases the GIL and bounds vocabulary growth and hash probes. A table collision exceeding the probe limit retries in Python. The 0.10 reader already understands the bytes it emits.
- Balanced word groups of at least 16 MiB can skip plain Zstd 22 when they have no layout program or shared dictionary and only Zstd 22 is enabled. A combined sample of three 1 MiB pieces from the start, middle and end must save at least 2% after word coding at Zstd 6. The full word-coded level 22 frame must then beat the full plain level 6 control by at least 10%. Otherwise both strong candidates compete. This heuristic can miss a smaller plain frame. Deep and smallest retain their full trials. The `word_shortcuts` counter measures how often the shortcut won.
- Compact SQLite routes outside the fast goal use 8 MiB groups unless the plan requests another size. The new `lzma2-page` trial uses raw LZMA2 with four literal context bits and one position bit. For 8 MiB balanced groups with a Zstd candidate, LZMA2 must save at least 12% over the smallest Zstd frame. The codec settings are stored in the LZMA2 frame. Explicit 32 MiB groups preserve the older default SQLite boundary.
- A 96 MiB group option permits more parallelism on some text inputs at the cost of less shared history. Keep group settings equal when fitting. Only the archive is portable across 0.10 and 0.11. A plan using new sizes or codec names needs 0.11.
- A reader can decode a frame while hashing it in physical order. The archive checksum and all group hashes remain mandatory before publication. Up to seven additional writers serve batches of at least 384 single-extent files. Smaller batches of at least 96 use at most three. Other extents retain their existing owners.

## Reader concurrency

`verify` and `restore` accept `--group-workers 1` through `--group-workers 8` on ACA6–9. The default remains four. On a machine with spare cores and memory, try `python -m aca restore chosen.aca recovered8 --group-workers 8 --memory-mib 1280`. The limit applies to independent groups. If only one group exists, more workers cannot split it. Compare `max_in_flight`, elapsed time and peak working set on your own files. File writers can use additional threads. One group always runs even if it exceeds the soft workspace target. Larger targets can raise memory usage substantially.

A restore reuses one unbuffered output handle when at least two groups each cover one continuous range of the same selected file and they cannot all be queued at once. A lock keeps each seek and write together. The decoder checks the group digest before writing and waits for all workers before closing the handle. The `shared_output` field records this choice. Multi-file groups and scattered references keep independent handles.

A Windows sharing or access error on final directory publication can be transient. Version 0.11 retries that rename up to five times with 385 ms total scheduled delay. It checks the source stamp, staging directory identity, cancellation and destination vacancy before trying again. The `publish_retries` result counts retries. A persistent error still fails the operation.

## Fitting two encodings

Each `--pair` has two complete inputs and one new output. Repeat it for a combined limit over up to 64 pairs. All files must be under stable local directories. The example uses a 300 MB upper bound. Both complete input archives and the staged results consume disk space while fitting. Use a single profile to avoid this extra cost when the cap is optional.

Both inputs of a pair must verify and have identical compressed manifest pages, group order, raw lengths and group digests. The current fitter requires archives without stored K dictionaries. Matching routes, deduplication settings and unchanged source trees help ensure matching boundaries. If a pair is incompatible or the cap cannot be met, the command stops. See [publication constraints](../SECURITY.md).

For every nonidentical pair of frames, `fit` times three verified inverses of each in alternating order. It minimizes the sum of median inverse times, subject to an exact byte budget including all container overhead. Equal frames add no decision cost. A dynamic program discards dominated size/time states. If the frontier exceeds 2,048 states it subsamples while retaining both extremes and reports `frontier_thinned=true`. The minimum-size choice is preserved. Probe costs exclude file writes, contention and group scheduling. Actual end-to-end speed can differ. Selection never uses measured restore times from the later comparison.

The resulting .aca files can be copied and restored individually. Keep independent originals. `fit` never overwrites its inputs or removes them. The local MCP server offers single-pair fitting using `aca_fit` in write mode.
