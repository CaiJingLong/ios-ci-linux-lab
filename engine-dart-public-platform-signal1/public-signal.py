#!/usr/bin/env python3
"""Public XNU exact signal names for the single original Dart platform TU."""
import pathlib,sys,re,difflib
sdk,evidence,out=map(pathlib.Path,sys.argv[1:])
old=(evidence/"old-signal.h").read_text()
new=(evidence/"current-signal.h").read_text()
def exact(s,pattern):
    m=re.findall(pattern,s,re.M|re.S)
    assert len(m)==1,(pattern,len(m))
    return m[0]
names="ILL_ILLOPC ILL_ILLOPN ILL_ILLADR ILL_ILLTRP ILL_PRVOPC ILL_PRVREG ILL_COPROC ILL_BADSTK SEGV_MAPERR SEGV_ACCERR BUS_ADRALN BUS_ADRERR BUS_OBJERR TRAP_BRKPT TRAP_TRACE SA_SIGINFO SIG_BLOCK SIGPROF SIGTTOU SIGPIPE".split()
def macro(s,n):
    m=re.findall(r"^#define[ \t]+"+n+r"[ \t]+([^\n]+)",s,re.M)
    assert len(m)==1,(n,len(m))
    return m[0]
for pat in (r"typedef struct __siginfo \{.*?\} siginfo_t;",r"union __sigaction_u \{.*?^\};",r"struct  sigaction \{.*?^\};"):
    assert exact(old,pat)==exact(new,pat)
p=sdk/"usr/include/signal.h";a=p.read_text();b=a
for n in names:
    av,bv=macro(old,n),macro(new,n)
    assert av==bv,(n,av,bv)
    b+="\n#ifndef "+n+"\n#define "+n+" "+bv+"\n#endif\n"
p.write_text(b)
(out/"public-signal.patch").write_text("".join(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile="a/signal.h",tofile="b/signal.h")))
proof=out/"public-abi-proofs";proof.mkdir(exist_ok=True)
values="\n".join("static_assert("+n+" == "+macro(new,n).split()[0]+");" for n in names)
(proof/"platform_macos.cpp").write_text(r"""#include <signal.h>
#include <stddef.h>
#include <stdint.h>
// Layout derived from equal public XNU LP64 bodies in two pinned releases.
static_assert(sizeof(void*)==8 && sizeof(long)==8 && sizeof(pid_t)==4 && sizeof(uid_t)==4);
static_assert(sizeof(sigset_t)==4 && sizeof(siginfo_t)==104 && alignof(siginfo_t)==8);
static_assert(offsetof(siginfo_t,si_signo)==0 && offsetof(siginfo_t,si_errno)==4 && offsetof(siginfo_t,si_code)==8);
static_assert(offsetof(siginfo_t,si_pid)==12 && offsetof(siginfo_t,si_uid)==16 && offsetof(siginfo_t,si_status)==20);
static_assert(offsetof(siginfo_t,si_addr)==24 && offsetof(siginfo_t,si_value)==32 && offsetof(siginfo_t,si_band)==40);
static_assert(sizeof(struct sigaction)==16 && alignof(struct sigaction)==8);
static_assert(offsetof(struct sigaction,sa_mask)==8 && offsetof(struct sigaction,sa_flags)==12);
using action_fn = int (*)(int,const struct sigaction*,struct sigaction*);
static_assert(__is_same(decltype(&sigaction),action_fn));
"""+"\n"+values+"\n")
