#include <xlocale.h>
#include <wctype.h>
#include <wchar.h>
static_assert(sizeof(wctype_t) == 4);
static_assert(sizeof(wctrans_t) == 4);
static_assert(sizeof(wint_t) == 4);
static_assert(sizeof(mbstate_t) == 128);
[[maybe_unused]] auto* const classify = &iswctype_l;
[[maybe_unused]] auto* const wideLower = &towlower_l;
[[maybe_unused]] auto* const wideCollate = &wcscoll_l;
[[maybe_unused]] auto* const wideTransform = &wcsxfrm_l;
[[maybe_unused]] auto* const convert = &mbsnrtowcs_l;
[[maybe_unused]] auto* const charConvert = &btowc_l;
