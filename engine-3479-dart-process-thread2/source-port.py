import pathlib,sys,re,hashlib,json,difflib
sdk,evidence,out=map(pathlib.Path,sys.argv[1:])
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
orig=(evidence/"process_macos.cc").read_text()
assert "Spawning new processes isn\'t supported on iOS." in orig
before="#include <signal.h>     // NOLINT"
after=before+"\n#include <sys/resource.h> // NOLINT"
assert orig.count(before)==1 and "#include <sys/resource.h>" not in orig
assert "#include <spawn.h>" not in orig
assert "getrusage(RUSAGE_SELF, &usage)" in orig
patched=orig.replace(before,after,1)
assert patched.replace(after,before,1)==orig
(out/"process_macos.modified.cc").write_text(patched)
(out/"process-ios-include-guard.patch").write_text("".join(difflib.unified_diff(orig.splitlines(True),patched.splitlines(True),fromfile="a/runtime/bin/process_macos.cc",tofile="b/runtime/bin/process_macos.cc")))
# Source-backed public Darwin ABI layouts. Check exact names/order/types
# against public XNU and pinned compatibility header; no implementation.
def body(s,name):
    return re.search(r"struct\s+"+name+r"\s*\{(.*?)\n\};",s,re.S).group(1)
def clean(s):
    return re.sub(r"\s+","",re.sub(r"/\*.*?\*/", "", s,flags=re.S))
pubmach=(evidence/"task_info.h").read_text()
shimmach=(sdk/"usr/include/mach/task_info.h").read_text()
assert "Apple Public Source License" in pubmach
assert clean(body(pubmach,"mach_task_basic_info"))==clean(body(shimmach,"mach_task_basic_info"))
assert re.search(r"#define MACH_TASK_BASIC_INFO\s+20\b",pubmach)
assert "#pragma pack(push, 4)" in pubmach and "#pragma pack(push, 4)" in shimmach
defs=(evidence/"task.defs").read_text()
assert re.search(r"routine task_info\(\s+target_task\s*:\s*task_name_t;\s+flavor\s*:\s*task_flavor_t;\s+out\s+task_info_out\s*:\s*task_info_t,\s*CountInOut\);",defs)
resource=(evidence/"resource.h").read_text()
shimmem=(sdk/"usr/include/sys/resource.h").read_text()
public_rusage=body(resource,"rusage")
active=public_rusage[:public_rusage.index("#if")]+public_rusage[public_rusage.index("#else")+5:public_rusage.index("#endif")]
active=re.sub(r"(?m)^#define[^\n]*","",active)
assert clean(active)==clean(body(shimmem,"rusage"))
assert re.search(r"int\s+getrusage\(int, struct rusage \*\);",resource)
assert re.search(r"#define RUSAGE_SELF\s+0\b",resource)
signal=(evidence/"signal.h").read_text()
shim_signal=(sdk/"usr/include/signal.h").read_text()
for name in set(re.findall(r"\bSIG[A-Z0-9]+\b",orig))-{"SIG_DFL","SIGPOLL"}:
    public=re.findall(r"(?m)^#define\s+"+name+r"\s+(\d+)\b",signal)
    compat=re.findall(r"(?m)^#define\s+"+name+r"\s+(\d+)\b",shim_signal)
    assert public==compat and len(public)==1,(name,public,compat)
proof=out/"public-abi-proofs";proof.mkdir(exist_ok=True)
(proof/"process_macos.cpp").write_text(r"""#include <TargetConditionals.h>
#include <mach/mach.h>
#include <sys/resource.h>
#include <signal.h>
#include <fcntl.h>
#include <poll.h>
#include <sys/event.h>
#include <unistd.h>
#include <stddef.h>
#if !TARGET_OS_IPHONE || TARGET_OS_OSX || TARGET_OS_SIMULATOR
#error wrong_device_identity
#endif
static_assert(sizeof(void*)==8 && MACH_TASK_BASIC_INFO==20);
static_assert(sizeof(mach_task_basic_info)==48 && alignof(mach_task_basic_info)==4);
static_assert(offsetof(mach_task_basic_info,resident_size)==8 && MACH_TASK_BASIC_INFO_COUNT==12);
static_assert(__is_same(decltype(mach_task_basic_info::resident_size),mach_vm_size_t));
using GetTaskInfo=kern_return_t(*)(task_name_t,task_flavor_t,task_info_t,mach_msg_type_number_t*);
static_assert(__is_same(decltype(&task_info),GetTaskInfo));
static_assert(sizeof(rusage)==144 && offsetof(rusage,ru_maxrss)==32 && sizeof(rusage::ru_maxrss)==8 && RUSAGE_SELF==0);
using GetUsage=int(*)(int,struct rusage*);
static_assert(__is_same(decltype(&getrusage),GetUsage));
using Exec=int(*)(const char*,char* const*);
static_assert(__is_same(decltype(&execvp),Exec));
using SigAction=int(*)(int,const struct sigaction*,struct sigaction*);
static_assert(__is_same(decltype(&sigaction),SigAction));
""")
(out/"process-source-port-manifest.json").write_text(json.dumps({"canonical_eligible":False,"source_modified":True,"source_delta":"Direct include the verified public sys/resource.h needed by older MaxRSS; all body bytes unchanged","original_sha256":digest(evidence/"process_macos.cc"),"modified_sha256":digest(out/"process_macos.modified.cc"),"public_XNU_pin":"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea","public_evidence":{p.name:digest(p) for p in evidence.iterdir()}},indent=2)+"\n")

# Older authentic thread_macos only uses POSIX pthread/snprintf; normalize its unused transitive Mach header dependencies to direct public headers.
thread=(evidence/"thread_macos.cc").read_text()
start=thread.index("#include <mach/mach_host.h>")
end=thread.index('#include "platform/assert.h"',start)
old=thread[start:end]
assert old.count("#include <mach/")==7 and "#include <sys/errno.h>" in old
new="#include <pthread.h>  // NOLINT\n#include <stdio.h>    // NOLINT\n#include <errno.h>    // NOLINT\n#include <sys/types.h> // NOLINT\n\n"
body=thread[end:]
assert not re.search(r"\b(?:mach_|sysctl|thread_self_trap|mach_reply_port)\w*\b",body)
for name in ("pthread_attr_init","pthread_attr_destroy","pthread_attr_setdetachstate","pthread_attr_setstacksize","pthread_create","pthread_setname_np","snprintf"):
 assert name+"(" in body,name
port=thread[:start]+new+thread[end:]
assert port.replace(new,old,1)==thread
(out/"thread_macos.modified.cc").write_text(port)
(out/"thread-public-include-port.patch").write_text("".join(difflib.unified_diff(thread.splitlines(True),port.splitlines(True),fromfile="a/runtime/bin/thread_macos.cc",tofile="b/runtime/bin/thread_macos.cc")))
pt=(evidence/"pthread-source.h").read_text();types=(evidence/"pthread-types-source.h").read_text()
assert re.search(r"(?m)^#define __PTHREAD_ATTR_SIZE__\s+56$",types)
assert re.search(r"(?m)^#define PTHREAD_CREATE_DETACHED\s+2$",pt)
for declaration in ("int pthread_attr_setdetachstate(pthread_attr_t *, int);","int pthread_attr_setstacksize(pthread_attr_t *, size_t);","int pthread_attr_init(pthread_attr_t *);","int pthread_attr_destroy(pthread_attr_t *);"):
 assert declaration in pt,declaration
assert re.search(r"(?m)^int\s+pthread_setname_np\(const char\*\);",pt)
(proof/"thread_macos.cpp").write_text(r"""#include <pthread.h>
#include <stddef.h>
#include <errno.h>
static_assert(sizeof(void*)==8 && sizeof(long)==8 && sizeof(pthread_t)==8);
static_assert(sizeof(pthread_attr_t)==64 && alignof(pthread_attr_t)==8 && PTHREAD_CREATE_DETACHED==2);
using Attr = int (*)(pthread_attr_t*);
using AttrDetach = int (*)(pthread_attr_t*,int);
using AttrStack = int (*)(pthread_attr_t*,size_t);
using Create = int (*)(pthread_t*,const pthread_attr_t*,void* (*)(void*),void*);
using SetName = int (*)(const char*);
static_assert(__is_same(decltype(&pthread_attr_init),Attr));
static_assert(__is_same(decltype(&pthread_attr_destroy),Attr));
static_assert(__is_same(decltype(&pthread_attr_setdetachstate),AttrDetach));
static_assert(__is_same(decltype(&pthread_attr_setstacksize),AttrStack));
static_assert(__is_same(decltype(&pthread_create),Create));
static_assert(__is_same(decltype(&pthread_setname_np),SetName));
""")
(out/"thread-source-port-manifest.json").write_text(json.dumps({"source_modified":True,"body_modified":False,"canonical_eligible":False,"original_sha256":digest(evidence/"thread_macos.cc"),"modified_sha256":digest(out/"thread_macos.modified.cc"),"public_pthread_source_sha256":digest(evidence/"pthread-source.h"),"public_pthread_types_sha256":digest(evidence/"pthread-types-source.h"),"source_delta":"Replace unused transitive Mach imports by direct public pthread, stdio, errno, and sys/types includes; no executable body changes"},indent=2)+"\n")
