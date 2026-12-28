# ACA1 through AC26 format and limits

The standalone reader is in [archive.py](../aca/archive.py) and [codecs.py](../aca/codecs.py). All unsigned integers are little-endian. Size units are bytes. The archive is independent of plans, job state, remote services and external model files.

ACA 0.33 adds an optional [member receipt](RECEIPTS.md) outside the archive. It leaves ACA6 through AC26 unchanged. Full verification and ordinary member extraction retain all checks described below. Only an explicit receipt with a member enables verification of the selection alone.

ACA 0.32 changes only the implementation of [text and rank decoding](PIPELINES.md). No worker counts, scheduling choices, checksums or new layout tags are added to the format. Older archives can benefit without repacking.

ACA 0.31 keeps the AC26 reader and all prior method IDs. The [word order trial](WORD-ORDER.md) permutes two-byte references and dictionary entries together. The existing dictionary in each group completely specifies the code order. A writer may also start a new group at a file boundary. Neither choice adds a flag, feature ID or dependency on earlier output files.

## ACA1 through ACA5 stream

1. Magic bytes `41 43 41 31 0d 0a 1a 0a` for ACA1. Byte offset 3 is `32` for ACA2, `33` for ACA3, `34` for ACA4 and `35` for ACA5. The highest selected feature determines this byte even when individual blocks fall back to built-ins. The maximum accepted codec IDs are 4, 6, 7, 8 and 10 respectively.
2. Zero or more entries. Directory tag `D` and file tag `F` are each followed by a u32 byte count and that many UTF-8 path bytes. The portable path rules in `aca.core.parts` limit names to 32,768 bytes and reject traversal, absolute paths, backslashes, device names and invalid characters. A directory precedes its descendants. Names must be unique under Unicode case folding.
3. Files append a u64 logical size followed by enough records to reconstruct the file. Boundaries restart at each file. A block expands to the lesser of 1,048,576 and the file bytes remaining. Empty files have no records.
4. `E` terminates the entries. A 32-byte SHA-256 digest covers the magic through `E`, inclusive. No trailing bytes.

## Records

`B` is followed by `<BIIQ32s` in Python struct notation and then the stored payload.

| Field | Encoding | Meaning |
|---|---|---|
| Codec | u8 | Transform ID below |
| Plain length | u32 | Must match expected block length |
| Stored length | u32 | From 1 through plain length |
| Base | u64 | Absolute byte offset of an earlier independent B tag for codecs 4, 6, 9 and 10, zero otherwise |
| Digest | 32 bytes | SHA-256 of the original block |

`R` followed by u64 points to an earlier `B` tag at its absolute byte offset. The reconstructed length must match. A reference can point to a dependent block. Codecs 4, 6, 9 and 10 can use only an independent block as their base. No recursive chains are permitted.

| ID | Payload | Inverse |
|---|---|---|
| 0 | Raw bytes | Copy directly |
| 1 | Single Zstd frame | Decompress |
| 2 | Four byte lanes compressed with Zstd | Decompress and interleave width 4 |
| 3 | Eight byte lanes compressed with Zstd | Decompress and interleave width 8 |
| 4 | Zstd-compressed XOR residual | Decompress then XOR with decoded base |
| 5 | ACA2 inline program and Zstd frame | Decompress then invert the operations |
| 6 | ACA2 inline program and Zstd frame, with anchor | Invert as above, finishing with aligned XOR |
| 7 | ACA3 column layout and Zstd frame | Recover fields in ascending column order |
| 8 | ACA4 structural descriptor and Zstd frame | Reassemble scalar properties, database pages or regions |
| 9 | ACA5 Zstd frame with raw prefix | Use the earlier block's original bytes as prefix |
| 10 | ACA5 structure descriptor, stream map and prefixed frame | Rebuild the structure body and invoke the ACA4 inverse |

For width W the encoder concatenates `data[i::W]` for i from 0 up to W−1, so odd tails round-trip. Zstd frames use no external dictionary. Encoder output never stores a compressed payload larger than raw. The Zstd window limit is 2 MiB for codecs 1–7, 4 MiB for codec 8 and 8 MiB for codecs 9 and 10.

All recipes share exact SHA-256 block indexing. `snapshot` compares regular Zstd-6 with a Zstd-6 XOR residual for full-size blocks at matching file-relative indices within a family. The first eligible independent block serves as the anchor. The encoder retains direct bytes if neither option saves space. The in-memory offset index grows with the number of unique blocks. Reader memory also grows with member count and path lengths. Inserting bytes near the start of a file can break fixed-block alignment.

## ACA2 program

The payload contains a u8 program length, 1–56 bytes of instructions, then a single Zstd frame. The length counts just the instructions. Validate the entire program before running any inverse. There are one to four instructions in encoding order. Apply their inverses in reverse order. All operations preserve the length of the block. See [rules.py](../aca/rules.py).

| Opcode | Encoded arguments | Encoding operation |
|---|---|---|
| 1 | u8 width W, 2–64 | Gather lanes as defined above. |
| 2 | u8 count K, 1–4, then K pairs (u16 distance, i8 weight) | Copy initial history, then subtract a weighted prediction for each byte. |
| 3 | i16 signed shift S, −32767…32767 | XOR with the rotated base. Only permitted first and required exactly once for ID 6. Forbidden for ID 5. |

Distances are strictly increasing in 1…65535. Nonzero weights range from −127 to 127. Preserve the first `min(length, max_distance)` input bytes. For later positions i, encode `r[i] = (x[i] - sum(w * x[i-d])) mod 256`. The inverse reads the recovered prefix in ascending position order, adding the same sum modulo 256. Each instruction starts with its own input buffer and history resets at each block.

Use `base[(i+S) mod length]` at position i for both forward and inverse XOR. The encoder estimates S by voting over matches within an author-specified radius. Only S is stored. In the absence of a usable anchor the encoder omits the alignment step. If no instructions remain or the entire payload fails to beat raw size it tries regular Zstd-6 with a raw fallback. No executable code, external model, dictionary or plan is referenced.

## ACA3 field layout

Codec 7 has a zero base pointer, one u8 code length and a layout followed by one Zstd frame. The layout is exactly `3 + 5 × count` bytes, at most 83 bytes. It starts with three u8 values, opcode 4, prefix length and field count (1–16). Each field stores `<BBBH` in order, width (1–8), mode (0–5), reference and lag (1–65535 records). A zero reference means independent. Other values are the one-based indices of earlier fields with identical width. The JSON input uses zero-based indices.

Copy the block prefix unchanged. The record width is the sum of field widths. After the prefix, only complete rows are transformed. Copy the final partial row unchanged. If no row fits, the entire input passes through. A block starts a fresh history and does not rely on alignment of earlier blocks.

Each column occupies `width × rows` bytes in declaration order. First subtract the referenced field of the same row, if any, bytewise modulo 256. Call the result x and treat all missing history as zero. Modes 0 and 1 require lag one. Modes 1–5 store separate byte planes from lowest byte index to highest.

| Mode | Name | Operation before Zstd |
|---|---|---|
| 0 | raw | Gather x in row order without plane separation |
| 1 | split | Gather x into planes |
| 2 | delta | Subtract x from L rows earlier bytewise |
| 3 | xor | XOR with x from L rows earlier |
| 4 | delta2 | Store `x[i] - 2*x[i-L] + x[i-2L]` bytewise |
| 5 | word | Subtract the value L rows earlier modulo `2^(8 × width)` as a little-endian integer |

L is the field lag. Inverse prediction recovers the column residuals in row order, then the decoder adds the earlier reconstructed base column bytewise. Byte arithmetic wraps modulo 256. The [reference implementation](../aca/fields.py) and [optional C extension](../native/kernels.c) preserve all bits. A layout cannot contain additional ACA2 instructions. Legacy IDs reject the new opcode.

## ACA4 structure programs

Codec 8 forbids anchors. A u8 descriptor length (2 or 3), the descriptor, and exactly one Zstd frame form its payload. For a block of n original bytes the frame may expand to at most `3*n + 8192` bytes including intermediate metadata. Inversion must return exactly n bytes and pass the block digest. The [structure module](../aca/structures.py) and the optional C scalar reassembler use the same format.

### Property columns

Descriptor `[5, k]` selects 1–128 columns. A table of k+1 little-endian u32 lengths precedes a skeleton and k column streams. All lengths are positive and must account for every byte. In the skeleton a literal zero is doubled. Zero followed by j in 1…k consumes the next nonempty NUL-terminated scalar from column j. All streams must be consumed exactly. The decoder copies bytes and never parses or normalizes JSON. The lexical encoder recognizes short quoted keys followed by string, number, boolean or null values. It can operate on fragments. Equal key spellings at different nesting depths may share a column.

### SQLite

Descriptor `[6, p, k]` selects a page width of `2^p` bytes for p in 9…16. With k positive, first undo the property columns defined above to obtain exactly `n + 3*m` bytes, where m is the whole page count and must be at least two. With k zero, the decompressed frame already has this length.

Three m-byte arrays hold the page class and the low and high bytes of each prefix length. Classes 0–5 mean opaque, probable overflow, interior index, interior table, leaf index and leaf table. Class 0 has no prefix. Class 1 has four prefix bytes. Other classes have a prefix of at least eight bytes that includes the cell pointers. Lengths must fit a page. The encoder checks the [SQLite file format](https://www.sqlite.org/fileformat.html) for page sizes and header fields. Fragments use statistical evidence. Classifications are only compression hints.

The remainder contains all six prefix streams in class order, then the six suffix streams, followed by any partial page. Within each stream the source order is preserved. The directory determines every stream length. No database API or schema is needed during recovery.

### Binary regions

Descriptor `[7, p]` selects `2^p` KiB regions for p in 4…8. There is one tag per region, including a short final one. A tag is the base-two logarithm of the byte stride (0–6), plus 8 for byte differences. The encoder compares trial costs at level 3 for each region including original order. It gathers regions with equal tags in input order and concatenates these groups in ascending tag order. Each group optionally subtracts the previous stride of original bytes modulo 256, preserving its first stride. It then gathers lanes at that stride. The decoder reverses each group and scatters its regions according to the tags. If every tag matches, the equivalent compact ACA2 program or untransformed frame suffices.

## ACA5 cross-file records

`cross_file=true` selects ACA5. Matching is local to the writer. It sketches keys, tokens and 32-byte samples from up to three 8 KiB spans of each eligible block. The index contains at most 128 recently emitted independent records across all groups. The chosen candidate comes from a different file in the same group. Exact block references have priority. Short blocks below 128 bytes and the store recipe skip matching. At a directory transition the writer waits for an independent sibling when needed and favors seeding one if the alternative would save less than one eighth of the payload. For equal lengths, a sparse aligned XOR difference can use codec 4. These decisions are encoder heuristics.

Codecs 9 and 10 require both lengths to be at least 128 bytes. The parent must be in an earlier file and can have a different length. Each prefixed frame uses a raw Zstd prefix for one frame. Codec 9 uses the original decoded parent and expands to the exact target length. Codec 10 requires a codec 8 parent. Its prefix is the complete inflated ACA4 body before inverse transformation. The parent and child must have the same first descriptor byte.

Codec 10 carries a u8 descriptor length, the 2 or 3 ACA4 descriptor bytes, a u8 pair count in 0…129, that many pairs of u8 target and parent slots, then a single prefixed frame. The frame expands to at most `3 * plain_length + 8192` bytes. A zero pair count means a complete ACA4 body. Otherwise the target and parent must both have column streams. The frame retains the complete u32 length table but omits the mapped streams. Slot 0 is the skeleton. Slots 1 through the column count contain original scalar tokens. Each side's slots must be unique, in bounds and have matching lengths. Insert the exact parent streams, consume all other bytes in order, enforce the same expansion cap on the rebuilt body, then apply the normal ACA4 inverse. The decoder never has to rediscover columns or sketch keys.

Decoding can hold one inflated structure dictionary in addition to the verified block cache. A damaged parent can affect multiple members. The stream is a single trust domain. Restore of a selected member still verifies the entire archive.

## Validation

`list` parses names and framing, skips payloads and marks output unverified. `verify` decodes each unique block, checks its digest, validates reference sizes and checks the complete stream digest. `restore` verifies the entire archive first, then scans again for selected paths and materializes references on demand. A selected path never removes its root prefix. Even selective extraction needs the whole archive.

The ACA1–5 reference reader can reuse up to 32 MiB of verified block contents across the two restore passes, capped at 2,048 entries. The reader prefers verified program blocks over ordinary literals and avoids refilling the cache during the linear replay. For files larger than 32 MiB, up to four workers decode independent blocks with at most eight jobs in flight. The main thread hashes the archive stream in order and writes in original block order. A failed preflight prevents destination creation.

Checksums do not authenticate an author. The format carries neither filesystem permissions nor timestamps. The metadata fingerprint in a plan covers traversal order, paths, entry kinds, lengths and modification times. It detects some changes without freezing the source tree.

## ACA6 independent solid groups

The wire format in [solid.py](../aca/solid.py) is distinct from ACA1–5. All integers are little-endian. `ACA6\r\n\x1a\n` precedes an interleaving of `G` and `M` records. The end tag `E` and a SHA-256 of all bytes through `E` conclude the stream. No trailing bytes are allowed.

### Physical data

`G` is followed by `<IIIB32s` and a payload. Fields are group ID, original size, payload size, kind and SHA-256 of the group's original bytes. IDs form a dense zero-based range in any physical order. Each ID appears once. Each group holds between one byte and 8 MiB. The payload length is positive and cannot exceed the original size.

| Kind | Payload |
|---|---|
| 0 | Uncompressed bytes of exactly the original size |
| 1 | One Zstd frame |
| 2 | One raw LZMA2 stream |
| 3 | One Zstd frame containing reordered tiles |
| 4 | One raw LZMA2 stream containing reordered tiles |

The maximum Zstd window is 32 MiB. LZMA2 uses an 8 MiB dictionary with literal context and position settings carried in the stream. The writer selects raw storage or Zstd 19, adding LZMA2 extreme preset 7 with an 8 MiB dictionary in deep mode. It can retry a compressible LZMA2 winner with four literal context bits and zero position bits. Each decoder must encounter an end marker and consume its complete frame.

### Reversible tiles

Kinds 3 and 4 divide the independent original group into 1 MiB tiles with a possible shorter tail. Every original tile slot occurs exactly once. A record comprises `<BBI` holding zero-based original slot, code length and transformed body length, followed by code and body. The code can be empty for identity, an unanchored ACA2 or ACA3 inverse, or a complete ACA4 descriptor. The maximum code length is 83. The body length must equal the tile size for identity and fixed-size transforms. ACA4 bodies are bounded by three times the tile size plus 8192 bytes. The frame expansion limit is `3 * original_size + 8 * (8192 + 83 + 6)`. Restore the tiles in slot order and verify the group digest.

### Paths and extents

`M` is followed by `<II` holding plain page length and stored length, then one Zstd frame. Plain pages contain at most 256 KiB and stored pages at most 260 KiB. Metadata records never cross page boundaries. Concatenate decoded pages in stream order. A directory or file has the same `D` or `F` name header and file size as ACA1. Each nonempty file consumes a sequence of `S` extents totaling exactly its declared length. An extent contains `<III` with group ID, start offset and length. Length is positive, at most 1 MiB and bounded by both the group remainder and the file remainder. Groups can precede or follow their metadata. Every group must be referenced. No recursive references exist. The overall digest covers the file mappings.

### Encoder policy and resource limits

The writer keeps four open groups. It scores blocks of the same family by byte signatures and common keys, can coalesce related directories, and tries a nearest-neighbor tile order. A group's stored order is recoverable without similarity search. Solid mode uses independent groups in place of ACA5 prefix selection. Explicit store overrides skip compression for new group bytes. Alignment with no base is a no-op.

Whole input blocks use a SHA-256 index. Optional content-defined slicing restarts at each 1 MiB input block, with a 16 KiB minimum except for the final tail and a 256 KiB maximum. A shift-and-add hash modulo 65,536 identifies boundaries. The chunk index retains up to 65,536 distinct slices of at least 4 KiB. Adjacent ranges coalesce. Content boundaries, hashes and similarity sketches are encoder decisions and absent from the stored file map. Whole-block index memory still grows with the number of unique blocks.

## ACA7 long-distance groups

Magic `ACA7\r\n\x1a\n` uses the same record grammar, checksums, directory pages, IDs, tile descriptors and range bounds as ACA6 with the following limits.

- The maximum group size and Zstd window are each 128 MiB. Up to 128 tile slots fit the existing unsigned byte field. An LZMA2 reader provides a 64 MiB dictionary. The reference encoder can choose a smaller history for short groups.
- Each decoded mapped frame consumes at most 160 MiB including tile headers and transform codes. Apply the per-tile and descriptor limits as well. Read exactly the declared output, demand end-of-frame and reject a suffix, extra frame or missing bytes. A rejected transformed layout can always use the original group.
- The encoder places directories before files. Within a plan family it examines batches of up to 64 files, using samples from the beginning, middle and end. It orders files by shared property keys, tokens, byte fingerprints and length. A single open group receives new bytes. The same exact-block and variable-slice references as ACA6 can also span groups. Physical order and encoder heuristics are independent of file reconstruction.
- Zstd level 19 uses long-distance matching for candidates over 8 MiB. A supplied rule can generate a second layout of contiguous transformed tiles. Deep mode also tries raw LZMA2 preset 9 extreme. Only the winning payload is stored. The block and file indexes grow with input count. Multiple 128 MiB inputs, transformed layouts and codec workspaces can require several GiB during compression. Reduce packing parallelism with `-j 1`.

## ACA6 and ACA7 restore in 0.7

The reader scans headers, skipping payloads, and validates the path pages, coverage and output limit. For each selected file a running logical offset maps every extent to its sole output position. This reverse index is proportional to selected extents. Adjacent source and output ranges can share one write. A separate sequential pass hashes the stream and dispatches each payload exactly once. By default up to four workers check group lengths and SHA-256. They write disjoint ranges through independent file handles or share a single handle for simple multi-batch restores in 0.11. Shared seeks and writes are serialized. ACA7 decodes compressed groups in tiles, retaining their bytes only until that group's writes finish. No persistent cache of expanded groups is needed. Working memory includes pending payloads, decoder windows, original tiles, paths and extent indexes. It is independent of the distance to a reference for a fixed number of extents.

Listing skips data verification. Ordinary restore and verify check every group even for a selected member. The requested destination must be absent. The reader prepares a new temporary tree next to it and publishes the tree by rename after checking the output count, archive stamp, group digests and stream checksum. With a trusted member receipt the final checks cover the saved index and the required groups. The stream checksum and unselected predictions are checked only by a full read. Normal exceptions and cancellation close outstanding handles and remove staging. Crashes can leave a temporary tree. This procedure provides no disk durability guarantee. See [operating limits](../SECURITY.md).

## ACA8 shared dictionaries

The magic is `ACA8\r\n\x1a\n`. Start with the ACA7 grammar. The following additions use little-endian integers.

- `K` stores a u32 slot, u32 byte length, SHA-256 of the dictionary and the uncompressed full Zstandard dictionary. Slots are unique in 0–63. Length is 1–65,536. Reject zero internal dictionary IDs. Every record must be referenced. The final stream hash covers the entire record.
- `G` kinds 5 and 6 correspond to kinds 1 and 3 with a dictionary. The first four payload bytes name an earlier K slot. They count toward payload length. The remaining bytes form a single Zstd frame. Kind 6 carries the existing inverse tile descriptions. Check the reconstructed group digest as in ACA7. Reject missing, duplicate, forward or unused dictionaries. Previous versions reject these tags.
- ACA8 may carry no K records. During packing the encoder draws fragments from up to 128 files per family, using JSON property boundaries, SQLite page edges or regular byte windows. It tries a dictionary on the original and any candidate layout. A dictionary win must pay for the entire record and all four-byte references. Pending wins are settled at a family change, the end or a buffering threshold of 8 MiB or 1,024 groups. A large group can exceed this threshold. A missed break-even opportunity is possible, an unpaid dictionary is never written. Group IDs are dense, physical order may differ.
- `dictionary_bytes` counts complete K records. `dictionary_saved_bytes` subtracts K and reference bytes compared with the same groups and layout candidates without dictionaries. File frames close open groups after each file. Exact and chunk references remain global. This option does not provide independent file extraction.

### Scheduling and limits

ACA6 through ACA9 restore or verify accept a soft `memory_mib` target. The dispatcher estimates output bytes, compressed buffers, decoder history and scratch space before reading another frame. Up to four groups are pending by default. Readers from 0.10 accept a `group_workers` setting from one to eight. When a group alone exceeds the target it still runs. A target of zero disables budgeting. The estimate excludes indexes, runtime overhead, dictionaries and OS cache. `peak_estimated_workspace_bytes` and `max_in_flight` describe the queue, not measured process memory. ACA1 through ACA5 use their existing path. The group size selected at packing controls new byte capacity independently of this scheduling target. Files covered by one extent can be created directly by their sole writer inside staging.

## Selection in 0.9

Automatic mode writes the same ACA8 records. The encoder's chosen Zstd level and the LZMA2 literal/position settings are recoverable from the existing codec streams or irrelevant to decoding. No plan, helper executable, neural network or external dictionary is required for restoration. The [selection and decoder guide](AUTO.md) covers route validation, optional native processing, fallback behavior and memory accounting.

## ACA9 word groups

The eight-byte magic is `ACA9\r\n\x1a\n`. The remaining record grammar is ACA8. Two new independent G record kinds are 7 (Zstd) and 8 (raw LZMA2). The frame contains a self-contained word stream strictly shorter than its declared raw byte count. Neither kind references a K record. The group SHA-256 covers the reconstructed raw bytes. Standard ACA8 methods 0 through 6 remain valid.

The word stream starts with a little-endian u32 vocabulary count from 1 to 48,000. Each entry has 1 to 48 ASCII letters followed by a single zero byte. Entries are numbered from zero. The rest of the stream is decoded from left to right.

| Byte(s) | Interpretation |
|---|---|
| 9, 10, 13 or 32–126 | Copy one literal |
| 0, n, payload | Copy the next n literal bytes, with n in 1–255 |
| 1 or 2 | Modify the next word only. Uppercase its first letter or all letters respectively |
| 5–8, 11–12, 14–31, 127–166 | Word indexes 0–63 in that order |
| 167–254, b | Word index `64 + (prefix - 167) * 256 + b` |
| 255, lo, hi | Word index `22592 + lo + 256 * hi` |

Consecutive word symbols imply exactly one ASCII space. A case modifier belongs to the same word symbol. Literal bytes and runs clear that state. Reserved bytes 3 and 4, stacked modifiers, a modifier before a literal, bad indexes, missing tails and all length mismatches are errors. Index bytes and escaped payloads have no special meaning. There is no terminator after the last symbol. The decoder must consume exactly one frame and produce exactly the declared output length, at most 128 MiB.

`fit` rewrites the selected group records, preserves the first source's manifest pages, and writes a new full-stream digest. Both encodings use the same grammar. Only the selected frames are necessary to restore the new archive.

## AC10 structural archives

The first eight bytes are `AC10\r\n\x1a\n`. AC10 retains ACA9 records and frame types and adds group kinds 9 and 10 and a manifest entry X. Numeric fields below are unsigned and little-endian unless specified. The archive digest covers on-disk bytes just as in ACA9. Only readers supporting the new magic may accept these records.

### Template groups

Group kind 9 uses Zstd and 10 uses raw LZMA2. The uncompressed original count N is at most 64 MiB. Inflate exactly one frame to at most min(2N + 65,536, 128 MiB). The decoded template stream has this grammar.

- One byte R for record layout or J for JSON, u8 pattern count (1–255), u32 event count (1 through min(N, 4,000,001)), then one byte per event.
- One gap lane, then the patterns in ascending one-based order. Each pattern has u8 slot count (1–128), that many literal and lane pairs and a final literal. A literal is a u16 byte length then its bytes. There are at most 4,096 lanes total.
- A lane is u8 mode, u32 length-stream bytes, u32 body bytes, then the length stream and body. Mode 0 takes one length per event using unsigned base-128 little-endian groups with high-bit continuation, up to four bytes. Other modes have an empty length stream. Modes 1–127 take that many bytes per value. Modes 129–136 take mode minus 128 bytes as a big-endian unsigned delta. Add the previous value modulo the width and output big-endian. Mode 137 takes a 32-bit unsigned varint with up to five bytes from the body, applies ZigZag inverse, adds modulo 2^32 and prints the unsigned integer in ASCII without padding. Each delta lane starts at zero. Reject other modes.
- Event zero emits the next gap. Other events index a pattern. Emit each prefix then the next value from its corresponding lane, then the suffix. Require nonempty output for every event, every pattern referenced, all streams fully consumed, exactly N bytes of output and a matching original digest.

### Cross-file prediction X

After the byte X read u32 group, u32 source offset, u32 count (8,192–1,048,576), u8 stripe width, u32 frame length (1–65,536), 32-byte SHA-256 of the reconstructed target and the frame. The complete record fits within one metadata page. Only a previously referenced independent group is legal. The source range must fit in it. The target consumes the next count bytes of the current file, subject to the same cursor and output bounds as an S span. At most 8,192 such records and 32 MiB in aggregate are allowed, including tags and headers before metadata compression.

Expand exactly one Zstd frame with a maximum 1 MiB window to count bytes. Allowed stripe widths are 1, 2, 3, 4, 6, 8, 12, 16, 20, 24, 32, 40, 48, 56 and 64. In ascending index order i from 0 to width minus 1, fill positions i, i + width, … from consecutive residual bytes. XOR with the base range. On a full read verify the target digest even for an unselected member. Predictions never provide new group data.

## AC11 optimized archives

The eight-byte signature is `AC11\r\n\x1a\n`. Preserve the AC10 framing, record types, ordering rules, payload lengths and SHA-256 checks. Add metadata record Y and G methods 11–20. These extensions are invalid under older signatures. No new agent instructions are executed at restore time.

N denotes the declared group size. The compressed payload, including any prefixes, cannot exceed N. Each pair of G methods below uses a single Zstd frame for the odd method and a raw LZMA2 stream for the even method. The optional numeric side stream always uses Zstd. Preserve the ACA9 window limits. All fixed-width fields are little-endian unless specified. Validate each length and output bound before use. Require exact consumption of every input and exactly N output bytes.

| G | Inverse | N limit | Before the main compressed stream |
| --- | --- | ---: | --- |
| 11, 12 | Key columns | 64 MiB | Nothing |
| 13, 14 | Page and index columns | 8 MiB | Nothing |
| 15, 16 | Signal tiles | 64 MiB | One three-byte descriptor per tile |
| 17, 18 | Tagged text | 128 MiB | u32 tagged length |
| 19, 20 | Numeric text | 128 MiB | Four u32 values, u8 marker and optional packed number stream |

### Key columns

Inflate to at most min(128 MiB, 2N + 133120). Read u8 rule count R, u8 column count C and u32 skeleton length L. Require 1 ≤ C ≤ R ≤ 255 and 2 ≤ L ≤ 2N. Each rule holds u8 zero-based column, u8 closing quote flag (0 or 1), u16 prefix size (1–512) and that many literal bytes. Read L skeleton bytes followed by C columns. Each column begins with u32 length. The high bit selects Unicode windows and the low 31 bits give a positive byte length.

Copy nonzero skeleton bytes directly. A zero followed by zero produces a single zero. A zero followed by j from 1 through R expands rule j. Emit the prefix, the next zero-terminated value from its column without the delimiter, and byte 34 when the flag is set. All rules must occur. Permit at most 2,000,000 expansions. Raw columns supply bytes verbatim.

For a window column, retain a separate current page across values, initially unset. Bytes 32–127 are literals. Bytes 128–255 require a current page P and emit the standard UTF-8 encoding of 128P + (byte AND 127). Bytes 1–29 set P directly. Byte 30 followed by b sets P to b in 30–255. Byte 31 followed by two nonzero bytes a,b sets P to 255(a−1) + b−1 in 256–8703. Each selector must change P, avoid pages 432–447 and immediately precede a byte at least 128 in the same value. This excludes surrogate code points and values above U+10FFFF. The encoder leaves invalid UTF-8 and reserved controls in raw columns. It performs no normalization.

### Page and index columns

Inflate to at most min(16 MiB, 2N + 65536). Read u8 page exponent e in 9–16, u32 table row count B ≤ 300,000 and floor(N / 2^e) flag bytes. A zero flag means a literal page. Other flags have field count k in bits 0–4 (1–31), index bit 5, tight packing bit 6 and reversed pointer order bit 7. Require at least one modeled page and at most 1,000,000 modeled cells. The low six bits define a shape.

All following streams have u32 byte length then that many bytes. Read six streams for literal pages plus the partial tail, eight-byte page headers, gaps, pointer permutations, table row IDs and index links. For each distinct nonzero shape in ascending order, read k pairs of streams, one tag stream and one body stream per field. Integer codes in gaps, permutations, IDs and links are minimal unsigned LEB128 values up to 32 bits. ZigZag inverse maps even 2x to x and odd 2x+1 to −1−x.

1. Visit modeled table leaves in page order, then modeled index leaves in page order. Restore skipped pages and any partial final page literally. The eight-byte header must have type 13 or 10 respectively. Read n at offset 3 and first cell position at 5, both u16 big-endian. Require n positive, 8 + 2n ≤ first position < page width, and header byte 7 ≤ 60. Copy the gap after the pointer array up to the first cell from the gap stream.
2. Process cells in physical order. Pointer ordinal for cell j is n−1−j for reversed pages. Otherwise add a ZigZag delta to the previous ordinal, initially n on each page. Require an unused ordinal in 0…n−1 and write this cell's offset into the corresponding big-endian u16 pointer. After each cell on a non-tight page, read the next gap length and literal gap bytes from the gap stream. Finish exactly at the end of each page.
3. Keep separate running table ID and index link values, both initially zero. Each table cell adds a ZigZag ID delta and must stay in 0…2^31−1. Remember its ID and field sequence at the next zero-based table slot. Exactly B slots must be filled before processing indexes.
4. Each index cell reads a link code. Zero uses normal column decoding. For a positive code, add the ZigZag inverse of code−1 to the running link and use the referenced table slot. Require k ≥ 2. Take the first k−1 fields, including their exact serial types and bodies, and append the table ID using SQLite serial 8 or 9 for zero or one, otherwise the shortest positive signed integer type 1–4. A linked cell consumes no field codes and updates no field caches.
5. Normal column decoding starts each cell without a context key. A tag 128–255 gives key tag−128 and the same canonical integer encoding for that value. It supplies the context key for the immediately following field. Other tags clear the key after use. Tag 10 repeats the latest cached pair for the column. Tag 11 repeats the cached pair for the incoming key in this column. Require the selected cache to exist. Other tags 0–127 are single-byte SQLite serial types, consuming 0,1,2,3,4,6,8,8,0,0 bytes for 0–9 or floor((tag−12)/2) for 12–127. Every expanded pair with at least two body bytes updates the latest pair and, when present, the incoming key's cache.
6. Rebuild each cell as canonical SQLite payload length, canonical row ID for table cells only, the single byte k+1, k serial bytes and the concatenated bodies. Payload length counts the record starting at k+1. SQLite integers here use the big-endian grouping of the [SQLite record format](https://www.sqlite.org/fileformat2.html#record_format). No database engine or schema lookup is involved.

### Signal tiles

Read ceil(N / 524288) descriptors, each a u8 code and u16 parameter. Inflate exactly N bytes, cutting 512 KiB tiles and a possibly shorter final tile. Invert each tile independently. Reject unlisted codes or parameters.

- Code 0 and parameter zero copy the bytes. Code 1 with zero scans for bytes E8 and E9 in hexadecimal. If four following bytes exist, advance over all four in every case. If the fourth is 00 or FF, subtract the offset of the first following byte within the tile from the little-endian value modulo 2^25. Sign-extend that 25-bit result to 32 bits. Keep a short tail verbatim.
- Codes less than 32 with low three bits 2–5 decode 16-bit values. Bit 3 selects big-endian output. Bit 4 preserves a leading byte. Require at least one complete value. Preserve any final odd byte. Split the remaining bytes into low and high planes of equal length. Apply ZigZag inverse to each combined value and add the prediction modulo 65536. Method 2 uses the previous output (zero before the first) and requires parameter zero. Methods 3–5 use stride s from 1 to 4096. At zero-based index i ≤ s use the previous output. Otherwise let L, T and D be the results at i−1, i−s and i−s−1. Method 3 predicts floor((L+T)/2), method 4 predicts L+T−D and method 5 clamps that sum to the range between L and T.
- Codes 32–35 set unit size u = 2^(code−32). Parameter low byte is row width w in 4–128, high byte is phase p with p < u. Require w divisible by u, w > u and at least one complete row after p. Preserve p leading bytes and any trailing fragment. Each consecutive lane holds u contiguous bytes for row zero, then row one and so on. Place lanes in ascending column order to reconstruct the rows.
- Code 36 uses parameter c in 128–65535 for the number of LF-terminated lines. Read three slots of u8 width, u8 unit and u16 row count, then ceil(c/4) label bytes. The first label uses the least significant two bits. Reject nonzero unused bits. An unused slot is all zeros. Active slots have width 4–255, unit 1…width and a positive row count. Read the slot bodies in order using the same transpose as above, shortening the final unit if needed. Let H be the 12 descriptor bytes plus the label bytes and M the sum of slot row counts. Require H ≤ M ≤ c. The last M−H bytes must be zero. Each nonzero label takes the next fixed-width row from that slot (1–3) and appends LF. A zero label takes one literal line through LF from the region after the bodies and before the zero padding. After c lines append any remaining literal fragment. Consume every slot exactly.

### Tagged text

Read the u32 length T with 4 < T < N. Inflate the main stream and apply the ACA9 word inverse to exactly T bytes. The resulting layout begins with u8 marker m and u8 class count in 1–60. Each class stores u16 prefix length in 1–360, u16 suffix length in 1–68, u32 positive values length, then prefix, suffix and values. This metadata through the last values stream fits in 8 MiB.

The rest is a skeleton. Preserve bytes other than m. Each m followed by 35+j selects zero-based class j. Emit its prefix, next value through but excluding its terminating m, and suffix. Require all values exhausted, no dangling markers and exactly N bytes of output.

### Numeric text

Read u32 middle length M, u32 intermediate length T, u32 number count C, u32 side frame length L and u8 indentation marker. Require 4 < M < T ≤ N, C ≤ min(M, 6291456), and L positive exactly when C is positive. A nonzero marker is one of 9, 13, 30, 31 and requires T = N. At least one of marker and C is nonzero.

If present, the next L bytes are exactly one Zstd frame with a declared output of ceil(C/1024) + 4C bytes and a maximum 32 MiB window. The first ceil(C/1024) bytes give strides 0, 1, 2 or 4 for each 1024-number tile. Four C-byte planes follow, least significant first. At stride zero use the combined unsigned 32-bit value. Otherwise add its ZigZag inverse to the value one stride back within the same tile, using zero before the tile. Every result must be 0…999999999.

Inflate the remaining main stream and apply the ACA9 word inverse to M bytes. When C is nonzero, replace each ASCII `0` byte with the next result as decimal ASCII without leading zeros. The encoder preserves leading zeros by encoding separate zero values. Require exactly C results consumed. A nonzero marker takes one additional byte b in 36–47 or 58–64. Change the prior indentation level, initially zero, by b−45 or b−55 respectively. The new level must be 1–63. Emit LF followed by four spaces per level. Copy other bytes literally. Require exactly T bytes. If T < N, apply the tagged layout inverse to recover N bytes.

### Cross-file prediction Y

After Y read u32 group, u32 offset, u32 source length, u32 target length, u32 frame length, 32-byte target SHA-256 and the frame. Source and target lengths are each 2,048–1,048,576 and neither may exceed twice the other. Frame length is 1–65,536. The same group reference rules as X apply. Count X and Y together against the AC10 prediction limits. Decode exactly one Zstd frame using the source bytes as a raw, single-use prefix and a maximum 2 MiB window. See [ZstdDict.as_prefix](https://docs.python.org/3.14/library/compression.zstd.html#compression.zstd.ZstdDict.as_prefix). Consume exactly the stated frame, produce the declared target length, verify the target digest for every decoded prediction (including unselected members on a full read) and advance the target file cursor. The generated bytes cannot serve as another source.

## AC12 columns

The eight-byte signature is `AC12\r\n\x1a\n`. AC12 accepts every AC11 record and method. It adds G methods 21 (one Zstd frame) and 22 (one raw LZMA2 stream). They are invalid in AC11 and earlier. Keep all AC11 framing and digest checks. A table route selects the AC12 signature before any complete-group trial. An AC12 archive can contain only earlier methods when every group falls back.

The declared original size N of a table group is 1–8,388,608. The compressed frame length is 1–N. Inflate at most `2*N + 16384` bytes. The following structures are packed in little-endian order without alignment. Reject unknown modes, invalid lengths, overflow, unconsumed bytes, unused values, short output, excess output or a digest mismatch. The reader needs no input format detector, model file, JSON library or CSV parser.

### Header and row order

Read four u8 values (separator, CR flag, column count W, partition count P), then two u32 values (row count R and row-order length L). Require 2–64 columns, 1–32 partitions, 1–524288 rows, R×W at most 3145728, R×(W+CR) at most N and R ≤ L ≤ remaining size. CR is 0 or 1.

- Separators 9, 31, 44, 59 and 124 mean tab, unit separator, comma, semicolon and vertical bar. Join the W fields with that byte and then append LF, preceded by CR when flagged.
- Separator zero means concatenate all fields with no inserted bytes. Require CR zero and odd W ≥ 5. The encoder uses alternating literal and scalar fields for JSON objects. Quotes, braces and whitespace are ordinary stored bytes.

The next L bytes describe output order. A byte below P selects the next row of that partition. Byte 255 takes a positive u32 length followed by that many literal bytes. A literal emits no fields. Reject other tags. Count the rows of each partition before allocating its field streams. Each partition must be used and the sum must equal R. A literal span can precede or follow all rows, including a partial record at a group boundary.

### Field streams

Read P partitions in index order. Each has W columns in order. A column starts with u8 mode, u8 argument, u32 body length and exactly that many bytes. Let C be the partition's row count. Keep separate cursors and history per column in each partition. To emit one row, advance all its cursors once in column order. References always name an earlier column in the same partition and current row.

| Mode | Argument | Body |
| --- | --- | --- |
| 0 | 0 | C NUL-terminated fields. Exclude the terminators from output. |
| 1 | 0 | C equal-width fields. Require length divisible by C. |
| 2 | 0 | A single literal repeated for every row, possibly empty. |
| 3 | Last valid index | Argument + 1 NUL-terminated byte strings, then C u8 indices. |
| 4 | Decimal separator | Numeric stream with unit 1. |
| 5 | Decimal separator | u32 unit in 2–2³⁰, then numeric stream. |
| 6 | Decimal separator | u32 unit, u8 reference, i32 slope, i64 offset, then numeric stream. |
| 7 | Decimal separator | u32 unit, u8 reference, u8 history bits B, then numeric stream. |

For modes 6 and 7 require unit 1–2³⁰. Mode 6 requires a numeric reference, absolute slope ≤ 2²² and absolute offset ≤ 2⁴⁸. Mode 7 needs a reference to mode 0–3, 4 ≤ B ≤ 16 and 2×2ᴮ ≤ C. Allocate 2ᴮ signed 32-bit slots set to zero. Across all partitions the history cannot exceed 1572864 slots.

### Numeric streams

Read u8 formatting, u8 precision D, u8 difference order, u8 width and u16 exception length E. Bit 7 of formatting requests surrounding ASCII double quotes. The low seven bits give the padded integer width A. Require D ≤ 17, A+D ≤ 18 and E ≤ 128. The argument is zero for integer output, otherwise 44 or 46. Order is 0, 1 or 2, and must be zero in mode 7. Read E bytes of literal exception text.

For width 1–8, read exactly that many planes of C bytes, least significant plane first. Combine the bytes at the row index into an unsigned code. Width `0x82` uses one plane of C bytes followed by two planes of H bytes each. Infer H from the remaining length and require 1 ≤ H ≤ C. Each 255 in the first plane takes the next little-endian 16-bit excess from the two shorter planes. Add 255 and reject a result greater than 65535. Consume exactly H excesses. Other widths are invalid.

Let M = 10¹⁸−1 and S = 2³¹−1. Code zero emits the E bytes unchanged, sets the current reference value to zero and leaves all difference and keyed history untouched. Quotes are never added to an exception. Other codes are at most 8M+1. An odd code means (code−1)/2. An even code means −code/2.

1. The two previous values start at zero. To the signed residual add zero for order 0, the last value for order 1 or twice the last minus the penultimate value for order 2. Require magnitude ≤ M. Update these two values with this result **before** applying any other predictor.
2. For mode 6, let x be the reference's current unscaled value, with |x| ≤ S. Add the floor of `(slope*x + offset) / 16384`. Negative results round down.
3. For mode 7, start with h = 0. For each byte b of the final at most 16 bytes of the reference, in original order, compute `h = (31*h + b) mod 2^32`. The index is the high B bits of `(2654435761*h) mod 2^32`. Add the stored value at that index. Require magnitude ≤ S and replace the slot with this result. Collisions use the same slot on both sides.
4. Store the resulting value as the numeric reference for later columns. Require its magnitude ≤ floor(M/unit), then multiply by the unit. Emit the signed decimal text using absolute digits, a minus sign only for negatives, and exactly D fractional digits with the chosen separator when D is positive. Keep at least one integer digit. For nonzero A, pad the integer with leading zeros to exactly A digits and reject values that do not fit. Require at most 18 total digits. Apply surrounding quotes when flagged.

Finish with exactly N bytes. Each column and its exception planes must be exhausted exactly. See [selection, examples and limits](TABLES.md).

## AC13 SQLite indexes and short fields

The signature is `AC13\r\n\x1a\n`. The archive accepts AC12 and older group methods. G methods 23 and 24 contain one Zstd or LZMA2 frame respectively. Both use the AC11 row layout with the following differences. The decoded group is limited to 8 MiB. The intermediate layout remains bounded by min(16 MiB, 2N + 65536). B is the number of table records, at most 300,000. Index records cannot be bases. The page size, maximum number of cells, literal pages, exact byte coverage, field lengths and outer SHA-256 rules are unchanged.

### Context and index control

The index link stream begins with a mode byte. Only bits 0 and 1 are defined. Bit 0 is set exactly when the layout contains a positive rank interval. Bit 1 is set exactly when the compact history extension is active and tag 9 is used in a field stream. With both bits clear the group must have at least one page with a field map. Ordinary AC11 groups have no mode byte and retain their original tag meanings.

With bit 1 set, tag 9 requests a context repeat. ACA writes a literal integer one with tag 129. Each field in each shape has an initially empty 128-entry table beside its AC11 caches. Resolve tag 9 before handling any other tag. Require a key from the preceding column and a populated slot for that key. A slot contains either an immediate integer tag in 128–255 or the AC11 tag 11. For an incoming key, save the resolved immediate tag when consuming a compact integer. Save 11 whenever updating that key's AC11 long-field cache, including after a repeat. Other fields leave this table intact. A resolved integer supplies its key to the next field. A resolved 11 uses the AC11 long-field cache and clears the outgoing key. Neither cache is populated from an elided index cell.

Read one canonical unsigned base-128 value per modeled index page, before reading its cell references.

| Code | References in physical cell order |
| --- | --- |
| 0 | Decode the usual AC11 link per cell. |
| 1 | Read k−1 zero-based column numbers as bytes. Then decode the AC11 link per cell. A nonzero link takes those columns from the referenced table row, in that order, and appends its canonical row ID. Require 2 ≤ k ≤ 9, at least one link, and every column present in every row used by the map. A zero link uses the stored columns of the index shape. |
| 2 or greater | Set start to code−2. The n entries of this page use a consecutive interval of n ranks. Require k ≥ 2 and start+n within the ordered table. Omit every per-cell link code on this page. |

### Stable rank order

The table traversal assigns zero-based base numbers in physical cell order. Consider only bases with at least two fields and eligible values A and B in the first two fields. Serial types 8 and 9 mean 0 and 1. Types 1 and 2 contribute their one or two bytes interpreted as unsigned big-endian integers. Require A ≤ 65535 and B ≤ 255. All other records have no rank.

Order eligible records by (A, B, table page number, cell pointer slot). The slot is the logical zero-based position in that page's pointer array. Keep both the ordered base numbers and the reverse ranks. The C decoder uses stable counting passes on B and A, plus two histograms and three arrays with at most one entry per table row. No database engine or external collation is involved.

For each cell at pointer slot j on a ranked page, reference the base at rank start+j. Use the first k−1 fields and append the row ID exactly as in AC11. Update the running base number on every link, including implicit links. A reversed page still uses its implicit descending slot order. On other ranked pages a zero permutation value predicts the next physical base after the previous linked base. Require a preceding cell on this page, a valid next base with a rank and a resulting slot inside this interval. All other permutation values keep their AC11 ZigZag meaning. Each slot must be filled exactly once.

The encoder can emit an AC13 header even when every group chooses a legacy method. The plan's eligible routes determine the header before group competition. [SQLite planning](INDEXES.md) describes selection and compatibility.

## AC14 SQLite signed integer columns

The signature is `AC14\r\n\x1a\n`. G methods 25 and 26 use Zstandard and raw LZMA2, respectively. Earlier methods keep their original definitions. Bounds are the same as AC13, including the 8 MiB output group limit and the inflated layout limit. AC14 can use the AC11 record layout or the AC13 projected index layout for a given group. The high bit of the page-size exponent selects AC13. The remaining seven bits must be in 9–16. Other header, page, gap, permutation and reference rules follow the corresponding layout.

In methods 25 and 26 every column has a length-prefixed type stream and a length-prefixed value stream. The first byte of the type stream is included in its length. At least one column must have a nonzero mode.

| Mode | Interpretation |
|---|---|
| 0 | The rest of the type stream and all of the value stream use the underlying AC11 or AC13 field rules. Only such a stream can provide the AC13 compact prediction marker. |
| 1 | Delta from this column's previous non-NULL value. Start at zero. |
| 2 | Difference from zero for every value. |

For either numeric mode, there must be at least one code after the mode byte. Each unlinked field consumes one code. Codes 0–253 are the ZigZag value directly. Code 254 denotes NULL, leaves the prediction unchanged and emits SQLite serial type 0. Code 255 consumes a canonical unsigned LEB128 value from the value stream. Add 254 to that value and reject results beyond 4,294,967,295.

Invert ZigZag and add the predictor modulo 2³². Interpret the low 32 bits as a signed integer. Emit values 0 and 1 with serial types 8 and 9, with no body. Emit all others using the shortest signed big-endian width from one through four bytes, with that width as the serial type. For prediction of the next column, values 0–127 supply their value as the key. All other values and NULL leave the key absent. Numeric columns have no other history. A residual byte 9 is ordinary numeric data.

Consume every stream exactly. Check page sizes, cell boundaries, link mappings and hashes as for the underlying layout. A group that uses no numeric columns can keep the earlier methods. The AC14 header is selected from eligible routes before packing begins.

## AC15 JSON token dictionaries

The signature is `AC15\r\n\x1a\n`. Methods 27 (`values_zstd`) and 28 (`values_lzma2`) use Zstandard and raw LZMA2 respectively. AC15 retains the meanings of all earlier methods. New methods require a positive original size N no greater than 64 MiB. Inflate at most min(128 MiB, 2N + 65,536) bytes. The inflated layout uses the AC10 pattern grammar with kind J and at least one dictionary lane. The gap lane must use an AC10 mode. Only slots in patterns may use the three new modes.

For a dictionary lane the usual length stream holds a dictionary and the body holds the codes. Read u16 C (1–65,535 entries) and u32 R (C through 2,000,000 token uses) from the dictionary. Read C token lengths followed by C consecutive byte slices in that order. Each length is a minimal unsigned base-128 little-endian integer in 1–65,535, using at most three bytes. There are no trailing dictionary bytes. The sum of C across the group must be at most 262,144. Entry numbers start at zero.

| Mode | C | Body |
|---|---|---|
| 138 | 1–256 | Exactly R one-byte entry numbers. |
| 139 | 257–65,535 | Exactly R low bytes, then R high bytes. Entry i is low[i] + 256 × high[i]. |
| 140 | 257–65,535 | R primary bytes, then E low bytes and E high bytes. E is the number of primary bytes equal to 255. For the j-th such byte emit entry 255 + low[j] + 256 × high[j]. Other primary bytes directly select an entry. |

Use a separate cursor per lane and per escape stream. Check each entry number against C before reading it. A token is copied verbatim. No interpretation as text or JSON is required. The final event must leave every slot's R codes and all escape bytes consumed. Check the complete AC10 invariants, exact output length, group SHA-256 and archive digest. No dictionary is shared across groups.

The native inverse may cache the concatenation of a literal prefix, token and optional final suffix. This is an implementation detail with a 2 MiB limit per group. Its absence cannot affect the reconstructed bytes. See [encoding choices and reader versions](VALUES.md).

## AC16 exact JSON decimals

The signature is `AC16\r\n\x1a\n`. Methods 29 (`decimals_zstd`) and 30 (`decimals_lzma2`) retain the AC15 size bounds, compression formats and AC10 kind J event grammar. The ordinary gap lane can only use an AC10 mode. Pattern slots may mix AC10, AC15 and decimal lanes. A new group must use at least one decimal lane, mode 141. Older groups keep all their original semantics.

### Shape and literal stream

The length stream of mode 141 starts with the following fields, packed without padding in little-endian order.

| Bytes | Meaning |
|---|---|
| 4 | Number of slot uses R, from 1 through 2,000,000 |
| 1 | Predictor P |
| 1 each | Vector modes for the head H and correction C |
| 4 each | Byte lengths of the H and C vectors |
| R | One shape tag per slot use |
| Remaining | Literal and exponent records in encounter order |

The body is exactly the two vectors, H followed by C. Tag 254 emits the four bytes `null`. Tag 255 consumes a positive u16 length followed by that many literal bytes. Neither tag consumes a vector element. All other tags consume one value from each vector. There must be at least one numeric use.

In a numeric tag the low five bits give D, the original number of fractional digits, 0 through 17. Bit 5 adds a verbatim exponent after the digits. Consume a u8 byte count and a suffix matching `[eE][+-]?[0-9]{1,9}` in full. Bit 6 surrounds the number and any suffix with double quotes. Bit 7 applies a minus sign to zero and is invalid on a nonzero result.

### Integer vectors

One vector emits one signed integer for each numeric use. Let M be that count and L be `10^18 − 1`. Bit 4 of the mode enables differences from the preceding integer, initially zero. Higher bits must be clear. The low nibble selects the following representations.

| Low nibble | Representation |
|---|---|
| 0 | All zeros with an empty body. The difference flag must be clear. |
| 1 | M minimal unsigned little-endian base-128 codes, each one to nine bytes. |
| 2–9 | W equal to the nibble minus one. W planes of M bytes each, least significant plane first. |
| 10–12 | W equal to the nibble minus nine. The same planes, then one minimal base-128 code per all-ones value in order. Add each extra code to the all-ones value, including a possible zero excess. |

Reject codes above `4L`. An even code z denotes `z / 2`, an odd code denotes `−(z + 1) / 2`. Apply the difference flag and check the resulting value against `[−L,L]`. Both vectors, the shape stream and all literal bytes must end exactly with the last use.

### Prediction and spelling

All calculations below use mathematical integers. Let `R(x,q) = floor((x + floor(q/2)) / q)` for positive q. This rounds an exact half toward positive infinity, including for negative x. The implementation bounds intermediate products or splits them into limbs before shifting.

1. **P from 0 through 17.** For `D ≥ P` let `u = 10^(D − P)`. Require `−floor(u/2) ≤ C ≤ floor((u−1)/2)`. The signed mantissa is `H × u + C`. For `D < P` require `C = 0` and use exact division of H by `10^(P − D)`.
2. **P equal to 32 or from 96 through 105.** Decode a signed 24-bit precision grid rank. Let `B = 2^23`, `j = max(0, floor(abs(H)/B) − 1)`, `v = 33 − j` and `n = H − sign(H) × j × B`. Require `j ≤ 33`. When `P ≥ 96` let `q = 10^(P − 96)` and `t = R(n × q, 2^v)`. Increase v by 29 and replace n with `R(t × 2^v, q)`.
3. **P from 64 through 73.** Let `q = 10^(P − 64)` and require `abs(H) < 2^24 × q`. Choose the smallest nonnegative v with `abs(H) × 2^v ≥ 2^23 × q`, capped at 33. Use 33 for zero. Set `n = R(H × 2^v, q)`. If `abs(n) = 2^24`, require positive v, halve n and decrement v.
4. Reject any other predictor. For `P = 32` the mantissa is `R(n × 10^D, 2^v) + C`. For the other binary grids, if `−32 ≤ C < 32` use `R((n + C) × 10^D, 2^v)`. Otherwise use `R(n × 10^D, 2^v) + C − sign(C) × 32`.

Require the mantissa in `[−L,L]`. Print its absolute value in decimal with at least D + 1 digits, padding on the left with zeros only as needed. For positive D insert the period before the last D digits. Emit the sign, quotes and suffix as specified above. Apply all pattern, length, per-group SHA-256 and archive digest checks. The decoder never needs a floating-point conversion, a trained model or the input JSON file.

See [the AC16 encoder and compatibility guide](DECIMALS.md).

## AC17 grids and row references

The signature is `AC17\r\n\x1a\n`. Group methods 31 (`grids_zstd`) and 32 (`grids_lzma2`) share the AC16 size limits, compression formats, gap lane and pattern grammar. Older methods keep their existing semantics. The new body must contain at least one row reference or at least one mode 142 slot. All multibyte integers below are little-endian and unpadded.

### Row events

| Bytes | Meaning |
| --- | --- |
| 1 | ASCII G |
| 1 | Pattern count N, 1 through 254 |
| 4 | Event count E, 1 through the smaller of the output length and 4,000,001 |
| E | One byte per event |
| 4 | Reference count K, equal to the number of events with byte 255 |
| 1 | Reference vector mode |
| 4 | Size B of the reference vector in bytes |
| B | One [AC16 integer vector](#integer-vectors) containing K row IDs in encounter order |
| Remaining | Gap lane, then N pattern descriptions in AC16 order |

When K is zero, the reference mode and B must both be zero. There are at most 2,000,000 nonzero events, counting ordinary rows and copies together. A zero event emits one gap field. An event from 1 through N consumes one ordinary row from that pattern. Number ordinary rows from zero in output order across all patterns. Each such row spans its entire output including template literals. Event 255 reads one ID from the vector and copies the bytes of that previously completed ordinary row, without consuming pattern slots. Require a nonnegative ID strictly below the current ordinary row count. Neither copies nor gaps are assigned an ID.

Reject other events, unused patterns, empty outputs for any event, excess bytes, leftover vector elements and writes beyond the declared group length. The gap lane uses an AC10 mode. Slots can use the AC16 set of modes plus mode 142.

### Grid columns

Mode 142 has the mode 141 layout with two bytes inserted immediately before the first shape tag. They are the shared precision code W from 0 through 18 and a binary shift S from 0 through 30. At least one must be nonzero. When S is positive require P from 0 through 9. The null, literal, exponent, quote and minus-on-zero rules of AC16 remain in effect. Let t be the low five bits of a numeric shape tag.

| Condition | Fractional digit count D | Formatting |
| --- | --- | --- |
| W = 0 | t, at most 17 | Use exactly D digits. |
| W > 0 and t = 0 | W − 1 | Remove trailing fractional zeros after reconstruction. |
| W > 0 and 1 ≤ t ≤ 18 | t − 1 | Use exactly D digits. |

Reject other numeric tags. For S = 0 apply the [AC16 prediction](#prediction-and-spelling) at precision D. For S > 0 use the signed mantissa `R(H × 10^D, 10^P × 2^S) + C`. As in AC16, R rounds exact halves toward positive infinity. The signed head H, correction C and recovered mantissa must each be in `[−L,L]`. Consequently the rounded term before adding C cannot exceed `2L` in magnitude. Use checked integer arithmetic or sufficiently wide intermediate values.

Where the tag requests removal of trailing fractional zeros, divide the mantissa by ten and decrement D while D is positive and the mantissa is divisible by ten. Apply the AC16 spelling rules with the new D, omitting the point at zero digits. Enforce complete stream consumption and the original size and digest checks.

See the [AC17 encoder and compatibility guide](GRIDS.md).

## AC18 text phrases and UTF-8 codes

The signature is `AC18\r\n\x1a\n`. AC18 preserves the AC17 records and adds G methods 33, 34 and 35. Reject them in older versions. N is the declared uncompressed size. The complete payload must be nonempty and at most N bytes. Keep the group SHA-256, stream SHA-256 and all earlier manifest checks. Require exact input consumption at every stage and exactly N restored bytes. All fixed-width numbers are little-endian.

| G | Name | Maximum N | Inverse order |
| --- | --- | ---: | --- |
| 33 | `phrases_ans` | 128 MiB | Layout prefix, phrase stream, word expansion, optional tag or number expansion |
| 34 | `utf8_zstd` | 64 MiB | One ordinary Zstd frame, scalar expansion |
| 35 | `utf8_ans` | 64 MiB | Phrase stream, scalar expansion |

### Choosing the intermediate size

For method 33, read a single layout byte. The table gives the header to consume immediately after that byte. M denotes the target output length of ACA9 word expansion.

| Layout | Extra header | M | Final step |
| ---: | --- | --- | --- |
| 1 | None | N | The word output is final |
| 2 | AC11 tagged-text u32 | Tagged length, strictly between 4 and N | Undo AC11 tags |
| 4 | AC11 notation header and its compressed numeric column | Intermediate length from that header | Undo AC11 notation using the column |

All other layout bytes are invalid. Apply the AC11 header and column bounds unchanged. The remaining payload is one phrase stream. Decode its token bytes, then apply the ACA9 word inverse and any indicated AC11 expansion.

For 34 and 35 there is no layout byte. M equals N. Method 34 expands one Zstd frame with the usual wide-group limits to **fewer than M** token bytes. Method 35 obtains those bytes from one phrase stream. In both cases apply the scalar inverse below directly to the token bytes.

### Phrase stream

1. Read the token length T (u32), precision B (u8) and compressed model length L (u32). Require `5 ≤ T < M`, T at most 64 MiB, B in 9 through 11 and `1 ≤ L ≤ 262144`. Leave at least 40 bytes after the next L bytes.
2. Decode the next L bytes as one Zstd frame with no dictionary, a window at most 256 KiB and a declared and actual size of 213,022 bytes. Reject trailing frame data. The first 65,536 bytes map a two-byte history to a row number. Then read 256 rows of 285 u16 event frequencies, then 29 rows of 27 u16 distance frequencies. Rows are in increasing symbol order. Event rows sum to `2^B` and distance rows to 1024. An entirely zero row is allowed only if never used.
3. Read four u32 values A, C, D and R. The first three are counts of u32 stack words. R is the number of remainder bits, at most 16T. Read `ceil(R/8)` bytes, low bit first. Unused high bits of the final byte must be zero.
4. Read three u64 initial states, each at least `2^32`. Then read the three stacks in order with A, C and D words respectively. No bytes may follow. Each stack supplies words from its end toward its start.

To pull a symbol at precision b, let `v = state mod 2^b`. Find its unique nonempty frequency interval `[a, a + f)` using cumulative counts in the selected row. Set `state = f × floor(state / 2^b) + (v − a)`. If the result is less than `2^32`, pop one u32 from this stack and append it as the low 32 bits after shifting the state left by 32. Reject an empty pop or use of an unpopulated row.

Start with two zero history bytes and no remembered distance. Repeat until T token bytes have been produced.

- Use `256 × penultimate + last` to look up the event row in the history map. Alternate stacks 0 and 1 for every event, beginning with 0. Pull at precision B. A symbol below 256 emits that byte and keeps the remembered distance.
- For a symbol between 256 and 284 let `g = symbol − 256` and `b = floor(g/4)`. Pull distance symbol d from row g on stack 2 at precision 10. Read b remainder bits as unsigned integer t. Length equals `((4 + (g mod 4)) × 2^b) − 2 + t`.
- If d is zero, reuse the last distance. Otherwise require length at least 3, read `d − 1` remainder bits as u, and remember distance `2^(d−1) + u`. All remainder reads use increasing bit positions, first bit least significant. A zero-width read yields zero.
- Require length at most 512, a positive distance no greater than bytes already produced and a copy fitting the remaining output. Copy forward, allowing overlap. History always tracks the last two emitted bytes, including copied bytes.

Require exactly R consumed bits, three empty stacks and all three final states equal to `2^32`. These checks supplement the outer digest.

### UTF-8 scalar inverse

Read a u16 count K and a u32 alphabet byte length H. Require `1 ≤ K ≤ H ≤ 4K`. The next H bytes must contain exactly K valid Unicode scalars in UTF-8, in table order. Reject overlong forms, surrogates, incomplete sequences and values above U+10FFFF. Each entry's UTF-8 width must be at least the width of its index code. At least one byte must remain for codes.

| First byte x | Following bytes | Zero-based index |
| --- | --- | --- |
| 0 to 239 | None | x |
| 240 to 254 | u8 y | `240 + 256 × (x − 240) + y` |
| 255 | u16 z | `4080 + z` |

Read each whole index, require it below K and emit the original bytes of that scalar. Check capacity before each write. Do not normalize, reinterpret a byte-order mark or change line endings. Consume all token bytes. The width rule and final length check support an in-place inverse when a reader also enforces the unread input boundary.

The 0.27 writer can reprice another path and retain two distinct candidate distances during encoding. Only one ordinary stream and its model are serialized. This requires no additional method, flag, stack or decoder memory. See [the AC18 guide](PHRASES.md#search-changes-in-027) for the writer policy, fallback and reader compatibility.

## AC19 ranked 16-bit units

The signature is `AC19\r\n\x1a\n`. Keep all AC18 records and bounds. AC19 adds two G methods. Reject both methods in earlier formats. Neither has a layout byte. Their common inverse expands tokens into exactly N original bytes. Require `0 < stored ≤ N ≤ 64 MiB`.

| ID | Name | Token source |
| ---: | --- | --- |
| 36 | `units16_zstd` | One ordinary Zstd frame with the wide-group limits and no external dictionary |
| 37 | `units16_ans` | One [AC18 phrase stream](#phrase-stream) with M equal to N |

1. Require `5 ≤ T < N` for the number of decoded token bytes. The first two bytes of the tokens hold an unsigned little-endian count A. Require `1 ≤ A ≤ 65281`. Read A literal byte pairs in rank order. Keep both bytes in the order given.
2. Reserve the final byte of the tokens when N is odd. The other bytes after the table are the code stream. It must contain at least `floor(N / 2)` bytes.
3. Let `K = min(256, floor((65536 - A) / 255))`. A leading byte b below K is the rank itself. For b at least K require a second byte c and use `K + 256 × (b - K) + c`. Require every rank below A.
4. Emit the indexed two bytes. Require exactly `floor(N / 2)` codes, all bytes consumed and no write past the output buffer. In-place expansion must copy the table before writing and never overwrite unread codes. Append the reserved byte if present. Check the group's SHA-256 as usual.

For example, `01 00 41 00 00 00 00 00 7f` with N = 9 would have T = N, which is invalid even though the four zero codes can be read. A valid example for N = 11 is `01 00 41 00 00 00 00 00 00 7f`. This produces five copies of `41 00` followed by `7f`. See [selection, memory and compatibility](UNITS.md).

## AC20 fitted grids and sorted alphabets

The signature is `AC20\r\n\x1a\n`. All AC19 records retain their meanings. Add three independent G methods. Reject them in earlier formats. Require `0 < stored ≤ N ≤ 64 MiB` and verify the SHA-256 of exactly N output bytes. Parameters are data. A reader never runs the writer's fitting procedure.

### Method 38, surfaces_ans

Read the following fields in order.

1. Read width W (u16), flags F (u8), ten two's-complement signed bytes and length L (u16). Require `16 ≤ W ≤ 4096`, `F ≤ 7`, coefficient sum 64, `N ≥ 4` and `1 ≤ L ≤ 5736`. Bit 0 of F selects big-endian output words. Bit 1 gives the leading byte count P (0 or 1). Bit 2 selects a high-bit flip. Compute `n = floor((N − P)/2)` and `T = N − P − 2n`. Read P leading and T trailing literal bytes here, both before the table.
2. Read L bytes as a single Zstd frame with no dictionary, a window of at most 16 KiB, declared and actual size 5,480 and no unused input. Interpret it as 20 rows of 137 u16 counts. Each populated row sums to 4,096. An all-zero row is legal only if never used.
3. Require 20 through `20 + 4n` bytes remaining. Read a u32 byte count E and four u32 rANS states, each at least 65,536. Read E bytes of extra bits, least significant bit first. The rest must consist of whole u16 words consumed in forward order.
4. Initialize circular arrays A and B of `floor((W + 4)/8)` zeroes, an index j and two sums u and v initially zero. Decode consecutive batches of eight symbols, shortening only the last batch. Select row `floor(log2(1 + A[j] + floor((u + v)/4) + floor(B[j]/2)))`. After each batch assign `v = B[j] = old A[j]`, `u = A[j] = sum of this batch's expanded unsigned codes`, then advance j by one modulo the array length. Batches do not restart at row boundaries.
5. For code index i beginning at zero, use state x in lane `i mod 4`. Find the symbol s whose nonempty interval `[a, a + f)` contains `x mod 4096`, using cumulative frequencies in symbol order. Set `x = f × floor(x/4096) + (x mod 4096) − a`. If x is below 65,536, shift it left 16 bits and append the next u16. Save the updated state. The unsigned code q is s when s is below 128. Otherwise read `b = s − 121` extra bits as r and set `q = 2^b + r`.
6. Reject all overruns. Require precisely n codes, four final states of 65,536, all words and all E bytes consumed, and zero high padding bits on the last partial byte.

Interpret q as `d = (q >> 1) XOR −(q & 1)`. Reconstruct words modulo 65,536 in row-major order. For the first 2W words, add d to the preceding word, using zero before the first word. On later rows, for columns 0, 1, W − 2 and W − 1, add d to the word one row above. For every other column, form h as 32 plus the coefficient dot product with signed 16-bit interpretations of already reconstructed words. The ten relative offsets, in order, are

```text
−1, −W, −W+1, −W−1, −2, −2W, −W−2, −W+2, −2W−1, −2W+1
```

Add d to `floor(h/64)` if bit 5 of h is clear, otherwise subtract d. Bit numbering starts at zero and applies to the two's-complement representation. After prediction is complete, XOR every word with 32,768 if flag bit 2 is set. Emit the leading literal, words in the chosen order and trailing literal when present. See [fitting and the reader](SURFACES.md).

### Methods 39 and 40, alphabets_zstd and alphabets_ans

1. Read flags F (u8), count A (u16) and length L (u32). Bit 2 marks an uncompressed table. With that bit removed, require layout 0 (UTF-8 scalar), 1 (little-endian unit) or 2 (big-endian unit). Require `1 ≤ A ≤ 65535` for layout 0 or `1 ≤ A ≤ 65281` otherwise, `1 ≤ L ≤ 262144` and at least one byte after the L-byte table.
2. Read exactly L bytes. If compressed, use a single Zstd frame with no dictionary, a window at most 256 KiB and a known size. Require complete consumption and a declared and actual output length between A and 3A bytes. The same length bounds apply to a literal table.
3. For scalars split ranks `[0,A)` at 240 and 4,080. For units split at K from [AC19](#ac19-ranked-16-bit-units). Ignore cuts outside the range. Split each resulting band into successive runs of at most 512 ranks. At each run's start set the next value to zero. Each rank reads one canonical unsigned little-endian base-128 integer of one to three bytes. Bits 0 through 6 are payload and bit 7 means another byte follows. Reject a zero final digit in a multi-byte integer. Add this gap to the next value to obtain the symbol. Set the next value to that symbol plus one. Consume the whole table.
4. For layout 0 require a Unicode scalar, with UTF-8 length no shorter than the code for its rank. Construct the AC18 header consisting of A, the u32 byte length of the encoded scalars and their concatenated UTF-8 bytes. Otherwise require symbols below 65,536 and construct the AC19 header consisting of A and the A words in the chosen byte order. Let H be this reconstructed header's length. Require `H + 1 < N`.
5. Method 39 decodes the remaining payload as a single ordinary wide Zstd frame with no dictionary, limited to `N − H − 1` decoded bytes. Method 40 uses one [AC18 phrase stream](#phrase-stream) with `M = N − H`. Append the decoded bytes to the reconstructed header. Apply the [AC18 scalar inverse](#utf-8-scalar-inverse) or the AC19 unit inverse to this complete token stream. Preserve the unpaired byte for odd N in the unit layouts. See [selection and worked example](ALPHABETS.md).

## AC21 version edits

The signature is `AC21\r\n\x1a\n`. Keep AC20 methods and metadata. Add G method 41 and metadata record `Z`. Reject both under older signatures. Neither requires an external file. All integer fields below are little-endian unless a bit packing rule is given. One MiB is 1,048,576 bytes.

### Method 41, edits_group

For N output bytes, require `0 < stored ≤ N ≤ 128 MiB`. A literal stream holds all bytes outside the target spans. Base references name the literal stream directly, so a patch can never depend on the output of a different patch.

1. Read a method B (u8), literal byte count L and stored literal length S (both u32). Require `2048 ≤ L ≤ N − 2048`, `0 < S ≤ L` and `0 ≤ B ≤ 40` excluding 5 and 6. For B = 0, require S = L and take S raw bytes. Otherwise read a 32-byte SHA-256 followed by S bytes. Decode as a wide group of method B with its existing size limits, exactly L output bytes and that digest. No shared dictionary, recursion or other AC21 frame is permitted inside B.
2. Decode the remaining input as a single Zstd frame without a dictionary. Its declared and actual output length must be the same, between 2 and `min(32 MiB, 3 × (N − L))`. Limit the window to 32 MiB. Reject missing sizes, trailing bytes and concatenated frames. This yields the edit stream.
3. Read a u16 count C in 1…4096. Repeat C times. Read five u32 values `target, base, n, m, length` and then `length` bytes for one patch. Both n and m must be in 2048…1,048,576 and the larger must be at most twice the smaller. Require `7 ≤ length ≤ 2m + 64`.
4. Start the literal and output cursors at zero. Copy exactly `target − output_cursor` bytes from the next literals, advancing both cursors. Reject negative lengths or overruns. Require `base + n ≤ literal_cursor`. Apply the patch using the n literal bytes at `base`, append exactly m bytes and advance only the output cursor. Reject any write past N.
5. Consume the entire edit stream and append all unused literals. Require exactly N bytes and check the outer group SHA-256.

### Metadata Z

Read five u32 fields for group number, byte offset, base length n, target length m and frame length P. Then read a 32-byte SHA-256 of the target and P bytes. Apply the same n and m limits as for method 41. Require `1 ≤ P ≤ 196608` and a complete record within the metadata page. The group must already have appeared in an S extent. The base must lie within that group's reconstructed data, and the target must fit in the current file. X, Y and Z share a maximum of 8192 references and 32 MiB of metadata including tags, descriptors and frames.

Decode P bytes as one Zstd frame with a window up to 4 MiB and no dictionary. Require a known, matching output length of 7 through `2m + 64` bytes and complete consumption. Interpret that output as a patch, restore m bytes, then check the target digest. A metadata patch can only reference a group. It cannot target another metadata patch as its source.

### Patch representation

Each patch starts with a predictor, word width and residual coding (three u8 fields) plus a map length R (u32). Read R bytes of map data and use the remainder for the residual. Within maps and residuals `var` denotes an unsigned base-128 integer using one to four bytes, low seven bits first. High bit 1 continues. Require a final byte with high bit 0 and forbid zero as the final byte of a multi-byte form. Signed values use `signed(v) = (v >> 1) XOR −(v & 1)`. Bit fields are packed low bits first with zero final padding. Require exact consumption of each part.

Start with a zeroed m-byte prediction. Choose one map.

- **0** requires R = 0. Copy the first `min(m,n)` bytes from the base.
- **1** stores at most 32,768 pairs of var integers for length and signed displacement change. Start at destination offset zero with bias zero. Add each change to the bias. For each destination index j in this run, copy `base[j + bias]` when that index is in range and leave zero elsewhere. Each run must have at least one in-range byte. Require the sum of lengths to be m.
- **2** starts with row width W and output row count T, both u16. For W > 0, split the base into exact W-byte rows and require `T × W = m`. For W = 0, split after each LF, keeping it, and include any unterminated final row. Require both T and the number of base rows B to be in 1…32,768. Read T zero-based ranks below B using `max(1, ceil(log2 B))` bits each. Repetition is allowed. With W = 0, read T signed var length corrections after the rank bitstream. Add each correction to the selected base row length. Require positive lengths summing to m. For each row, copy as many bytes as fit, padding a longer row with zeros.

### Residual coding

Reconstruct exactly m residual bytes. Sparse layouts begin with m zeros and set the indicated nonzero bytes. Reject missing or extra data, unknown codes, noncanonical integers, out-of-range positions and overlapping runs. Each sparse run has a positive length. The first may start at zero. Consecutive runs must have at least one zero between them. Use the following layouts.

| Code | Contents |
| --- | --- |
| 0 | m bytes in order. |
| 1 | u32 count C no greater than m, C var gaps, then C nonzero bytes. Starting at index 0, add each gap, write one byte and advance past it. |
| 2 | One count byte per successive 256-byte block, including a partial last block. Read all low index bytes in block order, strictly increasing within each block, then all corresponding nonzero bytes. |
| 3 | u32 run count C no greater than m, C var gaps, C var lengths, then the concatenated nonzero runs. Each gap is measured from the previous exclusive end, starting at zero. |
| 4 | As for code 3. Each gap is split into its high bits as a var and its low byte. Store all high parts before all low bytes, then lengths and values. |
| 5 | u8 bit count b in 1…16, then one count byte per `2^b`-byte tile, including a partial last tile. The counts give the number of run starts in each tile. Require the total C to be at most `ceil(m/2)`. Read C var lengths, C packed b-bit offsets in tile order and all nonzero run values. A run may cross the end of its starting tile. |
| 16 + W | All m residual bytes by column, first column 0, then 1 through W − 1. Column i contains every index `i + j × W < m` for nonnegative j. |
| 96 + W | A nonzero u64 mask below `2^W`, followed by the indicated full columns in increasing index order. Decode all remaining bytes as code 1 over m positions. No sparse location may lie in a masked column. |

For both column layouts W must be one of 2, 3, 4, 6, 8, 12, 16, 20, 24, 28, 32, 40, 48, 56 or 64. Allow only word widths 1, 2 and 4. For widths 2 and 4, read each full residual word v, add `signed(v)` to the corresponding prediction word and wrap to that width. For width 1 and for every byte left over after full words, add the unsigned residual modulo 256. See [selection and diagnostics](EDITS.md).

## AC22 exact numeric fields

The signature is `AC22\r\n\x1a\n`. Preserve AC21 metadata and all earlier group methods. Add independent group methods 42, 43 and 44. They require AC22. The literal stream inside method 41 still permits only its AC20 subset. For each numeric group require `0 < stored ≤ N ≤ 64 MiB`, where N is the uncompressed size. Verify the outer SHA-256 over **all** N original bytes, including any unaligned edges.

### Common header and edges

Read a six-byte header in the order below. All integers in the payload use little-endian byte order except for raw source bytes.

| Field | Type | Meaning |
| --- | --- | --- |
| W | u8 | Word size 4 or 8. Let B = 8W. |
| F | u8 | Bit 0 selects big-endian source words. Bits 1 through 3 give the leading byte count P. Bits 4 through 7 select the scale S. |
| O | u8 | Bit 7 enables the bitmap, bit 5 enables channel layout. Clear both bits to obtain operation A in 0…10. |
| R | u8 | Right rotation before prediction, 0…B−1. |
| L | u16 | Lag in active words, 1…4096. Require 1 for A = 0, at least 2 for A = 5…9 and at most 16 for A = 10. |

Require P < W and N ≥ P + W. The channel flag requires 2 ≤ L ≤ 16 and method 42 or 44. Define C as L with this flag, otherwise 1. Read the following extensions in order.

1. For S = 15 read a u16 grid exponent U. For W = 4 require 2…230. For W = 8 require 2…1993. For other values of S require 0…10 with W = 4 or 0…5 with W = 8.
2. For A = 10 read L pairs of W-byte unsigned integers, intercept followed by slope, in channel order.
3. Read P leading bytes then `(N − P) mod W` trailing bytes. Set M = floor((N − P)/W).
4. Without a bitmap, all M words are active. With a bitmap read a W-byte raw pattern, a u32 compressed length D and D bytes of Zstd. Require 1 ≤ D ≤ 2H + 64 with H = ceil(M/8). Decode H bitmap bytes, low bit first. Require unused high bits zero. One denotes an active word, zero denotes the repeated pattern. Let n be the count of active words. Require 0 < n < M with a bitmap and n = M otherwise. All predictors and channel indices count **only active words**, preserving their order.

For every Zstd payload in these methods require one ordinary frame, no dictionary, no extra data and a declared content size matching the exact required expansion E. Bound the window by the smallest power of two at least max(1024, E). Check the output length.

### Residual stream

A byte shuffle of stride J concatenates the bytes at indices `r, r + J, r + 2J, …` for each r from 0 through J−1. Each lane stops at the input length. Its inverse scatters exactly those bytes back to those indices. A partial final row has no padding.

* **42, precision_zstd.** Decode the remaining payload as Zstd to nW bytes. Undo a byte shuffle of stride WC. Read n little-endian unsigned words.
* **43, precision_ans.** Read a u16 compressed length D in 1…568. Decode D bytes of Zstd to 504 bytes containing 252 u16 frequencies. Read the suffix below, four u32 initial states, then zero or more u16 renormalization words. The entire part following the compressed table has length 20…20 + n(W + 2). Recover n symbols using the frequency table.
* **44, precision_heads.** Read a u32 compressed length D in 1…2n + 64. Decode D bytes of Zstd to n one-byte symbols. Invert a shuffle of stride C, then read the suffix. No frequency table or ANS states follow.

In 43 and 44 the suffix consists of a u32 bit count T ≤ nB followed by ceil(T/8) bytes with unused high bits zero. Read its bits from low to high within each byte. For a symbol h let t = max(0, floor(h/4) − 1). Require t + 3 ≤ B, including for every symbol with positive frequency in method 43. Read t bits with the first bit least significant to obtain b. The residual is `((h − 4t) << t) | b`. For example, h = 8 with suffix bit 1 denotes 9. Require exactly T bits and exact consumption of the group.

For method 43, concatenate each symbol's slots in increasing symbol order. The frequencies must sum to 8192. Number slots from zero, with j the offset within a symbol's own range. Start each state at its stored value, at least 65536. For word i from 0 to n−1, read state x in lane `i mod 4`. Look up slot `x mod 8192` to obtain h, frequency f and j. Replace x by `floor(x/8192) × f + j`. If x < 65536, read one u16 value v and set `x = 65536x + v`. Write the updated lane back. At the end all four states must be 65536 and all renormalization words must have been consumed.

### Predictor inverse

Use arithmetic modulo 2^B. Operation 0 keeps the words as is. For operation 1, XOR each position i ≥ L with the already reconstructed word at i−L in increasing order. For all remaining operations first undo zigzag on every residual q using `(q >> 1) XOR −(q & 1)`.

For operation 10 add `intercept[c] + floor(i/L) × slope[c]` at each index i, with c = i mod L. For operations 2…9 use the following numbers of prefix sums. Each pass at distance d adds word i−d into word i for every i from d through n−1, in order. A distance at least n changes nothing.

| Operation | Passes at distance 1 | Subsequent passes at distance L |
| --- | ---: | ---: |
| 2 | 0 | 1 |
| 3 | 0 | 2 |
| 4 | 0 | 3 |
| 5 | 1 | 1 |
| 6 | 2 | 1 |
| 7 | 1 | 2 |
| 8 | 2 | 2 |
| 9 | 3 | 1 |

Rotate every reconstructed B-bit word left by R, undo its scale exchange and write it in the original byte order. Insert raw pattern bytes at inactive positions. Restore the leading and trailing bytes.

### Scale exchange

For S = 0 use the identity. Otherwise let (m, bias) be (23, 127) or (52, 1023) for W = 4 or 8. The scale is an exchange of disjoint pairs of bit patterns. In each pair one endpoint is the B-bit two's-complement representation of a nonzero signed integer q. The other endpoint is the IEEE binary32 or binary64 representation described below. Swap in **both** directions and keep all words outside the pairs unchanged.

* For S = 1…10 or 1…5 as allowed by W, set k = S−1. Require |q| < 2^m. Pair q with the nearest representable value of q / 10^k. To construct its magnitude with integers, take d = 5^k, e = floor(log2(|q|/d)) and a = floor((|q| × 2^(m−e) + floor(d/2))/d). Combine `((bias + e − k − 1) << m) + a` with the sign bit. The odd d excludes ties. An inverse that estimates q by rounding must re-encode and compare every bit before accepting the match.
* For S = 15 require |q| < 2^(m+1). Pair q with the exact value q × 2^(U−bias). The allowed U places its exponent field strictly between the two lowest and two highest fields. Check that no nonzero significand bit would be discarded during inverse scaling.

Apply the exchange to raw words, including any NaN payloads or signed zeros. Do not convert the input to host floating-point values. See [selection, limits and diagnostics](PRECISION.md).

## AC23 DEFLATE block bodies

The signature is `AC23\r\n\x1a\n`. Preserve AC22 metadata and methods. Add methods 45 (`deflate_zstd`) and 46 (`deflate_lzma2`) only in AC23 or later. They cannot occur in a method 41 literal substream. Require `0 < stored ≤ N ≤ 64 MiB`. Decode one complete, independent Zstandard frame or raw LZMA2 stream with at most a 128 MiB Zstd window or a 64 MiB LZMA2 dictionary. Reject unconsumed bytes. The resulting layout has 8…min(3N, 128 MiB) bytes. Use little-endian integers throughout.

1. Read a u32 with the block count B in bits 0…30 and a join flag in bit 31. Require 1…32,768 blocks. If joined, read a u32 K in 1…65,535, then K u32 offsets into the **original** N bytes. The 12-byte ranges at these offsets must be sorted, non-overlapping and in bounds. The projection places all these ranges in order at its end, after concatenating the intervening bytes. Its length is still N. Without joins, the projection is the original data.
2. Read B rows of four u32s each. They give start and exclusive end in bits of the **projection**, literal count n and match count m. Bit zero is the low bit of byte zero. Require ascending non-overlapping ranges of at least 256 bits ending at or before 8N, and `n + 2m < end − start`. Check arithmetic before indexing or allocating.
3. Read B tables of 160 bytes each in row order. Each byte stores two bit lengths, low nibble first. The first 288 lengths describe literal/length codes, the final 32 describe distance codes. Construct the two canonical alphabets independently as in [RFC 1951 §3.2.2](https://www.rfc-editor.org/rfc/rfc1951.html#section-3.2.2). Zero means absent. Unused code space is permitted. Reject oversubscription and any attempt to emit an absent symbol.
4. Start with a zeroed N-byte projection. For each gap [a,b) before, between and after the ranges, copy bytes from the layout to byte positions floor(a/8)…ceil(b/8) exclusive. The low bits before a and high bits from b that are present in these bytes must be zero. An empty gap at an unaligned offset therefore consumes one zero byte. Gap bytes include any wrapper, block header, unused bits, stored block and other opaque content.
5. Let L and M be the sums of n and m. The remaining consecutive lanes hold L literal bytes, R run bytes, M length bytes, M low distance bytes and M high distance bytes. Derive R by subtraction and require `M ≤ R ≤ M + floor(L/255)`. Consume all lanes exactly, advancing global cursors in row order.
6. For each row, write exactly its bit range, preserving adjoining bits. For each of its m matches sum successive run bytes through the first byte less than 255. Emit that many literal symbols without exceeding n. The next length byte plus 3 gives a length from 3 through 258. Combine the corresponding low and high distance bytes as a u16. The low 15 bits plus one give the distance. Use [RFC 1951 §3.2.5](https://www.rfc-editor.org/rfc/rfc1951.html#section-3.2.5) for length and distance symbols and their extra bits. For length 258 emit symbol 285 unless bit 15 is set, in which case emit 284 with five extra bits of value 31. Reject this flag on every other length. Emit all remaining literals of the row, then symbol 256. Huffman codes enter the bit stream most significant bit first, and extra bits least significant bit first. Never expand a backreference.
7. If joined, split off the final 12K bytes. Scatter these 12-byte slices into the recorded original ranges, filling all other positions from the leading N − 12K bytes in order. Check the group's SHA-256 over all N original bytes after this step.

Neither a valid enclosing file nor a guessed file type is a condition of this inverse. It reproduces bits, including unrelated or damaged sections. See [selection, examples and limits](DEFLATE.md).

## AC24 translated byte runs

The signature is `AC24\r\n\x1a\n`. Preserve AC23 metadata, checksums and all older wide-group methods. Method 47 (`shifts_ans`) reconstructs one group directly. It does not nest a word or text transform. The payload is at most the uncompressed size N, which must not exceed 64 MiB. Its prefix is a byte H in {0, 1}, followed by a little-endian uint32 M in 1…262144 and exactly M bytes of one Zstd frame. Require the declared expansion size below, a window of at most 256 KiB, no dictionary, no concatenated frames and no trailing data within M. The remaining payload must contain at least 40 bytes.

### Probability tables and literal order

Let R be 58 if H is zero and 232 otherwise. The expanded table occupies exactly `65536 + 2*(256*285 + R*54 + 4*256) + 257*64` bytes. Read these sections consecutively.

1. A 65,536-byte context map. The previous two output bytes, older first and padded with leading zeroes at the start, form a big-endian index. The byte at that index is the event row r.
2. 256 rows of 285 little-endian uint16 event frequencies. Follow them with R rows of 54 distance frequencies, then four rows of 256 translation frequencies, all uint16. Each row sums to 2048 or is completely unused. Decoding from an unused row fails.
3. A palette of 64 distinct bytes. Then 256 permutations of 0 through 63, each stored as 64 individual bytes. Validate even the rows not selected by this group. Append the 192 bytes absent from the palette, in increasing numerical order, to form the global alphabet.

### Three stacks and a shared remainder

Read four little-endian uint32 values A, B, C, L. L counts remainder bits and must be at most 16N. Read `ceil(L/8)` bytes of remainder data, least significant bit first, with zero high padding. Read three little-endian uint64 states at least 2³² each, then exactly A, B and C little-endian uint32 words for their stacks. Pop the last word of the corresponding stack first. Reject underflow.

For each rANS pull with state v, take the unique symbol whose cumulative interval [a, a+f) in numerical symbol order contains `v mod 2048`. Replace v by `floor(v/2048)*f + (v mod 2048) - a`. When the new v is less than 2³², replace it by `v*2³² + pop()`. Events alternate between the first and second stacks, starting with the first. Use the third stack for both distance and translation symbols.

### Events

Start with previous distance D and previous-copy indicator F both zero. Repeat until exactly N bytes have been written.

- For a literal rank 0…63, let p be the number of bytes already produced. Use as recent bytes those in positions `max(0,32*floor(p/32)-32)` through `p-1`. Take the palette in permutation r. Stably place its recent values first, followed by the rest, then select the zero-based rank. For ranks 64…255 use the corresponding global alphabet byte directly. Append it and set F to zero. Keep D unchanged.
- For event `256+g` let b be the count of thresholds 16, 256 and 4096 strictly below D. Decode a distance symbol from row `2*g+F` if H is zero or `8*g+2*b+F` otherwise. Distance symbols 27…53 indicate a translated copy. Subtract 27 in that case to get the distance code d. Read one nonzero translation byte from the row indexed by the count of thresholds 0, 8 and 14 strictly below d. For ordinary copies use a translation of zero and consume no translation symbol.
- Let t be `floor(g/4)`. The copy length is `(4 + g mod 4)*2^t - 2` plus the next t remainder bits as an unsigned integer. Reject lengths above 512. If d is nonzero, reject length two and set D to `2^(d-1)` plus the next d−1 remainder bits. Code zero retains D. Require D between one and p, and length at most N−p.
- Copy forwards one byte at a time. Add the translation modulo 256 to the byte D positions back, even if that byte was just produced by this same copy. Every byte contributes to recency and the next context, including bytes that cross a 32-byte boundary. Set F to one.

Finally require consumption of exactly L remainder bits and all three stacks, all states equal to 2³² and the group SHA-256 over the N original bytes. See [selection and examples](SHIFTS.md).

## AC25 binary glTF and fixed record filters

The signature is `AC25\r\n\x1a\n`. Keep AC24 metadata, digests and older methods. IDs 48 and 49 are `mesh_zstd` and `mesh_lzma2`. Use the existing wide Zstd or raw LZMA2 reader, respectively, with an expansion cap of `N + 4 + 24*min(8192,N)`. The group size N ranges from one byte through 64 MiB. Check the SHA-256 of all N bytes after inversion. The reader consumes fixed arrays in the byte stream. It uses integer operations throughout, without a glTF parser or URI access.

Methods 50 and 51, `mesh_wrap_zstd` and `mesh_wrap_lzma2`, compose exactly two transforms. Let `U=min(64 MiB,N+4+24*min(8192,N))`. Limit the Zstd or raw LZMA2 output to `min(128 MiB,4+3*U)`. Its first little-endian u32 is a length `L` in `4..U`. The remaining bytes must be a complete AC23 DEFLATE token layout of at most `min(128 MiB,3*L)` bytes. Reconstruct exactly L bytes, then apply the AC25 directory below for exactly N bytes. No further nesting is possible. The stored frame must fit within N bytes. Check the final digest as for methods 48 and 49.

### Directory and dependencies

Read a little-endian u32 count C in 1..8192 and C descriptors `<IIIII4B` with fields `offset,n,u,ref,aux,w,k,mode,ids`. Each output interval is `[offset,offset+n*w*k)`. Require ascending disjoint intervals inside N, `1 <= n <= 12*2^20`, `w` in {1,2,4}, `1 <= k <= 64` and `w*k <= 252`. Each record has k little-endian words of w bytes. A body for each descriptor follows in directory order. Each body is at most as long as its output interval. All uncovered bytes follow, in original order, with no extra data. Put each gap, including the final suffix, back exactly once.

- When `u=0` require `ids=0`. Modes 6 and 7 have `k=1` and body length `aux`. The other modes require `aux=0` and a full `n*w*k` bytes.
- When `u>0` require `u<n`, `u<=2^20`, `ref=0` and a mode other than 6 and 7. Read `aux` bytes as an array of n scalar indices in method `ids`, an integer from 0 through 7. Use width 1 for u up to 256, 2 for u up to 65536 and 4 otherwise. Modes 0 through 5 require exactly n times that width. The next `u*w*k` bytes are u unique records coded with `mode`. Decode them and expand the table in index order. Require every index below u.
- Only modes 8 through 12 can use `ref`. They require `w=4` and `k<=4`. For a table use its own n indices and u vertices. Otherwise use n vertices and require a one-based reference into the directory. The referenced descriptor must be an independent, non-table scalar array with mode 0 through 7, of any allowed width. A forward reference is legal. Decode independent arrays first. Chains and cycles are invalid.
- In both traversal cases V, the number of vertices, is at most `2^20`. The number of indices must be a positive multiple of three no greater than 12V. Validate every index against V, including references after all vertices have been visited.

### Ordinary arrays and scalar IDs

All word arithmetic wraps modulo `2^(8*w)`. Interpret a zigzag code q as `(q >> 1) XOR -(q & 1)`. Mode 0 copies bytes in record order. In modes 1 through 5 and 8 through 12 read one plane per byte position. For a stream of L records, byte b of word j in record i is at `(j*w+b)*L+i`, least significant byte first.

| Mode | Reconstruction for word j |
| --- | --- |
| 1 | Join the byte planes directly. |
| 2 | XOR the code with the previous word. |
| 3 | Add the signed difference to the previous word. |
| 4 | Add the signed difference to twice the previous word minus the penultimate word. |
| 5 | Add the signed difference to the word three records back. |

Missing history is zero. Modes 6 and 7 have one tag per element followed by E literals stored as w planes of E bytes. Mode 7 alone starts with a one-byte selector in {0,1} before the tags. Infer E from the remaining byte count divided by w. Require exact divisibility, `0<=E<=n` and consume all E entries. Maintain a frontier f and previous value p, initially zero. After each x set `f=max(f,x+1)`, reducing the result to the word width after the comparison. Set `p=x`. A recent value at distance d requires at least d earlier outputs.

Mode 6 uses tag 0 for f, tags 1..16 for the value that distance back and tag 255 for the next literal. For every other tag set `q=tag-17`. Add the zigzag-decoded `q>>1` to f if q is odd or to p if q is even.

Mode 7 uses depth D of 16 or 32 for selector 0 or 1 respectively. Allocate a power-of-two row count `min(32768,next_power_of_two(max(32,2*n)))`. Here next power includes the argument itself if already a power of two. Row i is an initially empty list of up to eight values. Address x's row by `(x XOR (x>>16)) AND (rows-1)`.

- Tag 0 gives f. Tags 1..D select recent values. For tags D+1..D+16 set `j=tag-D-1`. Use p's row for j below 8 and the penultimate output's row otherwise. Require entry `j mod 8`, counting from zero at the front.
- Tag 255 adds the zigzag-decoded next literal to p. For other tags set `q=tag-D-17`. Selector 0 adds the zigzag-decoded q to p. Selector 1 adds the zigzag-decoded `q>>1` to the value three positions back if q is odd, or to p if q is even.
- After each complete triple (a,b,c), process pairs (b,c), (a,b), (c,a), in order. For pair (x,y) skip the update if y is already present in x's row. Otherwise push y to the front of x's row, then x to the front of y's row. Truncate each to eight after each push, even when the two rows alias. A final incomplete triple needs no update.

### Triangle traversal

The residuals are V planar records in visit order. Each ID is marked after its first visit. Initially no vertex is marked. For each triangle (a,b,c) process (x,y,z) in rotations (a,b,c), (b,c,a), (c,a,b). Ignore a marked x. A missing prior vertex predicts zero. Add the signed residual for each word to its predictor modulo `2^32` and write it at vertex x.

- Mode 8 predicts from the most recently visited vertex.
- Mode 9 chooses z if marked, else y if marked, else the most recently visited vertex.
- Modes 10 and 11 start with mode 9. When both y and z are marked and the exact edge (y,z) is present, predict `word[y]+word[z]-word[opposite]`. Mode 11 uses the involution `v XOR 0x7fffffff` for words with the high bit set, leaving other words alone. Apply it to each predictor operand and to the result of the addition.
- After each complete triangle update edges (a,b), (b,c), (c,a) with opposite IDs c, a, b respectively. The power-of-two slot count is `min(65536,next_power_of_two(max(32,2*V)))`. Sort endpoints low, high. Use slot `((low*2654435761) XOR (high*2246822519)) AND (slots-1)`. Replace the slot, storing both endpoints and the opposite ID. A lookup requires both endpoints to match.
- Mode 12 uses the edge lookup and folded residual of mode 11. On an edge hit predict a binary32 word from the three **unfolded** words a, b and c at y, z and the opposite vertex. If a field has exponent 255, or the largest and smallest effective exponents among nonzero values differ by more than 31, use a. The effective exponent is the encoded exponent or 1 when it is zero.
- Otherwise compute a + b − c exactly. One integer implementation represents each word as its signed 23-bit fraction with an implicit leading one for a normal number. Shift this integer left by `31 + effective_exponent - E` with E the largest effective exponent. Use zero for both signed zeros. The sum in those units has a magnitude below 2^57 and fits in a signed 64-bit integer. Normalize and round **once** to nearest binary32 with ties to even, including subnormals. Exact zero gives positive zero. If the rounded value overflows, use a. Apply the mode 11 fold to the predicted word, add the unzigzagged residual modulo `2^32` and undo the fold. Rounding affects only the prediction. All original bits are restored.
- Finally visit unmarked vertices in increasing ID order, each predicting from the last visit. Apply the same fold for modes 11 and 12. Shared traversals may run together only with the same index array, V and visit rule.

See [selection and examples](MESH.md).

## AC26 MIDI channel events

The signature is `AC26\r\n\x1a\n`. AC25 metadata, file records, integrity checks and earlier methods remain valid. IDs 52 and 53 add `midi_zstd` and `midi_lzma2`. Use the existing wide Zstd and raw LZMA2 decoders respectively. Expand at most `min(96 MiB, 2*N + 33)` bytes for a group of `N` original bytes in `1..64 MiB`. There is exactly one layer of event columns. The inverse must produce N bytes and match the group SHA-256. It never opens an embedded file.

### Layout

All counts are unsigned little-endian 32-bit integers. A one-byte mode precedes eight counts. Immediately after this 33-byte header come eight byte arrays with those lengths in the following order. A zero count takes no space in the array region.

| Position | Column | Count rule |
| --- | --- | --- |
| 0 | Tags | `1 <= E <= floor(N/2)` |
| 1 | Time bytes | `E..4*E` |
| 2 | Start keys | A |
| 3 | End keys or queue positions | B |
| 4 | Other first values | C, with `A+B+C=E` |
| 5 | Start velocities | A |
| 6 | Explicit release velocities | At most B |
| 7 | Other second values | At most C |

After the arrays, read run descriptors until exactly E events have been processed. Each descriptor gives a positive event count, the length of a literal prefix, then that many literal bytes. Emit the prefix first and then the declared number of events. Never advance an array beyond its own end. Allow at most 65,536 runs. Reset predictors at each run. Literal prefixes may contain any bytes, including track headers and system messages.

Each event starts with the next time value in column 1. Copy the bytes through the first byte with bit 7 clear. Reject missing terminators and values longer than four bytes. Preserve leading zero groups exactly. Read a tag from column 0. Bits 0–3 give the channel. Bits 4–6 give the operation. Bit 7 says whether to write a status byte. If set, write the tag except for operation 7, which writes `0x90 | channel`. If clear, emit no status byte. The inverse does not infer status from earlier output.

| Operation | First output field | Second output field |
| --- | --- | --- |
| 0 | End key from column 3 | Column 6 |
| 1 | Start key from column 2 | Nonzero velocity from column 5 |
| 2, 3, 6 | Column 4 | Column 7 |
| 4, 5 | Column 4 | None |
| 7 | End key from column 3 | Literal zero, consuming no velocity |

All data fields are seven-bit values. The only high-bit form in these data columns is a queue position in column 3. Tags, time bytes and literal regions are exempt from the seven-bit field rule.

### Predictors

Mode values are 0 through 7. Bits are independent. All predictor state is per channel within a run.

- Bit 1 (value 2) predicts the next start key. Add the value in column 2 to the previous reconstructed start key modulo 128, starting from zero.
- Bit 2 (value 4) applies the same rule to the start velocity in column 5 with its own history. Reject a reconstructed zero. Operations 0 and 7 leave both histories unchanged.
- Bit 0 (value 1) enables a list of at most 128 start keys per channel. Begin empty. After each start, append the reconstructed key if the list has space. Repeated keys are distinct entries. An end token below 128 emits that key without modifying the list. A token at least 128 selects zero-based position `token - 128`, oldest first. Require the list feature and an existing entry. Emit that key and remove just this entry, preserving order.

A disabled predictor leaves the corresponding value literal. After the last event require exact exhaustion of all eight arrays, with no unfinished run. Treat every remaining byte as a literal suffix whose length must equal the remaining output length. Reject any out-of-bounds read, overrun or count mismatch.

### Decoding example

A mode 7 body with counts `(4,5,2,2,0,2,1,0)` and one run of four events with no prefix or suffix has the following columns in hex.

| Tags | Times | Starts | Ends | Other | Velocities | Explicit releases | Other seconds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `90 10 70 80` | `00 81 00 18 00` | `3c 01` | `80 80` | — | `40 10` | `20` | — |

The output is `00 90 3c 40 81 00 3d 50 18 3c 00 00 80 3d 20`. The second start and the silent start omit the status byte. Each end removes the oldest active key. The small example illustrates the wire format. The encoder requires more events before attempting compression.

See [selection and examples](MIDI.md).
