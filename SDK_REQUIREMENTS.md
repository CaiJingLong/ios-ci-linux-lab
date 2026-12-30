# Public header and link-symbol evidence for the Linux iPhoneOS Engine port

Updated 2026-12-30 16:41 UTC+8. This is a factual diagnostic inventory from real Linux CI and publicly documented APIs. It contains no copied Apple proprietary SDK content, no complete SDK file tree, no reconstructed system binary/stub library, and makes no claim to be a complete SDK dependency closure.

Machine-readable exact observations: [sdk-diagnostic-inventory.json](stage-artifacts/sdk-diagnostic-inventory.json).

## Header names actually reported missing by historical builds

| Name | Role | Status / source strategy |
|---|---|---|
| `shared/fp_bits.h` | Pinned LLVM libc dependency, not Apple SDK | Resolved by fetching the actual upstream source dependency. |
| `langinfo.h`, `setjmp.h`, `libgen.h` | Public libc/platform API | Relevant [Apple Libc](https://github.com/apple-oss-distributions/Libc) and [libplatform](https://github.com/apple-oss-distributions/libplatform) source; narrow public declarations where exact ABI verified. |
| `AvailabilityMacros.h` | Darwin deployment metadata | Native Linux iPhoneOS-specific unused legacy include avoided in Dart patch; no fake deployment version. |
| `sys/ucontext.h`, `libkern/OSCacheControl.h` | ARM64 user context/cache APIs | Public XNU declarations under their respective license; actual runtime semantics still require real device verification. |
| `flutter/shell/platform/darwin/common/InternalFlutterSwiftCommon/InternalFlutterSwiftCommon.h` | Generated Flutter Swift Objective-C bridge header, not Apple's SDK | Original Swift-generated Logger header and a narrow alternative bridge validated; other Swift source remains. |

The JSON preserves every observed missing header name and declaration by exact CI run/job. Historical missing declarations include `pthread_rwlock_t`, `pthread_atfork`, `CFArrayApplyFunction`, CoreText font format/variation constants, CoreGraphics context functions, and Metal command encoder/capture types. A successful isolated focused compilation does not imply the older complete GN graph now uses the same header profile.

## Real linker diagnostics

- Source Dart VM strict link: actual missing `-ldl`, `-lpthread`, `-lobjc`, `-lSystem`, and conventional Darwin libc/loader/pthread symbols; [run 52690063168](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52690063168).
- BoringSSL: native object archive complete, actual strict link reports libc/socket/runtime symbols; [run 52700678986](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52700678986).
- Metal mixed-profile diagnostic: actual 252 final undefined symbol names, including internal Flutter/Impeller, Abseil, C++ runtime and actual platform APIs; [run 52702883233](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52702883233). JSON classification is a name-prefix heuristic, not a definitive link-library mapping.

| Category | Public API examples and authoritative documentation | What remains |
|---|---|---|
| Darwin C/libSystem/loader/pthread | `memcpy`, `dlopen`, `pthread_mutex_lock`; [Libc](https://github.com/apple-oss-distributions/Libc), [libpthread](https://github.com/apple-oss-distributions/libpthread), [XNU](https://github.com/apple-oss-distributions/xnu) | Real OS exports/link interfaces and device runtime; declarations alone cannot supply them. |
| Objective-C/Blocks | `objc_retain`, `objc_msgSend`, `_Block_object_assign`; [objc4](https://github.com/apple-oss-distributions/objc4), [libclosure](https://github.com/apple-oss-distributions/libclosure) | Open sources may document ABI; actual iPhoneOS runtime is not obtained by compiling arbitrary substitute code. |
| Foundation/CoreFoundation | `NSString`, `NSMutableArray`, `CFArrayApplyFunction`; [Foundation](https://developer.apple.com/documentation/foundation), [Core Foundation](https://developer.apple.com/documentation/corefoundation) | Use accurate public API declarations for compile checks, actual SDK interface for genuine system linkage. |
| CoreGraphics/CoreText | Font/context functions and format constants; [Core Graphics](https://developer.apple.com/documentation/coregraphics), [Core Text](https://developer.apple.com/documentation/coretext) | Focused Skia source compile verified; actual full headers/linking not completed. |
| Metal/MPS | `MTLCreateSystemDefaultDevice`, `MTLCaptureManager`, `MPSImageBilinearScale`; [Metal](https://developer.apple.com/documentation/metal), [Metal Performance Shaders](https://developer.apple.com/documentation/metalperformanceshaders) | Real device framework imports/driver and runtime shader acceptance; no standalone replacement framework. |
| Swift | Generated Flutter common headers and native ARM64 stdlib | Separate verified Objective-C bridge prototypes; actual device Swift runtime remains unresolved. |
| Internal Flutter/third-party | Actual symbols in JSON, including FML/Impeller/Abseil and C++ templates | Solve from exact pinned open-source source and verified stage artifacts, not by inventing symbols. |

Apple's [Xcode and Apple SDKs agreement](https://www.apple.com/legal/sla/docs/xcode.pdf) includes SDK headers in its definition; this inventory does not redistribute those headers or other proprietary SDK content. Public source components remain governed by their individual licenses. An authorized Mac using its installed SDK may serve as an independent final-link reference, without copying the SDK into public CI artifacts.

