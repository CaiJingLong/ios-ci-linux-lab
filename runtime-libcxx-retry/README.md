# Retry the 22 originally blocked libc++ units

Both producer archives are exact-ID/SHA inputs. The 49 native objects and their
original GN outputs are hash-verified and never rebuilt. Only previously
blocked libc++ source_set units are attempted. The sole header adaptation is
declaration-only for wide-character locale functions with public API types,
verified against pinned Apple open-source Libc/XNU source blobs. No proprietary
SDK, no system function bodies, no host STL, no feature disabling, no relaxed
type-checking. Existing typedefs and macros are unchanged; static assertions
validate the sizes/types used by the new declarations. This is still a
compatibility-header profile, not a cohesive production SDK guarantee.

Native outputs and exact failures are packaged separately. The prior
Renderer+49 archive strict link result is re-established before adding new
objects. Full system runtime and physical device link remain unverified.
