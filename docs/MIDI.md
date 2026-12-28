# MIDI channel events in ACA 0.30

ACA looks for repeated channel messages, separates their fields and tries small predictors before the ordinary entropy codec. The decoder can recover a file byte for byte without a MIDI library, synthesizer, AI model or network connection. Its inputs are the archive and a compatible ACA reader.

## Run on a stable copy

Put the input in `performances` and choose unused output paths outside it. See the [native build instructions](../CONTRIBUTING.md) for encoder support. A portable Python installation can restore an AC26 archive.

```powershell
python -m aca --version
python -m aca plan performances --optimize --goal smallest --deep --save plan30.json
python -m aca pack performances.aca performances --plan plan30.json -j 4 --pack-memory-mib 2048
python -m aca verify performances.aca
python -m aca restore performances.aca recovered --group-workers 4 --memory-mib 512
```

For a quicker restore, try `--goal balanced` and `--goal fast` with fresh plans and outputs. To test the event transform in isolation, use `--optimize --structure-feature midi`. For older installations select a [compatible feature set](TABLES.md#try-a-stable-snapshot). The encoder still compares the enabled feature with its ordinary candidates.

## What the transform preserves

A [Standard MIDI File](https://midi.org/standard-midi-files) carries event timing and messages. Some encodings sound the same and have different bytes. For example, a writer can use a note-on message at zero velocity to end a note. A status byte can be omitted under running status. The AC26 tag keeps both distinctions. Timing bytes retain their original variable-width spelling.

The writer searches for complete `MTrk` regions within a group. It keeps headers, lengths, surrounding data, meta events and system messages in literal ranges. It may use just a valid prefix of channel events and leave a malformed remainder untouched. It never needs to decide whether a whole file would play. A matching byte sequence in another file is safe to try because the inverse is checked against the original.

1. The first scan counts eligible events, literal gaps and field lengths. It rejects groups outside 1 KiB through 64 MiB, fewer than 32 events, under 5% byte coverage or more than 65,536 runs.
2. A second scan writes eight columns plus the gaps. The input to both scans is one immutable byte string. Predictors reset at each discontinuity. The buffer cannot exceed the [AC26 layout bounds](FORMAT.md#ac26-midi-channel-events).
3. A start may store pitch and velocity differences from the last start on the same channel. An end may identify a position in the channel's list of active keys. The list holds up to 128 entries, including duplicate keys. An unmatched end uses a literal key. If a list is full the next start leaves the list unchanged.
4. During restoration the reader consumes explicit counts and columns, inserts the untouched bytes and verifies the reconstructed group. A group has no state inherited from another group.

## Selection

| Mode | Representation |
| --- | --- |
| 0 | Event columns without prediction |
| 1 | Active key lists |
| 3 | Lists and predicted start keys |
| 7 | Lists and predicted start keys and velocities |

Fast tries modes 3 and 0. Balanced and the size goal try 3, 1, 7 and 0. The writer skips repeated column bodies. Candidates use Zstd at 6, 19 and 22. The size goal can also use two raw LZMA2 settings. This search can take much longer than decoding.

Only a strictly smaller frame can replace the previous group candidate. Fast and Balanced time three checked decodes of each competing group with alternating order. They allow a median time up to 1.02 and 1.08 times the previous candidate respectively. If the smallest candidate fails, an available smaller unpredicted split gets a separate timing trial. The size goal requires a verified round trip and chooses by length. These local comparisons cannot guarantee a particular archive size or end-to-end extraction time.

A winning event group selects AC26 on ordinary seekable outputs. Other groups in the same archive may use earlier methods. A nonseekable writer reserves the required signature from its plan. A header is never changed after publishing.

## Inspect decisions

- In MCP, `aca_status.native_midi_encoder` reports the split kernel and `native_midi` reports the inverse. The full native path also needs native frame decoding.
- A planned `midi` route is a sample-based hint. Read `solid_methods.midi_zstd` and `solid_methods.midi_lzma2` in the pack result for actual selections.
- `optimization_trials.midi` counts groups attempted and selected. Its event, prediction, layout and saving counters cover selected groups. `simpler_groups` records a successful retry without the note list.
- `saved_vs_previous_bytes` compares the selected frame to the incumbent within that group. Whole archives can change grouping and metadata too. Compare actual output lengths on the same input.

## Reproduce a reader comparison

```powershell
python -m examples.compare_groove_readers performances/example.mid --mode 3 --rounds 9
```

Use a complete file with enough channel events. This runs the same precomputed columns through both the Python and C inverses. It reports input and layout hashes, all timings after two warmups and median throughput. Every result must match the original bytes. The timer excludes entropy decoding, checksums, file I/O and the byte comparison. The [public study](PUBLIC-0.30.md) measures complete archives and separates framed streams from 1,150 individual files.

Short, mostly textual or compressed MIDI data may have little eligible content. Group boundaries can split a track. The writer can leave a group on its previous route. Keep original files until independent verification and extraction are complete.
