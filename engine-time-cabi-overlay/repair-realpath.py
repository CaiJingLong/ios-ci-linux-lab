#!/usr/bin/env python3
"""Select the actual default ordinary ARM64 iPhoneOS Darwin extension declaration."""
import pathlib,re,sys,difflib
sdk,evidence,out=map(pathlib.Path,sys.argv[1:4])
p=sdk/"usr/include/stdlib.h";old=p.read_text()
lib=(evidence/"include/_stdlib.h").read_text();c=(evidence/"bsd/sys/cdefs.h").read_text()
assert "#if (__DARWIN_UNIX03 && !defined(_POSIX_C_SOURCE)) || defined(_DARWIN_C_SOURCE) || defined(_DARWIN_BETTER_REALPATH)" in lib
assert len(re.findall(r"(?m)^char \*_LIBC_CSTR[ \t]+realpath\(const char \* __restrict, char \* __restrict _LIBC_COUNT__PATH_MAX\) __DARWIN_EXTSN\(realpath\);$",lib))==2
assert re.search(r'#define\s+__DARWIN_SUF_EXTSN\s+"\$DARWIN_EXTSN"',c)
assert re.search(r'#define\s+__DARWIN_EXTSN\(sym\)\s+__asm\("_" __STRING\(sym\) __DARWIN_SUF_EXTSN\)',c)
iphone=c[c.index("/* Platform: iPhoneOS */"):c.index("#endif /* XNU_PLATFORM_iPhoneOS */")]
assert re.search(r"__DARWIN_ONLY_UNIX_CONFORMANCE\s+1",iphone)
assert re.search(r"#\s*elif __DARWIN_ONLY_UNIX_CONFORMANCE[\s\S]*?#\s*define __DARWIN_UNIX03\s+1",c)
line="char *realpath(const char *, char *);";assert old.count(line)==1
pos=old.index(line);assert old.rfind("__BEGIN_DECLS",0,pos)>old.rfind("__END_DECLS",0,pos)
# The original declaration lives in C linkage in isim's stdlib.h; preserve it.
# No macro is used to mask an unsupported configuration; the exact selected
# source profile must satisfy Apple's public condition, or compilation fails.
fix="""#if !defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__) || !defined(__aarch64__) || !defined(__LP64__) || defined(__arm64e__) || defined(__LIBC__) || defined(_NONSTD_SOURCE)
#error Public realpath extension overlay is limited to ordinary ARM64 iPhoneOS client ABI
#endif
#if defined(_POSIX_C_SOURCE) && !defined(_DARWIN_C_SOURCE) && !defined(_DARWIN_BETTER_REALPATH)
#error Selected public realpath extension condition not met
#endif
char *realpath(const char * __restrict, char * __restrict) __asm("_realpath$DARWIN_EXTSN");"""
new=old.replace(line,fix,1);p.write_text(new)
(out/"realpath-c-abi.patch").write_text("".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="a/stdlib.h",tofile="b/stdlib.h")))
(out/"stdlib.before.h").write_text(old);(out/"stdlib.after.h").write_text(new)
print("PUBLIC_DARWIN_EXTENSION_REALPATH_DECLARATION",flush=True)
