# Old Flutter 3.47.9 compact native-stage audit

Actual metadata-only checkpoint, not a full framework build or an admission receipt.
The prior planner source is copied unchanged from de5699c33f988fe182719abd2ed62c5bd2609699. Its graph and original response order are fixed. This adapter uses 13 small prior post-v7 ZIPs and the latest compact receipt checkpoint rather than rehydrating bulk compiler payloads. The 3037 and 3044 audit JSON files are independently executed real results, not synthetic fixtures.

- 3044 checkpoint d1eab18278773f57b3c1f39900cdb8bfb7a5514e: 2729 + 315 non-overlapping retained target identities = 3044 / 3070; four C ABI alternatives explicitly replace prior selections with zero extra identity credit.
- 2453 original-eligible selected profiles (2384 original and 69 original-generated); all remaining selected profiles are modified header/source/dependency/native-only alternatives. Neither category establishes complete SDK/device or strict link.
- Nine separately verified alternates (five actual Swift source profiles, three production generated shader embeds, one test-only compute embed). They remain a sidecar and are not inserted into the original linker response. Swift companion objects must be independently reviewed instead of silently coalesced into a target. UIPress initial generated header consumer failed; later consumer has separate summary, actor isolation remains unverified.
- 26 missing selected target slots, 17 after counting only alternate representation. Six original archive memberships complete **on metadata**, not physically reconstructed.
- New compact manifests retain native/raw SHA and size plus platform/target identity, not the full driver and pack summary; the adapter therefore explicitly requires original producer receipt, full ZIP SHA/CRC, inner packed tar and every selected native member verification at future admission. No output/link permission is granted.

## Reproduction

Supply already available graph ZIP 18380045030, v7 ZIP 18382870873, 13 small post-v7 ZIPs named by numeric ID in a local directory, the 8 distinct small alternate ZIPs named by numeric ID, and the compact checkout directory (`../old-receipt-checkpoint`, pinned at d1eab182). No new CI is required.

```sh
python3 audit_checkpoint.py --graph-zip /path/18380045030.zip \
  --v7-zip /path/18382870873.zip --prior-zip-dir /path/prior-small-zips \
  --alternate-zip-dir /path/alternate-small-zips \
  --checkpoint-dir ../old-receipt-checkpoint --audit-output /tmp/audit.json \
  --selection-output /tmp/explicit-selections.json
```

The explicit selection digest is computed from the exact original RSP ordering and candidate identities. Both audit outputs were tested in memory with real graph and receipts; corrupt gzip, duplicate candidate, duplicate explicit selection and unknown candidate all fail closed. No Apple SDK, fake provider, stock runtime, binary download or linker invocation is involved in this metadata plan; no earlier artifact is deleted.

## Corrected AX/Splash sidecar extension

`audit-3044-plus11.json` extends the frozen 3044 audit with two independently downloaded and verified actual native Objective-C equivalent Swift-port candidates, artifact 18414571785 corrected AX and 18414685818 Splash only. The old malformed AX provider from the second archive is excluded. Actual generated/port ABI consumer objects are byte-identical for both, and the corrected AX native selector matches the real generated header; no iPhone or original Swift proof. With `--include-corrected-ax-splash` and both additional verified ZIPs, the CLI reproduces 3044+11 sidecar representation and 15 unrepresented original slots. This does not change the original RSP selection digest, canonical eligibility, or link blocker.
