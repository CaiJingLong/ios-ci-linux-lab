# Comparison methods

- [Exact input receipt](inputs.json), [configuration](../config.json): actual official normal/extension release and matching UUID dSYM, compared to final native candidate.
- [Exports](exports.json) and [dependencies](dependencies.json): Mach-O export trie, chained imports, libraries, nlist; common actual provider names and weak flags are compared explicitly.
- [Sections](sections.json) and [Objective-C](objc.json): sizes, names, metadata, class/category/protocol methods and layouts; no source or runtime behavior is inferred from symbols alone.
- [Internal symbols](internal-symbols.json): exact official-only defined/text names, counts, sorted-list SHA-256 for common, lab-only, official-only; intentionally omits the two large lab-only arrays. Use `--full` in the reusable comparison script for all lists; names are sorted, newline-separated before hashing.
- [Metal](metal.json): actual embedded groups, per-function metadata framing/body hashes and AIR code hashes, separate from GPU runtime.
- [Framework resources](framework-resources.json): exact member sizes/hashes, matching prior resources only, not official resource redistribution.
