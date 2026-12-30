# Required signed 128-bit division builtin

Compile only upstream LLVM divti3.c at the exact Flutter clang revision.
The implementation calls __udivmodti4; preserve the already verified
three unsigned native objects and archive by exact artifact/member SHA.
No SDK or host library is used in the target native build. A real signed
C operator caller is strictly linked to the four-builtin archive, without
undefined symbols. Host-only semantic test uses Python-oracle vectors and
ordinary host compiler runtime for the unsigned dependency; it is not an
iPhone execution test. This is a focused subset, not all compiler-rt.
