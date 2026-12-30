# Linux → ARM64 iPhoneOS Flutter Engine: verified link-input checkpoint

Updated 2026-12-30 22:17 UTC+8. Engine source pin: `95122026668d749d712dbdb069255e7385e5029f` (Flutter 3.50.3). This is an experimental, compile-only/source-port result, **not a working Flutter.framework, an IPA, or a production iOS SDK**.

## Exact target ledger

The final incremental index [run 52767989419](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52767989419) verified 93 source-artifact inputs and reused the previous SQLite index, without compiling or linking. Download [artifact 18248551405](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52767989419/artifacts/18248551405), ZIP SHA-256 `ee89458db7c1858c70191f83d53e8e38e64aad847e48408e41d8ed122bbd7451` (19,111,034 bytes, expires 2027-03-30).

| Exact object/target identity | Ordinary device compilation plan | Actual framework link inputs |
|---|---:|---:|
| Native ARM64 iPhoneOS Mach-O retained | 2,893 | 2,893 |
| LLVM IR only retained (not native Mach-O) | 64 | 64 |
| Missing ordinary source/generated objects | 110 | 109 |
| Missing Swift object inputs | — | 11 |
| Total | 3,067 | 3,077 |
| Retained | 2,957 (96.41%) | 2,957 (96.10%) |

These are target identities, not unique object contents, source lines, completed milestones, elapsed build time, or proof of ABI/profile coherence. The global index has 4,796 unique byte payloads (2,799 native, 1,997 IR), including additional/variant objects; do not add these counts to target coverage. Three genuinely generated compute shader reflection targets are named test shaders in the original release graph; they have verified actual native objects. A conservative active-provider filter marks them separately (2,890 active native candidates); this does not mean they failed to compile. Recent additions generally ran on an x86_64 Linux host; earlier isolated stages had both hosts verified. The stored artifacts must be hydrated and individually checked before reuse.

## Actual upstream final link contract

[Graph extraction and independent query validation, run 52762726541](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52762726541), [artifact 18246390530](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52762726541/artifacts/18246390530), ZIP SHA-256 `bb47077837484a53893ef0d39ad2352e0aa02d3514e9f4ee0127a2ffded5dc75`.

- Real Ninja `libFlutter.dylib` expanded ordered filelist: 3,005 entries, 2,999 direct .o files and six original archives. Their 78 members give 3,077 unique link objects (3,066 ordinary + 11 Swift). The separate umbrella module verifier accounts for the ordinary plan's one extra compile target.
- Exact filelist SHA-256 `533d1200421052b87c3064783850bb824a93e0c1c6b9d84018b3c69e983f7a83`. The final index includes the original ordered link-required map, target-to-payload mappings, source provenance, archive membership/ordering, actual missing identities and profile disposition. No complete framework link was attempted from these artifacts.
- Original six archive member counts: JPEG 44, SIMD 1, Expat 3, skcms 2, FreeType 24, Dart AOT runtime 4. All 78 have retained payloads; 76 have native objects and two skcms members are IR-only. Stage convenience archives are not substitutes for the actual GN-generated ordered object/archives.
- Actual solink uses LTO, dead-strip, the upstream unexported-symbol list, `-nostdlib++`, and ordinary Darwin linker inputs `-ldl -lpthread -lobjc`, plus 17 Apple frameworks: AudioToolbox, CoreMedia, CoreVideo, IOSurface, QuartzCore, WebKit, UIKit, Foundation, CoreFoundation, ImageIO, MobileCoreServices, CoreGraphics, CoreText, Metal, MetalPerformanceShaders, Security, CoreServices. These genuine system link providers are not present in the Linux lab's compatibility declarations.

## Remaining exact ordinary compile targets (110)

| Group | Count | Boundary / next validation |
|---|---:|---|
| Shell/Darwin/Metal | 72 | Darwin common 11, graphics 3, iOS 49, GPU Metal 3, Embedder Metal 6. Includes one separate non-link umbrella module verifier. Full Apple platform API/layout/runtime compatibility is not verified. |
| Abseil | 21 | Remaining platform/system-specific targets (separate from 49 completed public portable targets); actual remaining APIs must be validated with real target environment. |
| Dart | 11 | Eight IO and three builtin targets have genuine Darwin socket/spawn/Security/signal/copyfile/ioctl/Mach interface gaps. |
| Impeller generated embeds | 4 | All 67 actual MSL shader-source/reflection inputs exist. Four genuine device metallib and symbol outputs require Apple's offline Metal toolchain. Structural MTLB or runtime MSL probes are not interchangeable with these inputs. |
| Skia/Wuffs | 2 | Skia Wuffs codec and upstream Wuffs target. Required exact DEPS source pin `600cd96cf47788ee3a74b6028b035c9fd6a61` could not be fetched from the two tested public sources. No alternate version was substituted. |
| **Total** | **110** | 109 are in the link, one is the separate module verifier. |

Additionally, the original two Swift module actions compile 2 common + 9 iOS production Swift sources, with 11 object outputs plus actual Swift modules/bridge artifacts (20 + 55 total declared outputs). Linux experiments did not establish a real iPhoneOS Swift target sysroot/stdlib or module ABI. Objective-C prototype ports are useful isolated experiments, not replacements for these eleven original objects.

## Milestones

| # | Milestone | Verified state |
|---|---|---|
| 1 | Linux host → ARM64 iPhoneOS compiler | Complete |
| 2 | Real GN host/target configuration | Complete |
| 3 | Genuine dependency graph/Ninja plan | Complete |
| 4 | FML / Impeller geometry source targets | Complete |
| 5 | GLSL/SPIR-V → real MSL/reflection source generation | Complete; 67 actual shader source inputs |
| 6 | Darwin/ObjC++ embedding | Partial; original Darwin/Metal code and real system integrations remain |
| 7 | Dart VM/AOT original source target build | Complete as target build, not full runtime execution |
| 8 | Skia/Impeller GPU backend | Partial; source/object groups, but not complete rendering integration |
| 9 | Real Metal library/device MSL | Partial; source generation verified, Apple offline container and device load not proven |
| 10 | Original Swift device toolchain/bridges | Blocked; prototype Objective-C ports are separate |
| 11 | Full source-built Flutter.framework link/package | Not passed; real ordered link graph and payload census extracted, system providers and required objects still missing |
| 12 | Sign/install/run complete source-built engine | Not reached |

Six of twelve major milestones are complete under their stated scope. This count is not an estimate of total effort or runner-time savings.

## Verification and next credible experiment

1. Restore the exact target-to-payload mapping and original order from the final index. Verify ZIP/inner SHA-256, original compile commands and pinned source/ABI profile; select one canonical object per original target. The existence of objects, particularly the 64 IR-only and 18 native byte-variant targets, does not prove coherent LTO or Apple SDK compatibility.
2. The remaining system-link/runtime/toolchain barrier is real in this Linux public-compatibility environment. Any future hybrid experiment should use a legitimately provisioned Apple macOS/Apple hardware environment and its genuine Xcode/SDK for missing native and Swift code, offline Metal libraries and original strict framework link. Compare against the unchanged original build. Do not assume that arbitrary Linux-stage artifacts are already compatible with its linker or headers.
3. Use the original GN response-file order and six archives, actual system frameworks, strict undefined-symbol checks and the original framework packaging/module-verifier steps. Do not substitute a prebuilt Flutter engine, fake Apple runtime symbols, or allow unresolved symbols to produce a false success.
4. Only after real framework link, verify metadata, sign via a lawful development profile, install on the device and test actual navigation/rendering, platform channels, Metal pipelines, Dart execution, and startup. The separate earlier unsigned device probes are not evidence of complete-engine runtime.
5. Retain exact reusable artifacts before expiry (some recent inputs expire 2027-01-13). The index itself is not a copy of all source-object bytes. Consult the verified manifests and preserve only required public build artifacts, not proprietary SDK contents, credentials, or signing secrets.

The nested runtime-init/cleanup link diagnostic in [run 52754576995](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52754576995) had 391 loaded objects and 273 unresolved system/runtime-like names; there were no remaining Flutter/FML/Tonic/Dart internal or C++-mangled unresolved names on that **particular** call path. This is not the full framework link.

## Selected recent evidence

- [Skia residual noncore](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52757652684), [94 algorithms](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52758668496), [core 100](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52758922235), [core 133](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52759819336), [front 100](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52759983826), [back 100](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52760005475): restoration of previously compiled but unretained historical targets, not first-time compile claims.
- [UI Painting 31](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52757480384) and [UI remainder17](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52758968955): all 68 original UI compile targets now have evidence.
- [Shell common17](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52761810594), [embedder18](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52765647415), [last portable6](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52766693616).
- [Dart small7](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52759277808), [Dart builtin32/35](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52757066713), [final small3](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52761065743).
- [Last public Abseil CF declaration check](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52764761730): true system symbols remain undefined C imports, no fake implementation.
- [Three compute reflection outputs](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52764923506), [initial 64 complete](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52756180817): genuine Linux host code generator and ARM64 iPhoneOS source compilation, not Apple offline metal/metallib.
