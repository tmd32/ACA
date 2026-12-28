# Lossless binary glTF in ACA 0.29

ACA can use the vertex data and triangle connectivity inside a GLB while preserving the **entire file**. A bytewise restore includes padding, unknown chunks, unusual floating-point bit patterns, compressed images and the original JSON spelling. There is no conversion to a new scene and no quantization.

## Try a snapshot

Put the original files in a read-only directory named `scenes`. Choose fresh output paths outside that directory. Build the [optional native kernels](../native/setup.py) for encoding. Both the standalone Python reader and the native reader support these archives.

```powershell
python -m aca --version
python -m aca plan scenes --optimize --goal smallest --deep --save plan29.json
python -m aca pack scenes.aca scenes --plan plan29.json -j 4 --pack-memory-mib 2048
python -m aca verify scenes.aca
python -m aca restore scenes.aca restored --group-workers 4 --memory-mib 512
```

For a lower restore cost, start with `--optimize --goal balanced`. Try `--goal fast` to tighten the speed test. Restrict the trial to geometry with `--structure-feature mesh`. Compare the final file sizes and verified restore times on the target machine. The [public study](PUBLIC-0.29.md) reports complete GLBs and separate results for all seven files in one folder.

## How the writer decides

1. Look for a binary glTF 2.0 signature in sampled bytes. A filename does not trigger the filter. Inspect only bounded JSON chunks and an embedded BIN chunk. Treat the metadata as hints. Never request external URIs, load an extension, invoke a viewer or unpack an image.
2. Locate disjoint arrays. Preserve interleaved rows including padding. Shared blocks, content-defined chunks and prediction can remove bytes before group compression. Translate consecutive surviving ranges from file to group offsets. Keep straddling row bytes in the opaque tail. Use connectivity only when the entire index array and the dependent array are still available together.
3. Compare original byte order, byte planes, XOR, first and second differences, and scalar index models. A repeated record can become a table entry with a narrow ID. Require complete byte equality before merging records. The index models can encode the next number, a recent reference, a short change or a previous triangle endpoint.
4. For eligible attributes, traverse the original triangle sequence and predict from previously seen vertices. An edge with a known opposite vertex enables a parallelogram prediction. An optional variant aligns the binary32 exponents before summing. It uses integer operations, so subnormals and rounding modes cannot change the prediction. A full residual preserves the original word, even for a NaN. It writes each reconstructed word to its original vertex, including vertices omitted from the mesh.
5. Include the directory, the unmodified bytes and every auxiliary array when comparing complete compressed frames. A larger candidate loses. Deep compares Zstd and LZMA2. If both geometry and DEFLATE are enabled, it can also group the geometry directory with the original DEFLATE tokens of embedded PNGs. The other goals can try this combination when DEFLATE already won the ordinary comparison. Only a further reduction in the complete frame justifies the second inverse. Restoration recreates the compressed image bytes directly. The other profiles also time alternate checked inverses. If traversal is too slow, try simpler record filters or only the scalar arrays. The speed screen uses three local medians and a tolerance of 2% for Fast or 8% for Balanced. These local checks cannot guarantee end-to-end speed on another machine.

The public [glTF 2.0 specification](https://github.com/KhronosGroup/glTF/blob/main/specification/2.0/Specification.adoc) defines the input container. The [AC25 wire format](FORMAT.md#ac25-binary-gltf-and-fixed-record-filters) defines the inverse independently. There are no archive instructions for arbitrary code or learned inference.

## Inspect the result

- `aca_status.native_mesh_encoder` describes the encoder. `native_mesh` reports support for native array reconstruction. A native entropy frame reader is needed for the full native path.
- `optimization_trials.mesh` counts tried and selected groups. `arrays`, `ranked_arrays`, `dictionaries` and `traversals` count arrays in winning layouts. `index_only` and `records_only` count groups selected after a simpler trial.
- `saved_vs_previous_bytes` compares winning groups with their current ordinary competitors. It does not measure the difference between two complete archives. Deduplication, grouping and final method selection also affect archive bytes.
- Regular seekable output advances to AC25 only when a geometry method wins. For an older reader, use the [explicit compatibility list](TABLES.md#try-a-stable-snapshot) and check the final signature. Unseekable streams can advertise the newest possible method in advance.

## Compare the two inverse paths

Run `python -m examples.compare_mesh_readers scenes/example.glb --rounds 51` on a stable copy. This prepares one layout and alternates per-array native calls with a single native group call. The result includes both hashes, all nanosecond timings and the median rate in MiB/s. Both outputs are checked byte for byte outside the timer. The measurement excludes frame decompression, file I/O, planning and SHA-256. Use the public study for complete restore costs.

## Scope and limits

An eligible group is at most 64 MiB. The encoder examines at most 128 container signatures per group scan, with a 1 MiB per-document and 2 MiB combined JSON limit. The first file block can provide a layout for subsequent groups. Metadata that extends beyond that first block may be missed. Dense images, tiny arrays, sparse accessors and compressed attribute extensions can leave little opportunity. A dropped hint always leaves bytes available to the ordinary compressor. A correct restore never depends on the hint parser.

Use a stable copy of a project. Keep the originals until independent extraction and verification are complete. The benchmark downloads no files during packing or restore.
