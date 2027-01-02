# Source and library boundaries

The 508 missing exact official `__TEXT,__text` names are mapped to actual official dSYM CU paths using DWARF address ranges in [source-map.json](official-only-code-source-map.json). This is a stronger source attribution than name heuristics; several symbols have multiple address/CU instances. Retain unclassified entries.

Independent CU classification: Swift 388, Skia 60, Flutter engine/embedder 22, third-party 21, Dart 6, Impeller 3, DisplayList 2, FML 1, unknown 7. Normalizing ONLY terminal numeric compiler clone suffixes creates 90 approximate additional matches, not identity. The residual 418 are Swift 386, Skia 15, Dart 4, DisplayList 2, Flutter 2, FML 1, third-party 1, unknown 7. All three exact Impeller-only code names had numeric-suffix counterparts. Source-port Swift internals account for the largest difference. Compare methods/runtime lookup and true behavior before claiming missing functionality.

Dart issue distinct from name statistics: official ClassTable uses CidIndexedTable<int,ClassPtr,unsigned int,UnboxedFieldBitmap> while candidate includes unsigned char and char const*; compare actual pinned GN command profile and PRODUCT config. Do not combine Dart layout correction with Metal framing fix when isolating cause.

## Per-component exact data

| Component | Distinct official-only code names | Data |
|---|---:|---|
| Dart VM | 6 | [JSON](dart-vm/official-only-code.json) |
| DisplayList | 2 | [JSON](displaylist/official-only-code.json) |
| FML | 1 | [JSON](fml/official-only-code.json) |
| Flutter engine/embedder | 22 | [JSON](flutter-engine-embedder/official-only-code.json) |
| Impeller | 3 | [JSON](impeller/official-only-code.json) |
| Skia | 60 | [JSON](skia/official-only-code.json) |
| Swift | 386 | [JSON](swift/official-only-code.json) |
| Third-party | 21 | [JSON](third-party/official-only-code.json) |
| unclassified/no arange | 7 | [JSON](unclassified-no-arange/official-only-code.json) |

[Machine-readable index](index.json). Re-generate with the common dwarf_source_map.py option --component-dir; a symbol may map to more than one category if multiple address records have distinct CU attribution. These are static linkage/name deltas, not feature failure counts.
