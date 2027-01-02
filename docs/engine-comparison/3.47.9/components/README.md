# Source and library boundaries

The 508 missing exact official `__TEXT,__text` names are mapped to actual official dSYM CU paths using DWARF address ranges in [source-map.json](official-only-code-source-map.json). This is a stronger source attribution than name heuristics; several symbols have multiple address/CU instances. Retain unclassified entries.

Independent CU classification: Swift 388, Skia 60, Flutter engine/embedder 22, third-party 21, Dart 6, Impeller 3, DisplayList 2, FML 1, unknown 7. Normalizing ONLY terminal numeric compiler clone suffixes creates 90 approximate additional matches, not identity. The residual 418 are Swift 386, Skia 15, Dart 4, DisplayList 2, Flutter 2, FML 1, third-party 1, unknown 7. All three exact Impeller-only code names had numeric-suffix counterparts. Source-port Swift internals account for the largest difference. Compare methods/runtime lookup and true behavior before claiming missing functionality.

Dart issue distinct from name statistics: official ClassTable uses CidIndexedTable<int,ClassPtr,unsigned int,UnboxedFieldBitmap> while candidate includes unsigned char and char const*; compare actual pinned GN command profile and PRODUCT config. Do not combine Dart layout correction with Metal framing fix when isolating cause.
