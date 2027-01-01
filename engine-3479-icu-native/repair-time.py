#!/usr/bin/env python3
"""Correct only the measured public function C linkage. No system implementations."""
import pathlib,re,sys,difflib,subprocess
sdk,evidence,out=map(pathlib.Path,sys.argv[1:4])
p=sdk/"usr/include/sys/time.h";old=p.read_text()
assert subprocess.check_output(["git","hash-object",str(p)],text=True).strip()=="b32cf56b931921410b63d9f340625d5d58ad2386"
x=(evidence/"bsd/sys/time.h").read_text();c=(evidence/"bsd/sys/cdefs.h").read_text()
assert re.search(r'#define\s+__BEGIN_DECLS\s+extern "C" \{',c)
rows=[]
for name in ["gettimeofday","utimes"]:
 lines=re.findall(r"(?m)^int[ \t]+"+name+r"\([^\n]+\);$",x);assert len(lines)==1,lines
 row=lines[0];pos=x.index(row)
 assert x.rfind("__BEGIN_DECLS",0,pos)>x.rfind("__END_DECLS",0,pos)
 rows.append(re.sub(r"^int[ \t]+","int ",row))
fix="#include <sys/cdefs.h>\n__BEGIN_DECLS\n"+"\n".join(rows)+"\n__END_DECLS"
new,n=re.subn(r"(?m)^int gettimeofday\(struct timeval \*, void \*\);\nint utimes\(const char \*, const struct timeval \*\);$",lambda m:fix,old)
assert n==1
p.write_text(new)
(out/"time-c-linkage.patch").write_text("".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="a/sys/time.h",tofile="b/sys/time.h")))
(out/"time.before.h").write_text(old)
(out/"time.after.h").write_text(new)
print("PUBLIC_XNU_TIME_DECLARATIONS_C_LINKAGE",rows,flush=True)
