#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-3479-pure-linux"
out="$root/lab-output/engine-3479-absl-retry3"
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
python3 "$root/engine-3479-absl-retry3/fetch-deps.py" "$checkout" "$out"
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
# Only the three measured public C/CF declaration gaps.
mkdir -p "$out/public-cf-evidence"
while read -r name blob; do
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/apple-oss-distributions/CF/dc54c6bb1c1e5e0b9486c1d26dd5bef110b20bf3/$name" -o "$out/public-cf-evidence/$name"
  test "$(git hash-object "$out/public-cf-evidence/$name")" = "$blob"
done <<'CFEVIDENCE'
CFString.h 9aaa942f2609bdb061fb3096f9d6531716a057be
CFBase.h aaca68ba7a1beaa6e6f1672b11a6f43cb7eda83a
CFEVIDENCE
test "$(git hash-object "$root/engine-3479-absl-retry3/adapt-cf.py")" = f7a75fbfab019990bba60331edb964853eae1a05
python3 "$root/engine-3479-absl-retry3/adapt-cf.py" "$sdk" "$out"
mkdir -p "$out/public-pthread"
while read -r name blob; do
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/apple-oss-distributions/libpthread/42d026df5b07825070f60134b980a1ec2552dfee/include/pthread/$name" -o "$out/public-pthread/$name"
  test "$(git hash-object "$out/public-pthread/$name")" = "$blob"
done <<'PTEVIDENCE'
pthread.h 5cc8ada7844753fbc53cb9a1b367f902acb0b676
sched.h 2ef6e2b8ab7c1a2ad0b52b341eba4f8f783fddb1
pthread_impl.h 35d32d30216b423282d98aa481c0b54f8e5d9d0d
PTEVIDENCE
python3 - "$sdk" "$out" <<'PY'
import pathlib,sys,re,difflib
sdk,out=map(pathlib.Path,sys.argv[1:]);proof=out/"public-pthread"
actual=(proof/"pthread.h").read_text()
assert re.search(r"int pthread_getschedparam\(pthread_t\s*, int \* _Nullable __restrict,\s*struct sched_param \* _Nullable __restrict\);",actual)
assert re.search(r"int pthread_cond_timedwait_relative_np\(pthread_cond_t \*, pthread_mutex_t \*,\s*const struct timespec \* _Nullable\);",actual)
sched=(proof/"sched.h").read_text();impl=(proof/"pthread_impl.h").read_text()
assert re.search(r"struct sched_param \{ int sched_priority;\s*char __opaque\[__SCHED_PARAM_SIZE__\]; \};",sched)
assert re.search(r"#define __SCHED_PARAM_SIZE__\s+4",impl)
p=sdk/"usr/include/pthread.h"
before=p.read_text(); assert before.count("__END_DECLS")==1 and "pthread_cond_timedwait_relative_np(" not in before and "pthread_getschedparam(" not in before
after=before
if "#include <sched.h>" not in after:
 assert after.count("#include <time.h>")==1
 after=after.replace("#include <time.h>","#include <time.h>\n#include <sched.h>",1)
after=after.replace("__END_DECLS","// Exact public C declarations from pinned libpthread headers, nullability omitted only.\nint pthread_getschedparam(pthread_t, int *, struct sched_param *);\nint pthread_cond_timedwait_relative_np(pthread_cond_t *, pthread_mutex_t *, const struct timespec *);\n__END_DECLS",1)
p.write_text(after)
(out/"pthread-public-only.patch").write_text("".join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile="a/pthread.h",tofile="b/pthread.h")))
PY
clang_rev=80743bd43fd5b38fedc503308e7a652e23d3ec93
clang_dir="$src/flutter/buildtools/linux-x64/clang"
mkdir -p "$clang_dir"
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:$clang_rev" -o "$work/clang.zip"
echo "2cb1c9337ce93fc48c245377e786975873b72684870c576109c2cc0830104b09  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$clang_dir"
"$clang_dir/bin/clang" --version | tee "$out/compiler-version.txt"
grep -Fq "$clang_rev" "$out/compiler-version.txt"
cat > "$out/absl-public-abi.cpp" <<'CPP'
#include <pthread.h>
#include <sched.h>
#include <stddef.h>
#include <CoreFoundation/CoreFoundation.h>
static_assert(sizeof(sched_param)==8 && alignof(sched_param)==4 && offsetof(sched_param,sched_priority)==0);
static_assert(kCFStringEncodingUTF8==0x08000100);
int check_abi(pthread_t p, int* policy, sched_param* param, pthread_cond_t* c, pthread_mutex_t* m, timespec* t, CFStringRef str, char* buf) {
 return pthread_getschedparam(p,policy,param)+pthread_cond_timedwait_relative_np(c,m,t)+(int)CFStringGetMaximumSizeForEncoding(1,kCFStringEncodingUTF8)+(int)CFStringGetCString(str,buf,16,kCFStringEncodingUTF8);
}
CPP
"$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -Werror -nostdinc++ -std=c++20 -c "$out/absl-public-abi.cpp" -o "$out/absl-public-abi.o"
"$clang_dir/bin/llvm-nm" --undefined-only --format=posix "$out/absl-public-abi.o" > "$out/absl-public-abi.symbols"
python3 - "$out/absl-public-abi.symbols" <<'PY'
import pathlib,sys
names={x.split()[0] for x in pathlib.Path(sys.argv[1]).read_text().splitlines() if x.split()}
assert {"_pthread_getschedparam","_pthread_cond_timedwait_relative_np","_CFStringGetMaximumSizeForEncoding","_CFStringGetCString"}<=names,names
PY
build="$src/out/ios_release";mkdir -p "$build/gen"
git -C "$src/third_party/abseil-cpp" diff --exit-code
python3 "$root/engine-3479-absl-retry3/compile.py" "$checkout" "$build" "$clang_dir/bin" "$plan" "$out"
