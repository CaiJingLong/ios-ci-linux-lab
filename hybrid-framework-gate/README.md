# Diagnostic hybrid Flutter 3.50.3 framework and actual public-consumer link
This lane independently verifies the exact baseline Linux linked hybrid
candidates from run 53085166721 plus the source-only resource and public header
artifacts. It does not recompile the Engine or use an Apple SDK on Linux.
The upstream full Linux assembler is retained byte-for-byte and must refuse
the actual hybrid diagnostic receipt. This separate diagnostic gate checks
platform, minOS, install name, two-level provider mapping, weak Translation,
actual export trie, all 57 required public exports, 22 exact retained source
members, exact original target omissions and hybrid Mac object provenance.
Both actual baseline link candidates must match the static export/import
contracts. Choose actual mixed original IR LTO only if checks agree, matching
upstream -flto. A new independently compiled real Objective-C public API
consumer must link against that actual Flutter binary with strict undefined
policy and only narrow observed system import contracts; no stock engine
binary, runtime library, dynamic lookup or fake implementation.
The output tar, if produced, contains a diagnostic unsigned framework layout
with exact source resources and actual linked binary. It does not establish
full original GN coverage, production/runtime/device acceptance, Metal
execution, signing, an installable app or a pure-Linux engine. One real
Translation Swift TU was compiled on macOS; the aggregate omits four
test-related graph identities and retains genuine modified profiles.
A source-backed runtime SPI remains an explicit caveat. Do not confuse static
consumer linkage with actual public API execution.
