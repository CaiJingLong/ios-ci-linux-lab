# Linux → iPhoneOS Flutter Engine source-port TODO

Updated 2026-12-30. Target: Flutter 3.50.3 engine `95122026668d749d712dbdb069255e7385e5029f`, physical ARM64 iPhoneOS, Linux x86_64 and ARM64 build hosts. This is an experimental port, not a production framework or a general iOS SDK.

## Milestones (5/12 complete)

| # | Milestone | State | Evidence |
|---|---|---|---|
| 1 | Linux-host compiler targeting ARM64 iPhoneOS | Complete | Actual upstream-pinned Fuchsia Clang 24.0.0git `07d67299a15ce03b053736e2d31a668ee0576987`; ARM64 device Mach-O/LTO target checked. |
| 2 | Genuine upstream GN host/target separation | Complete | [run 52666987380](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52666987380): x64 1278 targets / 340 files, ARM64 1302 / 341. Both jobs subsequently failed at the documentation-only `gn desc` invocation; GN itself returned 0. Fixed in subsequent commits. |
| 3 | Resolve real source dependencies and produce Ninja plan | Complete | Bounded pinned DEPS fetch resolver; local x64 attempt generated a 5,085-step full `flutter_framework` dry-run, including actual final link and framework copy. Dry-run is not compilation. |
| 4 | FML and Impeller geometry native source targets | Complete (local + Linux x64 CI) | Real upstream GN/Ninja built 69/69 C++ LTO objects (44 FML, 25 geometry) with the engine-pinned Clang 24. Each object was parsed by Clang with `-Werror=override-module` as `arm64-apple-ios15.0.0`. No linking or runtime claim. Hosted x64 [run 52667948282](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52667948282) reproduced 69/69 (44 FML, 25 geometry), [artifact 18206078687](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52667948282/artifacts/18206078687). |
| 5 | Impeller source GLSL → iOS MSL | Complete | [run 52662354306](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52662354306): 64/64 actual upstream shaders generated with pinned impellerc, both hosts. |
| 6 | Darwin Objective-C/C++ embedding and bridge | Partial | [run 52666026731](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52666026731): 9/10 native probes, including FlutterStandardCodec, helper, bundle utilities, channels, codecs and HourFormat. FlutterBinaryMessengerRelay requires the real Swift-generated header. |
| 7 | Dart VM/AOT runtime from source | In progress | Part of actual upstream Ninja graph. Earlier Dart app AOT used a matching compiler, not a source-built iPhoneOS runtime. |
| 8 | Skia and Impeller GPU backend from source | In progress | Genuine full build graph and pinned shader tools/dependencies; geometry success does not establish the GPU backend. |
| 9 | Apple-compatible Metal shader library or runtime MSL alternative | Partial | [Scion run 52662801195](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52662801195) validated 64/64 structural MTLB containers on both hosts, but all bitcode triples are `spir64`; Apple device loading is unverified. Upstream `ShaderLibraryMTL::RegisterFunction` already calls `newLibraryWithSource`, making device-side MSL compilation a separate candidate worth testing. |
| 10 | Swift device stdlib/SDK modules and generated bridging headers | Blocked | Actual Linux Swift 6.4.3 target fails to load the arm64-apple-ios15.0 standard library. The available compatibility SDK contains only x86 simulator Swift modules, not device modules. |
| 11 | Link and package complete source-built Flutter.framework | Not yet passed | Full GN/Ninja plan exists. The actual linker must produce real ARM64 iPhoneOS dylib and resolve required symbols with no fake SDK/runtime or permissive undefined-symbol workaround. |
| 12 | Install and run complete source-built Engine on actual iPhone | Not yet passed | Requires milestone 11, ordinary development signing and actual iPhone launch. |

The milestone count is not a percentage of effort. The remaining Swift, Metal, system-library and linking work is disproportionately difficult.

## Device acceptance utility (separate from full-engine milestones)

The [native device probe](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52666138087/artifacts/18206270680) was built on Linux and includes actual source-built FlutterHourFormat, real GPU compute control, source MSL compilation and candidate Scion MTLB load/function checks. It contains no official/prebuilt Flutter.framework. Follow [sign/install steps](device-engine-probe/README.md); the actual iPhone S/W result remains pending. The unsigned probe itself is not evidence that the device accepts its candidate shaders.

## Reproducibility corrections

The first isim compatibility-header snapshot hardcodes x86_64 simulator macros. Earlier iPhoneOS Mach-O objects had the correct binary target platform but could still have simulator-specific preprocessor semantics. The newer native and GN probes explicitly correct `TARGET_OS_SIMULATOR=0`, `TARGET_IPHONE_SIMULATOR=0`, `TARGET_CPU_ARM64=1`, `TARGET_CPU_X86_64=0`, `TARGET_OS_ISIM=0`; the exact source remains unchanged, and the public declarations/SDK adaptations are logged. Only declarations are added (no fake implementations). The original standalone HourFormat dylib used narrow public ABI declarations independently.

Upstream portability patch: [flutter-engine-linux-host-gn.patch](patches/flutter-engine-linux-host-gn.patch). The patch keeps Linux as the real host, chooses Linux host tools, configures an actual ARM64 iPhoneOS target compiler and corrects the embedder archive's host/target confusion; opt-in external SDK/header root only. Native headers are incomplete. The host sysroot is upstream's Debian sysroot and not an Apple SDK.

Workgroup naming: `ios-ci-linux-` prefix for future independent repos. The current lab remains the parent experiment; no separate engine repository is necessary while the reproducible patch is still experimental.

### Latest build continuation (11:10 UTC+8)

- [run 52667386274](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52667386274) reached 1,920/5,085 actual Ninja steps on ARM Linux, then failed on real compatibility header errors and missing header-only source dependency. The errors were corrected independently in the local compiler probe; this older run is not successful.
- [Latest run 52668770540](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52668770540) resolves pinned header-only DEPS from the actual generated Ninja command include roots, in addition to GN imports and dry-run missing inputs. Local `libcxx.charconv.o` previously failed on `shared/fp_bits.h`; fetching the pinned LLVM libc tree fixed this exact native Linux host object. Full framework is still not produced.
- **New runtime-MSL device verifier**: [run 52668661554](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52668661554), [unsigned artifact](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52668661554/artifacts/18206957214), [signing/readme](device-msl-verifier/README.md). The successful Linux build packages all 64 genuine MSL sources and reflection data (16 vertex / 48 fragment); the physical iPhone should compile them through Metal, check exact function names and shader stages, record per-file and total times, and create a real solid-fill render pipeline. It contains no Scion or prebuilt engine. Runtime results remain unverified until tested on the phone.

11:15 UTC+8: hosted x64 native subset reproduced 69/69; full framework still fails. New concrete OS header diagnostics: NSURL.fileSystemRepresentation, pthread_sigmask, langinfo.h, setjmp.h. The llvm_libc pinned header-only dependency fix is in the later workflow. These are compatibility-header gaps, not yet full framework/runtime success.
