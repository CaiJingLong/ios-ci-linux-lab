# Flutter 3.47.9 pure Linux: differential audit r1

- [Pinned configuration](config.json), [input receipt](methods/inputs.json), [runtime exports](methods/exports.json), [dynamic imports](methods/dependencies.json), [Mach-O sections](methods/sections.json), [actual Objective-C metadata](methods/objc.json), [matching official dSYM internal symbols](methods/internal-symbols.json), [Metal container metadata](methods/metal.json), [Framework resources](methods/framework-resources.json).
- [Component attribution](components/README.md), [source-mapped official-only code](components/official-only-code-source-map.json).
- [First measured findings and producer history](history/2027-01-02-baseline.md), [local framing correction receipt](history/2027-01-02-metal-framing-local-correction.json).

Candidate remains the original source-port profile, not upstream binary equivalence or physical validation.

**P0 static failure:** [actual engine machine-code feature string and App snapshot mode](methods/snapshot-mode.json) prove that the old candidate runtime uses release while the AOT snapshot requires product. Do not spend physical-device time on these historical baseline IPAs before corrected PRODUCT-mode candidates are available. This is a measured static mismatch, not an observed iPhone crash.

## Later profile: coherent PRODUCT

[Independent coherent PRODUCT differential](coherent-product-differential/README.md) compares the newly linked corrected PRODUCT candidate and source-generated Metal framing with the exact same official release/dSYM. The historical baseline above is retained as measured failure evidence. [Measured facts](coherent-product-differential/methods/facts.json), [reproducibility](coherent-product-differential/scripts/README.md).
