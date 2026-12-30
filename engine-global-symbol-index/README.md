# Batch retained-object symbol provider index

This is a **one-runner, artifact-only diagnostic**. The input manifest fixes
exact authorized GitHub artifact IDs and ZIP SHA256. Native object symbol
tables are read directly; LLVM bitcode is parsed by the original pinned
LLVM (`clang -S -emit-llvm -Werror=override-module` for checked IR serialization and `llvm-nm` for symbols), and is **never code-generated or linked**. Every unique object byte
hash is indexed once, and every archive/file occurrence and target mapping
is retained separately.

```sh
python3 query-symbol-providers.py symbol-provider-index.sqlite missing-symbols.txt > providers.json
python3 query-symbol-providers.py symbol-provider-index.sqlite missing-symbols.txt --active-native-only
python3 query-symbol-providers.py symbol-provider-index.sqlite missing-symbols.txt --all-directions
```

Each input line is an exact raw linker symbol. The default returns all
historical/native/LTO/experimental **definitions** separately; `--all-directions`
also returns imports. `--active-native-only` excludes LTO, prototype-only,
historical/superseded, and unmapped candidates. Read profile and occurrence
evidence for every candidate. A native mixed-profile candidate is **not**
proof of coherent compiler flags, system ABI, symbol closure, or successful
iOS linking. No symbol is silently renamed, no missing implementation invented.

`summary.json` records actual object counts, unique symbols, unavailable
artifacts, partial scanner errors, baseline GN coverage and four authoritative
ABI corrected overlays. `baseline-missing-valid-payload.csv` explicitly lists
planned targets without retained verified native/LTO bytes. The database keeps
weak/strong/private-extern definitions and references, source/target mappings,
input IDs/checksums and actual producer run/head where available.

LLVM bitcode symbol weakness is recorded using observed LLVM nm flags;
undefined IR entries without exposed weakness are labeled
`llvm-nm-undefined-weakness-not-distinguished`, never asserted native-linkable.
The original canonical active 70 libc++ archive is preferred over obsolete
runtime variants. Unwind trials with private or unavailable Apple interfaces
are proof-only, never claimed as native system providers.
