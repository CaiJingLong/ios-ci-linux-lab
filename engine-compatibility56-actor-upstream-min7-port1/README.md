# Genuine Compatibility56 Actor source-profile correction

**Result:** Linux compiled the real upstream Actor implementation at the original Swift toolchain's Compatibility56 iPhoneOS 7.0 minimum, with only two source-backed declaration availability annotations. Fourteen exact native members from the prior consumer iOS15 profile were reused. The aggregate candidate archive retains both real override hook sections and all 15 members. This is a modified source profile, not the stock Apple SDK/toolchain archive or canonical original credit. Flutter Engine deployment remains 15.0. No app-store suitability, device runtime, or full framework/link-success claim.

## Exact provider observations

[GREEN provider and source evidence run 52978940099](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52978940099), artifact `18335433419`, ZIP SHA256 `8473db17137e4404265e8434243feb2e77d7f100bdaf57822d7b418d157ff080`. Both exact same-pin official Flutter normal and extension-safe variants retain weak ordinal1 imports from `/usr/lib/libSystem.B.dylib` in nlist and chained fixups for all four names. Independent UTM Remote v5.0.9-2 official public open-source release IPA SHA256 `1b0911ebb7675312518c6e592a9d8d478688f893b5d500125ed2d5d434f69c0b`, actual iPhoneOS 15 ARM64 main executable SHA256 `36ff1a3a7f4fb6177d554a0bc705de8a6288d50d61882b5a44c71c552387ff63`, independently shows all four as ordinal42 libSystem.B in both nlist and chained fixups.

| raw symbol | exact official Flutter | independent UTM Remote | public source status |
|---|---|---|---|
| `_os_release` | weak ordinal1 | weak ordinal42 | public C API iOS8.0 |
| `_voucher_adopt` | weak ordinal1 | weak ordinal42 | upstream Swift runtime dependency; Apple **Voucher Transport SPI**, not app-public API |
| `_os_unfair_lock_lock` | weak ordinal1 | strong ordinal42 | public C API iOS10.0 |
| `_os_unfair_lock_unlock` | weak ordinal1 | strong ordinal42 | public C API iOS10.0 |

These are actual import/provider observations, not current system export tables or a claim that any direct application use of SPI is acceptable for App Store. The original Swift runtime implementation uses `voucher_adopt` to propagate/restore the current task's voucher. No fabricated symbols or runtime fallback were used.

## Exact upstream source and deployment

Swift 6.4.3 public source pin `51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2`:
- root CMakeLists.txt blob `c47789bc72ebd1d5b708a5d95d0a11bc0439d263` sets `COMPATIBILITY_MINIMUM_DEPLOYMENT_VERSION_IOS "7.0"`.
- Compatibility56 CMakeLists.txt blob `a1a55abd56c5da86940dd50956736a735aae6de7` uses that target minimum and includes Actor.cpp, MutexPThread.cpp and Overrides.cpp. Overrides.cpp blob `f30d16eadebe668499e2a6c4a3a4a59d84bce75f` emits real task creation/future wait/future wait throwing hooks and force-load symbol.
- RuntimeVersions.def blob `ee263b05e9ef73a4eb9515be3612d328e1e68987` maps Swift5.6 to iOS15.4. Actual earlier min15 consumer autolinks Compatibility56; no compatibility removal or deployment raise.
- Actor.cpp blob `459c118b92f8c3eec2e3d6551e01592c271a9f8e` source body unchanged; `vouchersAreDisabled` exact original iOS15.0–15.1 path preserved.
- VoucherShims.h blob `8aa6f0d8e9a08993105e26abcf1ed3c76774da2a` real upstream fallback when private header is absent declares the actual voucher call, which consumes an argument and returns retained value, and calls `os_release`. Only the iOS8 availability declarations were restored from matching published source; no private SDK or fabricated private header imported.
- VoucherSupport.h blob `1ffb2faed6f3615d038de19c9c54bb5c63e2d7ba` actual swap/restore logic unchanged.
- MutexPThread.cpp blob `18b2f25e1469bbd5d005ca6852f1a6aea74194f7` real lock/unlock calls remain unchanged.

Apple OSS libdispatch pin `2361ffb78a76f7ee488cd052eb0bc5c767118bf9`: actual `os/object.h` blob `0558895002b2efa4a5ba8c214fefc858c0ce74a7` public exported os_release iOS8; actual `src/object.m` blob `a23b4790a28216e083f69dc133c7293099b3a7e7` implementation. Actual public-released source `os/voucher_private.h` blob `3e0f5d3d606774773d97487f869e5fa45cdd0b3a` explicitly marks Voucher Transport SPI, `SPI_AVAILABLE(macos(10.10), ios(8.0))`, retained return/consumed argument, and `src/voucher.c` blob `51b0d5825494f0c9bfeab96cef29902ab37c4c18` real implementation. Apple OSS libplatform pin `2512ffd8bb5c6caff3c8ea83331ab8a0adc820c3`: `include/os/lock.h` blob `1a26a5f4d29486125d189aee71467c619819c019`, `src/os/lock.c` blob `e3ccced087a6aabd3eb9ed8c1552772a4a7a33fa`, exact public iOS10 lock/unlock.

No manual `weak_import` attribute force was added. The actual compiler's iOS7 deployment and genuine iOS8 annotations produce the observed weak reference semantics.

## Actual native archive

[GREEN run 52980048724](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52980048724) head `768d873d93a903e64639577bfeef9e5c5134d623`, artifact `18335589246`, ZIP SHA256 `c50e35b6fa3ac8ac4893db764361298dfde8b1a4db455a7fc4ba2417535910c0`.

- `libswiftCompatibility56-candidate.a`: SHA256 `6cf8f66ae2b611d5a08d4bfd5efdff7b2d30e505cdd0e2437dcd1e9956901b8e`.
- Previous actual archive artifact `18333492502`, ZIP SHA256 `7eece914665f8ce64e638417521f1c4a87d56005b14aa4c715308fbe2ec6935e`; SHA256 `e09d999a436d881cb45b75d65e87822bc28f3dcef20af91518a5e5c790b8a3bf`.
- New `native/stdlib_toolchain_Compatibility56_Concurrency_Actor.cpp.o` SHA256 `76d9afa76c8d8fe13916ea0f8cf4d49a16a75cb978f4b85fc9c7e94fd1342931`, MH_OBJECT ARM64 platform2 min7; prior Actor SHA256 `fdabcff0347a16b9d2496d6042c74b6ade80a98208fb67cfb730d1ba0bb88873`, min15.
- Actual nlist descriptors: `_os_release` 0→64, `_voucher_adopt` 0→64. Six other undefined names/reference strengths and all defined names exactly unchanged. Source header diff includes only two exact availability declarations. All 14 previous objects reused byte-for-byte; 15 archive members rehashed after `llvm-ar` readback; actual `__s_async_hook` and `__swift56_hooks` remain.
- Artifacts `Actor-native-reference-strength.json`, `Actor-public-availability-profile.json`, `VoucherShims-public-availability-only.diff`, and `summary.json` record exact evidence.

The linker may replace the earlier entire candidate archive with this variant after strict proof readback; do not include both. Only actual selected archive members expose real imports. No canonical count increase. Whether the overall strict link closes and actual device executes remains dependent on other unresolved work.
