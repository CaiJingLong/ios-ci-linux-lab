#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-3479-pure-linux"
out="$root/lab-output/engine-3479-icu-i18n-first127"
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
git -C "$checkout" sparse-checkout set engine/src/flutter/build/secondary/flutter/third_party/libcxx/config
timeout 180 git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
cmp "$checkout/DEPS" "$plan/DEPS.original"
src="$checkout/engine/src"
test "$(git hash-object "$src/flutter/build/secondary/flutter/third_party/libcxx/config/__config_site")" = f5696925ff8a0b82b82b9ada99bf3c9009cef7bb
python3 "$root/engine-3479-icu-native/fetch-deps.py" "$checkout" "$out"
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
row="int     open(const char *, int, ...) __DARWIN_ALIAS_C(open);"
assert xnu.count(row)==1
pos=xnu.index(row)
assert xnu.rfind("__BEGIN_DECLS",0,pos)>xnu.rfind("__END_DECLS",0,pos)
needle=b"int openat(int, const char *, int, ...);"
assert old.count(needle)==1
replacement=b'#ifdef __cplusplus\nextern "C" {\n#endif\n'+needle+b'\n#ifdef __cplusplus\n}\n#endif'
new=old.replace(needle,replacement,1)
assert new.replace(replacement,needle,1)==old
open_needle=b"int open(const char *, int, ...);"
assert new.count(open_needle)==1
open_replacement=b'#ifdef __cplusplus\nextern "C" {\n#endif\n'+open_needle+b'\n#ifdef __cplusplus\n}\n#endif'
corrected=new.replace(open_needle,open_replacement,1)
assert corrected.replace(open_replacement,open_needle,1)==new
new=corrected
p.write_bytes(new)
(out/"fcntl-header-shas.txt").write_text(hashlib.sha256(old).hexdigest()+"  original\n"+hashlib.sha256(new).hexdigest()+"  corrected\n")
(out/"open-openat-linkage-only.patch").write_text("".join(difflib.unified_diff(old.decode().splitlines(True),new.decode().splitlines(True),fromfile="fcntl.original.h",tofile="fcntl.corrected.h")))
PY
evidence="$out/public-time-source-evidence";mkdir -p "$evidence/bsd/sys"
while read -r path blob; do
  mkdir -p "$evidence/$(dirname "$path")"
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/$path" -o "$evidence/$path"
  test "$(git hash-object "$evidence/$path")" = "$blob"
done <<'PINS'
bsd/sys/time.h cf5e3d39a20fe64623ae71fff6871e6d64709156
bsd/sys/cdefs.h 8b810050fab1aaf227de97edcfd0e55f6ae3fc2b
bsd/sys/_types/_timeval.h 1b9a000a6be78efe2f68b326051010994af8cdb2
bsd/sys/_types.h 5aa02f270135bca45af4d073df9ca7279091ef6e
bsd/arm/_types.h 51cc23c7cf756e56652cdcf3c0149e22329f10dd
PINS
test "$(git hash-object "$root/engine-3479-icu-native/repair-time.py")" = 320d91ff88d05fbb6bccfe0b1894c381deae2d16
python3 "$root/engine-3479-icu-native/repair-time.py" "$sdk" "$evidence" "$out"
clang_rev=80743bd43fd5b38fedc503308e7a652e23d3ec93
clang_dir="$src/flutter/buildtools/linux-x64/clang"
mkdir -p "$clang_dir"
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:$clang_rev" -o "$work/clang.zip"
echo "2cb1c9337ce93fc48c245377e786975873b72684870c576109c2cc0830104b09  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$clang_dir"
"$clang_dir/bin/clang" --version | tee "$out/compiler-version.txt"
grep -Fq "$clang_rev" "$out/compiler-version.txt"
cat > "$out/public-abi-fixture.cpp" <<'CPP'
#include <sys/time.h>
#include <fcntl.h>
#include <stddef.h>
static_assert(sizeof(timeval)==16 && offsetof(timeval,tv_sec)==0 && sizeof(((timeval*)0)->tv_sec)==8 && offsetof(timeval,tv_usec)==8 && sizeof(((timeval*)0)->tv_usec)==4);
using Get=int(*)(timeval*,void*);
using Put=int(*)(const char*,const timeval*);
static_assert(__is_same(decltype(&gettimeofday),Get) && __is_same(decltype(&utimes),Put));
int actual_time_imports(const char* p,timeval* tv){return gettimeofday(tv,nullptr)+utimes(p,tv)+open(p,O_RDONLY);}
CPP
"$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -Werror -std=c++20 -c "$out/public-abi-fixture.cpp" -o "$out/public-abi-fixture.o"
"$clang_dir/bin/llvm-nm" --undefined-only --format=posix "$out/public-abi-fixture.o" | tee "$out/public-abi-fixture.undefined.txt"
test "$(awk '{print $1}' "$out/public-abi-fixture.undefined.txt" | LC_ALL=C sort)" = "$(printf '%s\n' _gettimeofday _open _utimes)"
build="$src/out/ios_release";mkdir -p "$build/gen"
git -C "$src/flutter/third_party/icu" diff --exit-code -- source/common source/i18n source/stubdata
python3 "$root/engine-3479-icu-native/compile.py" "$checkout" "$build" "$clang_dir/bin" "$plan" "$out"
