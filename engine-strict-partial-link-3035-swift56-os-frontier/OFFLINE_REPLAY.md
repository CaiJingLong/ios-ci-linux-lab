# Exact 3.50.3 strict replay input support

This auxiliary branch starts at the last strict link experiment,
`d1b63e0ccef8269a1d54a09545c8a7165d3bc946`. It changes only how existing
artifact ZIPs are obtained, not target identities, source/ABI assumptions,
linker arguments, or the requirement for the real Translation provider.

The default (no replay variables) still checks live GitHub artifact metadata
and downloads the exact ZIP, hash/size verified as before. Optional local
replay accepts only the original numeric `<artifact-id>.zip` form, not renamed
new artifacts or unpacked/repacked inputs. The independent previous output
`18337320300.zip` is pinned at **767,590 bytes** and SHA-256
`598c39744d7494d9ea95e89ee8a96e1fe8ac0682f91a117bc5978114bf6a85e2`.
Historical metadata is read from that exact ZIP's
`verified-artifact-inputs.json`, which recorded 119 inputs at the original run.

## Validate a local subset (no GH or compiler)

From the repository root:

```sh
python3 engine-strict-partial-link-3035-swift56-os-frontier/verify_retained_subset.py \
  /path/to/original-zips /path/to/original-zips/18337320300.zip
```

This checks the pinned receipt, exact ID/size/SHA/workflow run/head, and ZIP CRC
for each supplied input. It reports the missing historical IDs and does not
start or claim a link. It copies each verified ZIP into scratch, then deletes
only the scratch copy; the retained files remain unchanged. Both local and
live inputs count towards the existing 600,000,000-byte limit.

The currently preserved early-expiry subset has 22 inputs (27,584,071
bytes) and the previous output ZIP. This is not the entire 119-input
replay set.

## Optional local inputs with strict replay

Use a separate, fresh scratch root. The existing strict workflow has an
independently pinned open-source LLVM toolchain. Prepare that exact toolchain
as documented by the previous workflow if invoking the script yourself.

```sh
export GITHUB_REPOSITORY=CaiJingLong/ios-ci-linux-lab
export ENGINE_REPLAY_ARTIFACT_DIR=/path/to/original-zips
export ENGINE_REPLAY_RECEIPT_ZIP=/path/to/original-zips/18337320300.zip
python3 -u engine-strict-partial-link-3035-swift56-os-frontier/strict.py \
  /fresh/scratch /fresh/output /path/to/pinned/llvm/bin
```

An absent local ZIP may use the normal authenticated GitHub artifact download
if available. A present but invalid ZIP/receipt fails closed, with no fallback.
For a fully local-artifact-only replay use `ENGINE_REPLAY_OFFLINE_ONLY=1`;
any missing local input fails before that network request, so the partial
22-input set alone cannot run the full strict aggregate. The output receipt
keeps historical metadata unchanged and separately records local-vs-live
source in `verified-artifact-replay-sources.json`.
Do not upload the preserved ZIPs, credentials, or private backup paths to the
repository. This branch runs only lightweight synthetic tests automatically;
it deliberately does not launch a duplicate 413 MB aggregate link.

## Tests

```sh
cd engine-strict-partial-link-3035-swift56-os-frontier
python3 -B -m unittest -v test_replay_inputs.py
```

The synthetic tests isolate exact identity, provenance, corrupt/missing ZIPs,
symlinks, cumulative cap, and the default online path using mocked GH calls.
The subset verifier was independently run on the 22 actual retained ZIPs;
the strict entry point was also checked to fail before network or compiler
execution when using only this subset in offline-only mode. No new full
framework, source target, or physical-device runtime claim.
