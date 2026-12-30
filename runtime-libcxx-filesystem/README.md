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
