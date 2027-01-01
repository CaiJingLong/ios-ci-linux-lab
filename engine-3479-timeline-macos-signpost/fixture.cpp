#include <os/signpost.h>
static_assert(__builtin_os_log_format_buffer_size("")==2);
static_assert(__builtin_os_log_format_buffer_size("%s", (const char*)0)==12);
static_assert(__builtin_os_log_format_buffer_size("%s=%s", (const char*)0, (const char*)0)==22);
extern "C" void probe_event(os_log_t log,const char* value) {
  os_signpost_event_emit(log, OS_SIGNPOST_ID_EXCLUSIVE,"Event","%s",value);
}
extern "C" void probe_begin(os_log_t log, uint64_t id,const char* value) {
  os_signpost_interval_begin(log,id,"Event","%s",value);
}
extern "C" void probe_end(os_log_t log,uint64_t id) {
  os_signpost_interval_end(log,id,"Event");
}
extern "C" void probe_counter(os_log_t log,const char* a,const char* b) {
  os_signpost_event_emit(log,OS_SIGNPOST_ID_EXCLUSIVE,"Counter","%s=%s",a,b);
}
extern "C" void guard_null(os_log_t log,const char* v) {
  os_signpost_event_emit(log,0,"Event","%s",v);
}
extern "C" void guard_invalid(os_log_t log,const char* v) {
  os_signpost_event_emit(log,UINT64_MAX,"Event","%s",v);
}
