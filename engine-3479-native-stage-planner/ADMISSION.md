# Runner-local native payload admission (dry-run only)

This companion module extends the metadata planner on this branch. It has no network downloader, Actions workflow, archive builder, linker, Apple SDK, stock framework, or retained object artifact. It opens only local, explicitly staged ZIPs supplied by a provider. This is preparation for a separately authorized old Flutter 3.47.9 native-link experiment, not the experiment itself.

## What admission checks

1. Load the fixed old graph and pinned v7 metadata, plus optional exact post-v7 producer/shader receipt locks. Recompute the entire plan from the trusted catalog and the explicit selection. Every required original graph target must have exactly one selected candidate. A draft, missing/unselected/ambiguous slot, changed order or forged ready flag is rejected before touching a ZIP. The six original archive sets and their exact historical member order come from the planner, never from arbitrary input.
2. Process one artifact at a time. The artifact provider supplies a ZIP and independently obtained GitHub metadata: ID, current nonexpired state, size/digest, and matching expiry where recorded. Full physical ZIP size and streaming SHA-256 are checked, then the ZIP member list and full CRC are checked. Reject duplicate, traversal, absolute, link/special/encrypted member, ancestor collision, excessive member count or expanded size. The original local ZIP is never modified. A future on-demand provider may delete only its own temporary download when its context exits.
3. Check the actual producer manifest row, exact target/status/profile/source/native/raw hashes and byte sizes. Recheck compact receipt-lock manifest/summary digests, old historical/actual driver digests, raw repeat evidence and generated profile member paths. Legacy v7 normalized metadata anchors older provenance rows; any producer platform field present must agree, and physical native platform is always independently checked. A distinct actual producer receipt archive is handled separately, with matching actual original per-target log in the payload archive. Unsupported schemas fail closed.
4. For tar.zst use the actual packed receipt and co-located producer provenance to validate every member's path, exact size, SHA and status, including unselected/raw members. Write only the compressed container to scratch, verify its hash/size, stream the decoded tar through a SHA-256/byte-count reader, validate exact member order/identity/regular-file types and all member digests, drain tar padding and verify the entire inner tar SHA. Never materialize the decompressed tar or any raw/unselected object. Direct ZIPs admit only the selected native member and confirm the recorded dual-retained raw member exists at the expected path (no raw credit).
5. Materialize each selected native object once, at the exact original target path under a new private temporary stage using exclusive creation. Validate actual byte size/SHA, Mach-O 64-bit ARM64 MH_OBJECT header and complete load-command extent, exactly one LC_BUILD_VERSION iPhoneOS platform 2/minimum 15.0. Reject any raw/member-path alias. No candidate is admitted until all selected actual producer manifests and native payloads have been verified and the temp directory contains exactly the selected objects.
6. Disk preflight checks a conservative temporary lower bound: sum of selected native bytes + largest selected ZIP + largest nested compressed container + 16 MiB reserve. Temporary disk and retained remote artifact quota are separate. Linker/toolchain disk must be separately evaluated later.
7. Return native receipts in original expanded object order and **instructions** for the exact six original archives, including basename, SHA and source path of each ordered member. This module never calls ar/ranlib, creates a library, coalesces objects or links. Output has `link_permitted=false`, `strict_link_verified=false`, `raw_lto_link_verified=false`, and `archive_created=false`. The temporary native stage is removed even if admission fails.

## Dry-run CLI (for a separately approved runner)

The reviewed planner output must be complete. Supply the same graph/ledger/receipt metadata used to construct it. The local artifact directory contains ID.zip and ID.meta.json files, where metadata has been fetched from the authorized GitHub API. This module verifies expected metadata identity but does not authenticate a caller-provided JSON document by itself; a later runner is responsible for obtaining fresh metadata via the authorized API, not inventing it.

```sh
python3 admission.py \
  --graph-dir ./graph-metadata --v7-dir ./v7-metadata \
  --receipt-dir ./post-v7-metadata --shader-receipt-dir ./shader-metadata \
  --plan ./reviewed-complete-stage-plan.json \
  --artifact-dir ./verified-local-downloads --temporary-parent /runner/temp \
  --output ./admission-dry-run.json
```

No existing artifact or output path is overwritten. The CLI produces only the small dry-run manifest and removes the temporary native files. For a future runner, the Python context manager `admission_stage(plan, graph, catalog, provider, temporary_parent)` yields the verified private stage and manifest only after all admissions succeed. A separately authorized linker may use that context in the future, but this branch neither reconstructs the archives nor grants permission to invoke ld64.

## Local tests

```sh
python3 -m unittest -v test_planner.py test_admission.py
```

Actual local fixture tests: 27/27 admission tests passed. Synthetic small files used only for parser/security and ordering tests, never as engine artifacts. The success fixture exercises all six original archive names, eight selected native objects, direct ZIP and nested tar.zst, dual-retained and native-only profiles, separate producer receipt, shuffled reviewed selection order, unselected/raw exclusion and cleanup. Fail-closed fixtures cover full ZIP SHA/CRC (including correct outer SHA with corrupted internal CRC), expired metadata, unsafe/duplicate/symlink/ancestor ZIP, nested tar member/full tar hash/order/extra/unsafe/symlink, wrong iOS platform/minimum, mismatched metadata locks and separate receipt, unexpected raw in native-only, tampered/incomplete/ambiguous plan, selecting a raw path as native, and insufficient disk. Synthetic fixtures were created in local temporary directories and removed. The actual old archive artifacts were not downloaded, opened, rewritten or hydrated by this branch. No GitHub Actions run, no engine object retention, no archive reconstruction and no link occurred. Actual full archived producer schema compatibility and full native admission remain untested until authorized.
