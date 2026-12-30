#!/usr/bin/env python3
"""Measured Dart AOT-only public Darwin header gaps. No runtime implementations."""
import difflib
import pathlib
import sys

sdk, output = map(pathlib.Path, sys.argv[1:3])
usr = sdk / "usr/include"
diff = []

def change(path, fn):
    p = usr / path
    old = p.read_text() if p.exists() else ""
    new = fn(old)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(new)
    diff.extend(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                     fromfile="a/" + path, tofile="b/" + path))

def new_header(path, text):
    def missing(old):
        assert not old, path
        return text
    change(path, missing)

def add_decl(path, decl):
    def transform(text):
        assert text.count("__END_DECLS") == 1, path
        return text.replace("__END_DECLS", decl + "\n__END_DECLS")
    change(path, transform)

# Public declarations: apple-oss-distributions/libpthread
# 42d026df5b07825070f60134b980a1ec2552dfee: include/pthread/pthread.h.
add_decl("pthread.h", """int pthread_condattr_init(pthread_condattr_t *);
int pthread_condattr_destroy(pthread_condattr_t *);
int pthread_cond_timedwait_relative_np(pthread_cond_t *, pthread_mutex_t *, const struct timespec *);""")

# Public Libc 71bbe350ab79eef58113991d817ccc6165061a64:
# include/libgen.h Darwin UNIX03 branch, and include/_time.h.
new_header("libgen.h", """#pragma once
#include <sys/cdefs.h>
__BEGIN_DECLS
char *basename(char *);
char *dirname(char *);
__END_DECLS
""")
change("time.h", lambda old: old + "\n#define CLOCK_THREAD_CPUTIME_ID _CLOCK_THREAD_CPUTIME_ID\n")

# Public libplatform 2512ffd8bb5c6caff3c8ea83331ab8a0adc820c3:
# include/libkern/OSCacheControl.h. Not called by precompiled runtime.
new_header("libkern/OSCacheControl.h", """#pragma once
#include <stddef.h>
#include <sys/cdefs.h>
__BEGIN_DECLS
void sys_icache_invalidate(void *, size_t);
__END_DECLS
""")

# Public XNU f6217f891ac0bb64f3d375211650a4c1ff8ca1ea:
# EXTERNAL_HEADERS/mach-o/loader.h. Only the missing public load-command ABI.
change("mach-o/loader.h", lambda old: old + """
#define MH_MAGIC 0xfeedface
#define LC_REQ_DYLD 0x80000000
#define LC_UUID 0x1b
struct uuid_command { uint32_t cmd, cmdsize; uint8_t uuid[16]; };
""")

# ARM64 (NOT arm64e) transparent Darwin UNIX03 register/context ABI, expressed
# using standard integer type names. Source: XNU f6217f891ac0bb64f3d375211650a4c1ff8ca1ea
# osfmk/mach/arm/_structs.h (exception64, transparent thread64, NEON64);
# bsd/arm/_mcontext.h (mcontext64); bsd/sys/_types/_ucontext.h (ucontext).
# Do not broaden the target or infer ABI for any other architecture. No calls
# or fake implementations. Device runtime and signal handling remain untested.
new_header("sys/ucontext.h", """#pragma once
#include <stdint.h>
#include <stddef.h>
#include <signal.h>
#if !defined(__arm64__) || defined(__arm64e__) || !defined(__APPLE__)
#error This public declaration subset is only for non-arm64e Darwin ARM64.
#endif
struct __darwin_arm_exception_state64 {
    uint64_t __far;
    uint32_t __esr, __exception;
};
struct __darwin_arm_thread_state64 {
    uint64_t __x[29], __fp, __lr, __sp, __pc;
    uint32_t __cpsr, __pad;
};
struct __darwin_arm_neon_state64 {
    unsigned __int128 __v[32];
    uint32_t __fpsr, __fpcr;
};
struct __darwin_mcontext64 {
    struct __darwin_arm_exception_state64 __es;
    struct __darwin_arm_thread_state64 __ss;
    struct __darwin_arm_neon_state64 __ns;
};
typedef struct __darwin_mcontext64 *mcontext_t;
typedef struct __darwin_ucontext {
    int uc_onstack;
    sigset_t uc_sigmask;
    stack_t uc_stack;
    struct __darwin_ucontext *uc_link;
    size_t uc_mcsize;
    mcontext_t uc_mcontext;
#ifdef _XOPEN_SOURCE
    struct __darwin_mcontext64 __mcontext_data;
#endif
} ucontext_t;
""")

# Additional interfaces exposed by the next actual Dart AOT compile.
# XNU f6217f891ac0bb64f3d375211650a4c1ff8ca1ea:
# mach/arm/thread_status.h, mach/thread_status.h, mach/thread_act.defs.
# Alias the exact already-declared ARM64 transparent context state instead of
# making a second layout. Kernel calls remain external; nothing is simulated.
new_header("mach/thread_status.h", """#pragma once
#include <mach/mach_types.h>
#include <sys/ucontext.h>
typedef natural_t *thread_state_t;
typedef int thread_state_flavor_t;
typedef struct __darwin_arm_thread_state64 arm_thread_state64_t;
#define ARM_THREAD_STATE64 6
#define ARM_THREAD_STATE64_COUNT ((mach_msg_type_number_t)(sizeof(arm_thread_state64_t)/sizeof(uint32_t)))
""")
change("mach/thread_act.h", lambda old: old.replace("#include <mach/thread_info.h>", "#include <mach/thread_info.h>\n#include <mach/thread_status.h>", 1))
add_decl("mach/thread_act.h", """kern_return_t thread_get_state(thread_read_t, thread_state_flavor_t, thread_state_t, mach_msg_type_number_t *);
kern_return_t thread_suspend(thread_read_t);
kern_return_t thread_resume(thread_read_t);""")

# The platform source also uses standard pthread scheduling constants/functions,
# whose declarations are absent from the compatibility SDK. The exact sched_param
# fields already match libpthread's public 8-byte definition on ARM64.
# libpthread 42d026df5b07825070f60134b980a1ec2552dfee:
# include/pthread/pthread.h, sched.h, pthread_impl.h.
change("pthread.h", lambda old: old.replace("#include <time.h>", "#include <time.h>\n#include <sched.h>", 1))
change("sched.h", lambda old: old + "\n#define SCHED_OTHER 1\n#define SCHED_FIFO 4\n#define SCHED_RR 2\n")
add_decl("pthread.h", """int pthread_getschedparam(pthread_t, int *, struct sched_param *);
int pthread_setschedparam(pthread_t, int, const struct sched_param *);""")

# Apple Libinfo 39b70c515baee5b609e7e91693edbd934b6845a1
# lookup.subproj/grp.h, and XNU bsd/sys/_types.h + _types/_useconds_t.h.
new_header("grp.h", """#pragma once
#include <sys/types.h>
#include <sys/cdefs.h>
struct group { char *gr_name, *gr_passwd; gid_t gr_gid; char **gr_mem; };
__BEGIN_DECLS
struct group *getgrnam(const char *);
__END_DECLS
""")
change("unistd.h", lambda old: old.replace("int usleep(unsigned int);", "typedef unsigned int useconds_t;\nint usleep(useconds_t);", 1))

# XNU public vm_map.defs, mach_types.h, vm_inherit.h, memory_object_types.h.
# This is only the declaration of the existing OS API used by unmodified
# upstream VirtualMemory. No mapping behavior or security policy is changed.
change("mach/vm_map.h", lambda old: old.replace("#include <mach/vm_prot.h>", "#include <mach/vm_prot.h>\n#include <mach/vm_inherit.h>", 1))
new_header("mach/vm_inherit.h", """#pragma once
typedef unsigned int vm_inherit_t;
#define VM_INHERIT_COPY ((vm_inherit_t)1)
#define VM_INHERIT_NONE ((vm_inherit_t)2)
#define VM_INHERIT_DEFAULT VM_INHERIT_COPY
""")
change("mach/mach_types.h", lambda old: old + """
typedef mach_port_t vm_task_entry_t, mem_entry_name_port_t, memory_object_t;
#define MEMORY_OBJECT_NULL ((memory_object_t)0)
""")
add_decl("mach/vm_map.h", """kern_return_t vm_map(vm_task_entry_t, vm_address_t *, vm_size_t, vm_address_t, int, mem_entry_name_port_t, vm_offset_t, boolean_t, vm_prot_t, vm_prot_t, vm_inherit_t);
kern_return_t vm_remap(vm_map_t, vm_address_t *, vm_size_t, vm_address_t, int, vm_map_t, vm_address_t, boolean_t, vm_prot_t *, vm_prot_t *, vm_inherit_t);""")

output.write_text("".join(diff))
