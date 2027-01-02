# Components and source attribution

The current exact dSYM symbol comparison finds 492 official-only text symbol names. The [actual DWARF source-map](official-only-code-source-map.json) attributes names using compilation-unit address ranges: Swift 321, Skia 65, unclassified/no arange 52, Flutter 21, third-party 21, Impeller 6, Dart 6, DisplayList 3, FML 1. One actual official-only initializer is threadgroup_sizing_test.comp.cc; this was treated as proof-only excluded in the lab, so this is a coverage distinction, not yet a proven runtime requirement. This is not a count of missing functional features; LLVM clone suffixes, inlining, private Swift source ports and build flags matter. See [internal-symbols.json](../methods/internal-symbols.json) for exact official-only names and conservative name-family counts. Reconstruct component boundaries from source/CU, GN target ownership and retained ordered link inputs, not the presence of dynamic libraries alone.

Actual CidIndexedTable four-column (official PRODUCT) vs six-column (lab non-PRODUCT) is a specific source-backed discrepancy; unlike a generic name count, it points directly to an invalidated build profile. Dart runtime mode and Dart static export policy must mirror upstream. Swift Objective-C source ports, Skia compiler-generated clones, FML, Impeller, DisplayList and third-party symbols are separate categories. Preserve unknowns.

## Per-component exact data

| Component | Distinct official-only code names | Data |
|---|---:|---|
| Dart VM | 6 | [JSON](dart-vm/official-only-code.json) |
| DisplayList | 3 | [JSON](displaylist/official-only-code.json) |
| FML | 1 | [JSON](fml/official-only-code.json) |
| Flutter engine/embedder | 21 | [JSON](flutter-engine-embedder/official-only-code.json) |
| Impeller | 6 | [JSON](impeller/official-only-code.json) |
| Skia | 65 | [JSON](skia/official-only-code.json) |
| Swift | 321 | [JSON](swift/official-only-code.json) |
| Third-party | 21 | [JSON](third-party/official-only-code.json) |
| unclassified/no arange | 48 | [JSON](unclassified-no-arange/official-only-code.json) |

[Machine-readable index](index.json). Re-generate with the common dwarf_source_map.py option --component-dir; a symbol may map to more than one category if multiple address records have distinct CU attribution. These are static linkage/name deltas, not feature failure counts.
