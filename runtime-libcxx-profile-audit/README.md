# Artifact profile coherence: preprocess-only audit

The 49+19+3 actual native and original bitcode artifacts are verified by
immutable producer ZIP and member digests. The exact GN compiler command and
source hash for each target are reproduced. The historical compatibility
patches are replayed in chronological order and matched byte-for-byte to
the producer patches. No object is rebuilt: the only compiler action is -E
(with system dependency output -MD); no machine-code, IR or native object
generation.

For every old target compare its original profile's flattened preprocessor
output (excluding line markers) and the final profile's output. File-level
contributions and source dependency changes identify real feature or
declaration differences. Identical output excludes header-preprocessing
impact under the reproduced compiler/flags; it does not establish a complete
production SDK, runtime semantics or full Engine coherence. A change outside
compatibility headers is a focused revalidation candidate. Header-only
declaration changes are still conservatively potential semantic changes and
require further focused analysis; mere text differences do not prove all
such files must rebuild. Final three were actually built with final profile.
