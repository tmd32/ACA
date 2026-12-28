# Contributing to ACA

Small changes with a reproducible synthetic example are welcome. Describe the use case, expected bytes, observed bytes and reproduction steps. Do not attach customer data, private paths, saved plans, client settings or real backup archives.

## Local checks

Use a fresh Python 3.14+ virtual environment.

```sh
python -m pip install ".[mcp,dev]"
python -m ruff check aca tests examples native
python -m ruff format --check aca tests examples native
python -m unittest discover -v
python -I -m aca demo
python examples/mcp_roundtrip.py
python -m examples.compare
python -m pip install ./native
python -m unittest tests.test_rules tests.test_fields tests.test_structures -v
python -m examples.rulebench --cases motion --repeats 1
python -m build
```

The tests exercise only temporary synthetic inputs. The transport test requires the optional MCP extra. Test installed distributions outside the source tree so that imports and bundled skill files are checked independently.

## Extended decoder build

Use a fresh copy of the source tree and a Python 3.14+ environment with a working C compiler. The basic build requires no external codec source. The extended build links the fixed Zstd and LZMA2 decoders. The fetch step explicitly downloads two versioned source archives, checks each SHA-256 and writes only selected files to the local build copy. It refuses existing files. Neither installation nor restoration runs this script automatically.

```powershell
python native/fetch_sources.py
$env:ACA_FRAME_CODECS = "1"
python -m pip install --no-cache-dir --force-reinstall ./native
python -c "import aca_kernels_v1 as k; assert all(hasattr(k, method) for method in ('word_order', 'midi_split', 'unmidi', 'mesh_filter', 'mesh_distinct', 'mesh_expand', 'unmesh', 'mesh_group', 'shift_hits', 'shift_candidates', 'unshifts')) and hasattr(k, 'phrase_candidates') and hasattr(k, 'deflate_tokens') and hasattr(k, 'undeflate') and hasattr(k, 'precision_measure') and hasattr(k, 'unprecision') and hasattr(k, 'assemble_edits') and hasattr(k, 'edit_anchors') and hasattr(k, 'pipeline_frame') and hasattr(k, 'alphabet_frame') and hasattr(k, 'unsurface') and hasattr(k, 'units16_frame') and hasattr(k, 'phrase_frame')"
python -m unittest discover -q
```

For a POSIX shell use `export ACA_FRAME_CODECS=1` in place of the PowerShell assignment. To return to the basic build, unset the variable and install from a fresh build directory. Keep the generated dependencies outside distribution sources. The extended wheel includes its Zstd license.

Use `python -E -S -m unittest discover -q` from a clean source tree to exercise the portable reader. With no site packages, optional C and MCP transport tests are skipped. Report those separately from a fully equipped run.

## Review checklist

- Keep the decoder offline, bounded per block and usable without the SDK. Add round-trip, malformed input and compatibility tests for codec changes.
- Document new on-disk IDs and incompatible versions. Keep old readers available for experimental archives.
- Keep the CLI and MCP layers on the same engine. Document sample limits, omitted files, caller-visible output and write behavior. Exercise both default and explicitly write-enabled configurations.
- Include a low-redundancy control in benchmark proposals. Report planning, packing and restore costs with CPU, Python, versions, data shape and cache conditions.
- Keep release files limited to code, manifests, tests, synthetic examples, the skill, license and documentation. Check the staged paths before publishing.
