#include <unwind.h>
#include <libunwind.h>
_Static_assert(sizeof(uintptr_t)==8,"native arm64 word");
_Static_assert(sizeof(_Unwind_Exception)==32,"Itanium ABI record size");
_Static_assert(_Alignof(_Unwind_Exception)>=16,"Itanium ABI record minimum double-word alignment");
_Static_assert(sizeof(unw_context_t)==67*8,"pinned LLVM AArch64 context");
_Static_assert(sizeof(unw_cursor_t)==79*8,"pinned LLVM AArch64 cursor");
#define MATCH(fn,T) _Static_assert(__builtin_types_compatible_p(__typeof__(&(fn)),T),"ABI type " #fn)
MATCH(_Unwind_DeleteException,void(*)(_Unwind_Exception*));
MATCH(_Unwind_GetIP,uintptr_t(*)(struct _Unwind_Context*));
MATCH(_Unwind_GetLanguageSpecificData,uintptr_t(*)(struct _Unwind_Context*));
MATCH(_Unwind_GetRegionStart,uintptr_t(*)(struct _Unwind_Context*));
MATCH(_Unwind_RaiseException,_Unwind_Reason_Code(*)(_Unwind_Exception*));
MATCH(_Unwind_Resume,void(*)(_Unwind_Exception*));
MATCH(_Unwind_SetGR,void(*)(struct _Unwind_Context*,int,uintptr_t));
MATCH(_Unwind_SetIP,void(*)(struct _Unwind_Context*,uintptr_t));
