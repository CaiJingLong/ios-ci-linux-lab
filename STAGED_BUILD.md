# Independent iPhoneOS source-build stages

Use separate producer workflows and immutable, content-verified artifacts.
The experimental final link should not recompile a source stage whose exact
inputs did not change.

| Stage | Reusable output | Invalidate if |
|---|---|---|
| Toolchain | pinned Linux-host Clang/GN and compatible public headers | tool version, host architecture, header/ABI changes |
| Dart VM | source closure archive and 534 native iPhoneOS objects | Dart/engine commit, target triple, compiler, source patches, ABI flags change |
| Pure Dart | actual device AOT snapshot | Dart SDK, AOT source/compiler/options change |
| UIKit/VM consumer | Runner.o and runtime_consumer.o | embedding API or consumer code, SDK header/target flags change |
| BoringSSL | actual independent GN source-set object archive with SHA and device target manifests | BoringSSL commit, target flags, public pthread ABI headers or toolchain change |
| Skia | 581 verified source target objects (package full objects before reuse) | Skia/engine dependencies, headers/config change |
| Metal | 16/24 verified backend objects; genuine MSL sources separate | source, shader inputs, SDK, backend configuration |
| Swift bridge | native object/headers from actual implementation | bridge contract, Swift toolchain/runtime or port change |
| Final link | fully resolved device framework/app and verification evidence | any linked input or link contract changes |

The first real reuse workflow is `.github/workflows/dart-stage-artifact-reuse.yml`.
It downloads the exact three previous x86-host artifacts using run/artifact IDs
and verified ZIP hashes; it validates every one of the 534 native Mach-O
objects, snapshot and native shell, and publishes a single downstream package
with provenance and SHA256SUMS. It runs zero compilation commands. Do not
silently treat these artifacts as outputs of newer compile flags; if any
producer input changes, rebuild only the affected stage and update its pin.
A physical-device target built on x64/ARM Linux is not a simulator binary.

The source VM Linux-only final link is not yet demonstrated; genuine iPhoneOS
system-link interfaces are still a separate blocker. The optional local Mac
link-only fallback requires a legitimate installed Xcode SDK. No SDK binaries
or private signing material should be uploaded. Keep stages independent; only
the finished deliverable orchestrates all necessary verified inputs.
