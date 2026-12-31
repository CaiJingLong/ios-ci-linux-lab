# Observed public Swift Accessibility getter ABI source-port evidence

**Result:** Linux-only compilation of the retained real Objective-C Accessibility source port to ARM64 Mach-O iPhoneOS 15 succeeded using exact public observed Swift getter ABI. This is a modified source-port candidate; canonical original-source credit is zero. No device execution, no full framework/link-success claim, no production change, no private SDK and no synthesized system provider.

## Source and provider chain

- Flutter Engine commit `95122026668d749d712dbdb069255e7385e5029f`; original `AccessibilityFeatures.swift` Git blob `de21e82711472d4a568c82cdbfef141b84786774`. Original has three iOS18 predicates (two settings, notification collection), two iOS18-available notification getters, and the true/false defaults only below iOS18.
- Previous real port: artifact `18323427609`, ZIP SHA256 `f9054d8ace523301c0dcdab95b3746e85fe968ddc53acb6ea1d9e7496a71cae6`, native SHA256 `0fcda5a8434f1ca93f215bd4416c4ae62ab1d24da91f9d7f6854ff18eb8365a4`. Previous source port remains retained.
- Actual official same-pin normal+extension-safe public release import evidence: artifact `18290682046`, ZIP SHA256 `eb84fb0878c4e34cdcae263d30619b37f1b5e0fa9a384a4bcc8af3078396ae21`. Exact three observed public Swift getter symbols, each ordinal20, weak in both nlist and chained fixups:
  - `_$sSo21AccessibilitySettingsV0A0E21animatedImagesEnabledSbvgZ`
  - `_$sSo21AccessibilitySettingsV0A0E40prefersNonBlinkingTextInsertionIndicatorSbvgZ`
  - `_$sSo21AccessibilitySettingsV0A0E42animatedImagesEnabledDidChangeNotificationSo18NSNotificationNameavgZ`.
- Metadata/disassembly excerpt readback: [run 52973907133](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52973907133), artifact `18334385136`, ZIP SHA256 `83f3e630c6200aca8024ba2302561281cfccb714ead8b1e23d4cf5327533fac6`. Official call sites `0x4718` and `0x480c`: no static metatype argument, Bool returned in w0 low bit. `0x435c` returns retained NSString in x0; observed caller bridges to Swift String and releases the original object at `0x4374` (same pattern at `0x4260`).
- Public docs [run 52974185679](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52974185679), artifact `18333686259`, ZIP SHA256 `c93e22949b976b0ca14bf93c6fde5a461faf02d0be85c8d860793e69525c66b4`: static getters all introduced iOS18, real `NSNotificationName` public ObjC typedef `NSString *`. DocC exact hashes and declarations are included in artifact and the native manifest.
- Direct fourth raw notification symbol `_AXPrefersNonBlinkingTextInsertionIndicatorDidChangeNotification` already observed in both official variants and unchanged.

## Actual build

[GREEN run 52975498580](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52975498580), branch commit `14f88997d3440f65e75f5daeef1ca594188e6466`. Artifact `18333632746`, ZIP SHA256 `25a38764362be94e635746eca6b09d9a5994bdeed7f10f749c915b770bf3b847`, native `FlutterAccessibilityFeatures.o` SHA256 `a869236833feffc6779efac04209687464dcdab015e4d6b8c7d43cf992a3e3a7`. Artifact includes the exact native Mach-O, textual `Accessibility.device.ll`, header/source diffs, nlist readback and compile gates. No separate raw LTO bitcode was generated; this was already a native-only supplementary source port.

Only the three unobserved raw C imports are replaced with the exact observed real weak Swift getter symbols. All other undefined names and reference strengths, and external defined symbol set, match the prior native port. No synthetic names/implementations, no guessed notification strings and no new fallback. `swiftcall` uses the actual Swift ABI, `ns_returns_retained` preserves observed object ownership. Exact previous source bodies are reconstructed by reversing only those three call replacements. The actual target iPhoneOS public-header-only compile rejects all three unguarded iOS15 uses and accepts guarded iOS18 uses. `BOOL` target ABI is the actual compiler's `_Bool`.

[Independent artifact-only ownership readback GREEN run 52975809912](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52975809912) verifies the exact emitted methods:
- Both Bool methods invoke `__isPlatformVersionAtLeast(2,18,0,0)` and `call swiftcc i1` on supported OS, with exact original pre18 defaults only.
- Notification method performs `%5 = call swiftcc ptr` to the observed system getter, then `%6 = tail call ptr @llvm.objc.autoreleaseReturnValue(ptr %5)` and returns pointer, with no retain: +1 Swift result consumed as +0 Objective-C method return.

The initial experimental run `52974864513` failed because the full public compatibility tar included simulator SDKSettings metadata, rejected by the compiler for the iPhoneOS device target. Artifact-only diagnostic `52975334241` proved this before retry. The successful run restores the exact previously verified public-header-only extraction; no warning suppression.

## Integration boundary

The linker may replace only the prior native Accessibility source-port object with this actual verified replacement and admit its three exact observed weak system interfaces. Do not add both objects simultaneously or count this as a new canonical original target. Device runtime verification remains separate. Existing v3 verifier and the read-only diagnostic plan are unchanged. This is not a production dynamic-lookup workaround; actual system imports are retained and visible to the strict linker.
