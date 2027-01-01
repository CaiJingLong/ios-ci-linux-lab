#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-3479-pure-linux"
out="$root/lab-output/engine-3479-dart-vm-root98-128-packed"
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
python3 "$root/engine-3479-dart-vm-root98-128-packed/fetch-deps.py" "$checkout" "$out"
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
# Verified source-backed Darwin declaration-only adapter from earlier work;
# re-run its actual ABI fixture with the older pinned compiler, not a claim
# that previous old Dart runtime objects or source changes carry over.
test "$(git hash-object "$root/scripts/adapt-dart-device-headers.py")" = 652727d64113f32cf0f316db0235c3c8b6bb7a43
test "$(git hash-object "$root/scripts/verify-dart-device-header-abi.cpp")" = fbcae2b2c65f491d1d4b19f5ecb365e719c971e4
python3 "$root/scripts/adapt-dart-device-headers.py" "$sdk" "$out/dart-public-headers.patch"
# Exact public Apple OSS availability generator. Do not import Apple's SDK.
avail="$work/availability-oss";git init -q "$avail";git -C "$avail" remote add origin https://github.com/apple-oss-distributions/AvailabilityVersions.git
timeout 90 git -C "$avail" fetch --depth 1 origin 149b1777f3e8c2133042d8e188f72e3adf6a7110
git -C "$avail" checkout --detach FETCH_HEAD
test "$(git -C "$avail" rev-parse HEAD)" = 149b1777f3e8c2133042d8e188f72e3adf6a7110
mkdir -p "$out/public-availability-generated"
python3 "$avail/availability" --preprocess "$avail/availability" "$work/availability-generated"
for name in AvailabilityVersions.h AvailabilityMacros.h; do
  python3 "$work/availability-generated" --preprocess "$avail/templates/$name" "$out/public-availability-generated/$name"
  test -s "$out/public-availability-generated/$name"
  if ! test -e "$sdk/usr/include/$name"; then cp "$out/public-availability-generated/$name" "$sdk/usr/include/$name"; fi
done
# Exact same old and recent source header blob; apply solely the previously
# public-source-proven little-endian arithmetic portability hunk and label
# resulting objects as modified header profile, not unchanged original GN.
dart_dir="$src/flutter/third_party/dart"
test "$(git hash-object "$dart_dir/runtime/platform/utils_macos.h")" = cae3427e69d5fd135a91ad02b6cb17dc26ffe311
test "$(git hash-object "$root/patches/dart-runtime-ios-port.patch")" = 9ee2aa4a84ccd89d701bf8f332753e7873d073b5
test ! -e "$sdk/usr/include/libkern/OSByteOrder.h"
sed '/^--- a\/runtime\/vm\/os_thread_macos.cc$/,$d' "$root/patches/dart-runtime-ios-port.patch" > "$out/exact-byteorder-header-port.patch"
git -C "$dart_dir" apply --check "$out/exact-byteorder-header-port.patch"
git -C "$dart_dir" apply "$out/exact-byteorder-header-port.patch"
test "$(git -C "$dart_dir" diff --name-only)" = runtime/platform/utils_macos.h
git -C "$dart_dir" diff --exit-code -- runtime/bin
git -C "$dart_dir" diff > "$out/source-header-port.diff"
evidence="$out/public-byteorder-evidence"; mkdir -p "$evidence"
while read -r source dest blob; do
  curl -fLsS --retry 2 --max-time 100 "https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/$source" -o "$evidence/$dest"
  test "$(git hash-object "$evidence/$dest")" = "$blob"
done <<'PUBLIC'
libkern/libkern/OSByteOrder.h OSByteOrder.h 63d67d449677ef1eb72874ae9400383fbcd7efb8
libkern/libkern/_OSByteOrder.h _OSByteOrder.h 06232695d4c881e43bf1e15ead7da3ae7fe74a00
libkern/libkern/arm/_OSByteOrder.h arm-_OSByteOrder.h ad76091822d358124cb5eaffaec30d2826e6ddb5
bsd/sys/ioctl.h ioctl.xnu.h b5482799a6c13be3d1b7b025a6efb8806cb61807
PUBLIC
test "$(git hash-object "$root/engine-3479-dart-vm-root98-128-packed/prove-byteorder.py")" = 4c34ea18f704a42934485612f0f1bdc57a2f196c
python3 "$root/engine-3479-dart-vm-root98-128-packed/prove-byteorder.py" "$evidence" "$sdk" "$dart_dir"
clang_rev=80743bd43fd5b38fedc503308e7a652e23d3ec93
clang_dir="$src/flutter/buildtools/linux-x64/clang"
mkdir -p "$clang_dir"
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:$clang_rev" -o "$work/clang.zip"
echo "2cb1c9337ce93fc48c245377e786975873b72684870c576109c2cc0830104b09  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$clang_dir"
"$clang_dir/bin/clang" --version | tee "$out/compiler-version.txt"
grep -Fq "$clang_rev" "$out/compiler-version.txt"
"$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -Werror -std=c++20 -c "$root/scripts/verify-dart-device-header-abi.cpp" -o "$out/dart-public-header-probe.o"
"$clang_dir/bin/llvm-objdump" --macho --private-headers "$out/dart-public-header-probe.o" > "$out/dart-public-header-probe.macho.txt"
grep -Eq 'platform[[:space:]]+ios' "$out/dart-public-header-probe.macho.txt"
"$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -std=c++20 -O2 -S -emit-llvm "$evidence/public-byteorder-proof.cpp" -o "$evidence/public-byteorder-proof.ll"
python3 - "$evidence/public-byteorder-proof.ll" <<'PY'
import pathlib,re,sys
s=pathlib.Path(sys.argv[1]).read_text()
assert 'target triple = "arm64-apple-ios15.0.0"' in s
for bits in (16,32,64):
 for name in ("swap","little"):
    a=re.search(r"(?ms)^define[^\n]*@public_"+name+str(bits)+r"\([^\n]*\) [^\n]*\{\n(.*?)^\}",s)
    b=re.search(r"(?ms)^define[^\n]*@fallback_"+name+str(bits)+r"\([^\n]*\) [^\n]*\{\n(.*?)^\}",s)
    assert a and b and a.group(1)==b.group(1),(bits,name)
 print("ACTUAL_OLDER_PUBLIC_BYTEORDER_BODY_EQUIVALENT",bits,flush=True)
PY

# Reuse the exact output of the genuine retained older GN Perfetto buildflags action.
# No regeneration of the broad GN graph or unrelated source objects.
build="$src/out/ios_release";mkdir -p "$build/gen"
target=gen/flutter/third_party/dart/third_party/perfetto/src/build_config/perfetto_build_flags.h
rsp=__flutter_third_party_dart_third_party_perfetto_src_gn_gen_buildflags___build_toolchain_mac_ios_clang_arm__rule.rsp
perf="$dart_dir/third_party/perfetto/src"
test "$(git -C "$perf" rev-parse HEAD)" = 13ce0c9e13b0940d2476cd0cff2301708a9a2e2b
test "$(git hash-object "$dart_dir/third_party/perfetto/protos/perfetto/trace/trace_packet.pbzero.h")" = 372c9d0056a922fcb6b258ef166db7aace750d0b
echo "3023a525281d70433656603901a3b9ef4a8e02ea408d165f2dbab22d56ac932f  $plan/perfetto-build-flags.exact.rsp" | sha256sum -c
echo "bfb37fb4c31ea89124203d9228093c99953daba098c06200f68e0f868296b9a2  $plan/perfetto_build_flags.h" | sha256sum -c
mkdir -p "$build/$(dirname "$target")"
cp "$plan/perfetto-build-flags.exact.rsp" "$build/$rsp"
(cd "$build"; /usr/bin/python3 ../../flutter/third_party/dart/third_party/perfetto/src/gn/write_buildflag_header.py --out "$target" --rsp "$rsp")
cmp "$build/$target" "$plan/perfetto_build_flags.h"
cp "$build/$target" "$out/perfetto_build_flags.h"
cp "$build/$rsp" "$out/perfetto-build-flags.exact.rsp"
# Narrow source include-only changes from the existing pinned lab patch.
# Original old exact blobs and new blobs independently computed and verified.
test "$(git hash-object "$dart_dir/runtime/vm/os_thread_macos.cc")" = efc84b69d8ec406316f7050bcd5bdb41a514c46a
test "$(git hash-object "$dart_dir/runtime/vm/virtual_memory_posix.cc")" = 823c44ce48aaa5c44ef6f462c9b33e479bd64211
sed -n '/^--- a\/runtime\/vm\/os_thread_macos.cc$/,$p' "$root/patches/dart-runtime-ios-port.patch" > "$out/exact-source-include-port.patch"
git -C "$dart_dir" apply --check "$out/exact-source-include-port.patch"
git -C "$dart_dir" apply "$out/exact-source-include-port.patch"
test "$(git hash-object "$dart_dir/runtime/vm/os_thread_macos.cc")" = ea81daddfb047c21a59ddb0401d8c277a42fc3de
test "$(git hash-object "$dart_dir/runtime/vm/virtual_memory_posix.cc")" = 4b7ad7c94ab3e1365c6e04f5296e558dad119608
python3 - "$dart_dir" "$out" <<'PY'
import pathlib,subprocess,hashlib,json,re,sys
base,out=map(pathlib.Path,sys.argv[1:]); receipts=[]
expected={"os_thread_macos.cc":[(b"#include <mach/mach_traps.h>   // NOLINT\n",b""),(b"#include <sys/errno.h>         // NOLINT",b"#include <errno.h>             // NOLINT")],"virtual_memory_posix.cc":[(b"#include <sys/syscall.h>",b"#if !defined(DART_HOST_OS_MACOS)\n#include <sys/syscall.h>\n#endif")]}
for name,edits in expected.items():
 path="runtime/vm/"+name; original=subprocess.check_output(["git","-C",str(base),"show","HEAD:"+path]); rebuilt=original
 for old,new in edits:
  assert rebuilt.count(old)==1;rebuilt=rebuilt.replace(old,new)
 actual=(base/path).read_bytes();assert rebuilt==actual
 if name=="virtual_memory_posix.cc":
  # No syscall invocation or syscall number is used in the original source.
  body=re.sub(rb'/\*.*?\*/|//[^\n]*',b'',original,flags=re.S)
  body=re.sub(rb'(?m)^\s*#include[^\n]*$',b'',body)
  assert not re.search(rb'\bsyscall\s*\(|\bSYS_[A-Z_0-9]+\b',body)
 receipts.append({"source":path,"original_sha256":hashlib.sha256(original).hexdigest(),"ported_sha256":hashlib.sha256(actual).hexdigest(),"only_exact_include_lines_changed":True})
(out/"actual-source-include-port-receipt.json").write_text(json.dumps(receipts,indent=2)+"\n")
PY
test "$(git -C "$dart_dir" diff --name-only | sort)" = "$(printf '%s\n' runtime/platform/utils_macos.h runtime/vm/os_thread_macos.cc runtime/vm/virtual_memory_posix.cc)"
git -C "$dart_dir" diff > "$out/source-header-and-include-port.diff"
rc=0
python3 "$root/engine-3479-dart-vm-root98-128-packed/compile.py" "$checkout" "$build" "$clang_dir/bin" "$plan" "$out" || rc=$?
if test -s "$out/dart-vm-root98-128-packed-provenance.json"; then
  python3 "$root/engine-3479-dart-vm-root98-128-packed/pack-verified.py" "$out" dart-vm-root98-128-packed
fi
exit "$rc"
