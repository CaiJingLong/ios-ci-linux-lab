# LLVM Level1 unwinder boundary

Flutter's DEPS pins its clang toolchain LLVM revision; its custom C++ GN
config links an explicit libunwind only on Linux. iPhoneOS is expected to
use the Darwin system unwinder. The real renderer normal consumer has eight
unresolved _Unwind_* names. Existing Dart/runtime artifacts are examined
without recompilation. Exact LLVM upstream Level1 C source is compiled
only for an object/symbol/ABI evidence check using public source headers.

The C unit's underlying cursor/register/step interfaces are not provided.
The upstream Apple implementation's AddressSpace depends on
_dyld_find_unwind_sections (declared in Apple's OSS dyld_priv.h). Public
source visibility is not permission/guarantee for using private OS interfaces.
No system unwinder, Mach loader, dyld, Apple SDK, private interface implementation
or artificial ABI is substituted. The strict isolated link is expected to
fail; its actual unresolved list is the useful boundary. No full runtime,
physical-device validation or Engine completion claim.
