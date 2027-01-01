# Experimental release asset index

This is the durable lookup for **verified Linux iPhoneOS engine laboratory artifacts**. These are research prereleases, not official Flutter releases and not App Store-ready products. The [living engine checkpoint](ENGINE_LINK_CHECKPOINT.md) contains detailed build receipts.

For the proactive candidate assessment of every original milestone, see [RELEASE_RETROSPECTIVE.md](RELEASE_RETROSPECTIVE.md). This is a candidate list, not a claim of completed publication. See [RESEARCH_JOURNAL.md](RESEARCH_JOURNAL.md) for decisions and failed experiments and [RUNNER_USAGE.md](RUNNER_USAGE.md) for measured resource use.

## Naming and grouping

Tag: `lab-engine-v<flutter-version>-<route>-<stage>-r<revision>`

- `pure-linux`: all engine compilation and linking took place on Linux; independent Mac verification does not change the build route.
- `hybrid`: the release includes an explicitly documented Apple-host-compiled component.
- Stage: `toolchain` (source-built host tools), `dependency-libs` (independently reusable compiled libraries), `native-objects` (reusable object/archive groups), `build-cache` (verified whole-stage snapshots), `framework` (final packaged engine), `device-app` (final unsigned test app), `aot` (reusable app AOT intermediates), `shader-data` (source-generated shader inputs), `device-verifier` (standalone unsigned native checks), `aot-validation` (AOT comparison evidence), or `validation` (independent evidence). A compilation library, reusable intermediate stage, or final product can have its own release. Group by actual reuse boundary rather than placing every file together.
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

| 3.47.9 | pure-linux | build-cache | r1 | [lab-engine-v3.47.9-pure-linux-build-cache-r1](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.47.9-pure-linux-build-cache-r1) | Verified 3085 baseline members + seven measured final overlays and strict receipt; reusable, no rebuild |
| 3.47.9 | pure-linux | dependency-libs | r1 | [lab-engine-v3.47.9-pure-linux-dependency-libs-r1](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.47.9-pure-linux-dependency-libs-r1) | Genuine Linux-built CRT and SwiftCompatibility56 support libraries, exact selected objects |
| 3.47.9 | pure-linux | framework | r1 | [lab-engine-v3.47.9-pure-linux-framework-r1](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.47.9-pure-linux-framework-r1) | Complete selected-profile unsigned Framework; real strict link, 57 public ABI, reference SDK 931 imports; physical runtime pending |

| 3.50.3 | pure-linux | shader-data | r1 | [lab-engine-v3.50.3-pure-linux-shader-data-r1](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-pure-linux-shader-data-r1) | Exact original MSL/SPIR-V/reflection and two host logs (not GPU proof) |
| 3.50.3 | pure-linux | device-verifier | r1 | [lab-engine-v3.50.3-pure-linux-device-verifier-r1](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-pure-linux-device-verifier-r1) | Standalone native HourFormat/GPU test; unsigned, no engine stock payload |
| 3.50.3 | pure-linux | aot-validation | r1 | [lab-engine-v3.50.3-pure-linux-aot-validation-r1](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-pure-linux-aot-validation-r1) | Same AOT/kernel comparison facts; distinct native relocatable outputs; full binaries private pending notices |
| 3.47.9 | pure-linux | device-app | r1 | [lab-engine-v3.47.9-pure-linux-device-app-r1](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.47.9-pure-linux-device-app-r1) | Actual final unsigned IPA, Linux-native Runner/Engine/AOT; signing and runtime instructions |

### Asset receipts

All bytes are for the actual published files (selected, deterministic ZIPs, not the original full Actions ZIPs). The publication job checked draft assets and then downloaded the public releases anonymously, matching SHA-256.

| Asset | Bytes | SHA-256 | Original run / artifact |
|---|---:|---|---|
| [gen-snapshot-linux-x64-ios-arm64.zip](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-toolchain-r1/gen-snapshot-linux-x64-ios-arm64.zip) | 1,704,529 | `6fd6c10af67011109ab382e7112631023c73a4b4655e64a45a8e1a3229628363` | [53180687544 / 18418742245](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53180687544/artifacts/18418742245) |
| [toolchain PROVENANCE.json](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-toolchain-r1/PROVENANCE.json) | 4,473 | `1fbf37a9e8bf55ef38e6198100c17b514b5c82c4873e3e6280d345798f0e3289` | Exact source pin `fcbe292808fae4e47170931daa95c03207d38d27` |
| [strict-linux-facts.zip](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-validation-r1/strict-linux-facts.zip) | 32,472 | `1a47bb2a5109cdf58caf58422d0227f862ce3ebbc6b41e5cf5e6896d8e482ed2` | [53179276082 / 18417144622](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53179276082/artifacts/18417144622) |
| [apple-sdk-static-reference-facts.zip](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-validation-r1/apple-sdk-static-reference-facts.zip) | 15,509 | `28dc3c8fb9230f6ba9cae09443b0f6fa6bb96acda55d02c60bf3ba052e5b34dc` | [53181088832 / 18417914321](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53181088832/artifacts/18417914321) |
| [validation PROVENANCE.json](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-validation-r1/PROVENANCE.json) | 5,752 | `d3f788ce348a4a403fe5eb06ddb3221c954bdf032390c12d7c39d349e6d43339` | Exact strict pin `bb147286618c240a9131707092fa45257552949c` |

The validation archives contain selected factual metadata only, not SDK files, generated interface projections, engine binaries, or runner logs. The compiler archive includes actual ELF and six exact notices. The old heavy reusable dependency/native-object snapshot and Framework are now separately published below. Remaining current-version cache, hybrid products and old device-app publication are tracked in the checkpoint and retrospective; only verified public assets appear here.

### 3.47.9 native cache, dependency libraries and Framework

[Publication run53184437764](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53184437764) completed actual digest verification of all 14 public files. The cache is the exact old baseline stage **plus** selected corrections and strict replay receipts; use both layers, and companion dependency libraries. The final framework is distinct from the reusable objects. No stock Engine or Apple SDK payload included. Archive notices accompany all three releases.

| Asset | Bytes | SHA-256 | Provenance |
|---|---:|---|---|
| [old3479-verified-stage.tar.zst](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-build-cache-r1/old3479-verified-stage.tar.zst) | 209,861,294 | `1f7b1194d2e787910a4b62a6302c7f7ba2a3b46025d681fc1111c7721e16d126` | [53175372818 / 18415518741](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53175372818/artifacts/18415518741) |
| [snapshot-receipt.json](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-build-cache-r1/snapshot-receipt.json) | 735,984 | `6c1216db28daa08de3b975ad238f796554daaaf6e64e66b33966dcc39959a855` | Baseline member ledger |
| [final-native-overlays-and-link-receipts.zip](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-build-cache-r1/final-native-overlays-and-link-receipts.zip) | 1,780,075 | `4f9bb9e78c9e9fab15d2ac37507ace7cb69c93f5571fdc8343ac138b60ef8c59` | Seven final native overlays + strict link receipts |
| [PROVENANCE.json](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-build-cache-r1/PROVENANCE.json) | 820,546 | `56483a505940c8d4326409179189ab17cc2f1e18290306c1acef5543483a9004` | Exact input provenance |
| [ios-arm64-supplementary-source-built-libraries.zip](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-dependency-libs-r1/ios-arm64-supplementary-source-built-libraries.zip) | 23,700 | `2c73d50c607c50cfd9302fafd7758ea365e72005be74a4029df09f365d237b6b` | CRT and Swift56 true provider objects and archives |
| [PROVENANCE.json](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-dependency-libs-r1/PROVENANCE.json) | 5,718 | `257b93cea822412cff83b7aa951a1fc56abc49a60e9c587eb9c0be49d3cc9357` | Exact strict producer |
| [flutter-3.47.9-ios-arm64-linux-source-profile-diagnostic.tar.gz](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-framework-r1/flutter-3.47.9-ios-arm64-linux-source-profile-diagnostic.tar.gz) | 5,737,747 | `dee16d846278fbbebc9650dd6196309625279d46c7d5b2984af56845593a3121` | [53179891496 / 18417656616](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53179891496/artifacts/18417656616) |
| [old-framework-package-receipt.json](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-framework-r1/old-framework-package-receipt.json) | 11,508 | `9a2aa3f9bc347558211d88766959458a5f1be9ae9b7d8e99c9c02dadc21fbd7c` | Exact package receipt |
| [source-input-manifest.json](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-framework-r1/source-input-manifest.json) | 25,460 | `39a41969488d87c6a4f778fb1adf327717139cc6a88b108cc8b5c7b97fcb84cd` | Public source files/byte identities |
| [strict-artifact.json](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-framework-r1/strict-artifact.json) | 766 | `f30ec84485d1a8064d0b660b9d95683a8bde08186c3161ebb3ee47eaa07b9ce6` | [53179276082 / 18417144622](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53179276082/artifacts/18417144622) |
| [PROVENANCE.json](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-framework-r1/PROVENANCE.json) | 5,992 | `572be6155767ac585a2207b9405f3378452973114312d55cf46cfdbac006809f` | Exact source package producer |
| [THIRD-PARTY-NOTICES.zip](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-build-cache-r1/THIRD-PARTY-NOTICES.zip) | 140,462 | `ac2e6399fe537a03a9762ae41ed6b7bb17ecd4aa5da7a19f53a050ba9db8c4d4` | Same exact licensed notice companion |
| [THIRD-PARTY-NOTICES.zip](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-dependency-libs-r1/THIRD-PARTY-NOTICES.zip) | 140,462 | `ac2e6399fe537a03a9762ae41ed6b7bb17ecd4aa5da7a19f53a050ba9db8c4d4` | Same exact licensed notice companion |
| [THIRD-PARTY-NOTICES.zip](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-framework-r1/THIRD-PARTY-NOTICES.zip) | 140,462 | `ac2e6399fe537a03a9762ae41ed6b7bb17ecd4aa5da7a19f53a050ba9db8c4d4` | Same exact licensed notice companion |

### Earlier 3.50.3 independent stages and final 3.47.9 device App

[Historical publication run53184510885](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53184510885) verified all six public files across shader-data, standalone device-verifier and AOT-validation releases. Independent outside-CI downloads matched every SHA. The AOT-validation asset contains **facts only**, no compiler or binary; full original unique comparative ZIPs were durably preserved but not publicly redistributed before complete notice verification. [Old final device app publication run53184587888](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53184587888) verifies all 11 public files, including exact 6,730,038-byte IPA and sign-helper/guide. Real iPhone runtime still pending; use Release Notes and [signing instructions](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-device-app-r1/README-SIGN-AND-TEST.md).

| Asset | Bytes | SHA-256 | Provenance |
|---|---:|---|---|
| [original-impeller-msl-spirv-reflection.zip](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-pure-linux-shader-data-r1/original-impeller-msl-spirv-reflection.zip) | 609,392 | `58e9199adf9945e1d3ce232270d439f79e091fcb4d75747a7c21aa80b4290e07` | Original dual-host MSL/SPIR-V/reflection |
| [PROVENANCE.json](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-pure-linux-shader-data-r1/PROVENANCE.json) | 41,816 | `91bd48f30015946090849cea044d21e50d3aebaa2bfb71454d30a544e633fb1f` | Original dual-host MSL/SPIR-V/reflection |
| [PROVENANCE.json](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-pure-linux-device-verifier-r1/PROVENANCE.json) | 3,786 | `670bb301c8d609777c5183f3c2dba7b94f76f4f284d7f471c266576d003a1681` | Standalone HourFormat/GPU verifier |
| [source-hour-format-gpu-probe-unsigned.zip](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-pure-linux-device-verifier-r1/source-hour-format-gpu-probe-unsigned.zip) | 121,194 | `33b6029f8536f80835c0a36392a7b0ac2fd74336e6ef3b00700ed29b63715bfe` | Standalone HourFormat/GPU verifier |
| [dual-host-aot-comparison-facts.zip](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-pure-linux-aot-validation-r1/dual-host-aot-comparison-facts.zip) | 9,351 | `f995ed7f61df3ab02013678ad7a5fb1ec97cff9300939c5a16ff2fb0edf09286` | Dual-host AOT comparison facts |
| [PROVENANCE.json](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-pure-linux-aot-validation-r1/PROVENANCE.json) | 2,422 | `aa567345877f3aec12b9fe91a6af90966c6860a25f8dcb04df76ccf08b876a11` | Dual-host AOT comparison facts |
| [App-NOTICES.Z](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-device-app-r1/App-NOTICES.Z) | 98,127 | `2bb684ae8d6e771f59eea2f583fde8d38f2e690c36c0d33802d7535ce453ae9a` | Final old App 53183331544 / 18419156435 |
| [APP-PROVENANCE.json](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-device-app-r1/APP-PROVENANCE.json) | 4,719 | `67ac52edb2c7e64e381019b389489572bf3ab5fab4cd3f9fd8524cee20d4fd7e` | Final old App 53183331544 / 18419156435 |
| [LICENSE](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-device-app-r1/LICENSE) | 1,559 | `7a209dd1b94cabdb5ea9c6f9164b9546ffa5daaa671e7767d49510db055f5c51` | Final old App 53183331544 / 18419156435 |
| [LICENSE.flutter-source](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-device-app-r1/LICENSE.flutter-source) | 1,519 | `89519eca6f7b9529b35bdddd623a58c3af06a88c458dbd6531ddb4675acf75a9` | Final old App 53183331544 / 18419156435 |
| [LICENSE.icu-source](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-device-app-r1/LICENSE.icu-source) | 27,718 | `e55522d81edc687a341a4411e0776e54ca654e90147f354a90458aaced4116af` | Final old App 53183331544 / 18419156435 |
| [old-unsigned-device-app-proof.json](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-device-app-r1/old-unsigned-device-app-proof.json) | 18,232 | `a54f8e8a5761e623789bef70df8749f2a1ab86594b80ebd5dd4abeca813864c0` | Final old App 53183331544 / 18419156435 |
| [OldFlutterEngineProbe-unsigned.ipa](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-device-app-r1/OldFlutterEngineProbe-unsigned.ipa) | 6,730,038 | `95548ca47b30b76498fe260213c783c758ca91cb2b48f4896dd03968af4362b4` | Final old App 53183331544 / 18419156435 |
| [README-SIGN-AND-TEST.md](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-device-app-r1/README-SIGN-AND-TEST.md) | 1,997 | `f62ff10e08198394c5980c4587528d6a63f5692aaa086edf5c967dd7627dd72f` | Final old App 53183331544 / 18419156435 |
| [SHA256SUMS](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-device-app-r1/SHA256SUMS) | 889 | `225fff8505848da7bf3ad86cd1dbb7b5275bddcb2e44b28e86ad795b443937f7` | Final old App 53183331544 / 18419156435 |
| [sign-old3479-device-app.sh](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-device-app-r1/sign-old3479-device-app.sh) | 3,907 | `d35db647e5d62e92775c1ea9dea696614dde2828ea6693696f8d51bc45399c59` | Final old App 53183331544 / 18419156435 |
| [THIRD-PARTY-NOTICES.zip](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.47.9-pure-linux-device-app-r1/THIRD-PARTY-NOTICES.zip) | 140,462 | `ac2e6399fe537a03a9762ae41ed6b7bb17ecd4aa5da7a19f53a050ba9db8c4d4` | Final old App 53183331544 / 18419156435 |

## Consumers

Retrieve named assets using a pinned release tag and verify the byte count and SHA-256 before reuse. Never select a toolchain or framework merely by newest release, matching platform, or filename. A successful build or reference SDK link is not a physical-device runtime result. Runtime verification, signing, GPU checks and upstream source modifications are recorded separately.

Actions artifacts remain short-lived staging outputs. Retain originals until equivalent release downloads have been verified; no automatic deletion.
