// Native consumer compiles the C language operators, not substitute functions.
typedef unsigned __int128 U;
__attribute__((visibility("default"))) U divide128(U a,U b) { return a/b; }
__attribute__((visibility("default"))) U remainder128(U a,U b) { return a%b; }
