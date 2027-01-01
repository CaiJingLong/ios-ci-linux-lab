# Flutter 3.47.9 native stage manifest planner

This branch is **metadata planning only**. It contains no Actions workflow, archive download/extraction code, object materialization, archive creation, linker invocation, output dylib, SDK or stock engine binary. It preserves every previous artifact. Even a complete metadata plan always sets `payload_admission_verified=false`, `link_permitted=false`, and `strict_link_verified=false`.

## Fixed graph and selection contract

- Old engine 89c39edfdfae2949f6806e4a315c0c08522238b7; exact graph artifact 18380045030 (ZIP SHA-256 5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e).
- The original response file has 2,998 entries (2,992 direct objects plus six archives). Expand only the six original archives using their own ordered explicit members: JPEG 44, SIMD 1, Expat 3, skcms 2, FreeType 24, Dart AOT 4. Exact expanded order has 3,070 unique targets, SHA-256 3e080ac837ef7ef6eef8a743dff0a47a88cc5abff2e0ba086968a039881526c2. The ledger's sorted target order is NOT linker order.
- Planner pins original response, archive edges, census, compiler command text and original link-command hashes. It also pins the three compact v7 metadata documents from artifact 18382870873 (ZIP SHA-256 2f3e512823409da928ea129e5203d1f43afe49598abdb0dbfd2e5ca823318a5a).
- Base candidates use actual v7 artifact and provenance receipt identities including the special separate manifest receipt, direct ZIP members vs packed tar.zst layout, recorded native/raw hashes and separate modified/generated profiles.
- `known_receipts.json` specifies the 13 post-v7 producer artifacts, accepted status and **exact** target identities (34 additional selected candidates, no overlap assumed). New native-only objects require the actual historical compiler driver from exact graph, path-only rebase, source hash, repeated raw SHA/size equality and no physically retained raw claim. Dual retained candidates require both physical member kinds. Generated Dart version receives a separate exact-generated identity.
- `shader_receipts.json` separately describes the three source-derived production shader embed alternates with their original target, exact source-generated payload proof, native/raw member paths and known object hashes. They are never counted as canonical original Apple compiler outputs. No physical GPU/runtime proof follows. Unsupported nonuniform Swift alternate receipts or unrepresented test-only compute embeds remain missing until an explicit independently reviewed adapter exists; no inferred alias or stub.
- Every output slot must have exactly one **explicit** selection by target and candidate ID. The draft proposes only targets with one eligible record. Missing or ambiguous targets remain visible. A missing or unselected member blocks reconstruction of that entire archive, not a partial archive. Original direct-file and archive-member ordering cannot change; same-basename archive collisions fail. No synthetic mega archive, partial linker coalescing or `-all_load`.

## Local input format and usage

Provide already extracted, verified metadata files only, not archive payloads. Graph directory contains the five pinned graph files. v7 directory contains the three pinned v7 index documents. Optional receipt directory contains one directory per ID listed in `known_receipts.json`, with the named producer provenance and summary documents. Optional shader directory uses the IDs in `shader_receipts.json` and `manifest.json`.

Each optional ID directory also contains a `receipt-lock.json` recording the artifact identity and locally extracted metadata digests. This lock must be created by a trusted extraction step **after full outer ZIP SHA/size/CRC verification**; it is not proof the producer archive or native payload is currently available. The staging runner must recheck the same manifest bytes from the actual verified archive before trusting the plan. For nonuniform old v7 producer receipts, it must match the exact already-pinned normalized target/native hashes to the referenced manifest, including separate receipt artifact when specified.

Example shape (placeholder values, not valid credentials or digests):

```json
{"artifact_id":18391510416,"zip_sha256":"<64 hex>","zip_bytes":1928443,"manifest_sha256":"<64 hex>","summary_sha256":"<64 hex>"}
```

Shader locks omit summary_sha256. Missing receipt dirs, unrecognized profile/status, wrong manifest/summary hash, unapproved target or duplicate selection fail closed. Metadata-only draft and explicit reviewed plan are different:

```sh
python3 planner.py --graph-dir ./graph-metadata --v7-dir ./v7-metadata --output draft-base.json
python3 planner.py --graph-dir ./graph-metadata --v7-dir ./v7-metadata --receipt-dir ./post-v7-metadata --shader-receipt-dir ./shader-metadata --output draft-all.json
# Independently review the proposal list and record explicit selection entries in selections.json.
python3 planner.py --graph-dir ./graph-metadata --v7-dir ./v7-metadata --receipt-dir ./post-v7-metadata --shader-receipt-dir ./shader-metadata --selection selections.json --output stage-plan.json
```

Output path must be fresh (exclusive create). A plan with missing, unselected or ambiguous entries writes a diagnostic JSON and exits 2; malformed metadata/selection exits 1; complete metadata selection exits 0 but never grants link permission. The plan contains exact object member path, native hash/bytes, profile, outer artifact identity, inner container hash/tar hash where applicable, ordered archive member list and explicit blockers. It does not create a response file for an incomplete plan.

## Future separately authorized stage runner

1. Consume a reviewed complete plan and recheck fixed graph hashes/old compiler pin and receipt metadata locks. Check expiry and actual disk headroom; temporary runner disk is separate from retained-artifact capacity. Check actual GitHub artifact ID, outer digest/size, CRC and freshness, one archive at a time; reject unsafe/duplicate/symlink members. For packed receipts verify zstd container hash, actual decoded tar hash and each selected native member separately; all selected object bytes must match native SHA, size and actual Mach-O ARM64 iPhoneOS (platform 2, min 15).
2. Materialize native object files exclusively in a temporary stage at exact target paths. Later verify real native Mach-O target/load commands, not just manifest declaration. Drop only temporary ZIP/tar copies after all expected selected members are verified. Never delete/alter any remote artifact. Never assume raw is retained in a native-only profile; recorded same-path replay does not establish raw-LTO link.
3. Reconstruct **only** the six original archives with pinned llvm-ar/llvm-ranlib in exact original member order, verify `ar t`, member hashes and absence of extra members; no partial archive, no member coalescence. Use exact original response order. Missing/ambiguous/unverified members abort before invoking strict linker.
4. Run separately approved native-only strict diagnostic with the same old install name, deployment/arch/dead-strip/extension and original unexported symbols list. Distinguish original LTO flags from native-only pass; record why-load/map/undefined/duplicate diagnostics. No undefined dynamic lookup, synthetic definitions, stock framework or fake SDK. Observed import metadata can support a separately labeled interface diagnostic only, not a genuine runtime or device claim. Actual runtime/system-provider resolution and package/device acceptance remain gates.

## Verified tests (no workflow dispatch)

```sh
python3 -m unittest -v test_planner.py
```

Local in-memory execution: 22/22 fixture tests pass, including malformed path/hash, duplicate JSON/census/member/profile/selection, archive reordering, ambiguity/missing failure, false raw regeneration, altered argv, and distinct shader profile path. Actual independently downloaded/index-only graph and v7 metadata ZIPs were SHA/CRC checked and the planner parsed 2,998 ordered entries, 3,070 unique expanded targets, 3,061 historical compiler commands, 2,695 unique base selections and 375 missing. Exactly four of six original archive groups were fully represented in that historical base index (Expat and Dart AOT incomplete then); plan blocked link. No post-v7 archive payload was downloaded for these tests. Later full receipt admission and actual staging/link are intentionally untested. A selective HTTP range attempt on a post-v7 ZIP returned HTTP 200, so its body was not read; full archive verification belongs to a later authorized runner.

