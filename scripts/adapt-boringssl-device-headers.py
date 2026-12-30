#!/usr/bin/env python3
"""Provide the documented LP64 Darwin rwlock declarations ONLY for the device SDK."""
import difflib
import pathlib
import sys

sdk, report = map(pathlib.Path, sys.argv[1:])
p = sdk / "usr/include/pthread.h"
old = p.read_text()
assert old.count("__BEGIN_DECLS") == old.count("__END_DECLS") == 1
assert "pthread_rwlock_t" not in old
# Sources: Apple open-source libpthread, commit 42d026df5b07825070f60134b980a1ec2552dfee:
# include/sys/_pthread/_pthread_types.h (LP64 layout);
# include/pthread/pthread_impl.h (signature);
# include/pthread/pthread.h (initializer and public API declarations).
# No runtime implementation is supplied. These types are not used on Linux host.
block = """
#if defined(__APPLE__) && defined(__LP64__) && defined(__aarch64__) && !defined(__arm64e__)
typedef struct _opaque_pthread_rwlock_t {
    long __sig;
    char __opaque[192];
} pthread_rwlock_t;
typedef struct _opaque_pthread_rwlockattr_t {
    long __sig;
    char __opaque[16];
} pthread_rwlockattr_t;
#define PTHREAD_RWLOCK_INITIALIZER {0x2DA8B3B4, {0}}
int pthread_atfork(void (*)(void), void (*)(void), void (*)(void));
int pthread_rwlock_destroy(pthread_rwlock_t *);
int pthread_rwlock_init(pthread_rwlock_t *, const pthread_rwlockattr_t *);
int pthread_rwlock_rdlock(pthread_rwlock_t *);
int pthread_rwlock_wrlock(pthread_rwlock_t *);
int pthread_rwlock_tryrdlock(pthread_rwlock_t *);
int pthread_rwlock_trywrlock(pthread_rwlock_t *);
int pthread_rwlock_unlock(pthread_rwlock_t *);
int pthread_rwlockattr_init(pthread_rwlockattr_t *);
int pthread_rwlockattr_destroy(pthread_rwlockattr_t *);
int pthread_rwlockattr_getpshared(const pthread_rwlockattr_t *, int *);
int pthread_rwlockattr_setpshared(pthread_rwlockattr_t *, int);
#endif
"""
new = old.replace("__END_DECLS", block + "\n__END_DECLS", 1)
p.write_text(new)
report.write_text("".join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), fromfile="pthread.h", tofile="pthread.h")))
