#include <stddef.h>
#include <stdint.h>
#include <wchar.h>
#include <wctype.h>
#include <xlocale.h>
_Static_assert(sizeof(wctype_t)==4,"Darwin LP64 wctype_t");
_Static_assert(__builtin_types_compatible_p(wctype_t,uint32_t),"Darwin LP64 typedef");
_Static_assert(sizeof(wctrans_t)==4,"Darwin int wctrans_t");
_Static_assert(__builtin_types_compatible_p(wint_t,__WINT_TYPE__),"Darwin compiler wint_t");
_Static_assert(sizeof(mbstate_t)==128 && _Alignof(mbstate_t)==8,"Darwin XNU arm64 opaque multibyte state");
_Static_assert(__builtin_types_compatible_p(locale_t,struct _xlocale *),"Darwin locale_t pointer");
_Static_assert(sizeof(locale_t)==8,"Darwin native pointer");
int locale_probe(wint_t c,wctype_t type,locale_t loc) { return iswctype_l(c,type,loc); }
