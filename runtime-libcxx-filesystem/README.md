# Retry last three libc++ filesystem source units

Exact prior 49 and 19 native/bitcode members are verified and never recompiled.
The only new compatibility declarations are public Darwin statvfs and copyfile
API declarations and public stat mode/time declarations from pinned open
source Libc/XNU/copyfile. They are not system implementations. The existing
stat and dirent field layout is statically checked; the new statvfs uses
Darwin's 32-bit count types. The real UTIME_OMIT macro enables the actual
upstream Darwin utimensat path, not a fallback. It is a profile addition,
so integration with earlier native objects remains diagnostic, not guaranteed
coherent. Source commands are the original GN commands. Strict full archive
link result is measured without pretending to provide system runtime.

The first native filesystem attempt revealed malformed C++ mangled imports
for POSIX open/openat because the compatibility fcntl.h lacked C linkage.
Only the affected three units are rebuilt with public XNU C linkage for
open/openat/fcntl; prior 68 imports are scanned to prove they are unaffected.
A C++ caller probe verifies actual unmangled symbols. No SDK implementation.
