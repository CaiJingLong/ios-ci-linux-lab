#!/usr/bin/env python3
"""Exact public XNU Darwin device declaration-only profile and copyfile-166 header.
No ABI inventions, no system implementations. Native import proofs run separately."""
import pathlib,sys,re,difflib
sdk,modern,extra,out=map(pathlib.Path,sys.argv[1:5]);usr=sdk/"usr/include"
diff=[]
def read(root,path):return (root/path).read_text()
def change(path,fn):
    p=usr/path;old=p.read_text() if p.exists() else "";new=fn(old)
    assert new!=old,path
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(new)
    diff.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="a/"+path,tofile="b/"+path))
def append(path,text):change(path,lambda old:old+"\n/* Exact public Apple OSS source declarations, original license and hashes retained in evidence. */\n"+text+"\n")
def macro(text,name):
    lines=text.splitlines()
    hits=[i for i,l in enumerate(lines) if re.match(r"^#define[ \t]+"+re.escape(name)+r"(?=[( \t])",l)]
    assert len(hits)==1,(name,hits)
    i=hits[0];row=lines[i]
    while lines[i].endswith("\\"):
        i+=1;row+="\n"+lines[i]
    return row
def guarded_macros(text,names):
    return "\n".join("#ifndef "+n+"\n"+macro(text,n)+"\n#endif" for n in names)
def body(text,name):
    matches=re.findall(r"(?ms)^struct[ \t]+"+re.escape(name)+r"[ \t]*\{.*?^\};",text)
    assert len(matches)==1,(name,len(matches));return matches[0]
# Exact 2021 public release header with stable copyfile ABI, no pointer-check
# extension removed and no missing dependencies fabricated.
copy=read(extra,"copyfile-166.h")
assert "int copyfile(const char *from, const char *to, copyfile_state_t state, copyfile_flags_t flags);" in copy
def copy_missing(old):
    assert not old,"copyfile.h already exists"
    return copy
change("copyfile.h",copy_missing)
# Same public mode macros from XNU used by previous four source targets.
append("sys/stat.h",guarded_macros(read(modern,"bsd/sys/_types/_s_ifmt.h"),["S_IFLNK","S_IFSOCK","S_IFDIR","S_IFREG"])+ "\n"+guarded_macros(read(modern,"bsd/sys/stat.h"),["S_ISLNK","S_ISSOCK","S_ISDIR","S_ISREG"]))
# Resolve measured C linkage conflict: authoritative public ioctl declaration
# is in a C linkage guard. Preserve signature, do not provide an implementation.
ioctl=read(extra,"new/ioctl.h")
m=re.search(r"(?m)^__BEGIN_DECLS\nint[ \t]+ioctl\(int, unsigned long, \.\.\.\);\n__END_DECLS$",ioctl);assert m
srcdecl=m.group(0)
def ioctl_linkage(old):
    pattern=r"(?m)^int[ \t]+ioctl\(int, unsigned long, \.\.\.\);$"
    new,n=re.subn(pattern,"#include <sys/cdefs.h>\n"+srcdecl,old)
    assert n==1,n
    return new
# XNU's actual fcntl.h has no ioctl declaration. The compatibility copy
# incorrectly repeats one, with different linkage according to the compiler.
# Remove only that duplicate; real system declaration remains in sys/ioctl.h.
fcntl_public=read(extra,"new/fcntl.h")
assert not re.search(r"\bioctl\s*\(",fcntl_public)
def fcntl_port(old):
    new,n=re.subn(r"(?m)^int[ \t]+ioctl\(int, unsigned long, \.\.\.\);\n","/* Use the public sys/ioctl declaration before retained compatibility inline wrappers. */\n#include <sys/ioctl.h>\n",old)
    assert n==1,n
    return new
change("fcntl.h",fcntl_port)
change("sys/ioctl.h",ioctl_linkage)
# Preserve complete public 2022 BSD utime.h declaration and license.
# Compatibility sysroot has no internal Darwin typedef include; use public
# time.h for the exact existing time_t, independently prove LP64 below.
utime=read(extra,"utime-1507.h")
assert "<_types.h>" in utime and "<sys/_types/_time_t.h>" in utime
utime=utime.replace("#include <_types.h>\n#include <sys/_types/_time_t.h>","#include <time.h>")
def add_utime(old):
    assert not old
    return utime
change("utime.h",add_utime)
# Public read-only mmap flag: compare exact 2022/current public XNU macro
# bodies; leave Dart original source and runtime mapping semantics unchanged.
old_mman=read(extra,"old/mman.h");new_mman=read(extra,"new/mman.h")
assert macro(old_mman,"MAP_RESILIENT_CODESIGN")==macro(new_mman,"MAP_RESILIENT_CODESIGN")
append("sys/mman.h",guarded_macros(new_mman,["MAP_RESILIENT_CODESIGN"]))
filio=read(extra,"new/filio.h")
append("sys/ioctl.h","#ifdef FIONREAD\n#undef FIONREAD\n#endif\n"+macro(filio,"FIONREAD"))
# The older public XNU 8020 release has the same layouts without pointer
# annotation dependencies. Confirm current and older bodies differ only in
# the current pointer annotation; keep actual 2022 public body unmodified.
oldsocket=read(extra,"old/socket.h")
newsocket=read(modern,"bsd/sys/socket.h")
def clean(s):
    s=re.sub(r"/\*.*?\*/","",s,flags=re.S)
    s=re.sub(r"__sized_by\([^)]*\)","",s)
    return re.sub(r"\s+","",s)
assert clean(body(oldsocket,"msghdr"))==clean(body(newsocket,"msghdr"))
assert clean(body(oldsocket,"cmsghdr"))==clean(body(newsocket,"cmsghdr"))
for n in ("CMSG_DATA","CMSG_FIRSTHDR","CMSG_NXTHDR","CMSG_SPACE","CMSG_LEN"):
    assert clean(macro(oldsocket,n))==clean(macro(newsocket,n)),n
# Exact BSD iovec definition; reuse an already-present compatibility public
# definition if available rather than redeclaring. Only actual missing layout.
socketfile=usr/"sys/socket.h"
socktext=socketfile.read_text()
for name in ("msghdr","cmsghdr"):
    assert not re.search(r"\bstruct\s+"+name+r"\s*\{",socktext),name
iovec_source=read(extra,"old/iovec.h")
exact_iovec=body(iovec_source,"iovec")
has_iovec=bool(re.search(r"\bstruct\s+iovec\s*\{",socktext))
uio=usr/"sys/uio.h"
if has_iovec: pre=""
elif uio.is_file() and re.search(r"\bstruct\s+iovec\s*\{",uio.read_text()):
    pre="#include <sys/uio.h>\n"
else:
    pre="#include <stddef.h>\n#ifndef _STRUCT_IOVEC\n#define _STRUCT_IOVEC\n"+exact_iovec+"\n#endif\n"
# Ensure public LP64 scalar typedefs exact, as used by source alignment macros.
types=read(extra,"old/arm-types.h")
sz=re.findall(r"(?m)^typedef __SIZE_TYPE__[ \t]+__darwin_size_t;[^\n]*$",types);assert len(sz)==1
u32=re.findall(r"(?m)^typedef unsigned int[ \t]+__uint32_t;$",types);assert len(u32)==1
param=read(extra,"old/arm-param.h")
decls=pre+sz[0]+"\n"+u32[0]+"\n"+guarded_macros(param,["__DARWIN_ALIGNBYTES32","__DARWIN_ALIGN32"])+"\n"+body(oldsocket,"msghdr")+"\n"+body(oldsocket,"cmsghdr")+"\n"+guarded_macros(oldsocket,["CMSG_DATA","CMSG_FIRSTHDR","CMSG_NXTHDR","CMSG_SPACE","CMSG_LEN"])+"\n"
# On iPhoneOS public cdefs selects only UNIX conformance and default
# noncancelable=0; __DARWIN_ALIAS_C names the ordinary unsuffixed C symbols.
# Don't introduce a fabricated runtime: leave these declarations external.
cdefs=read(extra,"old/cdefs.h")
part=cdefs[cdefs.index("#ifdef PLATFORM_iPhoneOS"):cdefs.index("#endif /* PLATFORM_iPhoneOS */")]
assert re.search(r"__DARWIN_ONLY_UNIX_CONFORMANCE\s+1",part)
assert re.search(r'#\s*define __DARWIN_ALIAS_C\(sym\)\s+__asm\("_" __STRING\(sym\) __DARWIN_SUF_NON_CANCELABLE __DARWIN_SUF_UNIX03\)',cdefs)
assert re.search(r"(?m)^#\s*define __DARWIN_NON_CANCELABLE\s+0$",cdefs)
for n in ("recvmsg","sendmsg"):
    m=re.findall(r"(?m)^ssize_t "+n+r"\([^\n]*\) __DARWIN_ALIAS_C\("+n+r"\);$",oldsocket)
    assert len(m)==1
    # Existing compatibility declarations if any must remain unchanged;
    # actual imports and compiled caller ABI verified below.
    if not re.search(r"(?m)^\s*ssize_t\s+"+n+r"\(",socktext):
        decls+="#include <sys/cdefs.h>\n#if !defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__) || defined(__arm64e__) || (defined(__DARWIN_NON_CANCELABLE) && __DARWIN_NON_CANCELABLE)\n#error This exact normalized public declaration is for ordinary iPhoneOS ARM64 cancellation ABI only.\n#endif\n__BEGIN_DECLS\n"+m[0].replace(" __DARWIN_ALIAS_C("+n+")","")+"\n__END_DECLS\n"
# Repair the actual C++ ABI mismatch measured by the strict actual link.
oldfcntl=read(extra,"old/fcntl.h")
def public_c_decl(text,n):
    matches=re.findall(r"(?m)^int[ \t]+"+n+r"\([^\n]*\) __DARWIN_ALIAS_C\("+n+r"\);$",text)
    assert len(matches)==1,(n,matches)
    pos=text.index(matches[0]);assert text.rfind("__BEGIN_DECLS",0,pos)>text.rfind("__END_DECLS",0,pos)
    return matches[0]
def repair_open_fcntl(old):
    for n in ("open","fcntl"):
        before=public_c_decl(oldfcntl,n);after=public_c_decl(fcntl_public,n)
        assert before==after,(n,before,after)
        normalized=re.sub(r"^int[ \t]+","int ",after.replace(" __DARWIN_ALIAS_C("+n+")",""))
        assert old.count(normalized)==1,(n,normalized)
        old=old.replace(normalized,"#include <sys/cdefs.h>\n#if !defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__) || defined(__arm64e__) || (defined(__DARWIN_NON_CANCELABLE) && __DARWIN_NON_CANCELABLE)\n#error Exact ordinary iPhoneOS ARM64 cancellation ABI only.\n#endif\n__BEGIN_DECLS\n"+normalized+"\n__END_DECLS",1)
    return old
change("fcntl.h",repair_open_fcntl)
append("sys/socket.h",decls)
append("netinet/in.h",guarded_macros(read(modern,"bsd/netinet6/in6.h"),["IPV6_MULTICAST_HOPS","IPV6_MULTICAST_LOOP"]))
(out/"public-next-file-socket-profile.patch").write_text("".join(diff))
proofs={
"fdutils_macos":'#include <fcntl.h>\n#include <sys/ioctl.h>\n#include <termios.h>\nstatic_assert(FIONREAD==0x4004667fu);\nusing Ioctl=int(*)(int,unsigned long,...);\nstatic_assert(__is_same(decltype(&ioctl),Ioctl));\n',
"file_macos":'#include <copyfile.h>\n#include <sys/mman.h>\n#include <utime.h>\n#include <sys/stat.h>\n#include <stddef.h>\nstatic_assert(sizeof(copyfile_flags_t)==4 && COPYFILE_ALL==15 && sizeof(time_t)==8 && sizeof(struct utimbuf)==16 && MAP_RESILIENT_CODESIGN==0x2000 && PROT_READ==1);\nusing Copy=int(*)(const char*,const char*,copyfile_state_t,copyfile_flags_t);\nstatic_assert(__is_same(decltype(&copyfile),Copy));\nstatic_assert(sizeof(struct stat)==144 && offsetof(struct stat,st_mode)==4);\n',
"socket_base_posix":'#include <sys/socket.h>\n#include <netinet/in.h>\n#include <stddef.h>\nstatic_assert(sizeof(socklen_t)==4 && sizeof(struct iovec)==16 && offsetof(struct iovec,iov_len)==8);\nstatic_assert(sizeof(struct msghdr)==48 && offsetof(struct msghdr,msg_name)==0 && offsetof(struct msghdr,msg_namelen)==8 && offsetof(struct msghdr,msg_iov)==16 && offsetof(struct msghdr,msg_iovlen)==24 && offsetof(struct msghdr,msg_control)==32 && offsetof(struct msghdr,msg_controllen)==40 && offsetof(struct msghdr,msg_flags)==44);\nstatic_assert(sizeof(struct cmsghdr)==12 && offsetof(struct cmsghdr,cmsg_level)==4 && offsetof(struct cmsghdr,cmsg_type)==8 && CMSG_SPACE(1)==16 && CMSG_LEN(1)==13 && SCM_RIGHTS==1 && IPV6_MULTICAST_HOPS==10 && IPV6_MULTICAST_LOOP==11);\nusing Recv=ssize_t(*)(int,struct msghdr*,int);\nusing Send=ssize_t(*)(int,const struct msghdr*,int);\nstatic_assert(__is_same(decltype(&recvmsg),Recv) && __is_same(decltype(&sendmsg),Send));\n'
}
for k,v in proofs.items():(out/"public-abi-proofs"/(k+".cpp")).write_text(v)
