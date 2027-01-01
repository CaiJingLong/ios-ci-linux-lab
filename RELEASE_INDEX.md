# Experimental release asset index

This is the durable lookup for **verified Linux iPhoneOS engine laboratory artifacts**. These are research prereleases, not official Flutter releases and not App Store-ready products. The [living engine checkpoint](ENGINE_LINK_CHECKPOINT.md) contains detailed build receipts.

## Naming and grouping

Tag: `lab-engine-v<flutter-version>-<route>-<stage>-r<revision>`

- `pure-linux`: all engine compilation and linking took place on Linux; independent Mac verification does not change the build route.
- `hybrid`: the release includes an explicitly documented Apple-host-compiled component.
- Stage: `toolchain` (source-built host tools), `dependency-libs` (independently reusable compiled libraries), `native-objects` (reusable object/archive groups), `build-cache` (verified whole-stage snapshots), `framework` (final packaged engine), `device-app` (final unsigned test app), or `validation` (independent evidence). A compilation library, reusable intermediate stage, or final product can have its own release. Group by actual reuse boundary rather than placing every file together.
- Revision begins at `r1`. Changes to immutable payloads get a new revision, not replacement under an existing tag.
- Group related payloads that share a version, route, and stage; never mix incompatible caches or silently replace an earlier payload.
- Each release is an explicitly experimental prerelease, not marked latest. Its notes and manifest record source revisions, original run/artifact identities, exact byte counts, SHA-256 and redistribution notices.
- GitHub [limits each individual asset to less than 2 GiB and allows up to 1000 assets per release](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases); large stages may use numbered parts with per-part and assembled SHA-256. Publish only redistributable, verified assets. No Apple SDK, OS image, private credentials, or licensed system files.

## Verified release catalog

Publication is being prepared. **No release asset is listed until its public download has been independently verified against the pinned bytes.** For interim evidence consult the checkpoint above.

| Flutter | Route | Stage | Revision | Release | Validation |
|---|---|---|---|---|---|

## Consumers

Retrieve named assets using a pinned release tag and verify the byte count and SHA-256 before reuse. Never select a toolchain or framework merely by newest release, matching platform, or filename. A successful build or reference SDK link is not a physical-device runtime result. Runtime verification, signing, GPU checks and upstream source modifications are recorded separately.

Actions artifacts remain short-lived staging outputs. Retain originals until equivalent release downloads have been verified; no automatic deletion.
