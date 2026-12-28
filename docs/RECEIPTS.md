# Extract one member with a trusted receipt

ACA 0.33 can reuse the result of a successful full verification of an ACA6 through AC26 archive. This can help if you keep returning to a single file in a large collection. Existing archives work without repacking. There is no new archive magic or persistent cache.

## Decide what to verify

| Operation | Groups decoded | Checked on this call |
| --- | --- | --- |
| `verify` | All | Full archive including the stream checksum, plus a reusable receipt |
| `restore --member NAME` | All | Full archive including the stream checksum |
| `restore --member NAME --receipt VALUE` | Only the groups needed by the selection | Saved index, selected data, needed groups and predictions |
| `list` | None | Unverified listing |

Use the default for a one-time restore, when the receipt is missing, when the source may have changed, or when the health of the entire backup matters. Run a fresh full verification to detect corruption elsewhere. If every group is required, expect little benefit from a receipt.

## Command line

Use the archive name and exact member name from your own listing. The destination must be absent. For example, on PowerShell with a trusted local snapshot, start by verifying once.

```powershell
aca list snapshot.aca
$check = aca verify snapshot.aca | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $check.verified -ne $true -or -not $check.member_receipt) {
    throw "Need a successful full verification of a solid archive"
}
$receipt = $check.member_receipt
```

Keep that value independently of the archive. For a later request in the same session, use a fresh destination each time.

```powershell
aca restore snapshot.aca restored-01 --member assets/mesh.bin --receipt $receipt
aca restore snapshot.aca restored-02 --member assets/textures --receipt $receipt
```

A file keeps its original path. A directory selects its entire subtree. Older non-solid archives still support their usual operations and cannot issue a member receipt. With no receipt, a member request retains full verification.

## API and MCP

```python
from pathlib import Path
from aca.archive import read_archive

source = Path("snapshot.aca")
check = read_archive(source)
if not check["verified"] or "member_receipt" not in check:
    raise ValueError("A verified solid archive is required")
saved = check["member_receipt"]
one = read_archive(
    source, mode="restore", destination=Path("new-folder"),
    member="assets/mesh.bin", receipt=saved,
)
assert one["verification_scope"] == "member" and one["selected_verified"]
assert not one["archive_verified"] and not one["verified"]
```

With MCP, look for `aca_status.member_receipts`. Use the completed result of `aca_verify`. Send its `member_receipt` as `receipt` with the exact `member` on `aca_restore` in write mode. Observe the final result of the job. See [MCP](MCP.md) for workspace and quota rules.

A partial result sets `selected_verified=true`, `archive_verified=false`, `verified=false`, `verification_scope="member"` and `stream_sha256=null`, even if a particular selection happened to need every group. On a full solid verification or restore the scope is `archive`. Only full solid verification issues `member_receipt`. A member receipt cannot be requested with listing or supplied to verify.

- `decoded_groups` and `skipped_groups` count the data groups visited and omitted. Together they equal `solid_groups`.
- `group_payload_bytes` counts the stored byte lengths of visited groups. The reader also scans headers, dictionary data and every metadata page. This counter excludes them. It is not a disk I/O measurement.
- `decoded_bytes` counts expanded group data. `selected_bytes` counts the requested file bytes. Shared data and a large solid group can make these numbers very different.
- `decoded_predictions` counts completed prediction records. All referenced bytes are checked as part of their group.

## What the receipt covers

A receipt is a commitment to the original index and its content hashes. It is **not** a signature. A receipt supplied alongside an untrusted archive offers no independent assurance. Keep independent originals. Use stable local snapshots and retain a previously verified value in a trusted location. A path, a modification time or a current listing alone does not establish identity.

The ASCII prefix is `aca-index-v1-` followed by 64 lowercase hexadecimal SHA-256 digits. Hash the following byte sequences in order.

1. ASCII `ACA member index v1` followed by a single zero byte.
2. The eight-byte archive magic.
3. In physical record order, each one-byte tag, including E, and its fixed header if present. Include the little-endian u32 dictionary reference on a G record when its codec requires one. Skip dictionary bodies, group frames and metadata page frames in this pass. K and G headers include digests.
4. The stored 32-byte footer and the entire archive length as a little-endian u64.
5. All stored M page frames again in physical order, using their exact compressed bytes, without repeating their tags or headers.

The reader checks record and path validity, all page lengths, hashes, extents and references. It validates dictionaries. The receipt must match before staging begins. The reader takes the union of the groups containing selected extents and the source groups for selected X, Y and Z predictions. Predictions reference stored groups directly. The same worker checks the complete decoded SHA-256 of each needed group before using its bytes and checks every selected prediction digest. The output quota applies to selected bytes. Workspace estimates are not process memory limits. Archive stamp and output count checks still apply before publication.

Unrelated group bodies are skipped by seeking. The original full stream hash is **not** recomputed in this mode. Damage to an omitted frame can go undetected. An equivalent encoding that yields the same verified group bytes can also pass. Use full verification to check the exact stored stream. See the [format](FORMAT.md) and [operating limits](../SECURITY.md).

## Reproduce the extraction comparison

Use Python 3.14 or later, isolated extended installations of ACA 0.31 and 0.32, and the 0.33 source tree with its extended reader. Obtain the pinned public inputs following the [matched-reader experiment](PIPELINES.md). The same writer builds one archive for each profile. The two readers then use that exact file. Choose one of `library`, `collection`, `silesia`, `sqlite`, `cpython`, `cldr`, `combined` or `sessions`. The command below measures `silesia` and prints both result objects.

```text
python -m examples.member_study --case silesia --inputs INPUTS --writer ACA31 --reference ACA32 --scratch TEMP
python -m examples.member_dashboard docs/results/public-0.33.json review.html
```

The second command rebuilds the public dashboard from the published timings without downloading any source data. It refuses to overwrite an existing file. The report includes the cost of a separate initial verification as well as the steady-state measurements.

[All results](PUBLIC-0.33.md) · [한국어](PUBLIC-0.33.ko.md) · [Interactive calculator](PUBLIC-0.33.html)
