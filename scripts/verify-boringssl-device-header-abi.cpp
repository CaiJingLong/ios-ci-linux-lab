#include <pthread.h>
#include <stddef.h>
#if !defined(__APPLE__) || !defined(__aarch64__) || !defined(__LP64__) || defined(__arm64e__)
#error Expected physical iPhoneOS ARM64 public ABI
#endif
static_assert(sizeof(pthread_rwlock_t)==200);
static_assert(alignof(pthread_rwlock_t)==8);
static_assert(offsetof(pthread_rwlock_t,__opaque)==8);
static_assert(sizeof(pthread_rwlockattr_t)==24);
static_assert(alignof(pthread_rwlockattr_t)==8);
static_assert(offsetof(pthread_rwlockattr_t,__opaque)==8);
constexpr pthread_rwlock_t init = PTHREAD_RWLOCK_INITIALIZER;
static_assert(init.__sig==0x2DA8B3B4L && init.__opaque[0]==0);
extern "C" int real_rwlock_declarations_probe(pthread_rwlock_t *lock) {
  int result=pthread_rwlock_rdlock(lock);
  if(result) return result;
  return pthread_rwlock_unlock(lock);
}

extern "C" int real_atfork_declaration_probe(void (*prepare)(void), void (*parent)(void), void (*child)(void)) {
  return pthread_atfork(prepare, parent, child);
}
