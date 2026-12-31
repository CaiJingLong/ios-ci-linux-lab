#!/usr/bin/env python3
"""Validate target ABI against precise Apple OSS public declarations. No system implementations."""
import difflib,hashlib,pathlib,re,subprocess,sys
sdk,clang,out=map(pathlib.Path,sys.argv[1:])
e=out/"public-darwin-evidence"
time=(e/"_time.h").read_text()
pth=(e/"pthread.h").read_text()
types=(e/"_pthread_types.h").read_text()
assert re.search(r"struct tm\s*\{\s*int\s+tm_sec;",time)
fields=re.search(r"struct tm\s*\{(.*?)\};",time,re.S).group(1)
assert all(re.search(r"\bint\s+"+n+r"\s*;",fields) for n in ("tm_sec","tm_min","tm_hour","tm_mday","tm_mon","tm_year","tm_wday","tm_yday","tm_isdst"))
assert re.search(r"\blong\s+tm_gmtoff\s*;",fields)
assert re.search(r"\bchar\s+\*\s*_LIBC_CSTR\s+tm_zone\s*;",fields)
assert re.search(r"__PTHREAD_MUTEX_SIZE__\s+56\b",types)
assert re.search(r"__PTHREAD_COND_SIZE__\s+40\b",types)
for k in ("mutex","cond"):
    assert re.search(r"struct _opaque_pthread_"+k+r"_t\s*\{\s*long __sig;\s*char __opaque\[__PTHREAD_"+k.upper()+r"_SIZE__\];\s*\};",types)
decl=re.search(r"int pthread_cond_timedwait_relative_np\([^;]+;",pth).group(0)
assert re.fullmatch(r"int pthread_cond_timedwait_relative_np\(pthread_cond_t \*, pthread_mutex_t \*,\s*const struct timespec \* _Nullable\);",decl)
assert "__API_AVAILABLE(macos(10.4), ios(2.0))" in pth[pth.index(decl)-180:pth.index(decl)]
header=sdk/"usr/include/pthread.h"
before=header.read_text()
if not re.search(r"\bpthread_cond_timedwait_relative_np\s*\([^;]+\)\s*;",before):
    add="\n/* Declaration from public APSL libpthread-539 header, exact pin in evidence; no implementation. */\n#ifndef LAB_PUBLIC_PTHREAD_RELATIVE_WAIT\n#define LAB_PUBLIC_PTHREAD_RELATIVE_WAIT\n#ifdef __cplusplus\nextern \"C\" {\n#endif\n"+decl+"\n#ifdef __cplusplus\n}\n#endif\n#endif\n"
    after=before+add
    header.write_text(after)
else:after=before
(out/"darwin-relative-wait-header.patch").write_text("".join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),"a/pthread.h","b/pthread.h")))
(out/"darwin-relative-wait-header-sha.txt").write_text(hashlib.sha256(before.encode()).hexdigest()+" original\n"+hashlib.sha256(after.encode()).hexdigest()+" patched\n")
print("DARWIN_PUBLIC_RELATIVE_WAIT_DECLARATION", "existing" if before==after else "public declaration appended",flush=True)
checks={
"time":r'''#include <time.h>
_Static_assert(sizeof(time_t)==8, "Darwin arm64 time_t");
_Static_assert(__builtin_types_compatible_p(time_t,signed long), "Darwin LP64 time_t");
_Static_assert(sizeof(struct tm)==56, "Darwin struct tm");
_Static_assert(_Alignof(struct tm)==8, "Darwin struct tm alignment");
_Static_assert(__builtin_offsetof(struct tm,tm_sec)==0, "tm_sec");
_Static_assert(__builtin_offsetof(struct tm,tm_min)==4, "tm_min");
_Static_assert(__builtin_offsetof(struct tm,tm_hour)==8, "tm_hour");
_Static_assert(__builtin_offsetof(struct tm,tm_mday)==12, "tm_mday");
_Static_assert(__builtin_offsetof(struct tm,tm_mon)==16, "tm_mon");
_Static_assert(__builtin_offsetof(struct tm,tm_year)==20, "tm_year");
_Static_assert(__builtin_offsetof(struct tm,tm_wday)==24, "tm_wday");
_Static_assert(__builtin_offsetof(struct tm,tm_yday)==28, "tm_yday");
_Static_assert(__builtin_offsetof(struct tm,tm_isdst)==32, "tm_isdst");
_Static_assert(__builtin_offsetof(struct tm,tm_gmtoff)==40, "tm_gmtoff");
_Static_assert(__builtin_offsetof(struct tm,tm_zone)==48, "tm_zone");
_Static_assert(__builtin_types_compatible_p(__typeof__(((struct tm*)0)->tm_gmtoff),long), "tm_gmtoff type");
_Static_assert(sizeof(((struct tm*)0)->tm_zone)==8, "tm_zone pointer width");
static struct tm* (*const g)(const time_t*,struct tm*)=gmtime_r;
static struct tm* (*const l)(const time_t*,struct tm*)=localtime_r;
static time_t (*const m)(struct tm*)=mktime;
''',
"pthread":r'''#include <pthread.h>
#include <time.h>
_Static_assert(sizeof(long)==8, "Darwin LP64");
_Static_assert(sizeof(pthread_cond_t)==48, "Darwin cond long + char[40]");
_Static_assert(_Alignof(pthread_cond_t)==8, "Darwin cond alignment");
_Static_assert(sizeof(pthread_mutex_t)==64, "Darwin mutex long + char[56]");
_Static_assert(_Alignof(pthread_mutex_t)==8, "Darwin mutex alignment");
_Static_assert(sizeof(struct timespec)==16, "Darwin timespec");
_Static_assert(__builtin_offsetof(struct timespec,tv_nsec)==8, "Darwin timespec tv_nsec");
static int (*const r)(pthread_cond_t*,pthread_mutex_t*,const struct timespec*)=pthread_cond_timedwait_relative_np;
'''
}
assert re.search(r"__PTHREAD_ONCE_SIZE__\s+8\b",types)
assert re.search(r"typedef unsigned long __darwin_pthread_key_t;",types)
checks["thread"]=checks["pthread"]+r'''
_Static_assert(__builtin_types_compatible_p(pthread_key_t,unsigned long), "Darwin pthread key type");
_Static_assert(sizeof(pthread_once_t)==16, "Darwin once long + char[8]");
_Static_assert(_Alignof(pthread_once_t)==8, "Darwin once alignment");
_Static_assert(sizeof(pthread_t)==8, "Darwin pthread pointer width");
'''

# Prove pinned OSS scheduling parameter shape and declaration. Add only
# missing declaration and, if necessary, source-derived opaque padding.
source_sched=(e/"sched-oss.h").read_text()
source_impl=(e/"pthread_impl.h").read_text()
assert re.search(r"#define\s+__SCHED_PARAM_SIZE__\s+4\b",source_impl)
exact_struct=re.search(r"struct sched_param\s*\{\s*int sched_priority;\s*char __opaque\[__SCHED_PARAM_SIZE__\];\s*\};",source_sched).group(0)
scheddecl=re.search(r"int pthread_getschedparam\([^;]+;",pth).group(0)
assert re.fullmatch(r"int pthread_getschedparam\(pthread_t\s*, int \* _Nullable __restrict,\s*struct sched_param \* _Nullable __restrict\);",scheddecl)
assert "__API_AVAILABLE(macos(10.4), ios(2.0))" in pth[pth.index(scheddecl)-100:pth.index(scheddecl)]
assert pth.index("#include <pthread/sched.h>")<pth.index(scheddecl)
# Pinned public header includes the scheduling parameter type at file
# scope before declaring the function. Compatibility header omitted that
# include; make the same ordering explicit using the existing real header.
sched_include="pthread/sched.h" if (sdk/"usr/include/pthread/sched.h").is_file() else "sched.h"
assert (sdk/"usr/include"/sched_include).is_file()
(out/"public-sched-include-order.txt").write_text("public upstream pthread.h includes pthread/sched.h before pthread_getschedparam\ncompatibility alias="+sched_include+"\nsha256="+hashlib.sha256((sdk/"usr/include"/sched_include).read_bytes()).hexdigest()+"\n")

edits=[]
# Gate original struct layout separately. If compatibility implementation
# only declares 'int sched_priority', replace that exact body with OSS
# struct and verified numeric constant. Never modify any other layout.
layout=out/"sched-layout-preflight.c"
layout.write_text(r'''#include <pthread.h>
#include <sched.h>
_Static_assert(sizeof(struct sched_param)==8, "Apple public sched param size");
_Static_assert(_Alignof(struct sched_param)==4, "Apple public sched param alignment");
_Static_assert(__builtin_offsetof(struct sched_param,sched_priority)==0, "Apple sched priority");
''')
args=[str(clang),"-target","arm64-apple-ios15.0","-isysroot",str(sdk),"-isystem",str(sdk/"usr/include"),"-fsyntax-only",str(layout)]
orig=subprocess.run(args,text=True,capture_output=True,timeout=40)
(out/"sched-layout-original.log").write_text(orig.stdout+orig.stderr)
print("DARWIN_SCHED_ORIGINAL_LAYOUT_EXIT",orig.returncode,(orig.stdout+orig.stderr)[-1200:],flush=True)
if orig.returncode:
    roots=[sdk/"usr/include/sched.h",sdk/"usr/include/pthread.h",sdk/"usr/include/pthread/sched.h"]
    simple=re.compile(r"struct sched_param\s*\{\s*int\s+sched_priority\s*;\s*\}")
    candidates=[q for q in roots if q.is_file() and simple.search(q.read_text())]
    assert len(candidates)==1, "Unsupported existing sched_param layout; no fabricated correction"
    q=candidates[0];old=q.read_text()
    public=exact_struct.rstrip(";").replace("__SCHED_PARAM_SIZE__","4")
    new,n=simple.subn(public,old);assert n==1
    q.write_text(new)
    edits.append("".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),"a/"+str(q.relative_to(sdk)),"b/"+str(q.relative_to(sdk)))))
before=header.read_text()
if not re.search(r"\bpthread_getschedparam\s*\([^;]+\)\s*;",before):
    add="\n/* Public libpthread-539 declaration, no implementation. */\n#ifndef LAB_PUBLIC_PTHREAD_GETSCHEDPARAM\n#define LAB_PUBLIC_PTHREAD_GETSCHEDPARAM\n#include <"+sched_include+">\n#ifdef __cplusplus\nextern \"C\" {\n#endif\n"+scheddecl+"\n#ifdef __cplusplus\n}\n#endif\n#endif\n"
    after=before+add;header.write_text(after)
    edits.append("".join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),"a/pthread.h","b/pthread.h")))
(out/"public-sched-declaration-only.patch").write_text("".join(edits))
checks["mutex"]=checks["thread"]+r'''
/* pthread.h must now provide complete sched_param before its prototype. */
_Static_assert(sizeof(struct sched_param)==8, "Darwin sched param");
_Static_assert(_Alignof(struct sched_param)==4, "Darwin sched align");
_Static_assert(__builtin_offsetof(struct sched_param,sched_priority)==0, "Darwin sched priority");
int lab_public_schedparam(pthread_t thread, int *policy, struct sched_param *param) { return pthread_getschedparam(thread, policy, param); }
'''

for name,src in checks.items():
    p=out/("abi-"+name+".c");p.write_text(src)
    args=[str(clang),"-target","arm64-apple-ios15.0","-isysroot",str(sdk),"-isystem",str(sdk/"usr/include"),"-fsyntax-only","-Werror=incompatible-function-pointer-types",str(p)]
    result=subprocess.run(args,text=True,capture_output=True,timeout=40)
    (out/("abi-"+name+".exit")).write_text(str(result.returncode)+"\n")
    (out/("abi-"+name+".log")).write_text(result.stdout+result.stderr)
    print("DARWIN_PUBLIC_ABI_GATE",name,result.returncode,(result.stdout+result.stderr)[-2000:],flush=True)

    if name=="mutex" and result.returncode==0:
        # Inspect actual typed call lowering after exact source signature and
        # layout gates. No invented type conversion to attributed function.
        ir=out/"abi-mutex.ll"
        irargs=[str(clang),"-target","arm64-apple-ios15.0","-isysroot",str(sdk),"-isystem",str(sdk/"usr/include"),"-S","-emit-llvm","-Werror=incompatible-function-pointer-types",str(p),"-o",str(ir)]
        irresult=subprocess.run(irargs,text=True,capture_output=True,timeout=40)
        assert irresult.returncode==0,(irresult.stdout,irresult.stderr)
        irtxt=ir.read_text()
        assert 'target triple = "arm64-apple-ios15.0.0"' in irtxt or 'target triple = "arm64-apple-ios15.0"' in irtxt
        assert re.search(r"call(?:\s+\w+)*\s+i32\s+@pthread_getschedparam\(ptr\b[^,]*,\s*ptr\b[^,]*,\s*ptr\b[^)]*\)",irtxt), "direct call ABI lowering missing"
        assert re.search(r"declare\s+(?:\w+\s+)*i32\s+@pthread_getschedparam\(ptr\b[^,]*,\s*ptr\b[^,]*,\s*ptr\b[^)]*\)",irtxt)
        print("DARWIN_SCHED_DIRECT_TYPED_CALL_ABI external symbol pthread_getschedparam, i32 result, three ARM64 pointer parameters",flush=True)
