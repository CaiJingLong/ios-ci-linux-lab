#!/usr/bin/env python3
"""Measured target libc++ locale-header gaps for the real Dart consumer link."""
import difflib
import pathlib
import sys

sdk, output = map(pathlib.Path, sys.argv[1:3])
usr = sdk / "usr/include"
diff = []
def update(path, fn):
    p = usr / path
    old = p.read_text()
    new = fn(old)
    p.write_text(new)
    diff.extend(difflib.unified_diff(old.splitlines(True), new.splitlines(True), fromfile="a/"+path, tofile="b/"+path))
def add(path, text):
    def change(old):
        assert old.count("__END_DECLS") == 1, path
        return old.replace("__END_DECLS", text + "\n__END_DECLS")
    update(path, change)

# Apple open-source Libc 71bbe350ab79eef58113991d817ccc6165061a64:
# include/_types.h (LP64 __darwin_wctype_t == uint32_t, wctrans_t == int),
# include/___wctype.h, include/_wctype.h, include/xlocale/___wctype.h,
# include/xlocale/_wctype.h, include/xlocale/_wchar.h and _stdlib.h.
# Existing compatibility SDK wide-character and locale types are reused.
# Only declarations, no implementations or locale policy changes.
update("wctype.h", lambda old: old.replace("#include <_isim_cdefs.h>", "#include <_isim_cdefs.h>\n#include <stdint.h>", 1))
add("wctype.h", """#if !defined(__LP64__) || !defined(__arm64__)
#error this narrow Darwin wctype declaration is for actual ARM64 LP64
#endif
typedef uint32_t wctype_t;
typedef int wctrans_t;
int iswblank(wint_t);
int iswctype(wint_t, wctype_t);
wctype_t wctype(const char *);
wint_t towctrans(wint_t, wctrans_t);
wctrans_t wctrans(const char *);""")
update("xlocale.h", lambda old: old.replace("#include <locale.h>", "#include <locale.h>\n#include <wchar.h>\n#include <wctype.h>", 1))
add("xlocale.h", """int iswalnum_l(wint_t, locale_t);
int iswalpha_l(wint_t, locale_t);
int iswcntrl_l(wint_t, locale_t);
int iswctype_l(wint_t, wctype_t, locale_t);
int iswdigit_l(wint_t, locale_t);
int iswgraph_l(wint_t, locale_t);
int iswlower_l(wint_t, locale_t);
int iswprint_l(wint_t, locale_t);
int iswpunct_l(wint_t, locale_t);
int iswspace_l(wint_t, locale_t);
int iswupper_l(wint_t, locale_t);
int iswxdigit_l(wint_t, locale_t);
int iswblank_l(wint_t, locale_t);
wint_t towlower_l(wint_t, locale_t);
wint_t towupper_l(wint_t, locale_t);
wctype_t wctype_l(const char *, locale_t);
wint_t towctrans_l(wint_t, wctrans_t, locale_t);
wctrans_t wctrans_l(const char *, locale_t);
int wcscoll_l(const wchar_t *, const wchar_t *, locale_t);
size_t wcsxfrm_l(wchar_t *, const wchar_t *, size_t, locale_t);
wint_t btowc_l(int, locale_t);
int wctob_l(wint_t, locale_t);
size_t wcsnrtombs_l(char *, const wchar_t **, size_t, size_t, mbstate_t *, locale_t);
size_t wcrtomb_l(char *, wchar_t, mbstate_t *, locale_t);
size_t mbsnrtowcs_l(wchar_t *, const char **, size_t, size_t, mbstate_t *, locale_t);
size_t mbrtowc_l(wchar_t *, const char *, size_t, mbstate_t *, locale_t);
int mbtowc_l(wchar_t *, const char *, size_t, locale_t);
size_t mbrlen_l(const char *, size_t, mbstate_t *, locale_t);
size_t mbsrtowcs_l(wchar_t *, const char **, size_t, mbstate_t *, locale_t);""")
# Next real consumer build reached libc++ filesystem and required statvfs.
# Public Darwin declarations: Libc 71bbe350ab79eef58113991d817ccc6165061a64
# include/sys/statvfs.h, and XNU f6217f891ac0bb64f3d375211650a4c1ff8ca1ea
# bsd/sys/_types.h (both filesystem counters are unsigned int).
# This is a declaration of the public filesystem ABI, not a filesystem shim.
path = "sys/statvfs.h"
p = usr / path
assert not p.exists(), path
header = """#pragma once
#include <sys/types.h>
#include <sys/cdefs.h>
typedef unsigned int fsblkcnt_t;
typedef unsigned int fsfilcnt_t;
struct statvfs {
    unsigned long f_bsize, f_frsize;
    fsblkcnt_t f_blocks, f_bfree, f_bavail;
    fsfilcnt_t f_files, f_ffree, f_favail;
    unsigned long f_fsid, f_flag, f_namemax;
};
#define ST_RDONLY 0x00000001
#define ST_NOSUID 0x00000002
__BEGIN_DECLS
int fstatvfs(int, struct statvfs *);
int statvfs(const char *, struct statvfs *);
__END_DECLS
"""
p.write_text(header)
diff.extend(difflib.unified_diff([], header.splitlines(True), fromfile="a/"+path, tofile="b/"+path))

# Additional exact libc++ filesystem errors from run 52681621797.
# Apple open-source XNU f6217f891ac0bb64f3d375211650a4c1ff8ca1ea:
# bsd/sys/stat.h and bsd/sys/_types/_s_ifmt.h.
add("sys/stat.h", """int fchmod(int, mode_t);
int fchmodat(int, const char *, mode_t, int);
#ifndef S_IFBLK
#define S_IFBLK 0060000
#endif
#ifndef S_IFCHR
#define S_IFCHR 0020000
#endif
#ifndef S_IFIFO
#define S_IFIFO 0010000
#endif
#ifndef S_IFSOCK
#define S_IFSOCK 0140000
#endif
#ifndef S_ISBLK
#define S_ISBLK(m) (((m) & S_IFMT) == S_IFBLK)
#endif
#ifndef S_ISCHR
#define S_ISCHR(m) (((m) & S_IFMT) == S_IFCHR)
#endif
#ifndef S_ISFIFO
#define S_ISFIFO(m) (((m) & S_IFMT) == S_IFIFO)
#endif
#ifndef S_ISSOCK
#define S_ISSOCK(m) (((m) & S_IFMT) == S_IFSOCK)
#endif""")
# Apple open-source copyfile 9f91eb6ced021952278816cdc76ad68da8631ccb,
# copyfile.h. These are public types/functions, not a replacement copy routine.
path = "copyfile.h"
p = usr / path
assert not p.exists(), path
header = """#pragma once
#include <stdint.h>
#include <sys/cdefs.h>
typedef struct _copyfile_state *copyfile_state_t;
typedef uint32_t copyfile_flags_t;
#define COPYFILE_ACL (1<<0)
#define COPYFILE_STAT (1<<1)
#define COPYFILE_XATTR (1<<2)
#define COPYFILE_DATA (1<<3)
#define COPYFILE_METADATA (COPYFILE_SECURITY | COPYFILE_XATTR)
#define COPYFILE_SECURITY (COPYFILE_STAT | COPYFILE_ACL)
#define COPYFILE_ALL (COPYFILE_METADATA | COPYFILE_DATA)
#define COPYFILE_EXCL (1<<17)
#define COPYFILE_CLONE (1<<24)
#define COPYFILE_CLONE_FORCE (1<<25)
#define COPYFILE_STATE_COPIED 8
__BEGIN_DECLS
copyfile_state_t copyfile_state_alloc(void);
int copyfile_state_free(copyfile_state_t);
int copyfile(const char *, const char *, copyfile_state_t, copyfile_flags_t);
int fcopyfile(int, int, copyfile_state_t, copyfile_flags_t);
int copyfile_state_get(copyfile_state_t, uint32_t, void *);
int copyfile_state_set(copyfile_state_t, uint32_t, const void *);
__END_DECLS
"""
p.write_text(header)
diff.extend(difflib.unified_diff([], header.splitlines(True), fromfile="a/"+path, tofile="b/"+path))

output.write_text("".join(diff))
