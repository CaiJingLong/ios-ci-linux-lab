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
output.write_text("".join(diff))
