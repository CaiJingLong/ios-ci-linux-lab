#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-3479-pure-linux"
out="$root/lab-output/engine-3479-dart-os-macos-native-only"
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
test "$(git -C "$dart_dir" diff --name-only)" = runtime/platform/utils_macos.h
# Source-backed declaration evidence for this genuine original old OS TU. No Apple SDK.
os_evidence="$out/public-os-evidence"; mkdir -p "$os_evidence"
while read -r source dest sha; do
  curl -fLsS --retry 2 --max-time 100 "https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/$source" -o "$os_evidence/$dest"
  echo "$sha  $os_evidence/$dest" | sha256sum -c
done <<'PUBLIC'
osfmk/mach/task_info.h task_info.xnu.h 1c09d3ff0bb37b4c17da286f011c8ceb61962f610bd1304688bec4b90c556b81
osfmk/mach/task.defs task.xnu.defs f5c7269165d61c377164ee322da38a56493cdfc165bd16b1dc0706b9aff16ad7
osfmk/mach/vm_map.defs vm_map.xnu.defs 26c00af574aa05dfa5d1b42332305a260f8e3b4e8d255646b0e6edecfd610d39
libsyscall/mach/mach/mach_init.h mach_init.xnu.h c833855224de5646a449c08eda220a1c10521a36ebdaa184d0e69f5655cba53b
libsyscall/mach/mach/mach_error.h mach_error.xnu.h 9a59bf63a1d9597cd3b9bf4ac66cb470b22503b4d3206b0e7c252df2b9df610d
osfmk/mach/arm/vm_types.h vm_types.xnu.h b2deb6cfadc2972a42f698b1822393d240f96c1f91426f4f087e0cffc367225d
osfmk/mach/time_value.h time_value.xnu.h b11b0606d2f5f44bd0fa1728928ff6dd301b42d67d5ab2c035a84be85f1f7b21
EXTERNAL_HEADERS/mach-o/loader.h loader.xnu.h 8780a1e622375833b563f488bc820422c2fb5b8727bb8df8ceaa73ab6f0f88e3
bsd/sys/time.h time.xnu.h 863406e0dbf0b08d6bf8558026207496e292c4c3698f0a85da6706316e6a1ba5
bsd/sys/_types/_timeval.h timeval.xnu.h f723018fec267200e915777897515b5d7ed20901bcb294873f94b1d835f9ae45
PUBLIC
curl -fLsS --retry 2 --max-time 100 https://raw.githubusercontent.com/apple-oss-distributions/Libc/71bbe350ab79eef58113991d817ccc6165061a64/include/_time.h -o "$os_evidence/clock.public.h"
test "$(git hash-object "$os_evidence/clock.public.h")" = d4f7657c1120e6898602dc9dd7fc0cb7e7bbd3b6
python3 - "$sdk" "$os_evidence" <<'PY'
import pathlib,re,hashlib,difflib,sys
sdk,p=map(pathlib.Path,sys.argv[1:])
read=lambda name:(p/name).read_text()
src=read("task_info.xnu.h")
assert "#pragma pack(push, 4)" in src and re.search(r"#define\s+MACH_TASK_BASIC_INFO\s+20\b",src)
m=re.search(r"struct mach_task_basic_info\s*\{(.*?)\};",src,re.S);assert m
fields=[tuple(x.split()) for x in re.sub(r"/\*.*?\*/","",m.group(1),flags=re.S).split(";") if x.strip()]
base=(sdk/"usr/include/mach/task_info.h").read_text()
m=re.search(r"struct mach_task_basic_info\s*\{(.*?)\};",base,re.S);assert m
bf=[tuple(x.split()) for x in re.sub(r"/\*.*?\*/","",m.group(1),flags=re.S).split(";") if x.strip()]
assert fields==bf and "#pragma pack(push, 4)" in base
assert re.search(r"routine task_info\(\s*target_task\s*:\s*task_name_t;\s*flavor\s*:\s*task_flavor_t;\s*out\s*task_info_out\s*:\s*task_info_t, CountInOut\);",read("task.xnu.defs"))
assert re.search(r"routine vm_read_overwrite\(\s*target_task\s*:\s*vm_map_read_t;\s*address\s*:\s*vm_address_t;\s*size\s*:\s*vm_size_t;\s*data\s*:\s*vm_address_t;\s*out\s*outsize\s*:\s*vm_size_t\);",read("vm_map.xnu.defs"))
assert "#define mach_task_self() mach_task_self_" in read("mach_init.xnu.h")
assert "mach_error_string(" in read("mach_error.xnu.h")
assert re.search(r"typedef\s+uintptr_t\s+vm_size_t;",read("vm_types.xnu.h"))
assert re.search(r"typedef\s+uint64_t\s+mach_vm_size_t;",read("vm_types.xnu.h"))
clock=read("clock.public.h")
assert "CLOCK_MONOTONIC_RAW __CLOCK_AVAILABILITY = 4" in clock and "CLOCK_THREAD_CPUTIME_ID __CLOCK_AVAILABILITY = 16" in clock and "#define CLOCK_THREAD_CPUTIME_ID _CLOCK_THREAD_CPUTIME_ID" in clock
header=sdk/"usr/include/sys/time.h";old=header.read_text();decl="int gettimeofday(struct timeval *, void *);"
public=read("time.xnu.h")
assert "int     gettimeofday(struct timeval * __restrict, void * __restrict);" in public
assert "__BEGIN_DECLS" in public[:public.index("int     gettimeofday")].split("__END_DECLS")[-1]
assert old.count(decl)==1
new=old.replace(decl,"__BEGIN_DECLS\nint gettimeofday(struct timeval * __restrict, void * __restrict);\n__END_DECLS").replace("#pragma once\n","#pragma once\n#include <sys/cdefs.h>\n",1)
header.write_text(new)
(p/"gettimeofday-public-linkage.patch").write_text("".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="sys/time.h.before",tofile="sys/time.h.after")))
PY
echo "b260dc3fd7cdbb84325f50f2738b696718cde33d3e8e088d97f2f01ae2385418  $os_evidence/gettimeofday-public-linkage.patch" | sha256sum -c
cat > "$os_evidence/os-public-abi.cpp" <<'CPP'
#include <stddef.h>
#include <stdint.h>
#include <mach/mach.h>
#include <mach/clock.h>
#include <mach/mach_error.h>
#include <mach-o/loader.h>
#include <time.h>
#include <sys/time.h>
static_assert(sizeof(mach_port_t)==4 && sizeof(natural_t)==4 && sizeof(integer_t)==4 && sizeof(kern_return_t)==4);
static_assert(sizeof(vm_size_t)==8 && sizeof(vm_address_t)==8 && sizeof(mach_vm_size_t)==8 && sizeof(mach_msg_type_number_t)==4);
static_assert(MACH_TASK_BASIC_INFO==20 && MACH_TASK_BASIC_INFO_COUNT==12 && sizeof(mach_task_basic_info)==48 && alignof(mach_task_basic_info)==4);
static_assert(offsetof(mach_task_basic_info,virtual_size)==0 && offsetof(mach_task_basic_info,resident_size)==8 && offsetof(mach_task_basic_info,resident_size_max)==16);
static_assert(offsetof(mach_task_basic_info,user_time)==24 && offsetof(mach_task_basic_info,system_time)==32 && offsetof(mach_task_basic_info,policy)==40 && offsetof(mach_task_basic_info,suspend_count)==44);
static_assert(sizeof(timeval)==16 && alignof(timeval)==8 && offsetof(timeval,tv_sec)==0 && offsetof(timeval,tv_usec)==8);
static_assert(sizeof(mach_header)==28 && sizeof(mach_header_64)==32 && sizeof(load_command)==8 && sizeof(uuid_command)==24 && offsetof(uuid_command,uuid)==8);
static_assert(MH_MAGIC==0xfeedface && MH_MAGIC_64==0xfeedfacf && LC_UUID==0x1b && LC_REQ_DYLD==0x80000000);
static_assert(CLOCK_MONOTONIC_RAW==4 && CLOCK_THREAD_CPUTIME_ID==16);
extern "C" kern_return_t lab_os_task(mach_task_basic_info* info, mach_msg_type_number_t* count) { return task_info(mach_task_self(),MACH_TASK_BASIC_INFO,reinterpret_cast<task_info_t>(info),count); }
extern "C" kern_return_t lab_os_read(vm_address_t a,vm_size_t n,vm_address_t b,vm_size_t* count) { return vm_read_overwrite(mach_task_self(),a,n,b,count); }
extern "C" const char* lab_os_error(kern_return_t e) { return mach_error_string(e); }
extern "C" uint64_t lab_os_clock(timeval* t) { return gettimeofday(t,nullptr)+clock_gettime_nsec_np(CLOCK_THREAD_CPUTIME_ID); }
CPP
"$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -Werror -std=c++20 -c "$os_evidence/os-public-abi.cpp" -o "$os_evidence/os-public-abi.o"
"$clang_dir/bin/llvm-nm" --undefined-only --format=posix "$os_evidence/os-public-abi.o" | tee "$os_evidence/os-public-abi.symbols"
for sym in _task_info _vm_read_overwrite _mach_task_self_ _mach_error_string _clock_gettime_nsec_np _gettimeofday; do grep -q "^$sym " "$os_evidence/os-public-abi.symbols"; done
"$clang_dir/bin/llvm-objdump" --macho --private-headers "$os_evidence/os-public-abi.o" > "$os_evidence/os-public-abi.macho.txt"
grep -Eq 'platform[[:space:]]+ios' "$os_evidence/os-public-abi.macho.txt"
test "$(git hash-object "$dart_dir/runtime/vm/os_macos.cc")" = 727717b62df3eb0bc9c5c93174603691c0a0454b
rc=0
python3 "$root/engine-3479-dart-os-macos-native-only/compile.py" "$checkout" "$build" "$clang_dir/bin" "$plan" "$out" || rc=$?
if test -s "$out/dart-os-macos-native-only-provenance.json"; then
  test "$(git hash-object "$root/engine-3479-dart-vm-root98-128-packed/pack-verified.py")" = 98277a17f90362ea96e52ba4955c4f89994df00c
  python3 "$root/engine-3479-dart-vm-root98-128-packed/pack-verified.py" "$out" dart-os-macos-native-only
fi
exit "$rc"
