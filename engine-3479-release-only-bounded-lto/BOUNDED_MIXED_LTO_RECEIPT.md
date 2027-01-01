# Actual old 3.47.9 Release-only bounded mixed LTO

[Run 53189834673](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53189834673) / job 164712410434 succeeded. Artifact 18421334294 (8,888,224-byte ZIP; SHA-256 `edb4d78215104e2a4c9d2fb170f327d35e50c9083de1e0d8d37925c7fccc59a2`) independently read back CRC all 28 members. `result.json` SHA-256 `05990b51c5cfe7b1348fe0fe0c0659bbb68bd365ad5c117c7e945dde8c99cf2a`.

Both actual strict GNU/Linux-hosted ld64.lld links used `-undefined error --error-limit=0`, exact original order, genuine six source-derived archives and real 4 Swift support native objects, actual pinned compiler-rt+Swift56 archive, and 18 independently observed/source-backed projected system interfaces (not an official SDK). Both exit 0 with no undefined or other errors. No dynamic lookup, fake symbols, source compilation or ephemeral Actions input. Exact earlier N_OSO debug-only path variation independently proven in NATIVE_CONTROL_PATH_RECEIPT.md and the same-run native control passes exact SHA + normalized image/map checks.

| Metric | Actual native control | Actual bounded mixed |
|---|---:|---:|
| Original graph production slots | 3069 | 3069 |
| True LLVM bitcode slots | 0 | 317 (all 78 archive members included) |
| Native slots | 3069 | 2752 |
| Measured guarded elapsed | 0.634 s | 15.587 s |
| /usr/bin/time maximum RSS | 978264 KiB | 1648928 KiB |
| Dylib bytes | 17,030,632 | 16,926,848 |
| __TEXT,__text bytes | 7,849,056 | 7,832,532 |
| Source-required ABI | 57/57 | 57/57 |
| All exports | 567 | 567 |
| Dynamic imports (weak) | 931 (9) | 931 (9) |
| Exact 3 production shader blobs + linked length | 3/3 | 3/3 |

Native SHA-256 `1eed45cac5bf9c7457d28ce722790cef56923da461f4b36f39e07ab78fa0193a`. Mixed actual binary SHA-256 `e8ecb045ceeb6e3d980e6a25ae08696c1c9d01f268273caed8202a5b476d9f46`, independently verified 16,926,848 bytes, native ARM64 Mach-O dylib. Exact export names, dynamic import provider/ordinal/strength unchanged (zero deltas). Mixed 31 section content digests and 14 section sizes changed, all 42 section names retained. Actual mixed `__text` digest `4187b677dd5379931bb4a115c81c28539c1770b02a4791583cf92b939544a56f` vs native `70c3ce12f337931f8b578100d0990946a6825ea7c860d63c02e54ed9e4088fb2`. Candidate size reduction 103,784 bytes (-0.61%). The 12GB/600s guard did not fire. Different code is not a runtime correctness proof; no device execution, App Store readiness, Apple SDK link, or full 2913-BC LTO claimed.

Source inputs were downloaded from prior public Release assets (3 raw shards + exact native-stage/overlay/dependency/framework metadata) rather than expiring Actions artifacts. Scope excludes original test-only compute shader. This is direct evidence that retained release caches can reconstruct and optimize a real strict native candidate without repeating source compilation.
