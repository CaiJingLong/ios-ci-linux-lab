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
| Skia | 581 verified source target objects; current artifact is samples only (package all objects when needed) | Skia/engine dependencies, headers/config change |
| Metal | 24/24 verified native backend objects; real static archive and strict link diagnostics; genuine MSL sources separate | source, shader inputs, SDK, backend configuration |
| Swift bridge | four native objects and original/alternative headers from three separately verified bridge prototypes | bridge contract, Swift toolchain/runtime or port change |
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

## Verified evidence index (not a complete link closure)

`stage-artifacts/engine-stage-index.json` pins the available stage evidence by GitHub run ID, artifact ID, exact producer head, ZIP bytes and SHA256. `.github/workflows/engine-stage-index.yml` checks the authoritative metadata and downloads every exact ZIP, recomputes SHA256, and records archive member inventory; no source compilation or linkage. It explicitly marks incomplete sample artifacts, old/different compatibility profiles, partial alternatives and true diagnostic-only inputs. A verified index is not permission to combine incompatible source objects or to claim a completed engine. Apple-proprietary SDK is excluded; a link-only comparator on an authorized Mac uses its installed SDK locally and never uploads it to GitHub.
