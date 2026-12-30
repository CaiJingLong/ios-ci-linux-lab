"""Add only API declarations verified against Apple's public OSS distribution."""
import difflib, hashlib,json,pathlib,subprocess,sys
sdk,out=map(pathlib.Path,sys.argv[1:3])
refs=json.loads((pathlib.Path(__file__).parent/"public-source-provenance.json").read_text())
provenance=out/"public-source-provenance.json"
provenance.write_text(json.dumps(refs,indent=2)+"\n")
# Verify public source blobs directly; these are OSS repo revisions, NOT an SDK.
# Save provenance only, not the entire source or SDK.
for r in refs:
    url=f"https://raw.githubusercontent.com/{r['repo']}/{r['ref']}/{r['path']}"
    b=subprocess.check_output(["curl","-fLsS","--retry","2","--max-time","60",url])
    assert hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==r["sha"]
    if r["path"]=="include/_types.h":
        assert b"__uint32_t\t__darwin_wctype_t" in b
    if r["path"]=="bsd/arm/_types.h":
        assert b"__mbstate8[128]" in b and b"_mbstateL" in b
changes={
"wctype.h":r'''
/* Public Darwin wide-character ABI declarations, independently transcribed
 * from the Apple OSS public include/_types.h, _wctype.h and ___wctype.h.
 * No implementation; does not modify existing compatibility declarations. */
#include <stdint.h>
typedef uint32_t wctype_t; /* Darwin LP64 */
typedef int wctrans_t;
__BEGIN_DECLS
int iswblank(wint_t);
int iswctype(wint_t, wctype_t);
wctype_t wctype(const char *);
wctrans_t wctrans(const char *);
wint_t towctrans(wint_t, wctrans_t);
__END_DECLS
''',
"xlocale.h":r'''
/* Public Darwin xlocale wide API declarations only. */
#include <wchar.h>
#include <wctype.h>
__BEGIN_DECLS
int iswalnum_l(wint_t, locale_t);
int iswalpha_l(wint_t, locale_t);
int iswblank_l(wint_t, locale_t);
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
wint_t towupper_l(wint_t, locale_t);
wint_t towlower_l(wint_t, locale_t);
wctype_t wctype_l(const char *, locale_t);
wctrans_t wctrans_l(const char *, locale_t);
wint_t towctrans_l(wint_t, wctrans_t, locale_t);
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
size_t mbsrtowcs_l(wchar_t *, const char **, size_t, mbstate_t *, locale_t);
__END_DECLS
'''
}
diff=[]
for name,addition in changes.items():
    p=sdk/"usr/include"/name
    old=p.read_text()
    new=old+addition
    p.write_text(new)
    diff.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile=name+" (before)",tofile=name+" (after)"))
(out/"public-locale-declarations.patch").write_text("".join(diff))
print("PUBLIC_LOCALE_DECLARATIONS_ONLY",flush=True)
