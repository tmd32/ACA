# Translated runs in ACA 0.28

AC24 targets byte sequences that retain their shape when the absolute values change. A run of 252, 255, 1 followed by 4, 7, 9 can reuse the first three values and add eight modulo 256. Actual encoder matches compete with ordinary copies and literals. Long copies can overlap their own output.

## Use on a stable snapshot

Start with a small independent copy of the files. Keep outputs outside the source. For automatic selection with the native encoder run the following.

```sh
python -m aca plan copies --sample-mib 3 --optimize --goal smallest --deep --save seq-plan.json
python -m aca pack seq.aca copies --plan seq-plan.json -j 4 --pack-memory-mib 2048
python -m aca verify seq.aca
python -m aca restore seq.aca restored --group-workers 4 --memory-mib 512
```

- For an isolated trial use `--structure-feature shifts`. Repeat this option for every other desired feature. Balanced accepts an explicit request. Fast skips it. The default Balanced and Fast lists stay unchanged.
- To target a reader older than 0.28, use an explicit list without `shifts` and apply the [other reader limits](TABLES.md#try-a-stable-snapshot). A normal archive file moves to AC24 only when the writer emits a `shifts_ans` group. A non-seekable internal stream must announce the newest planned signature in advance.
- Compare both the final archive and the restored bytes. Isolating a file can change how its neighbors compress. For `fit`, choose matching features and compatible cuts. Different group boundaries, metadata or shared dictionaries can prevent pairing.

## How the writer chooses a path

The planner looks for repeated five-step differences whose initial bytes differ. It counts a six-byte match only if its even positions and its odd positions both vary. This filters out many interleaved numeric planes. It skips flat windows and samples up to eight windows of 16 KiB from the routing sample. A window contributes when at least `max(16, floor(window_bytes/48))` of its positions match. A multi-file family with unsampled data may defer the decision to packing. No extra source reads are needed then.

The encoder can isolate a member of at least 1 MiB when a majority of the sampled windows in its first block support the pattern. Exact block reuse remains available across the boundary. For groups between 256 KiB and 64 MiB it checks up to three windows again. A single supporting window admits the search. No path or extension selects this method directly.

For each position the search considers previous exact copies, translated repetitions at the last distance, and matching differences along bounded chains in a 2 MiB history. It learns 64 frequent byte values and a permutation per context, then gives recent entries priority. Larger groups use an additional distance history class. The initial context limit is four or sixteen below 2 MiB, sixteen or 48 below 8 MiB, 48 or 128 below 16 MiB, and 128 or 256 on larger groups. The writer tries both limits. For each one it can reprice its parse against the actual event distribution. It compares complete alternatives, choosing the smaller Zstd model at levels 17 and 22. It stores only one set of tables and one payload.

On the same group, equal or larger payloads keep the earlier winner. The size objective takes the smaller validated candidate. In Balanced mode a savings below 7% also requires a measured inverse time no more than 8% above the previous candidate. The writer checks the reconstructed group, including its digest. These are local decisions. They do not promise any size or speed on another file.

Peak encoding memory includes the search tree, a per-position code and the optional AC18 match log. The packing target controls concurrent groups and admits a single group even when it exceeds the target. Set fewer workers or a smaller group size on memory-constrained systems. A reader needs no search tree, learned model file, AI or network. It uses the [AC24 format](FORMAT.md#ac24-translated-byte-runs) and the table stored with each chosen group.

## Measure actual use

`aca_status.native_shift_encoder` and `native_shifts` are independent. The C inverse uses a scalar implementation or a runtime-selected vector path on compatible x86-64 processors. The portable Python inverse reads the same data. A missing encoder leaves conventional choices available.

- `routes.*.shifts` means the search is available. `groups.*.route_trial.shifts.deferred` means the planner left the check to the full pack.
- `shift_files` counts isolated members, including members that ultimately used a different codec.
- `solid_methods.shifts_ans` counts emitted groups. `optimization_trials.shifts` includes attempts and selections. Selected groups contribute compressed model bytes, number of models tried, sum of selected context limits, number of tried and retained repriced paths and bytes saved against the previous group winner. The savings from repricing overlap the gains against conventional candidates.
- `decoder_counts` reports `native_shifts_ans` or `stream_shifts_ans`. Verify both modes when portability matters.

The [public comparison](PUBLIC-0.28.md) keeps pitch, velocity and original MIDI inputs separate. The [offline results](PUBLIC-0.28.html) can filter by restore rate or a maximum number of stored bytes. Input files are excluded from the release.
