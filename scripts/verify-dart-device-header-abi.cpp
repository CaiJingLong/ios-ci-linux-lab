#include <pthread.h>
#include <libgen.h>
#include <time.h>
#include <libkern/OSCacheControl.h>
#include <mach-o/loader.h>
#include <sys/ucontext.h>
#include <mach/thread_act.h>
#include <mach/vm_map.h>
#include <grp.h>
#include <unistd.h>
static_assert(sizeof(__darwin_arm_exception_state64) == 16);
static_assert(sizeof(__darwin_arm_thread_state64) == 272);
static_assert(sizeof(__darwin_arm_neon_state64) == 528);
static_assert(alignof(__darwin_arm_neon_state64) == 16);
static_assert(sizeof(__darwin_mcontext64) == 816);
static_assert(offsetof(__darwin_mcontext64,__ss) == 16);
static_assert(offsetof(__darwin_arm_thread_state64, __pc) == 256);
static_assert(offsetof(__darwin_ucontext,uc_mcontext) == 48);
static_assert(sizeof(uuid_command) == 24);
static_assert(CLOCK_THREAD_CPUTIME_ID == 16);
uintptr_t read_context(ucontext_t* u) {
  return u->uc_mcontext->__ss.__pc + u->uc_mcontext->__ss.__fp + u->uc_mcontext->__ss.__x[15];
}
int check_api(pthread_cond_t* cond,pthread_mutex_t* mutex, char* path) {
  pthread_condattr_t a;
  struct timespec t = {};
  struct timespec now;
  (void)dirname(path);
  sys_icache_invalidate(path,0);
  return pthread_condattr_init(&a)+pthread_condattr_destroy(&a)+
         pthread_cond_timedwait_relative_np(cond,mutex,&t)+clock_gettime(CLOCK_THREAD_CPUTIME_ID,&now);
}

static_assert(ARM_THREAD_STATE64 == 6);
static_assert(ARM_THREAD_STATE64_COUNT == 68);
static_assert(sizeof(sched_param) == 8);
static_assert(SCHED_FIFO == 4);
static_assert(sizeof(useconds_t) == 4);
static_assert(offsetof(group, gr_gid) == 16);
static_assert(offsetof(group, gr_mem) == 24);
static_assert(VM_INHERIT_DEFAULT == 1);
static_assert(VM_INHERIT_NONE == 2);
// Compile/link symbol references only; the probe never executes these APIs.
[[maybe_unused]] auto* const public_thread_get_state = &thread_get_state;
[[maybe_unused]] auto* const public_thread_suspend = &thread_suspend;
[[maybe_unused]] auto* const public_thread_resume = &thread_resume;
[[maybe_unused]] auto* const public_sched_get = &pthread_getschedparam;
[[maybe_unused]] auto* const public_sched_set = &pthread_setschedparam;
[[maybe_unused]] auto* const public_group_lookup = &getgrnam;
[[maybe_unused]] auto* const public_vm_map = &vm_map;
[[maybe_unused]] auto* const public_vm_remap = &vm_remap;
