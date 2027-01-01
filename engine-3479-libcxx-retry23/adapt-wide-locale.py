#!/usr/bin/env python3
"""Declare only public Darwin wide locale functions used in pinned libcxx; no implementations or SDK."""
import pathlib,sys,re,hashlib,difflib
sdk,out=map(pathlib.Path,sys.argv[1:3])
inc=sdk/"usr/include"
sources={n:(out/n).read_text() for n in ("libc-types.public.h","libc-wctype-type.public.h","libc-wctype-base.public.h","libc-wctype-extra.public.h","libc-xlocale-wctype.public.h","libc-xlocale-extra.public.h","libc-xlocale-wchar.public.h","libc-xlocale-stdlib.public.h")}
types=sources["libc-types.public.h"]
assert re.search(r"#ifdef __LP64__\s*typedef\s+__uint32_t\s+__darwin_wctype_t;",types)
assert "typedef __darwin_wctype_t wctype_t;" in sources["libc-wctype-type.public.h"]
assert re.search(r"typedef\s+int\s+__darwin_wctrans_t;",types)
# Exact publicly declared _l classification (non-inline branch).
def decls(names,source):
 result=[]
 for name in names:
  m=re.search(r"\b(?:int|wint_t|wctype_t|size_t)\s+"+name+r"\s*\([^;{}]*?\)\s*;",source,re.S)
  assert m,name
  raw=m.group()
  # Annotation-only source tokens do not change C ABI. Retain qualifiers.
  raw=re.sub(r"_LIBC_COUNT\([^)]*\)|_LIBC_UNSAFE_INDEXABLE|_LIBC_CSTR","",raw)
  raw=re.sub(r"/\*.*?\*/","",raw,flags=re.S)
  result.append(" ".join(raw.split()))
 return result
oldw=(inc/"wctype.h").read_text()
assert hashlib.sha256(oldw.encode()).hexdigest()=="7eedfe02286e428e99f30eed78c519c1f06a294900608920f13c5fc4fc63bcdb"
assert "wctype_t" not in oldw and oldw.count("__END_DECLS")==1
wb=decls(["iswctype","wctype"],sources["libc-wctype-base.public.h"])+decls(["iswblank","towctrans"],sources["libc-wctype-extra.public.h"])
# wctrans type is publicly defined but only towctrans requires it here.
neww=oldw.replace("#include <_isim_cdefs.h>","#include <_isim_cdefs.h>\n#include <stdint.h>",1).replace("__END_DECLS","typedef uint32_t wctype_t;\ntypedef int wctrans_t;\n"+"\n".join(wb)+"\n__END_DECLS")
(inc/"wctype.h").write_text(neww)
oldx=(inc/"xlocale.h").read_text()
assert hashlib.sha256(oldx.encode()).hexdigest()=="65435b09bf051c141f28e5e5f328512aaf722878413aaf94f54385ceb22aa6d8"
assert oldx.count("__END_DECLS")==1
xw=decls(["iswctype_l","iswalnum_l","iswalpha_l","iswcntrl_l","iswdigit_l","iswgraph_l","iswlower_l","iswprint_l","iswpunct_l","iswspace_l","iswupper_l","iswxdigit_l","towlower_l","towupper_l","wctype_l"],sources["libc-xlocale-wctype.public.h"])+decls(["iswblank_l"],sources["libc-xlocale-extra.public.h"])
xw+=decls(["wcscoll_l","wcsxfrm_l","btowc_l","wctob_l","wcsnrtombs_l","wcrtomb_l","mbsnrtowcs_l","mbrtowc_l","mbrlen_l","mbsrtowcs_l","mbsinit_l"],sources["libc-xlocale-wchar.public.h"])
xw+=decls(["mbtowc_l"],sources["libc-xlocale-stdlib.public.h"])
newx=oldx.replace("#include <locale.h>","#include <locale.h>\n#include <wchar.h>\n#include <wctype.h>",1).replace("__END_DECLS","\n".join(xw)+"\n__END_DECLS")
(inc/"xlocale.h").write_text(newx)
changes=[]
for name,old,new in [("wctype.h",oldw,neww),("xlocale.h",oldx,newx)]:
 changes.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile=name+".before",tofile=name+".after"))
(out/"wide-locale-public-header.patch").write_text("".join(changes))
(out/"wide-locale-public-declarations.txt").write_text("\n".join(wb+xw)+"\n")
