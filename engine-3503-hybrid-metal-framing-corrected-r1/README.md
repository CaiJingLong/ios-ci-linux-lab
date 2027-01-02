# Static shader framing correction, Flutter 3.50.3 hybrid v3

The baseline selected source-built Engine is not a production candidate;
Dart PRODUCT profile mismatch is independently demonstrated and is intentionally
not changed here. This lane isolates the observed Metal framing issue. Input
is the prior verified three source-generated shader objects from run
53089184288 and exact strict-link selection of run 53172012619, including the
previous Mac-only Translation TU. No new Mac compilation or SDK. The native
and mixed raw-IR replay each replace only the three shader data/length slots
with new native data-only assembler objects, retaining all other IR and
native objects. This explicitly differs from the previous shader slots'
mixed IR form. Every corrected MTLB byte except four-byte metadata length
words (now inclusive), redundant ENDT removal and absolute section offsets
is preserved. All AIR, function tags and metadata bodies are unchanged.
Verification is strict actual native/dynamic ABI and linked byte readback,
not a GPU or device claim. No Release publishing.
