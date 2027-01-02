# Flutter 3.50.3 — PRODUCT native pure Linux Translation differential

This is the **separate source-derived pure-Linux candidate**, not a stock Swift implementation or physical-runtime acceptance. Previous [baseline](../README.md) and [coherent PRODUCT hybrid evidence](../coherent-product-native-differential/README.md) remain immutable. Engine `95122026668d749d712dbdb069255e7385e5029f`, iPhoneOS ARM64 minimum iOS 15.0, Translation wrapper availability iOS 17.4.

## Actual three-image measurements

| Metric | Official release | Prior hybrid native | Pure Linux native |
|---|---:|---:|---:|
| Engine dylib bytes | 9,442,672 | 17,604,864 | 17,586,744 |
| Dynamic exports | 135 | 162 | 174 |
| Common exports with official | 135 | 135 | 135 |
| Chained imports | 1,017 | 967 | 924 |
| Common imports with official | 1,017 | 942 | 883 |
| Objective-C classes | 105 | 105 | 107 |
| Defined dSYM / native symbol names | 38,123 | 47,705 | 47,587 |
| Defined common with official dSYM | 38,123 | 33,704 | 33,534 |
| Text symbol names | 27,058 | 39,464 | 39,421 |
| Common text names with official dSYM | 27,058 | 26,569 | 26,495 |
| Official-only text names | — | 489 | 563 |
| Swift reflection strings (common with official) | 47 | 14 | 4 |
| Swift type reference names (common with official) | 75 | 17 | 6 |

Exact comparisons:
- [Official/native methods](methods/README.md) and [direct hybrid-to-pure delta](methods/hybrid-to-pure.json). All 135 official dynamic exports present with unchanged flags; 39 pure-only exports, including the 12 added wrapper/bridge exports over hybrid. No new Dart C exports. Direct hybrid/pure common imports 902, 65 removed, 22 new; all common import providers and weak flags unchanged. Official-to-pure common providers match; known two unfair-lock imports stronger in candidates vs official. Old hybrid-only SDK direct-probe blocker `_$s12CoreGraphics7CGFloatVMn` is absent in the pure table, but that fact is not itself a full pure SDK validation.
- All 489 earlier hybrid official-only code names remain absent by name, plus 74 new; defined count and names do not prove functionality. Same-UUID CU intersection and explicitly unattributed names are in [components](components/README.md).
- [Direct Objective-C inventory and layout comparison](methods/hybrid-to-pure-objc.json): all common classes' selectors and type encodings remain unchanged hybrid-to-pure. Only two new classes: `LabTranslationDismissalBox` and Swift `CallbackOwner` runtime class. Official/pure common classes by exact runtime name remain 101, common protocol names 48/50. Official selector-name string intersection remains 2757/2798 for pure.
- Three Metal groups (57/5/2, 64 total) are exactly byte-identical hybrid-to-pure. Official-vs-pure public/private metadata framing and body hashes match as before; AIR code hashes are not stock identical. No GPU execution is implied.

## Translation compatibility — actual code and limits

The exact original Mac-compiled Translation object SHA `99f3ecd5375de6f7b940f18592975793c56817e11f0838645fe55fa260c09229` is not selected. The replacement controller SHA `4454568fe0e3901b38236d14483815cd3d64d61930f6f3641d4f0b61230a466a` plus four Linux-owned support objects are all native iPhoneOS ARM64 files. The actual receipt reports zero Mac-selected object slots. Apple-local strict provider validation is **reference facts only**, not an Apple-sourced build input in the linked Engine.

The original Swift and actual pure `FlutterTranslateViewController` each expose precisely six instance methods with matching ObjC encodings: both term initializers (CGRect variant), `viewDidLoad`, `initWithCoder:`, `initWithNibName:bundle:`, and `.cxx_destruct`. The recorded static ivar metadata is different: original Swift class starts at 8, size 57; pure nonfragile ObjC starts at 0, size 41, with retained NSString at offset 0, CGRect at 8 and BOOL at 40. These are file metadata, not measured adjusted runtime object offsets. Source-derived wrapper uses NSString UTF16 conversion into genuine Swift String, weak dismissal box, false-binding dismissal on the main queue, hosting-controller containment, clear view color/four edge constraints, iOS 17.4 availability, and unavailable trapped coder/nib initialization. The flattened expression constructs once instead of repeating the original custom SwiftUI View body. It is not byte-identical, nor evidence that UIKit/SwiftUI behavior, dismissal/reopen, translation, iPad popovers, ARC lifetime or nonfragile runtime ivar adjustment have been validated.

Verified source at [wrapper producer commit](https://github.com/CaiJingLong/ios-ci-linux-lab/tree/9b0a728e9a28da4e95c0ae5436862911a6529ee7/engine-3503-translation-wrapper) and exact object/provider receipts [here](history/README.md).

## Producer and actual gates

Final [run 53265928285](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53265928285), job 164955260125, artifact [18452412813](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53265928285/artifacts/18452412813), ZIP 7,569,884 bytes, SHA-256 `30334f786adb6844c52fa5423c3bc291822f527749bc5f8dde8e8e5ebd320350`, native Engine SHA-256 `ac1655f69c661e9b468ef26912249a548aebacaeb98b6dcd535d2739eb6f0fe9`. Strict native link passed, zero undefined or duplicate symbols. Bounded actual ARM64 AOT default feature comparison passed (102 instructions, exact ten App tokens, original-image BSS zero reads, JIT negative control differs). This is not full runtime proof. No package/SDK/device acceptance is inferred; downstream jobs get separate evidence.

[Exact receipts and historical stops](history/README.md), [reproducible local commands](commands/README.md). Only measured metadata, name sets and receipts are committed; no official image, dSYM, SDK or candidate binary is included.

## Follow-up static acceptance and package evidence

[Acceptance record](history/acceptance/README.md): Apple-local Xcode 27.1 actual 924/924 provider **and** strength matches and 30/30 actual consumer imports/57 exports, plus both independently verified unsigned IPA packages/Framework. Neither signed device install nor physical Translation/GPU behavior is validated.
