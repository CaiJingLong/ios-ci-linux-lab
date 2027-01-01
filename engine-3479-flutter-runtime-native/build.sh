#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-3479-pure-linux"
out="$root/lab-output/engine-3479-flutter-runtime-native"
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
git -C "$checkout" sparse-checkout set engine/src/build engine/src/flutter/fml engine/src/flutter/impeller engine/src/flutter/display_list engine/src/flutter/flow engine/src/flutter/lib engine/src/flutter/runtime engine/src/flutter/assets engine/src/flutter/txt engine/src/flutter/shell/common engine/src/flutter/third_party/tonic engine/src/flutter/testing engine/src/flutter/build/secondary/flutter/third_party/libcxx/config engine/src/flutter/common
timeout 180 git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
cmp "$checkout/DEPS" "$plan/DEPS.original"
src="$checkout/engine/src"
test "$(git hash-object "$src/flutter/build/secondary/flutter/third_party/libcxx/config/__config_site")" = f5696925ff8a0b82b82b9ada99bf3c9009cef7bb
python3 "$root/engine-3479-flutter-runtime-native/fetch-deps.py" "$checkout" "$out"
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
# Source-backed public declarations only: historical current runtime needed actual public generator+OSByteOrder.
# Use official open-source repositories; never copy a proprietary SDK or invent platform declarations.
avail="$work/availability-oss"
git init -q "$avail"
git -C "$avail" remote add origin https://github.com/apple-oss-distributions/AvailabilityVersions.git
timeout 180 git -C "$avail" fetch --depth 1 origin 149b1777f3e8c2133042d8e188f72e3adf6a7110
git -C "$avail" checkout --detach FETCH_HEAD
test "$(git -C "$avail" rev-parse HEAD)" = 149b1777f3e8c2133042d8e188f72e3adf6a7110
python3 "$avail/availability" --preprocess "$avail/availability" "$work/availability-generated"
for n in AvailabilityVersions.h AvailabilityMacros.h; do
  if ! test -e "$sdk/usr/include/$n"; then
    python3 "$work/availability-generated" --preprocess "$avail/templates/$n" "$sdk/usr/include/$n"
    test -s "$sdk/usr/include/$n"
    sha256sum "$sdk/usr/include/$n" >> "$out/availability-header-shas.txt"
  fi
done
while read -r source dest blob; do
  if test -e "$sdk/usr/include/$dest"; then continue; fi
  mkdir -p "$(dirname "$sdk/usr/include/$dest")"
  curl -fLsS --retry 2 --max-time 120 "https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/$source" -o "$sdk/usr/include/$dest"
  test "$(git hash-object "$sdk/usr/include/$dest")" = "$blob"
  sha256sum "$sdk/usr/include/$dest" >> "$out/public-xnu-byteorder-shas.txt"
done <<'HEADERS'
libkern/libkern/OSByteOrder.h libkern/OSByteOrder.h 63d67d449677ef1eb72874ae9400383fbcd7efb8
libkern/libkern/_OSByteOrder.h libkern/_OSByteOrder.h 06232695d4c881e43bf1e15ead7da3ae7fe74a00
libkern/libkern/arm/OSByteOrder.h libkern/arm/OSByteOrder.h 4a6516a0d51b1d798ea1ae1216932c21e52dee6e
libkern/libkern/arm/_OSByteOrder.h libkern/arm/_OSByteOrder.h ad76091822d358124cb5eaffaec30d2826e6ddb5
bsd/sys/_types/_os_inline.h sys/_types/_os_inline.h fd68cff47a57f2cfef94db5e7b4653c01b1f5e6e
osfmk/arm/arch.h arm/arch.h bfa00910f9c051fe0a0d5665a09f4ec0129b2ad1
bsd/sys/_types.h sys/_types.h 5aa02f270135bca45af4d073df9ca7279091ef6e
bsd/machine/_types.h machine/_types.h 47dbe8c1889038382c618d54767f6e1eb459bf15
bsd/arm/_types.h arm/_types.h 51cc23c7cf756e56652cdcf3c0149e22329f10dd
EXTERNAL_HEADERS/sys/_pthread/_pthread_types.h sys/_pthread/_pthread_types.h d9d51b89eae3f13e8b2d55486d574256c1aa2e94
HEADERS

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
python3 "$root/engine-3479-flutter-runtime-native/restore-generated.py" "$build" "$out" "$RUNNER_TEMP/older-msl.zip" "$RUNNER_TEMP/older-flatc.zip" "$plan" "$checkout" "$RUNNER_TEMP/older-runtime18.zip"
git -C "$checkout" diff --exit-code -- engine/src/flutter/runtime
cp "$src/flutter/runtime/BUILD.gn" "$out/original-runtime-BUILD.gn"
test "$(git -C "$checkout" rev-parse HEAD:engine/src/flutter/runtime/BUILD.gn)" = "$(git hash-object "$out/original-runtime-BUILD.gn")"
python3 "$root/engine-3479-flutter-runtime-native/compile.py" "$checkout" "$build" "$clang_dir/bin" "$plan" "$out"
