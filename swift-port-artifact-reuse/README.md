# Reusing three independent native Swift bridge prototypes

No source is compiled by this workflow. The exact six input ZIPs, from the
three already successful runs, are pinned by immutable artifact ID, producer
commit and ZIP SHA-256. The archived code members are production replacements
for three classes, plus the genuine upstream messenger Relay (umbrella import
adapted). The first two replacement headers are copied from their pinned
producer commits; the third also includes the original Swift-generated
Objective-C header from the compatibility simulator and the matching ABI probe.

The archive is a reusable **prototype input**, not a Flutter engine, framework,
SDK, signed product, or proof of iPhone device execution. The individual
objects were created using compatibility headers; no proprietary Apple SDK or
runtime is downloaded. The aggregate does not test combined Objective-C
runtime behavior and it does not claim Swift ABI compatibility. The original
Swift-generated header is evidence only and must not be co-imported with the
replacement header. ABI probe objects are evidence only and are excluded from
the archive. Strong duplicate definitions fail this stage; weak coalescible
definitions are disclosed. Remaining external symbols must be satisfied by
the actual target libraries; runtime selectors are not resolved by static
symbol inventory.

Artifacts expire at their indicated GitHub retention deadlines. The aggregate
includes original ZIPs for provenance and a SHA-256 inventory. Nothing here
modifies or builds main, links an executable, or changes the original CI.
