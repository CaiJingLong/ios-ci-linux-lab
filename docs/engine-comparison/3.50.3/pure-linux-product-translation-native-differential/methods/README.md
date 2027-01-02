# Comparison methods

- [inputs](inputs.json), [config](../config.json): checked official normal/extension and same-UUID dSYM, exact pure producer dylib, exact previously observed hybrid dylib; comparison-only tar combines prior framework resources and checked native dylib.
- [Exports](exports.json), [dependencies](dependencies.json): actual export trie, chained import provider/weak flags, nlist, dylib install names.
- [Sections](sections.json), [Objective-C metadata](objc.json): actual static metadata, selector/type strings, class/category/protocol inventories and differences.
- [Internal symbols](internal-symbols.json): exact official-only defined/text arrays, all counts and sorted-name SHA-256. Two large lab-only arrays omitted, reproducible with `--full`; no runtime interpretation.
- [Metal](metal.json) actual embedded function names/group metadata and code hashes; [framework resources](framework-resources.json) old verified resource package path and hashes, not a new package delivery.
- [Direct hybrid-to-pure](hybrid-to-pure.json): actual exact two-image export/import/defined/text name deltas and provider strengths, load/section/metadata differences, Metal SHA comparisons. [Direct Objective-C](hybrid-to-pure-objc.json) includes full actual three-image Translation class selector/type/ivar inventories; common-class method diff retains the shared parser labels with explicit first/second image legend.

All binary comparisons were independently measured with the repository's reusable parser. Source-derived ABI compatibility is not source identity or runtime validation.
