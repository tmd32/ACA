# Reading a large text group in ACA 0.32

One file can fit in a single solid group. Increasing the number of group workers used to leave the other workers idle during decoding. With the extended native module, one spare worker can turn tokens into text as the first worker decodes the rest of the tokens. This can also help an existing archive. No repacking, training or external dictionary is needed.

## Try the same bytes twice

Use a trusted archive and two fresh paths. Install the [extended native reader](../CONTRIBUTING.md#extended-decoder-build). The basic build and a portable installation still support the archive.

```powershell
python -m aca verify articles.aca
python -m aca restore articles.aca recovered1 --decoder auto --group-workers 1 --memory-mib 512
python -m aca restore articles.aca recovered4 --decoder auto --group-workers 4 --memory-mib 512
```

Compare the restored files against the originals. In either result check `verified`. The solid reader reports `pipelined_groups` for groups that actually used the second stage. In `decoder_counts` the corresponding keys start with `native_pipeline_`. A count of zero is normal on small or busy jobs. `max_in_flight` counts groups. One group can use two workers. The cap on group workers excludes I/O threads and the caller.

In MCP use `aca_status` to check `native_word_pipeline` and `native_rank_pipeline`, then compare the same two settings in `aca_restore`. They apply to `aca_verify` as well. Use `decoder="stream"` for an independent stream path. Some inverses can still use native code in that mode.

## Scheduling

* `auto` and `native` can use the helper in a wide solid archive. Supported frame types are word, tagged text, numeric notation, phrases, UTF-8 ranks, 16-bit units and sorted alphabets. The decision concerns existing methods, with the same AC26 ceiling. No flags enter the archive.
* The uncompressed group must reach 1 MiB. The threshold is 512 KiB for phrase frames and word, tagged or notation frames using LZMA2. Ranked symbols keep the full 1 MiB threshold even when the inner layer uses the phrase coder. This is a heuristic to limit the cost of a second thread and a private buffer. Machine load, file contents and core count matter.
* Each selected group gets a worker slot first. Reserve a further slot when file preparation is running alongside the decode. Only remaining slots can assist large groups. Consider groups by decreasing uncompressed size, then decreasing compressed length. A helper costs one more worker. A single worker always uses the ordinary path.
* Allow an extra uncompressed group plus 1 MiB in the scheduling estimate for each helper. Recheck the budget after reading a payload that has additional workspace requirements. `--memory-mib 0` removes this scheduling target. Keep a target on memory-constrained hosts. The estimate excludes interpreter memory, caches and some platform overheads. A lone group can exceed the target. Measure resident memory separately.
* [Fit](OPTIMIZE.md#combine-encodings-for-a-parallel-restore) uses these choices when probing candidates for a parallel restore. Changing the mixture of groups or overlapping file preparation can affect the final assignment. Time the published archive at the intended settings.

## What crosses the thread boundary

A producer decodes the Zstd, LZMA2 or phrase payload into a private history retained for backward references. At intervals of roughly 128 KiB it signals how many bytes the consumer may read. Only the consumer writes the expanded result. For sorted alphabets the consumer reconstructs the table in its own leading space. Publication and waiting use a condition variable and lock. The Windows build uses `_beginthreadex`. Supported Unix and macOS builds use pthreads. Neither worker calls Python while exchanging tokens.

Word expansion can look ahead across several codes or a literal of up to 255 bytes. Each reader waits for enough bytes for its lookahead or the end of the declared stream before proceeding. A split dictionary, incomplete rank, invalid final byte or failed producer cannot yield a partial success. Even on rejection the producer signals completion and joins the helper before releasing the history. If the private buffer or worker cannot be obtained, decoding can retry with the serial implementation. Malformed data still fails. Declared lengths, group digests, archive checks and staged file publication retain their original roles.

There are also changes to the serial reader. The phrase loop processes successive events from its two interleaved lanes and handles the odd tail explicitly. It retains the next entropy table position between reads. The word loop can take the common case with fewer checks of the remaining span. Test a single worker as well as several if you want to distinguish this effect.

## Measuring the effect

The [paired study](PUBLIC-0.32.md) uses one physical archive per profile and data set. For each reader, separate complete file restoration from serial, preloaded memory expansion. The latter omits the helper. Using several workers can also change concurrency between independent groups. Compare **both readers at the same worker count** to interpret this effect.

The [worker experiment](../examples/worker_study.py) holds archive bytes fixed across both readers and worker counts 1, 2 and 4. A third control uses the same 0.32 reader with its set of eligible layouts temporarily emptied in the benchmark process. This isolates overlap within groups while keeping the ordinary group scheduler active. The runner checks the restored tree after each timed operation. See the [interactive results](PUBLIC-0.32.html) and [comparison runner](../examples/compare_pipelines.py). The benchmark data include development cases and earlier regression inputs. They cannot predict the speed of a particular private collection.
