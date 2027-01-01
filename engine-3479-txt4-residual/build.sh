#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-3479-pure-linux"
out="$root/lab-output/engine-3479-txt4-residual"
plan="$RUNNER_TEMP/engine-3479-verified-plan"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
test "$(uname -m)" = x86_64
rev=89c39edfdfae2949f6806e4a315c0c08522238b7
checkout="$work/source"
git init -q "$checkout"
git -C "$checkout" remote add origin https://github.com/flutter/flutter.git
timeout 180 git -C "$checkout" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin "$rev"
git -C "$checkout" sparse-checkout init --cone
git -C "$checkout" sparse-checkout set engine/src/flutter
timeout 180 git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
cmp "$checkout/DEPS" "$plan/DEPS.original"
src="$checkout/engine/src"
test "$(git hash-object "$src/flutter/build/secondary/flutter/third_party/libcxx/config/__config_site")" = f5696925ff8a0b82b82b9ada99bf3c9009cef7bb
python3 "$root/engine-3479-txt4-residual/fetch-deps.py" "$checkout" "$out"
# Restore the exact open-source header profile from the older graph artifact.
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$work/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $work/isim.tar.gz" | sha256sum -c
tar -xzf "$work/isim.tar.gz" -C "$work" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/isim-0.36.0-linux-x86_64/sdk"
cmp "$sdk/usr/include/TargetConditionals.h" "$plan/TargetConditionals.original.h"
cp "$plan/TargetConditionals.device.h" "$sdk/usr/include/TargetConditionals.h"
test "$(git hash-object "$root/scripts/adapt-engine-device-headers.py")" = a6fc52d069dfdaa24a88057636627f08b488744a
python3 "$root/scripts/adapt-engine-device-headers.py" "$sdk" "$out/public-headers.patch"
cmp "$out/public-headers.patch" "$plan/public-headers.patch"
# Same proven C linkage only correction, re-evaluated against actual source
# for the older compile; the system openat symbol must stay undefined.
curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/sys/fcntl.h" -o "$out/xnu-fcntl-public.h"
test "$(git hash-object "$out/xnu-fcntl-public.h")" = 0fceed9045da36a4295fd318715b8bd06212164a
python3 - "$sdk/usr/include/fcntl.h" "$out" <<'PY'
import pathlib,hashlib,difflib,sys,re
p,out=map(pathlib.Path,sys.argv[1:])
old=p.read_bytes();xnu=(out/"xnu-fcntl-public.h").read_text()
assert "int     openat(int, const char *, int, ...)" in xnu and "__BEGIN_DECLS" in xnu
needle=b"int openat(int, const char *, int, ...);"
assert old.count(needle)==1
replacement=b'#ifdef __cplusplus\nextern "C" {\n#endif\n'+needle+b'\n#ifdef __cplusplus\n}\n#endif'
new=old.replace(needle,replacement,1)
assert new.replace(replacement,needle,1)==old
# Public XNU open declaration is inside the same C linkage lexical scope.
assert "int     open(const char *, int, ...) __DARWIN_ALIAS_C(open);" in xnu
open_decls=re.findall(rb'(?m)^[ \t]*int[ \t]+open[ \t]*\([^;\n]+\)[ \t]*;', new)
assert len(open_decls)==1,open_decls
needle2=open_decls[0]
assert b"char" in needle2 and b"const" in needle2 and b"int" in needle2 and b"..." in needle2,needle2
replacement2=b'#ifdef __cplusplus\nextern "C" {\n#endif\n'+needle2+b'\n#ifdef __cplusplus\n}\n#endif'
new2=new.replace(needle2,replacement2,1)
assert new2.replace(replacement2,needle2,1)==new
new=new2
p.write_bytes(new)
(out/"fcntl-header-shas.txt").write_text(hashlib.sha256(old).hexdigest()+"  original\n"+hashlib.sha256(new).hexdigest()+"  corrected\n")
(out/"openat-linkage-only.patch").write_text("".join(difflib.unified_diff(old.decode().splitlines(True),new.decode().splitlines(True),fromfile="fcntl.original.h",tofile="fcntl.corrected.h")))
PY
# The only actual missing CoreText key in the original three-heading build's fourth target
# is an ordinary public C global, not an implementation. Keep it unresolved.
# Apple developer public declaration: https://developer.apple.com/documentation/coretext/kctfontvariationattribute?language=objc
python3 - "$sdk/System/Library/Frameworks/CoreText.framework/Headers/CTFontDescriptor.h" "$out" <<'PY'
import pathlib,hashlib,difflib,sys
p,out=map(pathlib.Path,sys.argv[1:])
old=p.read_bytes()
needle=b"CT_EXPORT const CFStringRef kCTFontTraitsAttribute;"
assert old.count(needle)==1 and b"kCTFontVariationAttribute" not in old
decl=b'#ifdef __cplusplus\nextern "C" {\n#endif\nextern CFStringRef const kCTFontVariationAttribute;\n#ifdef __cplusplus\n}\n#endif'
replace=needle+b'\n'+decl
new=old.replace(needle,replace,1)
assert new.replace(replace,needle,1)==old
p.write_bytes(new)
(out/"coretext-variation-declaration.patch").write_text("".join(difflib.unified_diff(old.decode().splitlines(True),new.decode().splitlines(True),fromfile="CTFontDescriptor.original.h",tofile="CTFontDescriptor.public-decl.h")))
(out/"coretext-variation-evidence.txt").write_text("Apple Developer Documentation: https://developer.apple.com/documentation/coretext/kctfontvariationattribute?language=objc\nPublic declaration only: extern CFStringRef const kCTFontVariationAttribute;\nUnchanged original body calls CFDictionarySetValue; no fake provider.\n"+hashlib.sha256(old).hexdigest()+" original\n"+hashlib.sha256(new).hexdigest()+" patched\n")
PY
clang_rev=80743bd43fd5b38fedc503308e7a652e23d3ec93
clang_dir="$src/flutter/buildtools/linux-x64/clang"
mkdir -p "$clang_dir"
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:$clang_rev" -o "$work/clang.zip"
echo "2cb1c9337ce93fc48c245377e786975873b72684870c576109c2cc0830104b09  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$clang_dir"
"$clang_dir/bin/clang" --version | tee "$out/compiler-version.txt"
grep -Fq "$clang_rev" "$out/compiler-version.txt"
# Restore exact public Darwin locale declarations only from pinned Apple OSS Libc.
pub=https://raw.githubusercontent.com/apple-oss-distributions/Libc/71bbe350ab79eef58113991d817ccc6165061a64/include
curl -fLsS --retry 2 --max-time 60 "$pub/_types.h" -o "$out/libc-types.public.h"
echo "7fc5ebde1ee98cccb278646a2625ed672fa959ca06f050bee89241784c66c091  $out/libc-types.public.h" | sha256sum -c
curl -fLsS --retry 2 --max-time 60 "$pub/_types/_wctype_t.h" -o "$out/libc-wctype-type.public.h"
echo "490ae498e1bbc1397b115d4fdf6b64ec1168360a0b4502381a5ef6a20c840e6c  $out/libc-wctype-type.public.h" | sha256sum -c
curl -fLsS --retry 2 --max-time 60 "$pub/___wctype.h" -o "$out/libc-wctype-base.public.h"
echo "b226c1e20cabb4d18a12b50631ce14a6087deb9442a4a10dda96b8b4a773b667  $out/libc-wctype-base.public.h" | sha256sum -c
curl -fLsS --retry 2 --max-time 60 "$pub/_wctype.h" -o "$out/libc-wctype-extra.public.h"
echo "4742ee086f12d4ca9889f158d1b8bd23bc237c68152fb0a49f50059ec9b32573  $out/libc-wctype-extra.public.h" | sha256sum -c
curl -fLsS --retry 2 --max-time 60 "$pub/xlocale/___wctype.h" -o "$out/libc-xlocale-wctype.public.h"
echo "35ffdef950396bf9b23a70af29557f9f68b357c2435b2da26d0bed2befb66239  $out/libc-xlocale-wctype.public.h" | sha256sum -c
curl -fLsS --retry 2 --max-time 60 "$pub/xlocale/_wctype.h" -o "$out/libc-xlocale-extra.public.h"
echo "5a1711943361b97459d8ff6fd4733ab20ac36786ff6976b05aa8bbb897b6057e  $out/libc-xlocale-extra.public.h" | sha256sum -c
curl -fLsS --retry 2 --max-time 60 "$pub/xlocale/_wchar.h" -o "$out/libc-xlocale-wchar.public.h"
echo "05dd3ad2357a745220c6b106759131178d36361790402b7845e6151c24510c84  $out/libc-xlocale-wchar.public.h" | sha256sum -c
curl -fLsS --retry 2 --max-time 60 "$pub/xlocale/_stdlib.h" -o "$out/libc-xlocale-stdlib.public.h"
echo "36eb62f47d4c269558d9c815870aae03a0b78f6f69a772e8d3e4ec1d4741208e  $out/libc-xlocale-stdlib.public.h" | sha256sum -c
python3 "$root/engine-3479-txt4-residual/adapt-wide-locale.py" "$sdk" "$out"
# Keep the exact source-backed public locale patch receipt and actual import probe.
# Compile real public function imports and check target type sizes.
cat > "$out/wide-locale-probe.cc" <<'EOF'
#include <wctype.h>
#include <xlocale.h>
#include <type_traits>
static_assert(sizeof(wctype_t)==4 && std::is_unsigned<wctype_t>::value);
static_assert(sizeof(wctrans_t)==4 && std::is_signed<wctrans_t>::value);
static_assert(sizeof(wint_t)==4 && std::is_signed<wint_t>::value);
extern "C" int lab_wctype(wint_t c,wctype_t d,locale_t l) {
 return iswctype_l(c,d,l)+iswblank_l(c,l)+iswalpha_l(c,l)+towupper_l(c,l);
}
extern "C" size_t lab_wchar(wchar_t* a,const wchar_t* b,size_t n,locale_t l) {
 return wcsxfrm_l(a,b,n,l);
}
EOF
"$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -std=c++20 -nostdinc++ -I"$src/flutter/build/secondary/flutter/third_party/libcxx/config" -I"$src/flutter/third_party/libcxx/include" -I"$src/flutter/third_party/libcxxabi/include" -Werror -c "$out/wide-locale-probe.cc" -o "$out/wide-locale-probe.o"
"$clang_dir/bin/llvm-nm" --undefined-only --format=posix "$out/wide-locale-probe.o" | tee "$out/wide-locale-probe.symbols"
for s in _iswctype_l _iswblank_l _iswalpha_l _towupper_l _wcsxfrm_l; do grep -q "^$s " "$out/wide-locale-probe.symbols"; done
"$clang_dir/bin/llvm-objdump" --macho --private-headers "$out/wide-locale-probe.o" > "$out/wide-locale-probe.macho"

build="$src/out/ios_release";mkdir -p "$build/gen"
python3 "$root/engine-3479-txt4-residual/restore-generated.py" "$build" "$out" "$RUNNER_TEMP/older-msl.zip" "$RUNNER_TEMP/older-flatc.zip"
git -C "$checkout" diff --exit-code -- engine/src/flutter/flow engine/src/flutter/txt engine/src/flutter/common engine/src/flutter/third_party/spring_animation engine/src/flutter/third_party/tonic
python3 "$root/engine-3479-txt4-residual/compile.py" "$checkout" "$build" "$clang_dir/bin" "$plan" "$out"
