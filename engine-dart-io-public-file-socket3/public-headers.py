#!/usr/bin/env python3
"""Add only observed public XNU macro/typedef gaps from hash-verified sources.
No system implementations or proprietary SDK, no target flag changes."""
import pathlib,sys,re,difflib,json
sdk,evidence,out=map(pathlib.Path,sys.argv[1:4]); usr=sdk/"usr/include"
changes=[]
def source(path): return (evidence/path).read_text()
def macro(path,name):
    m=re.findall(r"(?m)^#define[ \t]+"+re.escape(name)+r"(?:\([^\n]*?\))?[ \t]+[^\n]*(?:\n[^\n]*)?",source(path))
    # Select complete declaration lines and continuations, not adjacent lines.
    lines=source(path).splitlines()
    matches=[i for i,l in enumerate(lines) if re.match(r"^#define[ \t]+"+re.escape(name)+r"(?=[( \t])",l)]
    assert len(matches)==1,(path,name,matches)
    i=matches[0];row=lines[i]
    while row.endswith("\\"):
        i+=1;row+="\n"+lines[i]
        if not lines[i].endswith("\\"):break
    return row
def append(path,text):
    p=usr/path
    if not p.exists():
        assert path=="limits.h",path
        # Clang already provides its resource limits.h; its hosted include-next
        # picks this supplemental public sysroot definition only for PIPE_BUF.
        old=""; prefix="#pragma once\n"
    else: old=p.read_text();prefix=""
    new=old+prefix+"\n/* Public declarations transcribed from XNU f6217f891ac0bb64f3d375211650a4c1ff8ca1ea, original licensed sources in evidence. */\n"+text+"\n"
    p.write_text(new)
    changes.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="a/"+path,tofile="b/"+path))
def macros(path, pairs):
    body=[]
    for original,name in pairs:
        row=macro(original,name)
        body.extend(["#ifndef "+name,row,"#endif"])
    append(path,"\n".join(body))
macros("limits.h",[("bsd/sys/syslimits.h","PIPE_BUF")])
macros("netinet/in.h",[("bsd/netinet6/in6.h","IPV6_MULTICAST_IF"),("bsd/netinet6/in6.h","IPV6_MULTICAST_LOOP")])
macros("sys/socket.h",[("bsd/sys/socket.h","SCM_RIGHTS")])
macros("sys/stat.h",[("bsd/sys/_types/_s_ifmt.h",n) for n in ("S_IFMT","S_IFCHR","S_IFIFO")]+[("bsd/sys/stat.h",n) for n in ("S_ISCHR","S_ISFIFO")])
# BSD typedef, exact public body guarded by same source guard.
u=source("bsd/sys/_types/_u_int.h");m=re.search(r"(?ms)^#ifndef _U_INT\n.*?^#endif /\* _U_INT \*/",u);assert m
append("sys/types.h",m.group(0))
# Exact public ioctl macro encoding, using source type declaration (repeated compatible typedef is permitted).
t=source("bsd/arm/_types.h");u32=re.findall(r"(?m)^typedef unsigned int[ \t]+__uint32_t;$",t);assert len(u32)==1
append("sys/ioctl.h",u32[0])
macros("sys/ioctl.h",[("bsd/sys/ioccom.h",n) for n in ("IOCPARM_MASK","IOC_OUT","_IOC","_IOR")]+[("bsd/sys/ttycom.h","TIOCGWINSZ")])
(out/"public-xnu-constant-profile.patch").write_text("".join(changes))
# Independent compile-time checks against public constants and LP64 XNU layout:
# sys/stat.h __DARWIN_STRUCT_STAT64 and sys/_types.h bsd/arm/_types.h actual typedefs;
# winsize exact four unsigned short fields + ioccom encoding.
proofs={
"eventhandler_macos":'#include <limits.h>\nstatic_assert(PIPE_BUF==512);\n',
"socket":'#include <netinet/in.h>\n#include <sys/socket.h>\nstatic_assert(IPV6_MULTICAST_IF==9 && SCM_RIGHTS==1);\n',
"socket_base_macos":'#include <sys/stat.h>\n#include <sys/types.h>\n#include <netinet/in.h>\n#include <stddef.h>\nstatic_assert(sizeof(u_int)==4 && sizeof(struct stat)==144 && offsetof(struct stat,st_mode)==4 && sizeof(((struct stat*)0)->st_mode)==2);\nstatic_assert(S_IFMT==0170000 && S_IFCHR==0020000 && S_IFIFO==0010000 && S_ISCHR(0020000) && S_ISFIFO(0010000) && !S_ISCHR(0010000) && IPV6_MULTICAST_LOOP==11);\n',
"stdio_macos":'#include <sys/ioctl.h>\n#include <termios.h>\n#include <stddef.h>\nstatic_assert(sizeof(struct winsize)==8 && offsetof(struct winsize,ws_row)==0 && offsetof(struct winsize,ws_col)==2 && offsetof(struct winsize,ws_xpixel)==4 && offsetof(struct winsize,ws_ypixel)==6);\nstatic_assert(TIOCGWINSZ==0x40087468u);\n'
}
proofdir=out/"public-abi-proofs";proofdir.mkdir()
for k,v in proofs.items(): (proofdir/(k+".cpp")).write_text(v)
