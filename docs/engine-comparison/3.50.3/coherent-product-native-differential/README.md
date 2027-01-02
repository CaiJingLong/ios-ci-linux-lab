# Flutter 3.50.3 — coherent PRODUCT native hybrid differential

This is a separate measured profile; the [earlier v3 baseline](../README.md) is unchanged. Engine pin `95122026668d749d712dbdb069255e7385e5029f`, device ARM64 iOS minimum 15.0. The final native Engine uses Linux-produced source-profile inputs and the genuine original Mac-only Translation TU. This is **not** a pure Linux or physical-device success.

## Exact measured evidence

| Measurement | Official release | Native PRODUCT hybrid |
|---|---:|---:|
| Engine dylib bytes | 9,442,672 | 17,604,864 |
| Dynamic exports | 135 | 162 |
| Common exports | 135 | 135 |
| Chained imports | 1,017 | 967 |
| Common chained imports | 942 | 942 |
| Objective-C classes | 105 | 105 |
| Defined dSYM / native symbol names | 38,123 | 47,705 |
| Common defined names | 33,704 | 33,704 |
| Text symbol names | 27,058 | 39,464 |
| Common text names | 26,569 | 26,569 |
| Official-only text names | 489 | — |

All 135 official exports now appear with equal flags. The candidate has 27 extra exports (24 private Objective-C class/metaclass and three trace globals), zero extra exported Dart C symbols. Previously it had 313 extra Dart C exports. The new official-only text set is 489 versus the baseline 492; 487 exact names retain earlier same-UUID CU mapping, two new names do not yet have source attribution, five previously absent names are now common. See [components](components/README.md). Counts and internal symbol absence are not functional equivalence.

Common import providers match. Two unfair-lock imports are strong in this candidate but weak in official. The 75 official-only and 25 candidate-only imports, complete export sets and flags, section/metadata and Objective-C method details are retained in [methods](methods/README.md). All 64 shader public/private metadata framing records and metadata body hashes match, group gaps match; shader AIR code hashes do not. No Metal GPU test is implied.

## Actual producer and verification

- Final run [53257517592](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53257517592), job 164928689988, artifact [18449730809](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53257517592/artifacts/18449730809), ZIP SHA-256 `53a8f55bdfd01eace62fc76954a4db4a1db44480a93635cf3be14b5aa0a39d8c`. Native Engine SHA-256 `8ecca2ce00c7da4734078ae9dc56964042fcaf273402983a1d80c7687aff9025`. Both native and mixed strict diagnostic links succeeded with zero unresolved symbols. Mixed is separate and does not meet the full native feature-function gate.
- Actual native bounded ARM64 diagnostic: 102 instructions executed, exact ten App AOT tokens match, actual default BSS flags read zero from mapped image, JIT negative control differs. The exact snapshot version and source-backed call chain are independently retained. This is a limited default-path proof, not runtime or actual iPhone execution; buffer-management calls are intercepted only to observe actual arguments.
- Linux package [53258566855](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53258566855), job 164932066536, unsigned IPA and Framework artifact 18449088193. Exact signed/installed device proof remains absent. Only Flutter runtime binary changed from previous IPA, 15 other members and modes match.
- Actual Xcode 27.1 SDK static check (job 164932066392, artifact 18448559419): 966/967 provider and strength checks match, all 30 consumer public references checked against 57 public exports; exact unmatched strong Swift CGFloat descriptor is `_$s12CoreGraphics7CGFloatVMn` in `/usr/lib/swift/libswiftCoreGraphics.dylib`. The exact official normal and extension release binaries also contain that same strong import. Diagnosis remains open; no claim of fully passing the SDK gate.

See [history](history/README.md), [recorded config](config.json) and [reproducible commands](commands/README.md). Only measured metadata, names, hashes and receipts are committed; no Apple SDK files, official binary/dSYM, or candidate binary is stored here.
