#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-3479-pure-linux"
out="$root/lab-output/engine-3479-skia-external/setup"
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
git -C "$checkout" sparse-checkout set engine/src/flutter/build/secondary/flutter/third_party/libcxx/config engine/src/flutter/build/secondary/flutter/third_party/expat/expat_config engine/src/flutter/common engine/src/flutter/third_party/libjpeg-turbo
timeout 180 git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
cmp "$checkout/DEPS" "$plan/DEPS.original"
src="$checkout/engine/src"
test "$(git hash-object "$src/flutter/build/secondary/flutter/third_party/libcxx/config/__config_site")" = f5696925ff8a0b82b82b9ada99bf3c9009cef7bb
test "$(git hash-object "$src/flutter/build/secondary/flutter/third_party/expat/expat_config/expat_config.h")" = 770a7759bc75f9adaef6e1f0e4e3f128f9407400
python3 "$root/engine-3479-skia-external/fetch-deps.py" "$checkout" "$out"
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
build="$src/out/ios_release";mkdir -p "$build/gen"
git -C "$src/flutter/third_party/skia" diff --exit-code -- src include modules
# These are original Skia checkout bytes; compatibility header edits are separate.
test "$(git -C "$src/flutter/third_party/skia" rev-parse HEAD)" = 8df24be66531469e576a806749a0202ae26b8d08
# Independent disjoint groups, one Linux runner, a single immutable source/toolchain setup.
# All groups retain their own exact object/driver provenance, including partial successes.
rc_all=0
for group in codec-encode shaper-unicode svg-xml public-header-retry; do
  if [ "$group" = public-header-retry ]; then
    # Reuse exact previous public declarations only when the resulting patch
    # replays byte-for-byte against the old graph's identical header profile.
    test "$(git hash-object "$root/scripts/adapt-skia-device-headers.py")" = ee6feded8ece9a42bed7c8f9bb4ad4127474927f
    python3 "$root/scripts/adapt-skia-device-headers.py" "$sdk" "$out/skia-public-headers.patch"
    echo "99fda75303c8ac52fd38f28ff25d2c4debab8ece3a025e0773c972f48522fd9b  $out/skia-public-headers.patch" | sha256sum -c
    # Actual Apple OSS objc4 runtime/objc.h public C++11 nil definition;
    # adapt only compatibility umbrella visibility, never edit Skia TUs.
    curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/apple-oss-distributions/objc4/fb265098298302243cd7eeaa1f63f0ba7786dd9a/runtime/objc.h -o "$out/objc4-public-objc.h"
    test "$(git hash-object "$out/objc4-public-objc.h")" = bed8b9d8bc4c23326e613ec64f3d572e03695052
    python3 - "$sdk/System/Library/Frameworks/CoreFoundation.framework/Headers/CoreFoundation.h" "$out" <<'PY'
import pathlib,sys,difflib
p,out=map(pathlib.Path,sys.argv[1:])
source=(out/"objc4-public-objc.h").read_text()
assert '#ifndef nil\n# if __has_feature(cxx_nullptr)\n#   define nil nullptr' in source
old=p.read_text()
assert '#define nil' not in old
new=old+"""
/* Old C++ SkCFObject expects objc4 nil to be visible from CF umbrella. */
#if defined(__cplusplus) && __has_feature(cxx_nullptr)
#ifndef nil
#define nil nullptr
#endif
#endif
"""
p.write_text(new)
(out/"objc4-nil-public-header.patch").write_text("".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="CoreFoundation.original.h",tofile="CoreFoundation.nil-profile.h")))
PY
  fi
  groupout="$root/lab-output/engine-3479-skia-external/$group"
  mkdir -p "$groupout"
  for n in dependency-pins.json public-headers.patch openat-linkage-only.patch fcntl-header-shas.txt xnu-fcntl-public.h compiler-version.txt; do
    cp "$out/$n" "$groupout/$n"
  done
  if [ "$group" = public-header-retry ]; then
    cp "$out/"{skia-public-headers.patch,objc4-public-objc.h,objc4-nil-public-header.patch} "$groupout/"
  fi
  if python3 -u "$root/engine-3479-skia-external/compile.py" "$checkout" "$build" "$clang_dir/bin" "$plan" "$groupout" "$group" 2>&1 | tee "$groupout/probe.log"; then
    echo "SKIA_GROUP_COMPLETE $group"
  else
    echo "SKIA_GROUP_INCOMPLETE $group"
    rc_all=1
  fi
done
git -C "$src/flutter/third_party/skia" diff --exit-code -- src include modules
exit "$rc_all"
