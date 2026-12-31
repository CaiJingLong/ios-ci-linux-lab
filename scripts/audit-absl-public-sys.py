#!/usr/bin/env python3
"""Exact public XNU/sysctl and libpthread declarations, no implementation."""
import difflib,hashlib,json,pathlib,re,shutil,subprocess,sys
sdk,clang,out,ref=map(pathlib.Path,sys.argv[1:])
e=out/"public-sys-evidence"
old=(e/"sysctl-old.h").read_text();modern=(e/"sysctl-modern.h").read_text();caps=(e/"cpu_capabilities_public.h").read_text();pth=(e/"pthread.h").read_text();armtypes=(e/"arm-types.h").read_text()
assert re.search(r"#define\s+CTL_HW\s+6\b",old)
assert re.search(r"#define\s+HW_CPU_FREQ\s+15\b",old)
assert re.search(r"#define\s+CTL_HW\s+6\b",modern)
assert re.search(r"#define\s+HW_CPU_FREQ\s+15\b",modern)
decl1=re.search(r"(?m)^int\s+sysctl\(int \*, u_int, void \*, size_t \*, void \*, size_t\);",old).group()
decl2=re.search(r"(?m)^int\s+sysctlbyname\(const char \*, void \*, size_t \*, void \*, size_t\);",old).group()
assert re.search(r"(?m)^int\s+sysctl\(int \*, u_int, void .*size_t \*oldlenp,\s+void .*size_t newlen\);",modern)
assert re.search(r"(?m)^int\s+sysctlbyname\(const char \*, void .*size_t \*oldlenp,\s+void .*size_t newlen\);",modern)
assert re.search(r"#define\s+CAP_BIT_FEAT_PMULL\s+11\b",caps)
assert re.search(r"#define\s+CAP_BIT_FEAT_CRC32\s+51\b",caps)
assert re.search(r"#define\s+CAP_BIT_CRC32\s+CAP_BIT_FEAT_CRC32\b",caps)
assert re.search(r"__API_AVAILABLE\(macos\(10.6\), ios\(3.2\)\)\s+int pthread_threadid_np\(pthread_t _Nullable,__uint64_t\* _Nullable\);",pth)
threaddecl=re.search(r"int pthread_threadid_np\([^;]+;",pth).group()
uintdecl=re.search(r"typedef\s+unsigned long long\s+__uint64_t;",armtypes).group()
for r in ref.glob("public-import-contract.json"):
    v=json.loads(r.read_text())
    assert v["engine"]=="95122026668d749d712dbdb069255e7385e5029f"
    observations={}
    for variant,record in v["records"].items():
        x={}
        for name in ("_sysctl","_sysctlbyname","_pthread_threadid_np"):
            val=record["observed_imports"].get(name,[])
            if val:assert all(i["install_name"]=="/usr/lib/libSystem.B.dylib" and i["ordinal"]>0 and not i["weak_reference"] for i in val),(name,val)
            x[name]=val
        observations[variant]=x
    (out/"sys-reference-observations.json").write_text(json.dumps({"engine":v["engine"],"archive_sha256":v["archive_sha256"],"observations":observations,"public_API_evidence_independent":True},indent=2)+"\n")
# Exactly known public declarations and macros from old XNU userland section;
# the complete XNU sysctl header has unrelated kernel/private dependencies.
# Do not create implementations or pretend this is an SDK.

# Recover the genuine small BSD typedef header. Both public XNU revisions
# include this exact header from sys/types.h and have identical contents.
# Use the complete source header, not a guessed alias or a replacement for
# sys/types.h; only restore the required include at the sysctl boundary.
import urllib.request
pins=[
    ("19c3b8c28c31cb8130e034cfb5df6bf9ba342d90","bsd/sys/types.h","0286b171ef667a64125f041296be82df91e22931","sys-types-old.h"),
    ("f6217f891ac0bb64f3d375211650a4c1ff8ca1ea","bsd/sys/types.h","32e8af69a5d7ffcfa0103526067497a6c46e8e10","sys-types-modern.h"),
    ("19c3b8c28c31cb8130e034cfb5df6bf9ba342d90","bsd/sys/_types/_u_int.h","161b3baf14192e3b90c355409581d89dd83f1457","u_int-old.h"),
    ("f6217f891ac0bb64f3d375211650a4c1ff8ca1ea","bsd/sys/_types/_u_int.h","161b3baf14192e3b90c355409581d89dd83f1457","u_int-modern.h")
]
records=[]
for rev,path,blob,leaf in pins:
    url=f"https://raw.githubusercontent.com/apple-oss-distributions/xnu/{rev}/{path}"
    data=urllib.request.urlopen(url,timeout=30).read()
    assert hashlib.sha1(("blob "+str(len(data))+"\0").encode()+data).hexdigest()==blob,(path,blob)
    (e/leaf).write_bytes(data)
    records.append({"url":url,"blob":blob,"sha256":hashlib.sha256(data).hexdigest()})
assert all(b"#include <sys/_types/_u_int.h>" in (e/f).read_bytes() for f in ("sys-types-old.h","sys-types-modern.h"))
assert (e/"u_int-old.h").read_bytes()==(e/"u_int-modern.h").read_bytes()
assert re.search(r"typedef\s+unsigned int\s+u_int;",(e/"u_int-old.h").read_text())
typedefhdr=sdk/"usr/include/sys/_types/_u_int.h"
typedefhdr.parent.mkdir(parents=True,exist_ok=True)
existing_typedef=typedefhdr.is_file()
if not existing_typedef:shutil.copyfile(e/"u_int-old.h",typedefhdr)
else:assert re.search(r"typedef\s+unsigned int\s+u_int;",typedefhdr.read_text()),"Existing compatibility u_int header not source-equivalent"
(out/"public-u-int-provenance.json").write_text(json.dumps({"sources":records,"selected_path":str(typedefhdr),"selected_sha256":hashlib.sha256(typedefhdr.read_bytes()).hexdigest(),"selected_exact_public_header":not existing_typedef,"sys_types_not_replaced":True,"type":"unsigned int","implementation":False},indent=2)+"\n")
print("PUBLIC_U_INT_BSD_SOURCE_HEADER_VERIFIED",hashlib.sha256(typedefhdr.read_bytes()).hexdigest(),flush=True)
sysctl=sdk/"usr/include/sys/sysctl.h";sysctl.parent.mkdir(parents=True,exist_ok=True)
before=sysctl.read_text() if sysctl.is_file() else ""
block="\n/* Public declaration subset of pinned XNU userland sysctl.h; no implementation. */\n#ifndef LAB_PUBLIC_SYSCTL_DECLARATIONS\n#define LAB_PUBLIC_SYSCTL_DECLARATIONS\n#include <sys/types.h>\n#include <sys/_types/_u_int.h>\n#include <stddef.h>\n"
for name in ("CTL_HW","HW_CPU_FREQ"):
    line=re.search(r"(?m)^#define\s+"+name+r"\s+\d+.*$",old).group()
    block+="#ifndef "+name+"\n"+line+"\n#endif\n"
block+="#ifdef __cplusplus\nextern \"C\" {\n#endif\n"
if not re.search(r"\bint\s+sysctl\(",before):block+=decl1+"\n"
if not re.search(r"\bint\s+sysctlbyname\(",before):block+=decl2+"\n"
block+="#ifdef __cplusplus\n}\n#endif\n#endif\n"
sysctl.write_text(before+block)
(out/"public-sysctl-declarations.patch").write_text("".join(difflib.unified_diff(before.splitlines(True),(before+block).splitlines(True),"a/sys/sysctl.h","b/sys/sysctl.h")))
cap=sdk/"usr/include/arm/cpu_capabilities_public.h";cap.parent.mkdir(parents=True,exist_ok=True)
if not cap.is_file():shutil.copyfile(e/"cpu_capabilities_public.h",cap)
else:shutil.copyfile(cap,e/"existing-compatible-cpu-capabilities-public.h")
pthpath=sdk/"usr/include/pthread.h";assert pthpath.is_file()
beforepth=pthpath.read_text()
if not re.search(r"\bint\s+pthread_threadid_np\(",beforepth):
    add="\n/* Pinned public libpthread iOS3.2 declaration, no implementation. */\n#ifndef LAB_PUBLIC_PTHREAD_THREADID\n#define LAB_PUBLIC_PTHREAD_THREADID\n#include <stdint.h>\n"+uintdecl+"\n#ifdef __cplusplus\nextern \"C\" {\n#endif\n__attribute__((availability(ios,introduced=3.2)))\n"+threaddecl+"\n#ifdef __cplusplus\n}\n#endif\n#endif\n"
    pthpath.write_text(beforepth+add)
else:add=""
(out/"public-pthread-threadid.patch").write_text("".join(difflib.unified_diff(beforepth.splitlines(True),(beforepth+add).splitlines(True),"a/pthread.h","b/pthread.h")))

# Pure C avoids Clang's unrelated default C++ standard-library include
# resolution. The original GN C++ commands and include roots stay untouched.
fixtures={"sysctl":r'''#include <sys/types.h>
#include <sys/sysctl.h>
#include <stdint.h>
#include <arm/cpu_capabilities_public.h>
_Static_assert(sizeof(u_int)==4 && __builtin_types_compatible_p(u_int,unsigned int),"Darwin sysctl u_int");
_Static_assert(sizeof(size_t)==8,"Darwin LP64 size_t");
_Static_assert(CTL_HW==6 && HW_CPU_FREQ==15,"public XNU selector constants");
_Static_assert(CAP_BIT_CRC32==51 && CAP_BIT_FEAT_PMULL==11,"public ARM capabilities bit ABI");
int lab_public_sysctl(int *m,void *p,size_t *n) { return sysctl(m,2,p,n,(void*)0,0); }
int lab_public_sysctlbyname(const char *m,void *p,size_t *n) { return sysctlbyname(m,p,n,(void*)0,0); }
''',"pthread":r'''#include <stdint.h>
#include <pthread.h>
_Static_assert(sizeof(uint64_t)==8 && __builtin_types_compatible_p(uint64_t,unsigned long long),"Darwin uint64_t width and type");
int lab_public_pthread_threadid(uint64_t *p) { return pthread_threadid_np((pthread_t)0,p); }
'''}
patterns={"sysctl":[r"call(?:\s+\w+)*\s+i32\s+@sysctl\(ptr\b[^,]*,\s*i32\b[^,]*,\s*ptr\b[^,]*,\s*ptr\b[^,]*,\s*ptr\b[^,]*,\s*i64\b[^)]*\)",r"call(?:\s+\w+)*\s+i32\s+@sysctlbyname\(ptr\b[^,]*,\s*ptr\b[^,]*,\s*ptr\b[^,]*,\s*ptr\b[^,]*,\s*i64\b[^)]*\)"],"pthread":[r"call(?:\s+\w+)*\s+i32\s+@pthread_threadid_np\(ptr\b[^,]*,\s*ptr\b[^)]*\)"]}
base=[str(clang),"-target","arm64-apple-ios15.0","-isysroot",str(sdk),"-isystem",str(sdk/"usr/include"),"-x","c","-std=gnu11","-Werror=unguarded-availability","-Werror=return-type","-Werror=incompatible-pointer-types"]
for name,src in fixtures.items():
    p=out/("abi-"+name+".c");p.write_text(src)
    q=subprocess.run(base+["-fsyntax-only",str(p)],capture_output=True,text=True,timeout=40)
    rc=q.returncode;log=q.stdout+q.stderr
    if not rc:
        ir=out/("abi-"+name+".ll")
        q=subprocess.run(base+["-S","-emit-llvm",str(p),"-o",str(ir)],capture_output=True,text=True,timeout=40)
        rc=q.returncode;log+=q.stdout+q.stderr
        if not rc:
            txt=ir.read_text()
            if not ('target triple = "arm64-apple-ios15.0.0"' in txt and all(re.search(pattern,txt) for pattern in patterns[name])):
                rc=1;log+="\nExpected exact external direct-call target ABI absent\n"
    (out/("abi-"+name+".exit")).write_text(str(rc)+"\n");(out/("abi-"+name+".log")).write_text(log)
    print("PUBLIC_SYS_ABI_GATE",name,rc,log[-1000:],flush=True)
