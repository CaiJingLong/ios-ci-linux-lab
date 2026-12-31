# Linux → ARM64 iPhoneOS Flutter Engine: verified link-input checkpoint

Updated 2026-12-31 08:56 UTC+8. Engine source pin: `95122026668d749d712dbdb069255e7385e5029f` (Flutter 3.50.3). This is an experimental, compile-only/source-port result, **not a working Flutter.framework, an IPA, or a production iOS SDK**.

## Exact target ledger

The latest artifact-only canonical index [run 52874517389](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52874517389) verified 102 input records, adding sixteen exact previously missing identities without compiling or linking. Download [artifact 18292078965](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52874517389/artifacts/18292078965), ZIP SHA-256 `4390ab9eacde1d34e74555bc875142a7fe3f33d634d71afe83ce5e0e93c21ec2` (19,282,695 bytes, expires 2027-03-31). Previous checkpoint: [run 52871497218](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52871497218), artifact 18290392658, SHA-256 `34cdb08176b4d2466dedf879842764ad5159af1c1a67d25697f49c25246eaef4`. Original retained baseline: [run 52767989419](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52767989419), artifact 18248551405.

| Exact object/target identity | Ordinary device compilation plan | Actual framework link inputs |
|---|---:|---:|
| Native ARM64 iPhoneOS Mach-O retained | 2,914 | 2,914 |
| LLVM IR only retained (not native Mach-O) | 64 | 64 |
| Missing ordinary source/generated objects | 89 | 88 |
| Missing Swift object inputs | — | 11 |
| Total | 3,067 | 3,077 |
| Retained | 2,978 (97.10%) | 2,978 (96.78%) |

These are target identities, not unique object contents, source lines, completed milestones, elapsed build time, or proof of ABI/profile coherence. The global index has 4,838 unique byte payloads (2,820 native, 2,018 IR), including additional/variant objects; do not add these counts to target coverage. Three genuinely generated compute shader reflection targets are named test shaders in the original release graph; they have verified actual native objects. A conservative active-provider filter marks them separately, together with one verified intentionally inactive native `unscaledcycleclock` object (2,910 active native candidates); this does not mean those four original targets failed to compile or do not belong in the actual ordered filelist. Recent additions generally ran on an x86_64 Linux host; earlier isolated stages had both hosts verified. The stored artifacts must be hydrated and individually checked before reuse.

## Actual upstream final link contract

[Graph extraction and independent query validation, run 52762726541](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52762726541), [artifact 18246390530](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52762726541/artifacts/18246390530), ZIP SHA-256 `bb47077837484a53893ef0d39ad2352e0aa02d3514e9f4ee0127a2ffded5dc75`.

- Real Ninja `libFlutter.dylib` expanded ordered filelist: 3,005 entries, 2,999 direct .o files and six original archives. Their 78 members give 3,077 unique link objects (3,066 ordinary + 11 Swift). The separate umbrella module verifier accounts for the ordinary plan's one extra compile target.
- Exact filelist SHA-256 `533d1200421052b87c3064783850bb824a93e0c1c6b9d84018b3c69e983f7a83`. The final index includes the original ordered link-required map, target-to-payload mappings, source provenance, archive membership/ordering, actual missing identities and profile disposition. No complete framework link was attempted from these artifacts.
- Original six archive member counts: JPEG 44, SIMD 1, Expat 3, skcms 2, FreeType 24, Dart AOT runtime 4. All 78 have retained payloads; 76 have native objects and two skcms members are IR-only. Stage convenience archives are not substitutes for the actual GN-generated ordered object/archives.
- Actual solink uses LTO, dead-strip, the upstream unexported-symbol list, `-nostdlib++`, and ordinary Darwin linker inputs `-ldl -lpthread -lobjc`, plus 17 Apple frameworks: AudioToolbox, CoreMedia, CoreVideo, IOSurface, QuartzCore, WebKit, UIKit, Foundation, CoreFoundation, ImageIO, MobileCoreServices, CoreGraphics, CoreText, Metal, MetalPerformanceShaders, Security, CoreServices. These genuine system link providers are not present in the Linux lab's compatibility declarations.

## Remaining exact ordinary compile targets (89)

| Group | Count | Boundary / next validation |
|---|---:|---|
| Shell/Darwin/Metal | 67 | Darwin common 6, graphics 3, iOS 49, GPU Metal 3, Embedder Metal 6. Includes one separate non-link umbrella module verifier. Full Apple platform API/layout/runtime compatibility is not verified. |
| Abseil | 11 | Ten exact newly verified targets in this continuation (nine active objects and one source-proven intentionally inactive original object); actual system imports preserved. |
| Dart | 7 | Four original Darwin IO targets passed; four IO and three builtin targets remain under public-source ABI study. |
| Impeller generated embeds | 4 | All 67 actual MSL shader-source/reflection inputs exist. The original graph requires four genuine iOS15 device metallib/symbol embeds; a separate open-source iOS18 converter experiment below does not fulfill them. Structural MTLB or runtime MSL probes are not interchangeable with these inputs. |
| Skia/Wuffs | 0 | Both original targets now retained. Earlier source-availability failure was a typo; the exact Flutter DEPS pin is `600cd96cf47788ee3a74b40a6028b035c9fd6a61`. No alternate version was substituted. |
| **Total** | **89** | 88 are in the link, one is the separate module verifier. |

Additionally, the original two Swift module actions compile 2 common + 9 iOS production Swift sources, with 11 object outputs plus actual Swift modules/bridge artifacts (20 + 55 total declared outputs). The signed open-source Linux Swift 6.4.3 toolchain does contain an Embedded Swift iOS module, with a minimum iOS 18 rather than the baseline 15. Two original logic slices compiled into real iPhoneOS18 ARM64 objects and linked with a C wrapper, but all eleven complete original source files still require real platform modules and Objective-C interoperation, which Embedded Swift disables. Previous Objective-C ports and the new C/Swift prototype are not replacements for these eleven original objects.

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
| 10 | Original Swift device toolchain/bridges | Blocked for full original targets; successful iOS18 Embedded Swift/C prototype is separate |
| 11 | Full source-built Flutter.framework link/package | Not passed; real ordered link graph and payload census extracted, system providers and required objects still missing |
| 12 | Sign/install/run complete source-built engine | Not reached |

Six of twelve major milestones are complete under their stated scope. This count is not an estimate of total effort or runner-time savings.

## Verification and next credible experiment

1. Restore the exact target-to-payload mapping and original order from the final index. Verify ZIP/inner SHA-256, original compile commands and pinned source/ABI profile; select one canonical object per original target. The existence of objects, particularly the 64 IR-only and 18 native byte-variant targets, does not prove coherent LTO or Apple SDK compatibility.
2. Continue the user-selected pure Linux research with verified public-source ABI evidence, real Embedded Swift target checks, and independent open-source Metal/AIR experiments. No hybrid/macOS runner in this stage. Any link-only reference interface must derive strictly from actual observed symbol/provider evidence, and must not be represented as an Apple SDK or final runtime verification.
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

## 2026-12-31 pure Linux continuation evidence

- [Wuffs exact two-device targets](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52870744876), artifact 18291465165, SHA-256 `25a2a7fa4a803dac3fcef2120748583d42b9fdd5f241ec24df5b3299e892b838`: exact corrected upstream lock, historical GN command validation and two real ARM64 iPhoneOS15 Mach-O objects. No other source targets rebuilt.
- [Public Darwin time/pthread ABI](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52870590596), artifact 18291550286, SHA-256 `b82c6a000e17db2076c06fd7aa8da37441dedc6890a26526a6888efcf8230692`: three original Abseil clock, time-zone-libc, and pthread-waiter GN objects, genuine system imports retained. All five new objects are accounted for in the canonical index above.
- [Swift target slices iOS18](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52870938469) and [strict C/Swift dylib](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52871187875): only actual original logic slices, not the eleven source modules. The 33,120-byte iPhoneOS18 dylib had zero unresolved symbols, load libraries or fixups. [ARM Linux raw-text execution](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52871483699) checked 2,088 positive calls and 3 negative controls using the exact linked code. This is not iPhone runtime execution or the baseline iOS15 ABI.
- [Observed system import inventory](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52871154124) from the exact official public Flutter device release (both normal and extension-safe variants) found 211 of the prior 273 narrow-runtime unresolved symbols with the same genuine provider, no ambiguous matches. [Strict diagnostic replay](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52871384556) supplied only those observed strong/provider-matched link-only interfaces, preserved all 391 original loaded members, and reduced residuals from 273 to 62, still exit 1. No SDK, system implementation, blanket dynamic lookup, or inferred unobserved symbols. This is a diagnostic for a narrow runtime path, not a completed framework link; the remaining 62 are unobserved in those reference binaries, not proven absent on iOS.
- [First exact retention bundle](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52870635804), artifact 18290656432 SHA-256 `d48159f7c74ca912bf63e8c0af21cd074a77c1271b92b8b72abed6f8b17090b1`, 29,040,162 bytes, expires 2027-03-31. Actual 162 verified payloads covering 83 exact targets (79 native, 83 IR), provenance and read-back verification; no compilation. [Remaining deduplicated retention plan](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52870927390) is in progress, not yet a completed archive of all inputs.

At the 08:35 checkpoint five original identities had been added; the 08:56 checkpoint adds sixteen more. Experimental Swift and linker diagnostics do not independently raise the original-target count.

## 08:56 UTC+8 continuation checkpoint

- Six more active exact original Abseil objects and one intentionally inactive original object retained: [run 52871618149](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52871618149), artifact 18291570790 SHA-256 `b8991e1e7d1ff92d56c928626740b891d91f3404e1cdafec3d49d89e9695137d`. [Exact macro/source audit](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52872627136) confirms that on the original Apple target the `ABSL_USE_UNSCALED_CYCLECLOCK` condition intentionally disables the implementation; retained object is real ARM64 iPhoneOS15 but not an active provider. No source substitution.
- Four more exact original Dart IO targets: [three](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52872791362) artifact 18291717992 SHA-256 `aa9e828505afa2801b89149f341b4c40965a19e001447d67e172007c8871b9d5` and [stdio](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52873376158) artifact 18291278063 SHA-256 `3f41a620a019b227d7794e53cea79798a3d10bdd9d9d9f9b47d124d8e0355517`. Historical driver equality, actual pinned XNU public constants and stat/winsize ABI checks; system imports retained.
- Five exact original Shell common Darwin targets: [three](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52873113448), [codec helper](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52873573853), [availability check](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52873841385), artifacts 18291427035 / 18292280584 / 18290449720. Exact original GN command replay and public CF declarations; ARM64 iPhoneOS15, no UIKit substitution. These sixteen identities now appear in the canonical index above.
- [Strict dead-strip runtime diagnostic](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52872199791) retained both actual fixture roots and 391 original loaded archive members, reducing the previous 273 unresolved to 10 under the original dead-strip flag plus observed interfaces. [Final narrow diagnostic](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52873792804) verified six further imports in exact same-revision official Profile and Debug device builds and four ctype function names through actual public Apple Libc definitions, iPhoneOS build/export and libSystem reexport chain. Observed interfaces alone still left those four names. Source-backed interfaces completed the strict diagnostic with exit zero, genuine MH_DYLIB platform2/min15 and 172 two-level imports; prior 391 archive members unchanged. This is not a real SDK, original full framework, or installed/validated iOS runtime. The binary was not published by that diagnostic; evidence artifact 18292077932 SHA-256 `384738229d8b10b8c883b14c068d7dc22fca752c1ec4e09dc2cc919d7f6cb5ff`.
- [LTO profile audit and strict skcms closure](https://github.com/CaiJingLong/ios-ci-linux-lab/blob/68efccc06b1cc30e57f00b241f00d1f95ffc0cae/engine-global-symbol-index/lto-profile-proof-20261231.json) directly decoded all 64 IR-only payloads as same LLVM24 ARM64 iPhoneOS15 and same data layout; 18 native variants each have one active selection. Actual two original ordered skcms bitcode members passed strict matrix closure LTO; Transform closure remains negative on four true post-LTO system dependencies, demonstrating why raw bitcode symbol lists alone do not prove full linkage. No original target count change.
- [Metal/AIR classifier](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52874006116) verifies all 67 original SPIR-V inputs and produces nine deterministic iOS18 structural candidates (seven fragments/two compute, three untouched SPIR-V, six single-word origin normalization with explicit coordinate-dependence guards). These are not original iOS15 complete embeds nor GPU runtime proof. [Linux-built unsigned iPhoneOS18 device verifier app](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52873216244/artifacts/18292275716) tests three earlier candidate libraries, actual MSL references and 64/288 expected compute values + guards; user signs/installs on their own device. No device result yet.
- [Actual front-stage retention receipt](https://github.com/CaiJingLong/ios-ci-linux-lab/blob/4840d1b9dafe2be3744afb43ff3216c6c9db74aa/engine-global-symbol-index/retention-final-20261231.json) verified 4,549 distinct native/IR payloads in 567,049,808 bytes of new archives plus four previously long-lived artifacts, covering all prior 2,957 target identities. New bundles retain through March 31; this is preservation, not compile coverage. Subsequent original object artifacts are separately retained.

Six original engine milestones completed; full framework link and real-device runtime remain open. Continue strictly bounded independent Linux paths without redoing verified inputs.
