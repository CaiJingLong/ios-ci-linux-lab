# Experimental release asset index

This is the durable lookup for **verified Linux iPhoneOS engine laboratory artifacts**. These are research prereleases, not official Flutter releases and not App Store-ready products. The [living engine checkpoint](ENGINE_LINK_CHECKPOINT.md) contains detailed build receipts.

For the proactive candidate assessment of every original milestone, see [RELEASE_RETROSPECTIVE.md](RELEASE_RETROSPECTIVE.md). This is a candidate list, not a claim of completed publication. See [RESEARCH_JOURNAL.md](RESEARCH_JOURNAL.md) for decisions and failed experiments and [RUNNER_USAGE.md](RUNNER_USAGE.md) for measured resource use.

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

Only releases with verified public downloads appear here. Source-to-output provenance is in each release's manifest. First publication: 2027-01-02 02:48 UTC+8; [publication workflow](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53183087203).

| Flutter | Route | Stage | Revision | Release | Validation |
|---|---|---|---|---|---|
| 3.47.9 | pure-linux | toolchain | r1 | [lab-engine-v3.47.9-pure-linux-toolchain-r1](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.47.9-pure-linux-toolchain-r1) | Source-built Linux x64 `gen_snapshot`, Dart 3.13.7, iOS arm64 target; compiler and notices verified |
| 3.47.9 | pure-linux | validation | r1 | [lab-engine-v3.47.9-pure-linux-validation-r1](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.47.9-pure-linux-validation-r1) | Original strict link facts plus official Apple SDK static reference; not device validation |

### Asset receipts

All bytes are for the actual published files (selected, deterministic ZIPs, not the original full Actions ZIPs). The publication job checked draft assets and then downloaded the public releases anonymously, matching SHA-256.

| Asset | Bytes | SHA-256 | Original run / artifact |
|---|---:|---|---|
| [gen-snapshot-linux-x64-ios-arm64.zip](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-toolchain-r1/gen-snapshot-linux-x64-ios-arm64.zip) | 1,704,529 | `6fd6c10af67011109ab382e7112631023c73a4b4655e64a45a8e1a3229628363` | [53180687544 / 18418742245](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53180687544/artifacts/18418742245) |
| [toolchain PROVENANCE.json](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-toolchain-r1/PROVENANCE.json) | 4,473 | `1fbf37a9e8bf55ef38e6198100c17b514b5c82c4873e3e6280d345798f0e3289` | Exact source pin `fcbe292808fae4e47170931daa95c03207d38d27` |
| [strict-linux-facts.zip](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-validation-r1/strict-linux-facts.zip) | 32,472 | `1a47bb2a5109cdf58caf58422d0227f862ce3ebbc6b41e5cf5e6896d8e482ed2` | [53179276082 / 18417144622](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53179276082/artifacts/18417144622) |
| [apple-sdk-static-reference-facts.zip](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-validation-r1/apple-sdk-static-reference-facts.zip) | 15,509 | `28dc3c8fb9230f6ba9cae09443b0f6fa6bb96acda55d02c60bf3ba052e5b34dc` | [53181088832 / 18417914321](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53181088832/artifacts/18417914321) |
| [validation PROVENANCE.json](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-validation-r1/PROVENANCE.json) | 5,752 | `d3f788ce348a4a403fe5eb06ddb3221c954bdf032390c12d7c39d349e6d43339` | Exact strict pin `bb147286618c240a9131707092fa45257552949c` |

The validation archives contain selected factual metadata only, not SDK files, generated interface projections, engine binaries, or runner logs. The compiler archive includes actual ELF and six exact notices. The heavy reusable dependency/native-object snapshots and final frameworks/apps are intentionally pending the full redistribution notice audit; their temporary evidence is indexed in [ENGINE_LINK_CHECKPOINT.md](ENGINE_LINK_CHECKPOINT.md).

## Consumers

Retrieve named assets using a pinned release tag and verify the byte count and SHA-256 before reuse. Never select a toolchain or framework merely by newest release, matching platform, or filename. A successful build or reference SDK link is not a physical-device runtime result. Runtime verification, signing, GPU checks and upstream source modifications are recorded separately.

Actions artifacts remain short-lived staging outputs. Retain originals until equivalent release downloads have been verified; no automatic deletion.
