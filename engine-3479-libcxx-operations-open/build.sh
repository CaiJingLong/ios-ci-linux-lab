#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-3479-pure-linux"
out="$root/lab-output/engine-3479-libcxx-operations-open"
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
git -C "$checkout" sparse-checkout set engine/src/flutter/build/secondary/flutter/third_party/libcxx/config engine/src/flutter/common
timeout 180 git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
cmp "$checkout/DEPS" "$plan/DEPS.original"
src="$checkout/engine/src"
test "$(git hash-object "$src/flutter/build/secondary/flutter/third_party/libcxx/config/__config_site")" = f5696925ff8a0b82b82b9ada99bf3c9009cef7bb
python3 "$root/engine-3479-libcxx-final4/fetch-deps.py" "$checkout" "$out"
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
import pathlib,hashlib,difflib,sys
p,out=map(pathlib.Path,sys.argv[1:])
old=p.read_bytes();xnu=(out/"xnu-fcntl-public.h").read_text()
assert "int     openat(int, const char *, int, ...)" in xnu and "__BEGIN_DECLS" in xnu
needle=b"int openat(int, const char *, int, ...);"
assert old.count(needle)==1
replacement=b'#ifdef __cplusplus\nextern "C" {\n#endif\n'+needle+b'\n#ifdef __cplusplus\n}\n#endif'
new=old.replace(needle,replacement,1)
assert new.replace(replacement,needle,1)==old
p.write_bytes(new)
(out/"fcntl-header-shas.txt").write_text(hashlib.sha256(old).hexdigest()+"  original\n"+hashlib.sha256(new).hexdigest()+"  corrected\n")
(out/"openat-linkage-only.patch").write_text("".join(difflib.unified_diff(old.decode().splitlines(True),new.decode().splitlines(True),fromfile="fcntl.original.h",tofile="fcntl.corrected.h")))
PY
clang_rev=80743bd43fd5b38fedc503308e7a652e23d3ec93
clang_dir="$src/flutter/buildtools/linux-x64/clang"
mkdir -p "$clang_dir"
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:$clang_rev" -o "$work/clang.zip"
echo "2cb1c9337ce93fc48c245377e786975873b72684870c576109c2cc0830104b09  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$clang_dir"
"$clang_dir/bin/clang" --version | tee "$out/compiler-version.txt"
grep -Fq "$clang_rev" "$out/compiler-version.txt"
# Reuse exact previous source-backed declarations only after verifying original public files.
pub=https://raw.githubusercontent.com/apple-oss-distributions/libpthread/42d026df5b07825070f60134b980a1ec2552dfee
curl -fLsS --retry 2 --max-time 60 "$pub/include/sys/_pthread/_pthread_types.h" -o "$out/pthread_types.public.h"
curl -fLsS --retry 2 --max-time 60 "$pub/include/pthread/pthread_impl.h" -o "$out/pthread_impl.public.h"
curl -fLsS --retry 2 --max-time 60 "$pub/include/pthread/pthread.h" -o "$out/pthread.public.h"
echo "741433612525badf767d48b1924d4c7ba564ccc5c1bab5cb7045c238850fa86b  $out/pthread_types.public.h" | sha256sum -c
echo "42896cbc575d9099c53f8c0afbaa04f40b2d11d24f92af5ccd7dacdaf8690231  $out/pthread_impl.public.h" | sha256sum -c
echo "c14ac88c6c17f6eaea94ecd5a6fed5bb2a509cc154be43bfea44e6a4430468ca  $out/pthread.public.h" | sha256sum -c
test "$(git hash-object "$root/scripts/adapt-boringssl-device-headers.py")" = 03eecca0c0094eb9d4de137da030c4a3e7131719
test "$(git hash-object "$root/scripts/verify-boringssl-device-header-abi.cpp")" = 9e376c3725741b2ba2b2aad70c0c91afbb2d4157
python3 "$root/scripts/adapt-boringssl-device-headers.py" "$sdk" "$out/pthread-public-header.patch"
echo "56ae3c3cf04430245028c383532d61ef707a3b6f352904f19c86dacb052d0a0f  $out/pthread-public-header.patch" | sha256sum -c
"$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -std=c++20 -nostdinc++ -I"$src/flutter/build/secondary/flutter/third_party/libcxx/config" -I"$src/flutter/third_party/libcxx/include" -I"$src/flutter/third_party/libcxxabi/include" -Werror -c "$root/scripts/verify-boringssl-device-header-abi.cpp" -o "$out/pthread-abi-probe.o"
"$clang_dir/bin/llvm-nm" --undefined-only --format=posix "$out/pthread-abi-probe.o" | tee "$out/pthread-abi-symbols.txt"
grep -q '^_pthread_rwlock_rdlock ' "$out/pthread-abi-symbols.txt"
grep -q '^_pthread_rwlock_unlock ' "$out/pthread-abi-symbols.txt"
grep -q '^_pthread_atfork ' "$out/pthread-abi-symbols.txt"
"$clang_dir/bin/llvm-objdump" --macho --private-headers "$out/pthread-abi-probe.o" | tee "$out/pthread-abi-macho.txt"
build="$src/out/ios_release";mkdir -p "$build/gen"
git -C "$src/flutter/third_party/libcxx" diff --exit-code -- src include
# These are original libcxx checkout bytes; compatibility header edits are separate.
test "$(git -C "$src/flutter/third_party/libcxx" rev-parse HEAD)" = bd557f6f764d1e40b62528a13b124ce740624f8f
# Public XNU exact declaration and field layout; no implementation or source changes.
pub=https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/sys
curl -fLsS --retry 2 --max-time 60 "$pub/time.h" -o "$out/xnu-time-public.h"
curl -fLsS --retry 2 --max-time 60 "$pub/_types/_timeval.h" -o "$out/xnu-timeval-public.h"
echo "863406e0dbf0b08d6bf8558026207496e292c4c3698f0a85da6706316e6a1ba5  $out/xnu-time-public.h" | sha256sum -c
echo "f723018fec267200e915777897515b5d7ed20901bcb294873f94b1d835f9ae45  $out/xnu-timeval-public.h" | sha256sum -c
cat > "$out/timeval-probe.cc" <<'EOF'
#include <sys/time.h>
#include <stddef.h>
static_assert(sizeof(timeval)==16 && alignof(timeval)==8 && offsetof(timeval,tv_sec)==0 && offsetof(timeval,tv_usec)==8 && sizeof(((timeval*)0)->tv_usec)==4);
extern "C" int lab_call(timeval* t) { return gettimeofday(t,nullptr); }
EOF
probe() {
  tag="$1"; symbol="$2"
  "$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -std=c++20 -nostdinc++ -I"$src/flutter/build/secondary/flutter/third_party/libcxx/config" -I"$src/flutter/third_party/libcxx/include" -I"$src/flutter/third_party/libcxxabi/include" -Werror -c "$out/timeval-probe.cc" -o "$out/timeval-$tag.o"
  "$clang_dir/bin/llvm-nm" --undefined-only --format=posix "$out/timeval-$tag.o" | tee "$out/timeval-$tag.symbols"
  grep -q "^$symbol " "$out/timeval-$tag.symbols"
  "$clang_dir/bin/llvm-objdump" --macho --private-headers "$out/timeval-$tag.o" > "$out/timeval-$tag.macho"
}
probe before __Z12gettimeofdayP7timevalPv
python3 - "$sdk/usr/include/sys/time.h" "$out" <<'PY'
import pathlib,difflib,sys
p,out=map(pathlib.Path,sys.argv[1:])
public=(out/"xnu-time-public.h").read_text()
assert "int     gettimeofday(struct timeval * __restrict, void * __restrict);" in public
assert "__BEGIN_DECLS" in public[:public.index("int     gettimeofday")].split("__END_DECLS")[-1]
fields=(out/"xnu-timeval-public.h").read_text()
assert "__darwin_time_t         tv_sec" in fields and "__darwin_suseconds_t    tv_usec" in fields
old=p.read_text();needle="int gettimeofday(struct timeval *, void *);"
assert old.count(needle)==1
new=old.replace(needle,"__BEGIN_DECLS\nint gettimeofday(struct timeval * __restrict, void * __restrict);\n__END_DECLS")
new=new.replace("#pragma once\n","#pragma once\n#include <sys/cdefs.h>\n",1)
p.write_text(new)
(out/"gettimeofday-public-linkage.patch").write_text("".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="sys/time.h.before",tofile="sys/time.h.after")))
PY
probe after _gettimeofday
! grep -q '^__Z12gettimeofdayP7timevalPv ' "$out/timeval-after.symbols"
echo "b260dc3fd7cdbb84325f50f2738b696718cde33d3e8e088d97f2f01ae2385418  $out/gettimeofday-public-linkage.patch" | sha256sum -c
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
python3 "$root/engine-3479-libcxx-retry23/adapt-wide-locale.py" "$sdk" "$out"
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
# Exact tracked missing shared header, not generated or patched.
test "$(git -C "$src/flutter/third_party/llvm_libc" rev-parse HEAD)" = 5af39a19a1ad51ce93972cdab206dcd3ff9b6afa
test "$(git -C "$src/flutter/third_party/llvm_libc" rev-parse HEAD:shared/fp_bits.h)" = "$(git hash-object "$src/flutter/third_party/llvm_libc/shared/fp_bits.h")"
git -C "$src/flutter/third_party/llvm_libc" rev-parse HEAD:shared/fp_bits.h > "$out/llvm-libc-fp-bits-source-blob.txt"
# The previous locale patch and real ABI proof are bitwise identical.
echo "7016e7606b1fee259d7a3e435a40e5f0426017db36e62592cbfe9825d1e52c91  $out/wide-locale-public-header.patch" | sha256sum -c
# Exact public Darwin statvfs fields/ABI, no implementation.
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/apple-oss-distributions/Libc/71bbe350ab79eef58113991d817ccc6165061a64/include/sys/statvfs.h -o "$out/libc-darwin-statvfs.public.h"
echo "658ae523adc689c84eef80fd16a9dbd7d4f00fbc7eba0499f96c1afba6033ace  $out/libc-darwin-statvfs.public.h" | sha256sum -c
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/sys/_types.h -o "$out/xnu-types.public.h"
echo "508393c2752392fb306f3f9540f848e766f9bb4b52a5f616739a9cc63006f9ec  $out/xnu-types.public.h" | sha256sum -c
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/sys/_types/_fsblkcnt_t.h -o "$out/xnu-fsblkcnt.public.h"
echo "f986ed21599c2e0e1fc2efb8e014aae5a99e9f40d374a3e1af9b7c98ac9815cf  $out/xnu-fsblkcnt.public.h" | sha256sum -c
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/sys/_types/_fsfilcnt_t.h -o "$out/xnu-fsfilcnt.public.h"
echo "e56f6f9b9c48eb7c035d5241a611169cd130a6319a5d179522c818d9d3384cdb  $out/xnu-fsfilcnt.public.h" | sha256sum -c
python3 - "$sdk/usr/include/sys/statvfs.h" "$out" <<'PY'
import pathlib,sys,re
p,out=map(pathlib.Path,sys.argv[1:])
assert not p.exists()
source=(out/"libc-darwin-statvfs.public.h").read_text()
types=(out/"xnu-types.public.h").read_text()
assert re.search(r"typedef\s+unsigned int\s+__darwin_fsblkcnt_t;",types)
assert re.search(r"typedef\s+unsigned int\s+__darwin_fsfilcnt_t;",types)
assert "__darwin_fsblkcnt_t             fsblkcnt_t;" in (out/"xnu-fsblkcnt.public.h").read_text()
assert "__darwin_fsfilcnt_t             fsfilcnt_t;" in (out/"xnu-fsfilcnt.public.h").read_text()
fields=source[source.index("struct statvfs {"):source.index("};",source.index("struct statvfs {"))+2]
assert len(re.findall(r"\bf_\w+;",fields))==11
decls=re.search(r"__BEGIN_DECLS\s+int fstatvfs[^;]+;\s*int statvfs[^;]+;\s*__END_DECLS",source).group()
flags="\n".join(l for l in source.splitlines() if l.startswith("#define") and ("ST_RDONLY" in l or "ST_NOSUID" in l))
assert len(flags.splitlines())==2
new="#pragma once\n#include <sys/cdefs.h>\n#include <sys/types.h>\ntypedef unsigned int fsblkcnt_t;\ntypedef unsigned int fsfilcnt_t;\n"+fields+"\n"+flags+"\n"+decls+"\n"
p.write_text(new);(out/"statvfs-public-declarations.h").write_text(new)
PY
cat > "$out/statvfs-abi.cc" <<'EOF'
#include <sys/statvfs.h>
#include <stddef.h>
#include <type_traits>
static_assert(sizeof(fsblkcnt_t)==4 && std::is_unsigned<fsblkcnt_t>::value);
static_assert(sizeof(fsfilcnt_t)==4 && std::is_unsigned<fsfilcnt_t>::value);
static_assert(sizeof(struct statvfs)==64 && alignof(struct statvfs)==8);
static_assert(offsetof(struct statvfs,f_bsize)==0 && offsetof(struct statvfs,f_frsize)==8);
static_assert(offsetof(struct statvfs,f_blocks)==16 && offsetof(struct statvfs,f_bfree)==20 && offsetof(struct statvfs,f_bavail)==24);
static_assert(offsetof(struct statvfs,f_files)==28 && offsetof(struct statvfs,f_ffree)==32 && offsetof(struct statvfs,f_favail)==36);
static_assert(offsetof(struct statvfs,f_fsid)==40 && offsetof(struct statvfs,f_flag)==48 && offsetof(struct statvfs,f_namemax)==56);
extern "C" int probe_statvfs(int fd,const char* p,struct statvfs* v) { return statvfs(p,v)+fstatvfs(fd,v); }
EOF
"$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -std=c++20 -nostdinc++ -I"$src/flutter/build/secondary/flutter/third_party/libcxx/config" -I"$src/flutter/third_party/libcxx/include" -I"$src/flutter/third_party/libcxxabi/include" -Werror -c "$out/statvfs-abi.cc" -o "$out/statvfs-abi.o"
"$clang_dir/bin/llvm-nm" --undefined-only --format=posix "$out/statvfs-abi.o" | tee "$out/statvfs-abi.symbols"
grep -q '^_statvfs ' "$out/statvfs-abi.symbols"
grep -q '^_fstatvfs ' "$out/statvfs-abi.symbols"
"$clang_dir/bin/llvm-objdump" --macho --private-headers "$out/statvfs-abi.o" > "$out/statvfs-abi.macho"
test "$(git -C "$src/flutter/third_party/llvm_libc" rev-parse HEAD:hdr/limits_macros.h)" = 2dc13b0cca60df3937113fa0502b6cf5842295ba
test "$(git hash-object "$src/flutter/third_party/llvm_libc/hdr/limits_macros.h")" = 2dc13b0cca60df3937113fa0502b6cf5842295ba
# Exact public XNU stat/fchmod and copyfile declarations; no implementation.
echo "3b7f56a15ad95f2d9d6e336dbd77014a005cba4b1858cf31ebbe92c4a736488a  $out/statvfs-public-declarations.h" | sha256sum -c
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/sys/stat.h -o "$out/xnu-stat.public.h"
echo "dd8154be80f467ba57d4edaa7c6617bd32db54bfebdda892b390f9b0364fe488  $out/xnu-stat.public.h" | sha256sum -c
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/sys/_types/_s_ifmt.h -o "$out/xnu-s-ifmt.public.h"
echo "95154f4d16869867b303c173ed569ab17957fedb98ce7140583df75bcca2bd9e  $out/xnu-s-ifmt.public.h" | sha256sum -c
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/apple-oss-distributions/copyfile/9f91eb6ced021952278816cdc76ad68da8631ccb/copyfile.h -o "$out/apple-copyfile.public.h"
echo "56f4a00b83f21ac98c818876eb1b3a3eb246d0a7a31e95fddbd1fd21f7c79ff9  $out/apple-copyfile.public.h" | sha256sum -c
python3 - "$sdk/usr/include" "$out" <<'PY'
import pathlib,sys,re,difflib
inc,out=map(pathlib.Path,sys.argv[1:])
p=inc/"sys/stat.h"
old=p.read_text(); source=(out/"xnu-stat.public.h").read_text(); bits=(out/"xnu-s-ifmt.public.h").read_text()
assert old.count("__END_DECLS")==1 and "int fchmod(" not in old and "int fchmodat(" not in old
decls=[]
for name in ("fchmod","fchmodat"):
 m=re.search(r"\bint\s+"+name+r"\s*\([^)]*\)",source);assert m
 decls.append(" ".join(m.group().split())+";")
new=old.replace("__END_DECLS","\n".join(decls)+"\n__END_DECLS",1)
for name in ("S_IFMT","S_IFBLK","S_IFCHR","S_IFIFO","S_IFSOCK"):
 m=re.search(r"^#define\s+"+name+r"\s+([0-7]+)\b",bits,re.M);assert m
 if not re.search(r"^#define\s+"+name+r"\b",old,re.M):new+="\n"+m.group()+"\n"
for name in ("S_ISBLK","S_ISCHR","S_ISFIFO","S_ISSOCK"):
 m=re.search(r"^#define\s+"+name+r"\(m\)[^\n]+",source,re.M);assert m
 assert not re.search(r"^#define\s+"+name+r"\(",old,re.M)
 new+="\n"+m.group()+"\n"
p.write_text(new)
(out/"stat-public-declarations.patch").write_text("".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="stat.h.before",tofile="stat.h.after")))
p=inc/"copyfile.h";assert not p.exists()
source=(out/"apple-copyfile.public.h").read_text()
names=("typedef struct _copyfile_state * copyfile_state_t;","typedef uint32_t copyfile_flags_t;","int fcopyfile(int from_fd, int to_fd, copyfile_state_t, copyfile_flags_t flags);","int copyfile_state_free(copyfile_state_t);","copyfile_state_t copyfile_state_alloc(void);")
assert all(x in source for x in names)
flag=re.search(r"^#define\s+COPYFILE_DATA\s+\(1<<3\)",source,re.M);assert flag
new="#pragma once\n#include <stdint.h>\n#include <sys/cdefs.h>\n"+names[0]+"\n"+names[1]+"\n"+flag.group()+"\n__BEGIN_DECLS\n"+"\n".join(names[2:])+"\n__END_DECLS\n"
p.write_text(new)
(out/"copyfile-public-declarations.h").write_text(new)
PY
cat > "$out/stat-copyfile-abi.cc" <<'EOF'
#include <sys/stat.h>
#include <copyfile.h>
#include <type_traits>
static_assert(S_IFMT==0170000 && S_IFBLK==0060000 && S_IFCHR==0020000 && S_IFIFO==0010000 && S_IFSOCK==0140000);
static_assert(S_ISBLK(0060000) && S_ISCHR(0020000) && S_ISFIFO(0010000) && S_ISSOCK(0140000));
static_assert(!S_ISBLK(0100000) && !S_ISCHR(0100000) && !S_ISFIFO(0100000) && !S_ISSOCK(0100000));
static_assert(COPYFILE_DATA==8 && sizeof(copyfile_flags_t)==4 && std::is_unsigned<copyfile_flags_t>::value && sizeof(copyfile_state_t)==8);
extern "C" int probe(int fd,const char* p, mode_t m) {
 copyfile_state_t s=copyfile_state_alloc();
 int r=fcopyfile(fd,fd,s,COPYFILE_DATA);
 return r+copyfile_state_free(s)+fchmod(fd,m)+fchmodat(fd,p,m,0);
}
EOF
"$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -std=c++20 -nostdinc++ -I"$src/flutter/build/secondary/flutter/third_party/libcxx/config" -I"$src/flutter/third_party/libcxx/include" -I"$src/flutter/third_party/libcxxabi/include" -Werror -c "$out/stat-copyfile-abi.cc" -o "$out/stat-copyfile-abi.o"
"$clang_dir/bin/llvm-nm" --undefined-only --format=posix "$out/stat-copyfile-abi.o" | tee "$out/stat-copyfile-abi.symbols"
for s in _fchmod _fchmodat _copyfile_state_alloc _copyfile_state_free _fcopyfile; do grep -q "^$s " "$out/stat-copyfile-abi.symbols"; done
"$clang_dir/bin/llvm-objdump" --macho --private-headers "$out/stat-copyfile-abi.o" > "$out/stat-copyfile-abi.macho"
# Exact previous public stat and copyfile profiles, then sole open declaration linkage remediation.
echo "1d9de2704f1023d72a9590732d8d47de34147fc040141e46a800881af3a0e308  $out/stat-public-declarations.patch" | sha256sum -c
echo "8e24a9617128cf29bc78bfb5b6e6b911a418e35c48a990d26cc5bc82d5aff943  $out/copyfile-public-declarations.h" | sha256sum -c
cat > "$out/open-probe.cc" <<'EOF'
#include <fcntl.h>
extern "C" int open_probe(const char* p) { return open(p,O_RDONLY); }
EOF
open_probe() {
  tag="$1"; symbol="$2"
  "$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -std=c++20 -nostdinc++ -I"$src/flutter/build/secondary/flutter/third_party/libcxx/config" -I"$src/flutter/third_party/libcxx/include" -I"$src/flutter/third_party/libcxxabi/include" -Werror -c "$out/open-probe.cc" -o "$out/open-$tag.o"
  "$clang_dir/bin/llvm-nm" --undefined-only --format=posix "$out/open-$tag.o" | tee "$out/open-$tag.symbols"
  grep -q "^$symbol " "$out/open-$tag.symbols"
  "$clang_dir/bin/llvm-objdump" --macho --private-headers "$out/open-$tag.o" > "$out/open-$tag.macho"
}
open_probe before __Z4openPKciz
python3 - "$sdk/usr/include/fcntl.h" "$out" <<'PY'
import pathlib,sys,difflib
p,out=map(pathlib.Path,sys.argv[1:])
public=(out/"xnu-fcntl-public.h").read_text()
decl="int     open(const char *, int, ...) __DARWIN_ALIAS_C(open);"
assert decl in public and "__BEGIN_DECLS" in public[:public.index(decl)].split("__END_DECLS")[-1]
old=p.read_text();needle="int open(const char *, int, ...);"
assert old.count(needle)==1
replacement='#ifdef __cplusplus\nextern "C" {\n#endif\n'+needle+'\n#ifdef __cplusplus\n}\n#endif'
new=old.replace(needle,replacement,1)
assert new.replace(replacement,needle,1)==old
p.write_text(new);(out/"open-public-linkage.patch").write_text("".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="fcntl.h.before",tofile="fcntl.h.after")))
PY
open_probe after _open
! grep -q '^__Z4openPKciz ' "$out/open-after.symbols"
rc=0
python3 -u "$root/engine-3479-libcxx-operations-open/compile.py" "$checkout" "$build" "$clang_dir/bin" "$plan" "$out" || rc=$?
git -C "$src/flutter/third_party/libcxx" diff --exit-code -- src include
test "$(git hash-object "$root/engine-3479-libcxx-native/pack-verified.py")" = d4fae241b302d43d4cd23ac5f73e4ea2cad62a15
if [ -f "$out/libcxx-provenance.json" ] && [ -f "$out/libcxx-summary.json" ]; then
  python3 "$root/engine-3479-libcxx-native/pack-verified.py" "$out" libcxx
fi
exit "$rc"
