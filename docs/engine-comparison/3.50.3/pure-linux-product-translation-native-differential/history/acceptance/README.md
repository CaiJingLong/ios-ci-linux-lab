# Downstream packaging and full Apple-local static acceptance

[Run 53266684230](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53266684230), commit `14cc118949c1c3ecdf43e86e3c84c7d0892ab869`, all three jobs passed. This entry appends new acceptance evidence to the preceding comparative profile; it is not a modification of the original link receipt.

## Actual Apple SDK provider gate — PASS

Xcode 27.1 Mac runner job164957647740, [artifact 18452078728](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53266684230/artifacts/18452078728), ZIP 27,662 bytes SHA `9d44c6f3beedda375694ad504a0d48fa3710838298072b1fe4b617f0a543099a`. Exact unchanged pure native candidate SHA `ac1655f69c661e9b468ef26912249a548aebacaeb98b6dcd535d2739eb6f0fe9`. Actual direct provider resolution **924/924**, actual strength match **924/924**, no unmatched imports. Genuine public consumer compilation/strict link passes, actual 30/30 consumer Flutter imports and 57 framework public exports. This was Apple-local verification only: no Mac Engine rebuild, no SDK files emitted, no physical device test. [SDK summary](current-product-native-official-sdk-summary.json), [consumer proof](actual-public-consumer-proof.json). The exact 924-row provider dataset is independently verified within the checked artifact (member SHA and bytes in [artifacts.json](artifacts.json)); it is not duplicated in repository docs.

## Actual unsigned packages

| Candidate | Bytes | SHA-256 |
|---|---:|---|
| `pure-linux-flutter-3.50.3-ios-arm64-product-native-diagnostic.tar.gz` | 5,991,161 | `2c56eeebd29ccdd3afe105d7bb867af0c2354b43404181f093a1201e93844875` |
| `PureLinuxFlutter-PRODUCT-native-unsigned.ipa` | 6,996,803 | `accc5d15eeee67b4d3293680905a44c7d1f52b48483d506877479d22d5a32ca6` |
| `PureLinuxTranslationProbe-PRODUCT-native-unsigned.ipa` | 7,093,846 | `be7f08566a3487eaf528c3b3f9c269a12f2db68d9581ad8eaf9e9cb9e748082c` |

Normal job164957647683 [artifact 18451719468](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53266684230/artifacts/18451719468) / [normal provenance](candidate-provenance.json). Translation job164957647404 [artifact 18452737497](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53266684230/artifacts/18452737497) / [Translation provenance](translation-candidate-provenance.json). All independently nested CRC, each IPA's 16 members byte SHA and mode, and Framework manifest28 byte hash/size/modes verified. The only IPA runtime member altered is Flutter.framework/Flutter, 15 other members and modes unchanged for each original control. The ordinary and Translation-specific Apps are different AOTs, each has independent actual 102-instruction default feature proof and JIT negative control (normal in prior link receipt; Translation [result](translation-aot-proof/result.json)).

Framework UUID is identical in both packages `4C4C44D7-5555-3144-A117-CBA8D10E189F`; Runner UUID `4C4C4430-5555-3144-A124-F15AD6F2ADC9`; normal App UUID `4E625F26-D364-571B-7FBF-2A7B99702B84`; Translation App UUID `A2734A8F-718A-3382-37E8-050C6DC21B02`. Translation bundle ID `com.example.ioscilinuxlab.translationprobe`; physical sheet opening, translation, iPad popover, signing and install remain unverified. Package provenance records SDK full gate was not yet claimed at package step; the independent later SDK result above establishes the static check only.

Release-preparation run53267213499 subsequently stopped fail-closed because regenerated PRODUCT notices ZIP timestamps changed the container digest. All 38 nested files verified byte-identical to the previously published stable notices archive. The proper retry is to use that exact stable archive, not bypass the digest. This is a packaging provenance issue, not native link or SDK failure. No release publication is claimed by this document.
