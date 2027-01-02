# Flutter 3.50.3 hybrid v3: differential audit r1

- [Pinned configuration](config.json), [input receipt](methods/inputs.json), [runtime exports](methods/exports.json), [dynamic imports](methods/dependencies.json), [Mach-O sections](methods/sections.json), [actual Objective-C metadata](methods/objc.json), [matching official dSYM internal symbols](methods/internal-symbols.json), [Metal metadata](methods/metal.json), [Framework resources](methods/framework-resources.json).
- [Component attribution](components/README.md).
- [First measured findings and producer history](history/2027-01-02-baseline.md), [local framing correction receipt](history/2027-01-02-metal-framing-local-correction.json), [independent Translation feature app proof](history/2027-01-02-translation-probe.json).

The lab hybrid contains a genuine Mac-compiled Translation TU and remaining Linux-generated objects. Strict link success does not imply the pure-current route is solved or that system Translation or physical GPU works.

**P0 static failure:** [actual engine machine-code feature string and App snapshot mode](methods/snapshot-mode.json) prove that the old candidate runtime uses release while the AOT snapshot requires product. Do not spend physical-device time on these historical baseline IPAs before corrected PRODUCT-mode candidates are available. This is a measured static mismatch, not an observed iPhone crash.
