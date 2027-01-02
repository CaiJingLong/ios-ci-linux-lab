# Component attribution

Official dSYM UUID `4C4C443D-5555-3144-A18A-DD06AD36C783` and SHA-256 `30849bc29e9cf0ecf96d315b731f922b7470752b81c7da0cc51a21bad9cf05db` equal the immutable earlier baseline. Of the final 489 official-only text names, 487 are exact-name intersections with the earlier 492-name [actual CU source map](../../components/official-only-code-source-map.json) (same official image, same UUID). Two newly absent names have NO prior CU attribution: they are explicitly left unattributed. Five formerly official-only names are now common. Full exact lists and provenance are in [index.json](index.json). A code-symbol name's absence may reflect source port, compilation/inlining or stripping; it is not proof that the associated behavior is missing.

| Baseline CU category (matched exact name) | Final official-only names |
|---|---:|
| [Swift](swift.json) | 321 |
| [unclassified/no arange](unclassified-no-arange.json) | 48 |
| [FML](fml.json) | 1 |
| [Flutter engine/embedder](flutter-engine-embedder.json) | 21 |
| [Impeller](impeller.json) | 6 |
| [Dart VM](dart-vm.json) | 2 |
| [Skia](skia.json) | 64 |
| [Third-party](third-party.json) | 21 |
| [newly absent; no CU attribution](newly-absent-no-cu-attribution.json) | 2 |
| [DisplayList](displaylist.json) | 3 |

The categories in [internal-symbols.json](../methods/internal-symbols.json) use the reusable tool's *name heuristic*, not CU attribution; their counts differ by design. No new DWARF source mapping or runtime behavior is inferred from the two newly absent names.
