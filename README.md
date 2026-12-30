# iOS CI Linux Lab

Independent research repository for iOS-compatible CI on GitHub-hosted Linux runners. This is not a production build or release pipeline.

The experiment reports runner capacity, compiles a small original Objective-C native image test as an iOS-simulator-targeted Mach-O using the open-source [isim](https://github.com/kolabs-dev/isim) SDK, and runs it headlessly under isim's own runtime. The checks are intended to catch real compile and behavioral failures without claiming Apple Xcode or Simulator equivalence.

- No Apple proprietary SDK, macOS image, provisioning profile, signing credential, or production project code.
- No macOS runner, remote Mac, or KVM is used for this experiment.
- The result is an independent compatibility check, not a substitute for Apple Xcode build, Apple Simulator, physical-device validation, signing or App Store publication.
- The Linux job runs on push to main and manual dispatch only, without secrets, and with a read-only token.
- Proof CI is deliberately omitted from this first experiment: actual tests run on every job.

## Success criteria

1. Linux host capability information is recorded.
2. The version-pinned isim release archive is verified against its recorded SHA-256 digest.
3. A fresh native Objective-C program compiles to a Mach-O executable targeting the iOS simulator.
4. The actual program runs successfully, checks Foundation Unicode-string behavior and CoreGraphics bitmap pixel values, and emits a unique success marker.

Future experiments should test Swift, SwiftPM, third-party native APIs, and a representative Flutter plugin separately. A green result here does not imply those work.

## Second experiment: SwiftUI Xcode-project smoke

Generate an Xcode-compatible project from isim's template and compile original SwiftUI and UIKit image code using Swift 6.2.4. Run an XCTest for a UIKit PNG round-trip and a headless XCUITest-style launch assertion. This also uses only the open-source compatibility SDK and Linux. Results are separate from the Objective-C smoke test.

## Third experiment: Flutter native-plugin compile and link

A small original Objective-C FlutterPlugin implements a method channel and uses UIKit image rendering. Compile and link the plugin against the official Flutter 3.50.4 simulator Flutter.framework (engine revision 9cd60c2018612c4602571f959abc20236181c996) and isim's self-authored SDK. This checks the actual native plugin API and Mach-O linking, but does not execute the Flutter engine, Dart code, CocoaPods, SwiftPM, or a full Flutter app. No Apple SDK or signing materials are downloaded or redistributed.

## Parallel Flutter probes

Separate workflows independently check the official Flutter Dart iOS debug asset bundle, native Runner compilation/linking, actual Flutter engine dynamic loading, and plugin compilation/linking. The header-layout adapter only forwards a missing split header to an existing isim umbrella header (no fake APIs). Failures are preserved as failures. A successful asset build alone or a linked Mach-O alone is not a running Flutter app. The individual results guide the later integrated .app experiment.

The first Flutter plugin attempt exposed a missing split UserNotifications header. A subsequent adapted attempt identified missing transitive CoreVideo declarations, legacy notification pointer names, extension-availability macro and sys/cdefs.h. The next header-only adapter forwards existing headers, declares opaque pointer names only, and supplies a matching Clang availability annotation. It does not implement the old notification APIs or claim runtime support. These are experimental, explicitly documented compatibility changes; actual engine loading is checked separately.

## Integrated debug app assembly

The original Flutter Dart app is compiled by the official Flutter 3.50.4 Linux CLI targeting iOS. The genuine native Runner and plugin are compiled and linked to the official Flutter simulator framework, with a debug App.framework marker and real kernel/assets. The resulting unsigned .app tarball is a Linux-built **experimental simulator bundle**, not an Apple SDK build or an App Store artifact. A build result does not imply that the engine can actually load or a screen can render. The separately tested runtime must prove that. The known zero-length VM snapshot is compared byte-for-byte to Flutter's own host SDK artifact rather than falsely failing on file length.

## Recorded experiment results — 2026-12-29

All runs below used GitHub-hosted Ubuntu 24.04; **no macOS jobs** ran in this repository. These are real, independently checkable Actions results; a passing compilation is not a passing runtime test.

| Probe | Result | Evidence |
| --- | --- | --- |
| Original Objective-C Foundation / CoreGraphics executable | 5 checks passed | [run 52539117313](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52539117313) |
| SwiftUI Xcode-compatible project, UIKit PNG roundtrip, headless launch/text test | 2 tests passed | [run 52539436214](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52539436214) |
| Flutter 3.50.4 original native plugin | compiled and linked against real Flutter simulator framework | [run 52540847072](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52540847072) |
| Flutter native Runner | compiled and linked against real Flutter simulator framework | [run 52540847083](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52540847083) |
| Official Flutter CLI iOS debug Dart bundle | kernel and assets compiled, validated against official SDK snapshots | [run 52541393781](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52541393781) |
| Integrated unsigned Flutter debug simulator .app | SUCCESS; artifact uploaded | [run 52541393402](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52541393402) |
| Thin genuine Flutter simulator engine load | FAILURE: missing IOSurface.framework | [run 52541393772](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52541393772) |
| Integrated app execution in isim | FAILURE: actual packaged Flutter.framework cannot load IOSurface.framework; no Dart frame/channel execution | [run 52542003373](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52542003373) |

Integrated artifact: `LabFlutter.app.tar.gz` (26 MB compressed, artifact retention 3 days). Build SHA `fe81bf76f45df193aaab58244f9b581f887175e2`; artifact ID `18153730692`; tarball SHA-256 `d75e19c0ae71bde297001f64df53ec3b4b54409e1b9247f68190ec3b0c605b03`. The independent runtime job verified this exact hash before launching. The native plugin registration symbol, real Runner, App.framework, official Flutter x86_64 simulator slice and generated Dart kernel/assets were all checked. The experimental bundle reports `iossimulator` and SDK n/a; it is neither Apple-Xcode-built nor proven on Apple's simulator or physical devices. This does **not** establish release AOT, arm64 device IPA, macOS desktop binary, complete CocoaPods/SwiftPM integration or code signing.

The failure is substantive, not an arbitrary queue failure: [isim's published API coverage](https://github.com/kolabs-dev/isim/blob/v0.36.0/docs/COVERAGE.md) lists IOSurface as unimplemented. No fake IOSurface implementation or suppressed test failure was added.

## ARM64 cross compilation experiments (phase 2)

Three independent workflows distinguish the host CPU from the target ABI.

- **ARM64 Flutter iOS native cross-compile on x86 Linux:** separate simulator/device targets using Clang, actual Flutter 3.50.4 official engine ARM64 slices, and the existing open-source compatibility SDK. A bare ARM64 Mach-O control is followed by compilation of the original Runner/plugin and real linking. The result must not be described as a complete iOS app unless all components actually link and bundle; the compatibility system frameworks are x86_64.
- **ARM64 Flutter iOS release AOT on x86 Linux:** uses Flutter 3.50.3's official Linux SDK and an exact-version open-source [xcross_gen_snapshot](https://github.com/arxdeus/xcross_gen_snapshot) compiler release. The pinned archive, executable, engine revision and attestation are checked before executing it. The official Flutter frontend compiles the original Dart app for iOS release; the compiler must produce a real ARM64 iOS device Mach-O dynamic library. This is a candidate App.framework binary, not a signed application.
- **ARM64 Linux host to ARM64 iOS probes:** independent GitHub-hosted Ubuntu ARM64 runner test, bare Clang ARM64 iOS object and executable, official ARM64 Flutter host artifacts/source-bootstrap and matching Linux ARM64 AOT compiler. It does not make simulator compatibility or real iPhone system frameworks available automatically.

These probes do not download Apple's SDK/macOS, sign anything, use signing credentials, run on macOS, or claim the results are installable. Logs and non-secret outputs are retained even for failures. Flutter versions are deliberately not mixed: the native engine test remains 3.50.4; the independently attested AOT compiler release available at experiment creation matches 3.50.3.
