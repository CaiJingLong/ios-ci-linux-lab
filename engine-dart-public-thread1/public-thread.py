#!/usr/bin/env python3
"""Public source header closure for one untouched original Dart thread TU."""
import pathlib,sys,re,hashlib,json
sdk,evidence,out=map(pathlib.Path,sys.argv[1:])
usr=sdk/"usr/include"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
# Existing compatibility headers from same pinned historical profile must still exist.
for n in ("mach_host.h","mach_init.h","mach_port.h","task_info.h","thread_act.h","thread_info.h"):
    assert (usr/"mach"/n).is_file(),n
old=(evidence/"mach/mach_traps.h").read_text()
new=(evidence/"current-mach_traps.h").read_text()
for line in ("extern mach_port_name_t mach_reply_port(void);","extern mach_port_name_t thread_self_trap(void);"):
    assert line in old and line in new
pt=(evidence/"pthread-source.h").read_text()
types=(evidence/"pthread-types-source.h").read_text()
assert re.search(r"(?m)^#define __PTHREAD_ATTR_SIZE__\s+56$",types)
assert re.search(r"(?m)^#define PTHREAD_CREATE_DETACHED\s+2$",pt)
assert "int pthread_attr_setdetachstate(pthread_attr_t *, int);" in pt
assert "int pthread_attr_setstacksize(pthread_attr_t *, size_t);" in pt
assert "int pthread_attr_init(pthread_attr_t *);" in pt
assert "int pthread_attr_destroy(pthread_attr_t *);" in pt
assert re.search(r"(?m)^int\s+pthread_setname_np\(const char\*\);",pt)
names=("mach/mach_traps.h","mach/std_types.h","mach/clock_types.h","mach/time_value.h","machine/endian.h","sys/_endian.h","sys/_types/_uuid_t.h","sys/_types.h","machine/_types.h","sys/_pthread/_pthread_types.h")
installed=[]
for n in names:
    p=usr/n;raw=evidence/n
    if p.exists():
        installed.append({"header":n,"policy":"existing compatibility retained","actual_sha256":sha(p),"public_source_sha256":sha(raw)})
    else:
        p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw.read_bytes());assert sha(p)==sha(raw)
        installed.append({"header":n,"policy":"intact public XNU source","actual_sha256":sha(p),"public_source_sha256":sha(raw)})
(out/"thread-public-header-manifest.json").write_text(json.dumps(installed,indent=2)+"\n")
proof=out/"public-abi-proofs";proof.mkdir(exist_ok=True)
(proof/"thread_macos.cpp").write_text(r"""#include <pthread.h>
#include <mach/mach_host.h>
#include <mach/mach_init.h>
#include <mach/mach_port.h>
#include <mach/mach_traps.h>
#include <mach/task_info.h>
#include <mach/thread_act.h>
#include <mach/thread_info.h>
#include <stddef.h>
#include <sys/types.h>
static_assert(sizeof(uuid_t)==16 && sizeof(__darwin_uuid_t)==16);
static_assert(sizeof(__darwin_pthread_attr_t)==64 && alignof(__darwin_pthread_attr_t)==8);
static_assert(sizeof(__darwin_ino_t)==sizeof(ino_t) && sizeof(ino_t)==8);
static_assert(sizeof(void*)==8 && sizeof(long)==8 && sizeof(pthread_t)==8);
static_assert(sizeof(pthread_attr_t)==64 && alignof(pthread_attr_t)==8 && PTHREAD_CREATE_DETACHED==2);
static_assert(sizeof(mach_port_name_t)==4 && sizeof(kern_return_t)==4);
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
using MachTrap = mach_port_name_t (*)(void);
static_assert(__is_same(decltype(&mach_reply_port),MachTrap));
static_assert(__is_same(decltype(&thread_self_trap),MachTrap));
""")
