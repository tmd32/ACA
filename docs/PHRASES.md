# Text phrases and multilingual UTF-8

ACA 0.21 adds two reversible transforms. One assigns short local codes to frequent UTF-8 characters. The other replaces repeated token sequences with backward copies and entropy-codes the choices. Each group carries its own alphabet or probability tables. Decoding needs no examples, AI model, network service or external dictionary.

This page describes the 0.21 writer. From 0.22, see [updated ranking, timing gates and group boundaries](UNITS.md). The AC18 inverse remains compatible.

## Search changes in 0.27

The reader still uses AC18 for word phrases. The new search lives in the optional encoder. Later archive signatures can also contain the same frames. Check the archive signature when choosing a reader.

### Choose and measure

For a text-heavy snapshot, start with the commands below. Add `--goal smallest --deep` for size or request `phrases` explicitly in a balanced plan. Compare complete archive bytes and the time taken to restore and verify the same input files. Changes in group size, file order or supporting codecs can also affect the result. The [0.27 study](PUBLIC-0.27.md) includes both single files and one folder containing the same bytes.

With `aca_status.native_phrase_candidates`, the writer can retrain the cost model on the first finished phrase sequence. On its next pass it considers two distinct previous copy distances at each position. It can preserve a slightly more expensive distance through literals to reuse it later. Only the winning path goes into the archive. The extra candidate uses the same symbol alphabet, rANS states and distance bounds as before. The choice includes the actual Zstd-compressed table and entropy stream. The original path wins a tie.

The search also applies to eligible ranked streams. For each model it starts with the ordinary parse. For token streams of at least 32 KiB it may cache increasing match lengths and distances in memory for replay. Adjacent lists can share a suffix. The cache is capped at the smaller of 512 MiB and 12 bytes per token byte plus 1,024 bytes. If unavailable or full, the search redoes the traversal. The second path adds a two-byte backpointer per input token byte during its search. Allocation failure for an optional candidate can leave just the original path. The scheduling target allows one job to proceed even when its estimate exceeds the target. Limit concurrent jobs and measure peak usage on the intended machine.

### Reduce full searches on large text

A group of at least 16 MiB on an eligible optimized text route can finish early under the smallest goal. The route must include words and phrases and use the normal text codec pair. An explicit program, shared dictionary or conflicting specialized search bypasses this shortcut.

The writer prices the full raw group and eligible word layouts with Zstd level 6. It requires at least 6% savings against raw and a 0.5% margin to the next layout. It skips this shortcut when raw Zstd already compresses below one eighth of the input. The complete phrase candidate must cost between 60% and 88% of the winning word estimate, at most 76% of the raw estimate and at most 98% of that layout encoded with Zstd 22. It must also decode to the original bytes. Otherwise ordinary search resumes. The thresholds save pack time on some inputs. Skipping a full LZMA2 comparison can miss a smaller archive.

For optimized Fast binary families of at least 128 MiB and multiple files, the starting group size is 24 MiB. This leaves more independent groups to restore. File frames, an explicit group size, single files and smaller families retain their own policy. Later specialized rules can still lower the size. A shorter window can increase compressed bytes.

### Interpret the counters

Look under `optimization_trials.phrases` for selected word-phrase groups. Missing counters count as zero.

| Counter | Meaning |
| --- | --- |
| `repriced_trials` | Additional paths priced on the selected groups. More than one model can run in a group. |
| `repriced_groups` | Groups whose extra path won after table compression. |
| `repriced_saved_bytes` | Bytes saved against the smallest original path across the same models and layout. |
| `screened_groups` | Groups that ended at the early decision above. |
| `raw_control_bytes`, `word_control_bytes` | Sum of raw and selected word Zstd 6 estimates on early exits. |

On early exits `saved_vs_previous_bytes` compares with the Zstd 22 control. On other selections it compares with the earlier ordinary winner. The savings from repricing are already reflected in the selected frame. Avoid adding the counters or treating them as a whole-archive comparison to a previous release. Measure those archives directly.

## Choose a preset

| Goal | Text choices with `--optimize` | Reader cost |
| --- | --- | --- |
| Balanced, the default | Try a UTF-8 frame if the sample qualifies. It must save at least 2% against the ordinary frame. | Zstd plus scalar expansion on selected groups |
| `--goal fast` | Try UTF-8 only if smaller. Compare three alternating pairs of full group decodes including integrity checks. Accept when the candidate median time is at most 104% of the earlier median. | A local estimate, sensitive to machine load |
| `--goal smallest --deep` | Include native phrase search on eligible groups. Try phrase coding of UTF-8 tokens too. Compare complete payloads, including tables. | More encoding time, more working memory and potentially slower reads |
| Balanced with `--structure-feature phrases` | Explicitly try phrases on word, tag and notation streams that can save at least 3%. | Measure the effect on a representative sample |

`--deep` expands the existing search. `--goal smallest` enables the phrase option by default. Fast skips phrase coding even if explicitly requested. An explicit list **replaces** the default features. For example, `--structure-feature utf8 --structure-feature phrases` requests just these two searches. It omits the optimized SQLite, JSON, delimited table and cross-file prediction features.

Use CPython 3.14+ with `compression.zstd` and a matching ACA 0.21 installation. The native extension is optional for restoration. A basic or extended 0.21 extension is needed for phrase **encoding**. The extended build additionally unpacks whole frames in C. Keep the input stable and use new paths outside `copies`.

```sh
python -m aca plan copies --by-extension --sample-mib 3 --optimize --goal smallest --deep --save text-plan.json
python -m aca pack text.aca copies --plan text-plan.json -j 4 --pack-memory-mib 2048
python -m aca verify text.aca
python -m aca restore text.aca recovered --group-workers 4 --memory-mib 512
```

For a quick comparison, repeat on the same copy without `--goal smallest --deep` using fresh output paths. The most useful comparison is complete archive bytes and actual file restoration time. Archive size includes more than compressed payloads.

## What happens to text

A sample of up to 64 KiB screens out ASCII, nulls and mostly invalid text. The full transform accepts well-formed UTF-8 groups of 64 KiB through 64 MiB and at most 65,535 distinct Unicode scalars. It ranks scalars by frequency with code point as a tie-breaker. The 240 one-byte slots always fit the observed ASCII values. The next 3,840 two-byte slots accommodate any remaining two-byte scalars. Other codes use three bytes. Reserving these positions lets the inverse expand the token stream within a single output buffer.

The writer keeps every byte of the selected input. It preserves combining marks, a byte-order mark, spacing, punctuation and newline spelling. In 0.21 a cut inside a multibyte character disqualifies that whole group from scalar coding. A group over 64 MiB also takes another path. For a large multilingual file try `--group-mib 32` and check actual selection counts. A positive sample probe does not guarantee a transform will win.

## How the phrase search works

The writer starts with the best ordinary candidate. For a word, tag or numeric notation winner, it recovers the intermediate word stream. On some mixed printable inputs it also compares eligible word layouts using a lower Zstd level. It considers phrase streams only for token lengths from 96 KiB through 64 MiB. The word path additionally needs a raw group of at least 256 KiB. A selected UTF-8 transform competes first.

A first parse estimates the cost of literals and backward matches up to 512 bytes long. The encoder groups two-byte histories that predict similar next events. A second parse uses those costs to choose between emitting a byte, copying from a new distance and reusing the previous distance. The tables store counts normalized to 9, 10 or 11 bits. Two alternating range asymmetric numeral system (rANS) states encode events and a third encodes distance classes. A separate bit stream carries length and distance remainders. Zstd compresses the model. Only complete, verified improvements are eligible. The encoder's search is bounded and does not guarantee a global minimum.

## Read the results

- `routes[family].utf8` and `.phrases` show the planned attempts. An enabled `utf8` route or a `phrases` route with an available phrase encoder selects AC18 for the archive, even when another method wins every group.
- `solid_methods.utf8_zstd`, `utf8_ans` and `phrases_ans` count actual selections. `optimization_trials.utf8` and `optimization_trials.phrases` give trial counts and selected-group savings against the prior candidate. These counters compare payloads inside the run. They do not compare whole archives from different versions.
- With MCP, check `aca_status.native_utf8_encoder`, `native_phrase_encoder`, `native_utf8`, `native_phrases` and `native_phrase_tokens`. The last three describe direct scalar frames, direct phrase frames and the token-level inverse. Python can read the same format with no ACA extension, at a higher cost.
- The reader verifies lengths, match references, final states, unused bits and digests. The pack and restore memory settings govern scheduling. A single large group can exceed the target. Check actual peak memory before scaling up.

## Reader compatibility

Use 0.21 or later to read AC18. To keep the optimized feature set of 0.20, list the earlier features explicitly and omit both new ones.

```sh
python -m aca plan copies --by-extension --optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers --structure-feature values --structure-feature decimals --structure-feature grids --save prior-plan.json
```

For `fit`, an AC18 input can pair with AC11 through AC17 if both have matching metadata and ordered group identities and neither uses shared dictionary records. If the selected methods all fit the earlier version, the mixed pair keeps the earlier signature. Other existing fit constraints still apply.

See the [wire specification](FORMAT.md#ac18-text-phrases-and-utf-8-codes), [MCP guide](MCP.md#optimized-archives) and [public comparison](PUBLIC-0.21.md).
