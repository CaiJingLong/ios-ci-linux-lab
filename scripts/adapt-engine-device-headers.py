#!/usr/bin/env python3
"""Narrow public declarations for actual iPhoneOS target; no implementations."""
import difflib,pathlib,sys
sdk,out=map(pathlib.Path,sys.argv[1:3])
usr=sdk/'usr/include'
changes=[]
def update(path,fn):
    p=usr/path
    old=p.read_text() if p.exists() else ''
    new=fn(old)
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(new)
    changes.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='a/'+path,tofile='b/'+path))
def add(path,decl):
    def transform(s):
        assert s.count('__END_DECLS')==1,path
        return s.replace('__END_DECLS',decl+'\n__END_DECLS',1)
    update(path,transform)
if not (usr/'sys/cdefs.h').exists():
    update('sys/cdefs.h',lambda s:'#include <_isim_cdefs.h>\n')
# Both existing definitions describe the same Darwin type. Use the existing
# canonical SDK header instead of separately creating another anonymous union.
old='typedef union { char __mbstate8[128]; long long _mbstateL; } __mbstate_t;\ntypedef __mbstate_t mbstate_t;'
def wchar(s):
    assert s.count(old)==1
    return s.replace(old,'#include <sys/_types/_mbstate_t.h>')
update('wchar.h',wchar)
update('stdio.h',lambda s:s.replace('#include <stdarg.h>','#include <stdarg.h>\n#include <sys/types.h>',1))
add('stdio.h','int fseeko(FILE *, off_t, int);\noff_t ftello(FILE *);\nint renameat(int, const char *, int, const char *);')
add('pthread.h','int pthread_getname_np(pthread_t, char *, size_t);')
add('objc/objc.h','OBJC_EXPORT SEL _Nonnull sel_getUid(const char * _Nonnull str);')
add('sys/stat.h','int mkdirat(int, const char *, mode_t);')
add('unistd.h','int faccessat(int, const char *, int, int);')
# The compatibility SDK already supplies Darwin's PATH_MAX in sys/param.h.
update('unistd.h',lambda s:s.replace('#include <sys/types.h>','#include <sys/types.h>\n#include <sys/param.h>',1))
out.write_text(''.join(changes))
