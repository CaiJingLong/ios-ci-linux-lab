# Release-only replay of the Flutter 3.50.3 Linux iPhoneOS Engine inputs

This is an experimental, source-built proof of **input restoration**, not a successful pure-Linux Engine link, a stock Flutter release, an Apple SDK, an application, or a device/GPU result. The exact Engine revision is `95122026668d749d712dbdb069255e7385e5029f`.

## Durable inputs

- [Canonical build cache r1](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-pure-linux-build-cache-r1): 22 assets / 609,031,239 bytes. The current selected replay uses only nine essential ZIPs (284,760,852 bytes), the fallback tar (37,051,872 bytes), and metadata. The six extra IR shards are not necessary for this specific historic replay.
- [Selected native companion r1](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-pure-linux-native-objects-r1): 12 assets / 24,872,684 bytes. The selected-only tar (22,540,616 bytes) covers 151 nonduplicate source-derived native/IR/archive payloads.
- [Original shader source data r1](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-pure-linux-shader-data-r1): separate original MSL/SPIR-V/reflection evidence; not required for rehydrating the selected compiled inputs, and not a substitute for the source-generated shader embedding candidates.

| Public file | Bytes | SHA-256 |
| --- | ---: | --- |
| `current-cache-canonical-target-map.json` | 3,579,437 | `effe7dcdb92872aafb3d3e32c31eee9443091bd7e3a55611aed30fb1cdbf9d1d` |
| `current-cache-canonical-fallback-objects.tar.gz` | 37,051,872 | `7886650af461c8ca26cad0ac32bdacb35972d2cfcb7e3280f3bb2756cd85ddf2` |
| `pure-linux-native-replay-selection.json` | 910,361 | `29f04c80021f26c301ec28a3ed127951a1a726e039fb8ac803270b958c2e1da9` |
| `pure-linux-selected-native-objects.tar.gz` | 22,540,616 | `95fcec3d94cd95ce78f177b7394cb42e6e86629e1fee6d3bd6d05a5bcdd6831d` |
| `historical-pure-linux-strict-replay-facts.json` | 18,675 | `b34fc358d6c7b2bc0478259baa4120a55e84430920a8db3d78a26d3ecc11da11` |

The [canonical manifest](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-pure-linux-build-cache-r1/release-manifest.json) locks each required essential ZIP and fallback. The [companion manifest](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-pure-linux-native-objects-r1/release-manifest.json) locks the companion tar, exact historical selected target map, and source notices. All 3,045 actual unique needed contents are available: 2,761 in nine essential shards, 133 in the fallback, 151 in the companion. Engine payload downloads total 344,353,340 bytes; including five metadata downloads, exactly 348,870,432 bytes. No Actions artifacts, source recompilation, stock Engine binary, or Apple SDK was needed for the reconstruction.

## Exact host archiver

The historic Engine raw bitcode is LLVM 24. A runner's preinstalled LLVM 18 cannot produce the real mixed archive symbol index. The independently verified legitimate public host tool package is:

```text
https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987
ZIP bytes: 567516080
ZIP SHA-256: 6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3
bin/llvm-ar: symlink payload "llvm"
bin/llvm: regular ELF, 164053768 bytes
ELF SHA-256: 01a6ac9dcb2b773537a4f17cc4cf90646e3bcede32d0f085ab80d63d1b987663
Observed --version: Fuchsia LLVM version 24.0.0git (Optimized build.)
```

The host package is a separately pinned public open-source tool dependency, not Engine input. The replay script verifies the whole exact ZIP, extracts only the verified regular multicall ELF and creates a confined local `llvm-ar -> llvm` symlink matching the original package. It invokes only the archiver, not Clang, SDK tools, linker or compilation. It never copies the toolchain into a release.

## Reproduce the mixed reconstruction

Use an ordinary Linux x86-64 host with Python 3.12, curl, and enough ephemeral disk for the approximately 1.2GB object stage, the 567MB host tool package and ZIP reads. The runner's standard storage was sufficient. Use fresh paths. Do not enable a GitHub token for public downloads.

```sh
git clone https://github.com/CaiJingLong/ios-ci-linux-lab.git
cd ios-ci-linux-lab
git checkout da51905a9837c0b72ba19a12f563105dcad13dc2
python3 -u engine-3503-release-only-reconstruction-r1/restore.py \
  /tmp/engine-3503-replay-stage /tmp/engine-3503-replay-evidence
```

[Immutable restore.py](https://github.com/CaiJingLong/ios-ci-linux-lab/blob/da51905a9837c0b72ba19a12f563105dcad13dc2/engine-3503-release-only-reconstruction-r1/restore.py) and [immutable workflow](https://github.com/CaiJingLong/ios-ci-linux-lab/blob/da51905a9837c0b72ba19a12f563105dcad13dc2/.github/workflows/engine-3503-release-only-reconstruction-r1.yml). The tested continuation deliberately restores only the mixed physical layout because the prior native physical layout was already verified. The [earlier native verification script](https://github.com/CaiJingLong/ios-ci-linux-lab/blob/0f151cc33396acd134772be589a862c056d0245e/engine-3503-release-only-reconstruction-r1/restore.py) attempted both; its native stage demonstrably completed before the mixed archive tool-version mismatch.

## Measured results

- [Native physical reconstruction run 53188372091](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53188372091), job 164707773385, head `0f151cc33396acd134772be589a862c056d0245e`: all public contents verified, Native 3,072 target slots and 3,000 ordered response entries, six actual indexed archives, all 78 actual archive members verified. The subsequent mixed archive step failed because LLVM 18 lacks support for LLVM 24 bitcode attributes. [Evidence-only artifact 18421596097](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53188372091/artifacts/18421596097), 44,129 bytes SHA `9aacce47e945937cfbacfb91875eabd941f454d4a78ef43c9e34df288621e4b4`.
- [Pinned host package inspection detour 53188637930](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53188637930), job 164708608718: actual exact ZIP verified, but `bin/llvm-ar` is a symlink rather than an ELF file. The run stopped before Engine content retrieval. Actual independent archive inspection resolved the legitimate confined `bin/llvm` target.
- [Corrected mixed reconstruction run 53188924447](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53188924447), job 164709493314, head `da51905a9837c0b72ba19a12f563105dcad13dc2`: independently verified all 3,045 unique contents; physical mixed 3,072 slots including 2,960 native objects and 112 real LLVM IR objects, expanded target bytes 1,142,876,960. Six actual indexed archives / 78 members restored. Same original ordered filelist and same selected response list as Native; verified two supplemental native objects and one exact real 15-member SwiftCompatibility56 archive. [Evidence-only artifact 18421273274](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53188924447/artifacts/18421273274), 209,880 bytes SHA `7e43b8b20d69ccef3474a5b274a74452874ce515675731c8ca8b8685b17db268`. Receipt files include every selected mixed target SHA, all archive member SHA, actual archiver version and the public download manifest.

Original ordered response list: 3,005 entries, 204,192 bytes, SHA `533d1200421052b87c3064783850bb824a93e0c1c6b9d84018b3c69e983f7a83` (newline-separated, no final newline). Both selected ordered lists: 3,000 entries, 203,722 bytes, SHA `6866449a37a7b6152399165ea3123baeb009181752a32d5c5f7acf2d48645551`. Actual mixed `libskcms.a` 389,528 bytes SHA `b64f4aba9963d3fc62649a0b9d09977647f7d8214e574750ba0ba389ad1d0c19`, with its two exact LLVM 24 bitcode members, produced by the correct archiver.

Five original slots intentionally remain unrepresented in this historical selection: `TranslateViewController.o`, test-only `compute_shaders.o`, and the three compute-test reflection objects `compute_3d_test.comp.o`, `prefix_sum_test.comp.o`, `threadgroup_sizing_test.comp.o`. The corrected current AX selector object is retained as a separate alternate, not silently substituted for the historical selected observed-getter object.

The separately observed actual historic pure-Linux strict diagnostic [run 52980983662](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52980983662) failed in both native and mixed modes on one genuine unresolved `_OBJC_CLASS_$_FlutterTranslateViewController`. Reconstruction does not repeat or convert that diagnostic into success. No system-provider projection, SDK, stock Engine binary, Mac Translation object, executable link, signing, or physical device/GPU claim was introduced.
## Current 3.50.3 coherent PRODUCT pure-Linux Native: actual Release-only link and packaging reproduced

This new gate supersedes the earlier historical reconstruction-only scope for the current pure Native profile, without rewriting historical results. Published [minimal replay input stage](https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-pure-linux-product-native-replay-inputs-r1) on commit `4dfd5269d0e82129afe84e4fdf897cc820a633c2`: eight public assets independently anonymously downloaded/hash verified. 13 original strict Actions ZIPs total92,093,792 bytes; new archive2,494,642 bytes (34 exact missing members, 109 IO objects), SHA `b4b3b1dfa493cfb7b6eedcc81ede83e59bf4e203b307562b2621a56ecb6fc8b5`, 97.29% smaller. Existing public exact C ABI and historical JSON receipt member projections reused, no duplicate Mac Translation object or linked runtime imported as a candidate. Complete inventory and source/command evidence in [versioned release-only native replay](docs/engine-comparison/3.50.3/release-only-native-replay/README.md).

Actual [clean Linux release-only run53284319058](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53284319058), job165014035939 / commit `5db553abdabeceec67a09863e456dee7b84eb1a7`, all steps success. No Actions artifact download/cache or SDK, same exact LLVM24 and deterministic backend lowering only, all 3038 actual selected object records byte-exact historical selection. Actual fresh Mach-O17,586,744B **byte-for-byte identical**, SHA `ac1655f69c661e9b468ef26912249a548aebacaeb98b6dcd535d2739eb6f0fe9`, UUID4C4C44D7-5555-3144-A117-CBA8D10E189F, no section/debug differences, strict zero unresolved/duplicates, 174 exports/924 actual imports/all135 required official. Only linker command change `-map` output directory. Both ordinary and Translation App native AOT feature path proofs exact, JIT negatives retained. Both unsigned IPA packages byte-identical to published outputs (6,996,803 and7,093,846 bytes). Framework tar payload exact; compressed gzip SHA differs **only four mtime header bytes at offsets4–7**, independently verified by substituting actual replay mtime into published original and reproducing actual compressed SHA. No redundant binary published. [Actual proof artifact18460162817](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53284319058/artifacts/18460162817), ZIP264147B SHA `6a83e2fb7da211584aa7749a7392209c1012ac13cbd8ecc90ea9199f71cbd479` CRC verified; durable [facts summary](docs/engine-comparison/3.50.3/release-only-native-replay/actual-proof/actual-replay-summary.json). Still no actual iOS/Metal/Translation/device runtime claim.

