# iOS CI Linux Lab

**Current project status:** [route-by-route status and 12-milestone consistency audit](PROJECT_STATUS.md). Older sections below are dated experiments; their original results are preserved.

**Research history and negative results:** [Research journal](RESEARCH_JOURNAL.md), including motivation, route changes, failed experiments and reproducibility.

**Durable verified artifacts:** see the [experimental Release asset index](RELEASE_INDEX.md) for pinned version/route/stage tags and SHA-256 download receipts. Current detailed status is in [ENGINE_LINK_CHECKPOINT.md](ENGINE_LINK_CHECKPOINT.md).

**Reproduce archived inputs:** [Release-only native and mixed replay guide](RELEASE_REPLAY.md), including the verified LLVM24 toolchain and exact cache/companion downloads.

**Preservation and usage:** [12-milestone release retrospective](RELEASE_RETROSPECTIVE.md) identifies reusable historical inputs, and [Runner usage](RUNNER_USAGE.md) provides measured resource records and the reproducible dataset.

Independent research repository for iOS-compatible CI on GitHub-hosted Linux runners. This is not a production build or release pipeline.

The initial simulator-compatibility experiment reports runner capacity, compiles a small original Objective-C native image test as an iOS-simulator-targeted Mach-O using the open-source [isim](https://github.com/kolabs-dev/isim) SDK, and runs it headlessly under isim's own runtime. The checks are intended to catch real compile and behavioral failures without claiming Apple Xcode or Simulator equivalence.

- No Apple proprietary SDK, macOS image, provisioning profile, signing credential, or production project code.
- No macOS runner, remote Mac, or KVM was used for this initial experiment. Later independent Mac SDK validation and the explicitly hybrid Translation route are recorded separately.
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


## Recorded ARM64 experiment results — 2026-12-30

All runs below are on real GitHub-hosted Linux runners. Neither Apple SDKs nor macOS images, device signing credentials, or Apple-hosted services were used.

| Host / target | Real result | Evidence |
| --- | --- | --- |
| x86_64 Linux → ARM64 iOS Simulator native | Bare executable linked; official Flutter engine slice verified (platform 7); original Runner and plugin compiled to ARM64 Mach-O objects; **full native linkage failed** | [run 52648732930, simulator job](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52648732930/job/162928429395) |
| x86_64 Linux → ARM64 iOS device native | Bare executable linked; official Flutter engine device slice verified (platform 2); original Runner/plugin ARM64 Mach-O objects compiled; **full native linkage failed** | [run 52648732930, device job](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52648732930/job/162928428903) |
| x86_64 Linux → ARM64 iOS device Dart release AOT | **SUCCESS**; real whole-program iOS release kernel and ARM64 Mach-O `App` dynamic library and `app.o`; LC_BUILD_VERSION = iOS device (2); both unified Dart snapshot exports verified | [run 52649777547](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52649777547/job/162931930626), [artifact 18199122585](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52649777547/artifacts/18199122585) |
| ARM64 Linux → ARM64 iOS device bare native control | **SUCCESS**; real ubuntu-24.04-arm host and Clang freestanding ARM64 iOS object/executable | [run 52649777465](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52649777465/job/162931930346) |
| ARM64 Linux → ARM64 iOS device Dart release AOT | **SUCCESS**; Flutter 3.50.3 source bootstrap, official ARM64 Dart SDK/frontend, attested native ARM64 Linux gen_snapshot; both unified Dart snapshot exports verified | [run 52649777465](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52649777465/job/162931930882), [artifact 18199246086](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52649777465/artifacts/18199246086) |

Both final AOT jobs ran at commit `5a2760dee8e46b53b7b641652f96f3069a6c3957`. They independently compile the same original Flutter app with Flutter 3.50.3 / Dart 3.14.3 / engine `95122026668d749d712dbdb069255e7385e5029f` and match the **exact bytes** of both the release kernel and the resulting device dynamic library:

- `App` (about 2.3 MiB, ARM64 Mach-O MH_DYLIB): SHA-256 `2633970f5bfc222222fb32c95533190600892b134558c1f3d11b9dd9e89c2a17`
- `app.dill` (about 14 MiB): SHA-256 `348feda69a7960fb0cda74211e88ff504fd0ce9bf4168e27788039835e4d0896`
- `app.o` (about 2.6 MiB): x86 host SHA-256 `e7122d0fd46c90c205c6310282379f2c372908ee6f6991d61eecf450558e361a`, ARM host SHA-256 `57fb1b7d090f0c826c5962718fd4f7125779d33abea4ebf41b1237801da709c1` (the relocatable object includes debug/toolchain metadata; the final dynamic library is byte-identical).
- Both dynamic libraries export `_kDartSnapshotText` at 0x4000 and `_kDartSnapshotData` at 0xF4000 in LLVM's Mach-O export trie, corresponding to [the exact Dart SDK embedding API](https://github.com/dart-lang/sdk/blob/a1c36d80a694895d4174b7229251261d7d524d2d/runtime/include/dart_api.h#L3792-L3809). The compiler archives and executable SHA-256 hashes and GitHub artifact attestations were independently verified before execution.

Earlier runs are intentionally retained: [first x86 AOT success](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52648733109), [first ARM host probe](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52648732858) (actual ARM SDK and compiler worked but the engine artifact erroneously offered x86-64 frontend_server), and [ARM](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52649108780) / [x86](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52649108756) runs which emitted real ARM64 binaries but failed an obsolete four-symbol assertion. The final runs correct that assertion to the two required unified exports and use the matching official native Dart SDK frontend on the ARM host, not emulation.

The remaining real blocker is **not CPU architecture nor Dart release AOT**: native Runner linkage needs ARM64 iOS system libraries. LLVM reports the isim v0.36.0 `libSystem.tbd` incompatible with arm64; its Foundation/UIKit dylibs are x86_64, with unresolved Objective-C/system symbols. No fake ARM shim, device SDK, permissive unresolved-symbol linker flag, signing, or Apple SDK was added. The earlier 3.50.4 native probes and 3.50.3 AOT probes remain separate (do not mix engine revisions). A valid ARM64 device AOT component is now reproducible on either Linux host; a complete linked iPhone `.app`, installation, runtime/UI behavior, full plugin/CocoaPods/SPM build and IPA/signing are **not** established.

Artifacts are retained for three days; rerun the matching independent workflow to regenerate them.


## iPhoneOS ARM64 device app candidate (2026-12-30)

The independent [Linux-only device app workflow](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52658913227) passed on both Ubuntu x86_64 and Ubuntu ARM64 at commit `232c119b1a1318d28bd3eca5b437c5feffab5a3e`.

- [ARM64 Linux artifact](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52658913227/artifacts/18201803937)
- [x86_64 Linux artifact](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52658913227/artifacts/18203345640)

Both include `LinuxFlutter.app.tar.gz`, `LinuxFlutter-unsigned.ipa`, `SHA256SUMS`, signing helper and logs. Actual native Runner (MH_EXECUTE), official Flutter 3.50.3 release framework and Dart AOT App.framework (MH_DYLIB) were verified as ARM64 iPhoneOS, not simulator. The AOT binary from both runners is byte-identical (SHA256 `f69e82684bd9f9fbddae55b86f3cda1f1e7d480a4043ea83b873770cc424f4b2`). The native Runner uses only public API import declarations with actual OS libraries resolving on the phone; no actual Apple SDK, fake system implementation, macOS runner or signing key is used. It adopts UIScene and renders an interactive counter plus a bundled asset. The minimum OS in the bundle is 15.0.

**No device launch has been verified yet.** This is an unsigned app candidate, not an installable signed IPA or general Xcode replacement. Before installing, use standard Apple Development signing and a provisioning profile covering the connected iPhone and your registered bundle identifier. Do not upload profiles or private keys to the public repository.

On a Mac with Xcode compatible with the device OS, extract the downloaded artifact and run:

```bash
shasum -a 256 -c SHA256SUMS
tar -xzf LinuxFlutter.app.tar.gz
security find-identity -v -p codesigning
xcrun devicectl list devices
bash sign-device-app.sh LinuxFlutter.app /path/to/development.mobileprovision 'Apple Development: YOUR NAME (TEAM)' your.registered.bundle.id
xcrun devicectl device install app --device DEVICE_ID LinuxFlutter.app
xcrun devicectl device process launch --device DEVICE_ID your.registered.bundle.id
```

Enable Developer Mode and pair/unlock the iPhone beforehand. Use a valid profile with the device registered. The helper signs embedded frameworks before the application and verifies the code signature; it has not yet been executed on an actual Mac profile. If installation or launch fails, collect the error and device crash log (no private credentials). Acceptance: visible Flutter screen, asset loaded, counter increments on taps, background/foreground works. This experiment remains restricted to a pure Flutter app; arbitrary plugins, native code, CocoaPods and SwiftPM are not yet demonstrated.


## Flutter Engine iPhoneOS source-build experiment (2026-12-30)

[Independent source-build workflow, final run 52662354306](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52662354306) checked out the actual Flutter 3.50.3 engine revision `95122026668d749d712dbdb069255e7385e5029f` and tested each stage on both x86_64 and ARM64 Linux. No iOS Flutter.framework was downloaded for this experiment.

| Stage | x86_64 Linux | ARM64 Linux |
|---|---|---|
| Exact source checkout | Pass | Pass |
| Upstream SDK discovery and GN generation | Failed before Ninja | Failed before Ninja |
| Impeller entity/modern/framebuffer GLSL → iOS MSL + SPIR-V + reflection | 64/64 | 64/64 |
| Upstream offline Metal library tool | Mac-only blocker | Mac-only blocker |
| Actual engine implementation source → ARM64 iPhoneOS objects | 6/12 | 6/12 |
| Link original FlutterHourFormat component into an ARM64 iPhoneOS dylib | Pass | Pass |
| Full Flutter.framework from source | **Not produced** | **Not produced** |

The genuine pinned GN binary (`81b24e01531e`) imports `build/config/darwin/darwin_sdk.gni` and encounters its `assert(host_os == "mac")` in the unmodified upstream graph. Independently, the SDK discovery function cannot find the required SDKs and the upstream SDK/Metal library Python tools reject non-Mac hosts. We did not pretend the host was Mac or obtain a proprietary Apple SDK. The full gclient dependency graph was not synchronized because actual GN fails before compilation; the separate native compilation probes checked out all tracked engine source and exposed missing dependencies/generated Swift headers and incomplete CoreFoundation/UIKit compatibility interfaces.

With Clang 20 and the open-source isim compatibility headers (header extraction only, no simulator/system library binaries), the six real implementation units `FlutterHourFormat.mm`, `FlutterChannels.mm`, `FlutterCodecs.mm`, `hex_codec.cc`, `color.cc`, `matrix.cc` generated arm64 Mach-O object code verified to have the iPhoneOS device platform. All six object SHA256 values and the combined static archive SHA256 are byte-identical on both runners (archive `01687c3e0e447e80beb66883bfca88d996b91e594258158d2fc1c1633f1b6c11`). Separately, `FlutterHourFormat.mm` was compiled unchanged against narrowly declared public Foundation ABI imports and linked into a genuine dylib with no unresolved link errors. These are components, not a full engine, and they have not run on a real device.

- [ARM64 native code artifact](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52662354306/artifacts/18204072180)
- [x86_64 native code artifact](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52662354306/artifacts/18202384817)
- [ARM64 source shader artifact](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52662354306/artifacts/18204470868)
- [x86_64 source shader artifact](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52662354306/artifacts/18203268062)

### Experimental open-source Metal library alternative

[Separate Scion v0.6.3 workflow run 52662801195](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52662801195) used the exact same source-generated MSL, the verified native open-source Scion MSL compiler, and LLVM's actual bitcode reader. Both Linux architectures generated **64/64** structurally valid MTLB containers with parseable LLVM bitcode and AIR-style stage metadata. Crucially, **all backend IR target triples are `spir64`**, not established native Apple AIR/iPhoneOS targets. Scion's own compiler is intended for its compatibility runtime, not certified for loading on Apple devices. These per-shader candidates are not real-device-validated Metal libraries, not linked group libraries as expected by the stock engine, and not a replacement for the official Metal compiler. No retagging or fake SDK was used.

- [ARM64 Scion experimental output](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52662801195/artifacts/18205045749)
- [x86_64 Scion experimental output](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52662801195/artifacts/18205115310)

A future full-engine port would need a real Linux-host Darwin toolchain/SDK-compatible ABI, source dependency builds, Objective-C++ and Swift embedding (including generated Swift headers), and an actual Apple-device-validated Metal library path. A small device test that calls Metal's public library-loading API on these candidates is a useful next validation, but has not been performed. The preceding complete **unsigned app bundle** experiment used an official prebuilt engine rather than building the engine from source, and remains a separate result.


## Continued Linux iPhoneOS engine port (2026-12-30)

See the living [12-milestone Engine port TODO](ENGINE_PORT_TODO.md) for current evidence, blockers and next steps. The new independent workflows ([device-correct common native source](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52666026731), [upstream GN Linux host port](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52667948282)) use real upstream source and explicit device target macros. The full GN graph has now generated successfully on **both** Linux architectures; the local x64 Ninja plan has 5,085 steps, and actual GN/Ninja compiled 69/69 FML/Impeller geometry ARM64 iPhoneOS LTO objects with the exact DEPS-pinned Clang 24. Full source-built framework, Swift, final Metal and physical-device runtime remain unverified.

[Independent unsigned native device verification App](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52666138087/artifacts/18206270680) ([signing/test guide](device-engine-probe/README.md)) is ready for the user's iPhone; it verifies original source-built HourFormat and actual device Metal checks and does not contain a prebuilt Flutter.framework. Please report actual device results before claiming the Scion candidates are Apple-compatible.
