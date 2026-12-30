#include <pthread.h>
#include <libgen.h>
#include <time.h>
#include <libkern/OSCacheControl.h>
#include <mach-o/loader.h>
#include <sys/ucontext.h>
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
