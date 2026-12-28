# ACA · AI Compression Agent

**Compress related files together. Restore them offline without an AI model.**

[한국어](README.ko.md) · [Public comparison](docs/PUBLIC-0.33.md) · [Interactive results](docs/PUBLIC-0.33.html) · [MCP setup](docs/MCP.md) · [Format](docs/FORMAT.md) · [MIT](LICENSE)

ACA is an experimental lossless archiver for project snapshots, SQLite databases, JSON, multilingual text and numeric arrays. It can reuse bytes across files and group similar fields before compression. The command-line planner works locally. An optional MCP client can propose reversible rules based on a sample. Python handles restoration, with optional C acceleration.

> **Before you start**
>
> Work on a stable copy and keep independent backups. ACA archives are unencrypted. Restoration preserves file contents, relative paths and empty directories. See [format limits](SECURITY.md) for details.

## Try it on synthetic data

From the repository root, use Python 3.14 or later with `compression.zstd`.

```sh
python -m aca demo
```

The demo packs, verifies and restores a temporary sample. Look for `verified` and `original_bytes_equal` in its output. Both should be `true`.

To install locally, run `python -m pip install .` in a virtual environment. Add `python -m pip install ./native` for basic acceleration with a working C compiler. The benchmark uses [the extended decoder build](CONTRIBUTING.md#extended-decoder-build).

The portable Python reader handles the same formats. Predictors, character codes and numeric layouts can take substantially longer without the C module.

## Archive a stable sample

Place a small representative copy in `copies`. Use a consistent snapshot for a live database. Choose new output paths outside the input and keep the source unchanged between planning and packing.

```sh
python -m aca plan copies --optimize --by-extension --sample-mib 3 --save plan33.json
python -m aca pack project.aca copies --plan plan33.json -j 4 --pack-memory-mib 2048
python -m aca verify project.aca
python -m aca restore project.aca recovered --memory-mib 512 --group-workers 4
```

`--sample-mib` limits file content read while planning. The planner still walks metadata and the packer reads the entire input. The memory options guide how much work to schedule concurrently. Keep independent originals and compare restored files.

| Priority | Add to the plan command |
| --- | --- |
| Balance size and speed | Use the example as written |
| Prefer fast reads | `--goal fast` |
| Spend more time packing to minimize size | `--goal smallest --deep` |

0.33 supports [repeated member extraction](docs/RECEIPTS.md). Save `member_receipt` separately after a trusted `verify` and supply it with `restore --member` using `--receipt`. This checks the selected data only. Use `verify` to detect damage elsewhere. Ordinary extraction continues to verify the whole archive. See also [text decoding](docs/PIPELINES.md) and [structural optimization](docs/OPTIMIZE.md).

## Public measurements

### Full restoration

The [0.32 reader study](docs/PUBLIC-0.32.md#general) measured 1,297,263,073 bytes in its General suite on Windows. ACA read archives written by 0.31. These numbers describe that workload and hardware.

| Method | Stored bytes | File restore (MiB/s) | Single-worker memory decode (MiB/s) |
| --- | ---: | ---: | ---: |
| ACA Deep | 237,418,421 | 448.62 | 197.14 |
| ACA Balanced | 255,182,332 | 683.06 | 369.38 |
| TAR + XZ 9e | 269,910,144 | 114.85 | 125.75 |
| TAR + Zstd 22 | 278,156,751 | 400.77 | 597.90 |

The file test includes reading, decoding, verification and writing. ACA used up to four group workers. TAR timings include process startup. In memory, each reader decoded preloaded data with one worker and checked SHA-256. Zstd was fastest in that test. See the [per-dataset results](docs/results/public-0.32.csv) for cases where the ranking changes.

### Repeated extraction in 0.33

We measured 39 members from eight public datasets on existing 0.31 Fast and Deep archives over 1,862 trials. Across the 46 combinations that could skip groups, median default to selective time was **1.97×**. It was **0.99×** across the 32 combinations that needed all groups. Including initial verification, five reads of the same selection have a lower estimated cost for 37 of 78 combinations. See the [matched-reader study](docs/PUBLIC-0.32.md) for archive sizes and full restore throughput.

[Study](docs/PUBLIC-0.33.md) · [Offline charts](docs/PUBLIC-0.33.html) · [CSV](docs/results/public-0.33.csv) · [Trial data](docs/results/public-0.33.json) · [Earlier comparisons](docs/BENCHMARKS.md)

## Connect an agent

```sh
python -m pip install ".[mcp]"
python examples/mcp_roundtrip.py
mkdir input
mkdir output
python -m aca connect --input-root input --output-root output --client codex
```

The example uses temporary inputs and a real stdio client. The final command prints read-only configuration for the two disjoint directories. Register it in your MCP client. The [agent skill](.agents/skills/aca/SKILL.md) is bundled and served at `aca://guide/skill`. In another project, run `aca skill .agents/skills/aca` to copy it to a fresh directory. Skill discovery and server registration are separate.

> Use $aca to compare two snapshots. Analyze up to 4 MiB for record widths and repeated fields. Try new reversible rules against built-ins on up to 12 more MiB. Show size and measured restore speed. Stop after the plan.

Add `--allow-write` to your server configuration to enable packing or restoring under the output root. See [MCP tools and permissions](docs/MCP.md), [rule authoring](.agents/skills/aca/references/rules.md) and [example field programs](examples/fields.json).

## What ACA preserves

- Explore [SQLite records and indexes](docs/INDEXES.md), [integer columns](docs/INTEGERS.md), [JSON schema and values](docs/VALUES.md), [tables](docs/TABLES.md), [shared rows](docs/GRIDS.md), [text](docs/PHRASES.md) and [cross-file prediction](docs/STRUCTURAL.md).
- 0.33.0 reads ACA1 through ACA9 and AC10 through AC26. It stores file bytes, relative paths and empty directories. ACLs, timestamps, alternate streams, sparse allocation and link identity are outside the format.
- Archives are unencrypted. Use trusted local copies. Keep private archives, plans and generated client settings out of public repositories.

[Older commands and examples](docs/WORKFLOWS-0.21.md) · [Security and limits](SECURITY.md) · [Contributing and tests](CONTRIBUTING.md)
