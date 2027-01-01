# Research journal: Linux-hosted Flutter iPhoneOS builds

**Baseline recorded through 2027-01-02 02:33 UTC+8.** This journal explains the research question, decisions, negative results and route changes. It is not a replacement for the exact build receipts in [ENGINE_LINK_CHECKPOINT.md](ENGINE_LINK_CHECKPOINT.md), the original [12-milestone TODO](ENGINE_PORT_TODO.md), or the [Release asset index](RELEASE_INDEX.md). Historical milestones are frozen here even if the latest checkpoint has progressed.

## 1. What problem are we solving?

Public GitHub-hosted macOS runners can be a scarce resource during peak CI demand. Flutter projects often need a macOS runner even for basic C/C++/Objective-C native compile checks, rather than for a real simulator or signed application. Can standard x86_64 and ARM64 Linux runners shoulder some of that work? Can they go further and generate real ARM64 iPhoneOS application components and eventually a complete source-built Flutter engine framework?

These are distinct hypotheses, not one pass/fail condition:

1. **Compile-only CI:** catch native plugin errors on Linux, without promising full Xcode, Swift, CocoaPods, SwiftPM or runtime parity. The separate reusable action is [ios-ci-linux-flutter-plugin-check](https://github.com/CaiJingLong/ios-ci-linux-flutter-plugin-check).
2. **Application build:** produce a correctly targeted native Runner, exact-version Dart AOT and app bundle. A prebuilt stock engine is acceptable only for the explicitly labeled early control experiment.
3. **Engine source build:** generate genuine Flutter Engine objects, shader data, Swift/ObjC bridges, engine dylib and complete framework layout without substituting a stock Engine. A pure Linux route means every selected engine compilation and final link occurred on Linux.
4. **Independent verification:** static linking with an official SDK on a Mac is useful reference evidence for a Linux-built candidate, not part of its engine production route. Actual device/GPU runtime and signing are separate gates.

An experimental framework that links does not automatically establish unchanged upstream source equivalence, complete runtime semantics, App Store eligibility, or a universally reusable SDK.

## 2. Design decisions and why

- **Separate host and target:** Linux x86_64 or ARM64 are build hosts. `arm64-apple-ios15.0` with Mach-O platform 2 is an iPhoneOS device target; platform 7 is a simulator target. An ARM64 host alone proves neither device ABI nor availability of iOS system libraries.
- **No redistributed Apple SDK or OS:** use pinned open-source toolchains, exact upstream sources, publicly evidenced compatibility declarations, and genuine actual OS import names. System interface projections describe observed external names, providers and import strength for strict link experiments; they are not implementations of Apple APIs. Do not invent functions, selectors, private layouts or provider symbols, disable safeguards to hide errors, or allow unknown dynamic lookup.
- **Independent experiments, reusable stages:** use separate workflows/branches; parallelize independent source families and host comparisons. Split into graph/toolchain, native objects, archives, symbols, generated resources, strict link, packaging, and verification. Preserve actual outputs and diagnose failing stages instead of rebuilding all dependencies after each change. Parallelism is bounded by available standard runners and storage.
- **Version pins matter:** target names can match across Flutter revisions while Clang, Dart, Skia and other dependencies differ. Reuse a recipe after exact source/driver/profile proof, not a binary just because its name matches. Record producer run/head, bytes, SHA-256, target platform, source/driver hashes and profile in manifests. Preserve superseded evidence.
- **Fail closed rather than hide failure:** a green inventory or fixture is not a green compiler run; a compile is not a strict link; a strict link is not a working GPU. Record native/IR/source-port/original/inactive/test-only slots separately. Distinguish actual unbounded linker errors from static union-of-symbols inventories, and retain genuine errors.
- **Readiness and legal separation:** standard development signing and a valid provisioning profile are needed for a physical iPhone. Keep all signing material off this public repository. Mac-only SDK reference checks may record facts and test outcomes, not export the SDK or use a resulting Mac engine binary as a Linux-produced engine.

## 3. How the engine dependency flow fits together

The original 12 milestones remain defined in [ENGINE_PORT_TODO.md](ENGINE_PORT_TODO.md). A conceptual dependency map (not a new milestone count):

```mermaid
flowchart TD
    A["Exact Flutter/Engine/Dart/DEPS + host toolchain"] --> B["GN host/target separation + Ninja plan"]
    B --> C["FML, Geometry, Abseil, libc++ / CRT"]
    B --> D["Dart VM/AOT runtime + Tonic"]
    B --> E["Skia, Impeller, Flow and Txt"]
    B --> F["Darwin ObjC/C++ + Swift bridge"]
    B --> G["Impeller source → MSL/SPIR-V → genuine Metal candidates"]
    C --> H["Exact retained native/IR/archive receipts"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I["Ordered strict native / LTO link + evidenced OS interfaces"]
    I --> J["Flutter.framework: binary, headers, modulemap, privacy, ICU"]
    J --> K["Matched Dart AOT + Runner + unsigned .app"]
    J --> L["Independent official SDK consumer / import verification"]
    K --> M["Development signing + real iPhone launch and GPU tests"]
    L --> M
```

The dependencies above are Engine implementation/build dependencies, not application-level pub packages. Some arrows produce immutable reusable artifacts; e.g. changing a bridge declaration need not rebuild Skia or Dart. A source-derived shader library is still a separate runtime risk even when embedded data hashes and symbol names match.

## 4. Parallel routes and current evidence

| Route | Pinned versions and scope | Latest verified result in this baseline | Remaining gate |
| --- | --- | --- | --- |
| 3.50.3 pure Linux | Engine `95122026668d749d712dbdb069255e7385e5029f`, Dart 3.14.3; original SwiftUI Translation remains active | Strict partial native and mixed-LTO diagnostics reached one real undefined Translation class ([run 52980983662](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52980983662)). Original-target count and alternate profiles remain distinct. | Faithful Translation SwiftUI generic/ABI implementation or source-derived alternative with tested real behavior; do not substitute the hybrid Mac object here. |
| 3.50.3 hybrid | Same pinned Engine/Dart; one unchanged Swift Translation source compiled with real Xcode, all other selected engine work and final link on Linux | Strict native and mixed-LTO zero undefined; corrected v3 diagnostic framework ([run 53172830306](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53172830306/artifacts/18415112192)) and matched unsigned app ([run 53173174433](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53173174433/artifacts/18414367842)) verified. | Physical-device signing, launch, rendering, Translation and GPU behavior. Not pure Linux. |
| 3.47.9 pure Linux | Framework `c197ca5199e9ee5661e865596c9c07294dfab51c`, Engine `89c39edfdfae2949f6806e4a315c0c08522238b7`, Dart 3.13.7 source `416e33b0ffaef062a60ec966bb8c82ed2b83f128`; predates Translation | Real strict native zero-error Linux link and complete unsigned framework ([run 53179891496](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53179891496/artifacts/18417656616)); independent official SDK consumer link and 931/931 provider/strength facts ([run 53181088832](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53181088832)). Modified-source profile, not original stock equivalence. | Exact old-version gen_snapshot/AOT, unsigned app, signing and physical runtime. |
| Independent iKernel/iDroid ARM64 host | Source-only host substrate comparator at pin `416b5ad430f1c04372f9f898c2e93a744d14bb53`; not a source-built engine | Native Linux ARM64 ELF, 7 substrate conditions and 8 selected original host tests passed ([run 53167801253](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53167801253)). | Actual guest requires real dyld/shared cache and platform binaries. No authorized guest/SDK-independent execution established; no macOS/Xcode/Metal or engine success. |

The 3.50.4 prebuilt-simulator early control is distinct from these source-build routes. The two production version pins must not be mixed; 3.47.9 and 3.50.3 use different compiler/runtime dependencies even though 3,054 target names coincide.

## 5. Timeline and pivots (UTC+8)

### 2026-12-29 — Initial feasibility, not engine compilation

- Started with ordinary Linux runners instead of a proof-only CI substitute. Original Objective-C Foundation/CoreGraphics tests and compatibility-runtime SwiftUI/UIKit tests passed ([52539117313](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52539117313), [52539436214](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52539436214)).
- Original Flutter native plugin and Runner linked against real stock Flutter 3.50.4 simulator framework. Independent Flutter CLI generated Dart kernel/assets; integrated x86_64 simulator bundle ([52541393402](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52541393402)) passed packaging.
- **Failure:** real thin engine and integrated app could not load IOSurface.framework ([52541393772](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52541393772), [52542003373](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52542003373)); compatibility runtime coverage is incomplete. No fake IOSurface substitute. Pivot to compile/link evidence and actual iPhoneOS target rather than treating Linux compatibility runtime as an iPhone.

### 2026-12-30 — Device target, then source engine

- Both x86_64-to-ARM64 and ARM64-to-ARM64 iPhoneOS controls worked. Native Runner/plugin initially failed full ARM64 linkage because available compatibility library binaries/stubs were x86_64. The actual Flutter 3.50.3 Dart release AOT dynamic library and kernel matched byte-for-byte on both hosts ([52649777547](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52649777547), [52649777465](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52649777465)). Fixed wrong host frontend selection and obsolete four-export assertion rather than dismissing the failures as infrastructure.
- Linux-only unsigned iPhoneOS candidate with **stock** Flutter 3.50.3 engine followed ([52658913227](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52658913227)). Genuine ARM64 device Runner and AOT, not a signed installation or a source-built Engine. [Initial app guide](README.md#iphoneos-arm64-device-app-candidate-2026-12-30).
- Shifted to source engine: exact upstream GN initially rejected Linux host, SDK discovery and offline Metal tool were Mac-only; actual 6/12 native source probes and 64/64 source-derived MSL/SPIR-V/reflection passed ([52662354306](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52662354306)). Scion produced 64 structural containers but IR triple was `spir64` ([52662801195](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52662801195)), not a validated Apple-device metallib.
- Ported host/target GN setup rather than impersonating Mac: both Linux hosts generated real GN plans; x64 Ninja full dry-run counted 5,085 steps, actual FML/geometry 69/69 compiled ([52667948282](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52667948282)). Actual source Dart runtime 283/283 and dependency closure 534/534 ([52676747617](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52676747617), [52682043679](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52682043679)), Skia 581/581 ([52690063193](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52690063193)), and 24-member Metal GPU archive ([52700442847](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52700442847)) followed.
- By 17:41, real pinned libc++/libc++abi 71/71 objects and Abseil/runtime closure verified, but forced-load diagnostics exposed further genuine imports. Pivot to reachability-based strict links plus separate whole-load audit ([52722484400](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52722484400), [52722706910](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52722706910)). Independent Go/Rust/Zig cross-compiler and ARM leaf arithmetic tests demonstrated useful stage separation, not full Apple SDK replacements. Source-level milestones then 6/12.
- Long silent CI steps and duplicate dependencies motivated smaller artifact-producing batches, diagnostic timeouts and reuse. Do not equate absence of visible GitHub log lines with an idle process; inspect actual progress/exit and retained artifacts.

### 2026-12-31 — Ordered full-graph coverage and actual strict failures

- 09:44: canonical ledger 3020/3077 distinct required identities ([52880784419](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52880784419)); 57 unavailable original targets, and relevant IR/native distinctions. Around 579 MB staged verified retained ZIPs. Count is a source/target/evidence census, not elapsed work or a successful link.
- 18:17: independently lowered 64 actual raw LTO inputs; actual native and mixed-LTO strict partial link with only measured system interfaces reported the same 12 remaining undefined names, not the 894 names in an earlier static union ([52946153917](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52946153917)). Some were wrong C linkage declarations (mangled `open`/`fcntl`), some real OS functions, and some missing Swift classes. Correct exact source/header declaration, verify real ABI; never fabricate system functions.
- Separate genuine source ports for VSync/DisplayLink, UIPressProxy, SceneLifeCycle, LaunchEngine and other bridges used actual prior Objective-C source or public-compatible Swift bridges, real compiler-generated header comparison and host fixtures. They remain alternate source profiles. Source-port/native objects and original Swift identity count do not merge.
- Metal: public compiler work used actual pinned source/reflection, deterministic AIR/MTLB candidate data, strict structural and host arithmetic tests, and legacy production group order. Entity57, Modern5, Framebuffer2 yielded 64/64 original structural entries. This does not prove Apple GPU behavior; typed-buffer ABI defects were later found by independent analysis and corrected.
- 22:26-era strict diagnostics reached a single true missing class `_OBJC_CLASS_$_FlutterTranslateViewController` ([52980983662](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52980983662)); no output engine at this stage. Original Swift code imports real SwiftUI Translation/Binding/UIHostingController etc. Linux Swift lacks the target platform stdlib/modules, so an empty replacement class would hide a required feature. Full source-only goal remains active.

### 2027-01-01 — Three routes proceed concurrently

- 12:01: authentic unchanged Translation.swift compiled with real Xcode 27.1, Swift6.4, device min15 ([53083865213](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53083865213)); hybrid Linux aggregate actual strict link native and mixed-LTO exit0 ([53085166721](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53085166721)). Current canonical count 3035/3077, selected hybrid 3073/3077 includes alternate profiles; omitted proof-only/test-only compute entries explicit. Hybrid must not increment pure-Linux progress.
- 12:10–12:20: genuine hybrid framework packaging and exact public consumer linked; 57/57 required public exports, 22 actual source resources ([53086372611](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53086372611), [53087478531](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53087478531)). No stock Engine fallback.
- 12:48: Independent typed UBO validation exposed real raw byte-pointer/typed layout mismatch; corrected 64/64 structural shader entries and 81 actual buffer types, relinked only three data objects, rebuilt v2 framework/app ([53089184288](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53089184288), [53090388354](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53090388354)). Host arithmetic and structural verification still distinct from hardware execution.
- 3.47.9 chosen as parallel near-current pre-Translation stable: no Translation source but still nine actual Swift targets. Exact recensus 3,070 required identities ([53084315638](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53084315638)); no blanket reuse of current binaries. Old pinned FML/geometry, Dart VM, rendering, bridges and data families independently staged; retain bounded native-only profiles wherever independently proven. By late afternoon, compact receipt planner used old native graph and exact source/driver/schema locks without pulling all payloads into the planning process.
- Staging cap became an actual operational constraint; preserve completed receipts and distinguish this self-imposed research budget from a provider quota. Continue on separately versioned artifacts and maintain public reproducible manifests.

### 2027-01-02 — Resuming old pure Linux and closing the measured strict frontier

- 00:47–01:19: experiment retention budget expanded from 600 MB to 3 GB, not a claim that a GitHub account limit changed. Parallel old Dart, rendering and shell stages closed remaining true source-slot candidates. Exact old ledger reached 3057/3070 distinct native original-slot candidates +9 Swift alternatives +3 production generated shader alternatives +1 test-only compute. Four actual support objects separate. Production is 3069 slots excluding test-only compute; original/test-inclusive graph 3070. [Immutable compact lock](https://github.com/CaiJingLong/ios-ci-linux-lab/tree/83d66816ceb80193bae816489f4504ab7aab4682/old-receipt-checkpoint).
- 01:24–01:32: corrected real Accessibility selector integrated into current hybrid v3, replacing only the defective profile; prior typed shader data and Runner/AOT retained. [Framework](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53172830306/artifacts/18415112192), [App](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53173174433/artifacts/18414367842). Fifteen other runtime files byte/mode equal to v2. Physical acceptance pending.
- 01:27–01:43: old strict admission failed closed on historical manifest aliases and omitted classification fields ([53173140970](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53173140970), [53173941230](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53173941230)). Actual producer evidence justified narrowly mapped metadata, not weaker gates. Final full admission restored actual native members and original archives. Unlimited real old linker ([53175372818](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53175372818)) reported 63 exact unresolved, not merely first 20 default-limit diagnostics. Verified runner-local native snapshot retained to avoid repeated 120-artifact hydration.
- 02:03–02:06: six exact old selected source/header recompiles demonstrated five public geometry inline functions, three UIKit iOS16 weak references and genuine severity-specific error logging; old control raw/native bytes matched prior selected objects. [Skia output](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53176868339/artifacts/18415603801), [Shell final five](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53177434222/artifacts/18417165389). Actual AX old Swiftcc getters and fresh CRT/Compatibility56 static objects selected with separate evidence. No new unique slot credit.
- 02:13: actual strict replay 63→2 ([53178479787](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53178479787)); remaining unfair lock strong references had public iOS10 availability and real measured strong system import provenance. No fake lock implementation or blanket weakening.
- 02:19: actual native strict production/test-inclusive links **both zero unresolved**, real Linux-produced ARM64 iPhoneOS min15 dylibs ([53179276082](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53179276082/artifacts/18417144622)). Production binary 17,088,168 B SHA-256 `cd95f7da464d5a08b16739f5b9ed3ed0d536fce88cd68dd102aa2b05f837b53c`; 567 exports, 931 genuine imports incl. 9 weak; all three production shader payloads exactly embedded, compute test dead-stripped. No unresolved masking. Source-profile diagnostic, not original upstream release.
- 02:24: complete old unsigned Flutter.framework package actual Linux job/independent readback ([53179891496](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53179891496/artifacts/18417656616)), 5,737,747 B tar SHA-256 `dee16d846278fbbebc9650dd6196309625279d46c7d5b2984af56845593a3121`; 19 public headers + modulemap/privacy/ICU, 22 exact source resources, generated Info.plist, 57/57 required public exports and real 30-import consumer strict link. No actual iPhone run.
- 02:26–02:33: independent Mac reference on pre-correction snapshot first exposed true original availability/source ABI defects, then actual final unchanged Linux framework passed official Xcode26.6/iPhoneOS26.5 SDK consumer link and 931/931 actual dynamic import/provider/strength checks ([53181088832](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53181088832/artifacts/18417914321)). Linux framework build route unchanged. Mac job did not export SDK files or a replacement engine; actual ARM hosted hypervisor support unavailable. [Old matched gen_snapshot source build](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53180687544) underway at baseline. No exact old public xcross release found, so do not substitute current AOT.

## 6. Reproduction, storage and release policy

- Start with the exact source version, route, stage, and original run/head in the [checkpoint](ENGINE_LINK_CHECKPOINT.md); use the original branch/commit workflow, not whatever happens to be current main. Keep [SDK_REQUIREMENTS.md](SDK_REQUIREMENTS.md) and the old compact lock alongside the recipes.
- Prefer small preflight for manifest schema, source/tool pins, target platform, exact selected member order, artifact count and storage; stop on a missing or modified payload. See the [artifact-only offline replay adapter](https://github.com/CaiJingLong/ios-ci-linux-lab/blob/6ab7769a69c5bd9545a5f9710fb2b9f906a71bd7/engine-strict-partial-link-3035-swift56-os-frontier/OFFLINE_REPLAY.md) and the metadata-only [3.47.9 profile lock](https://github.com/CaiJingLong/ios-ci-linux-lab/tree/83d66816ceb80193bae816489f4504ab7aab4682/old-receipt-checkpoint). Historical input expiry is real: do not assume every Actions URL still has downloadable bytes.
- Verify exact ZIP bytes/digest/CRC, manifest and selected members before reuse; compare native platform/min-version and actual defined/undefined symbols/weak flags. Retain raw LLVM only where available with genuine source/compiler identity. Never silently relabel alternative source or shader profiles as unchanged original target identities.
- Actions artifacts are short-lived **staging**, not durable research distribution. Publish verified reusable libraries, snapshots, framework/app and compact evidence under separate experimental version/route/stage Release tags as the [Release asset index](RELEASE_INDEX.md) defines. Use immutable revision numbers, SHA-256 and byte counts, exact source/run references, licensing notices; verify public download independently before indexing. Split large redistributable payloads into individually checksummed parts if needed. Do not claim an asset was published before public download verification. Do not delete earlier evidence automatically or publish Apple SDK/OS/credentials. Retain original staging artifacts until replacement download is proven.
- For framework consumers, require real Mach-O dylib with strict symbol closure, correct install name and source-required exports; verify the actual resource files and a linked public consumer. For physical validation, preserve the exact unsigned hashes, sign using normal development identity/profile, install/launch, record native launch and Flutter first frame, bundled asset, counter, background/foreground, independent GPU and Translation checks. A current limitation is runtime/distribution eligibility of compatibility SPI. Use sanitized device logs only. See [device-engine-probe](device-engine-probe/README.md) and exact versioned [hybrid app guide](https://github.com/CaiJingLong/ios-ci-linux-lab/blob/1694fdb1dcf341d47ff260c8b9a2d47cc23faa5a/engine-3503-hybrid-device-app/README.md).

## 7. Next experiments (do not mark complete prematurely)

1. Finish 3.47.9 matching Dart source gen_snapshot and AOT. Build unsigned app using the **Linux-produced 3.47.9 framework** and the exact old runtime pin. Validate actual binary target, runner import set, snapshot exports, assets and archive hash/contents. No mixing 3.50.3 components.
2. Verify physical device on preserved current hybrid v3 and older pure Linux app when available. Compare exact versioned unsigned baseline, sign conventionally, record real first frame and interactions, resolve actual crash/GPU logs. Verify real Metal load/pipeline/typed-buffer behavior; source-compatible structural shader data remains a hypothesis until then.
3. Continue current 3.50.3 pure route independently: genuine Translation source behavior, platform availability and SwiftUI ABI, testable source-derived route without Mac-compiled product input. Keep genuine Mac source object only as reference/hybrid.
4. Preserve reusable toolchain, dependency libraries, native-stage lock/snapshot and packaged outputs in independently verified Release assets; keep alternatives separate. Evaluate whether a future supported exact newer Flutter pin reduces source-port burden.
5. Treat iKernel/compatibility runtime alternatives as separate studies; no unauthorized Apple OS images, SDKs or unverified prepackaged tool execution. Only move beyond host substrate if actual lawful guest/toolchain inputs and test conditions are available.

## 8. Journal update template

Append a dated entry (UTC+8 and exact date). Update the technical checkpoint with full receipts and the Release index only after independent download verification. Do not overwrite past failures or make route-specific claims without corresponding evidence.

```markdown
### YYYY-MM-DD HH:mm UTC+8 — short outcome
- Route / version / exact source pin / source-profile:
- Question or blocker and why this experiment was selected:
- Producer workflow run / branch / immutable head:
- Actual source/driver/target/platform and input receipts:
- Actual measured result (exit code, compiler/linker errors, native/IR coverage, tests):
- Artifact ID/name/bytes/SHA-256/expiry and independent readback:
- Scope exclusions: original vs alternate, test-only, host vs target, static vs runtime:
- Negative controls, failure evidence, or superseded profile (do not delete):
- Decision / reusable stage / next independent experiment, dependencies and gate:
- Durable Release tag/download verification (if completed):
```
