# Flutter runtime prebuild experiment: compiler-rt division subset

Flutter's pinned GN config uses ABI version 1 namespace `std::__fl`, not host
libc++ or libstdc++. Actual libcxx and libcxxabi source_set and config files are
retrieved from the exact Flutter revision; DEPS pins distinct llvm subproject
commits. The artifact inventory scans the existing exact Dart and FML objects
before attempting any new compilation. Wrapper templates are not evidence of
a complete libc++ library.

Only the needed, independent compiler-rt unsigned 128-bit division functions
from the exact Flutter clang revision are built. The freestanding Apple target
uses compiler-builtin headers (no host Linux or proprietary Apple SDK headers).
The native archive is not a complete runtime. Linux host regression tests
use independent Python big-integer expected results; native iPhoneOS objects
are not executed. The strict no-undefined link of an actual division consumer
tests this small closure only. If the linker cannot produce even this closure,
its real error remains in the artifact. No Flutter Engine link claimed.
