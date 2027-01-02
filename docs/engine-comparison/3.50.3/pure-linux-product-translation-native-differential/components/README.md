# Component attribution

Same pinned official dSYM UUID `4C4C443D-5555-3144-A18A-DD06AD36C783`; [actual earlier source map](../../components/official-only-code-source-map.json) blob `036169ceb3f148a7eb7f4c3898aba3f52e02dc3f` is matched by exact symbol name only. Of the 563 final official-only code names, 487 have rows in the original 492-name CU map (48 of those remain unclassified/no arange); 76 names have no prior exact mapping. All 489 previous coherent-hybrid official-only names remain in the pure set and 74 additional names appear. The five baseline names restored by the hybrid candidate remain common.

| Prior CU category (same name and same official UUID) | Count |
|---|---:|
| Swift | 321 |
| unclassified/no arange | 48 |
| no prior CU attribution | 76 |
| FML | 1 |
| Flutter engine/embedder | 21 |
| Impeller | 6 |
| Dart VM | 2 |
| Skia | 64 |
| Third-party | 21 |
| DisplayList | 3 |

Exact names and original CU attribution rows: [official-only-text-cu-intersection.json](official-only-text-cu-intersection.json). The 76 names lacking prior map rows are left unattributed, not assigned invented source paths. Name heuristics in [internal-symbols.json](../methods/internal-symbols.json) are separate from CU attribution.

The most relevant source delta is the five-object Translation replacement and [actual three-image Objective-C metadata inventories](../methods/hybrid-to-pure-objc.json). The original and pure method selectors/type encodings match; storage layout and runtime implementation are not identical. No behavior is inferred from missing names alone.
