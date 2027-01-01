#pragma once
// Narrow, independently implemented 3.47.9 Dart signpost ABI compatibility.
// Only declarations and the four required literal/typed front-end wrappers.
// The actual logging implementation is ALWAYS an undefined system import.
// Reference facts: tmc/apple v0.7.6 (x/signpost/signpost.go) and public
// WebKit EWS preprocessed static analysis output; no Apple SDK header used.
#include <stdint.h>
#include <os/log.h>

typedef uint64_t os_signpost_id_t;
typedef uint8_t os_signpost_type_t;
enum : uint8_t {
  OS_SIGNPOST_EVENT = 0,
  OS_SIGNPOST_INTERVAL_BEGIN = 1,
  OS_SIGNPOST_INTERVAL_END = 2
};
static constexpr os_signpost_id_t OS_SIGNPOST_ID_EXCLUSIVE =
    UINT64_C(0xEEEEB0B5B2B2EEEE);
extern "C" bool os_signpost_enabled(os_log_t);
extern "C" void _os_signpost_emit_with_name_impl(
    void*, os_log_t, os_signpost_type_t, os_signpost_id_t,
    const char*, const char*, uint8_t*, uint32_t);
extern "C" void* __dso_handle;

#if !__has_builtin(__builtin_os_log_format) || !__has_builtin(__builtin_os_log_format_buffer_size)
#error required typed Clang log ABI intrinsics are unavailable
#endif
// The compiler must see the actual literal format and types at each callsite.
// Snapshot log/id once; do not evaluate message arguments when disabled.
// C-string-literal section placement is essential to the loaded-image offset
// based decoder. The existing Dart static direct calls remain untouched.
#define LAB_DART_SP(K, LOGGER, ID, NAME, FORMAT, ...) do {                      \
  const os_log_t lab_log = (LOGGER);                                           \
  const os_signpost_id_t lab_id = (ID);                                        \
  if (lab_id != 0 && lab_id != UINT64_MAX && os_signpost_enabled(lab_log)) {     \
    static_assert(__builtin_constant_p(NAME) && __builtin_constant_p(FORMAT));  \
    static const char lab_name[]                                               \
      __attribute__((section("__TEXT,__oslogstring,cstring_literals"), used)) = NAME; \
    static const char lab_format[]                                             \
      __attribute__((section("__TEXT,__oslogstring,cstring_literals"), used)) = FORMAT; \
    alignas(16) uint8_t lab_buffer[__builtin_os_log_format_buffer_size(          \
      FORMAT __VA_OPT__(,) __VA_ARGS__)];                                       \
    (void)__builtin_os_log_format(lab_buffer, FORMAT __VA_OPT__(,) __VA_ARGS__);  \
    _os_signpost_emit_with_name_impl(&__dso_handle, lab_log, K, lab_id,           \
      lab_name, lab_format, lab_buffer, static_cast<uint32_t>(sizeof(lab_buffer))); \
  }                                                                             \
} while (false)

#define os_signpost_event_emit(LOGGER, ID, NAME, ...) \
  LAB_DART_SP(OS_SIGNPOST_EVENT, LOGGER, ID, NAME, "" __VA_ARGS__)
#define os_signpost_interval_begin(LOGGER, ID, NAME, ...) \
  LAB_DART_SP(OS_SIGNPOST_INTERVAL_BEGIN, LOGGER, ID, NAME, "" __VA_ARGS__)
#define os_signpost_interval_end(LOGGER, ID, NAME, ...) \
  LAB_DART_SP(OS_SIGNPOST_INTERVAL_END, LOGGER, ID, NAME, "" __VA_ARGS__)
