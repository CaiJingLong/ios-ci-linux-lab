#!/usr/bin/env bash
# Experimental upstream GN host-toolchain port. Never claim a successful
# full engine until the real iPhoneOS framework dylib is compiled and linked.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/engine-3479-pure-linux"
out="$root/lab-output/engine-3479-dart-lib28"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
rev=89c39edfdfae2949f6806e4a315c0c08522238b7
dart=416e33b0ffaef062a60ec966bb8c82ed2b83f128
skia=8df24be66531469e576a806749a0202ae26b8d08
gn_rev=81b24e01531ecf0eff12ec9359a555ec3944ec4e
case "$(uname -m)" in
  x86_64) host=x64; cipd=linux-amd64; gn_sha=cd330cb4f4e0d8e5c82ca3a583798ea5337fd01308952dbe227c9dd8bc51d854 ;;
  aarch64) host=arm64; cipd=linux-arm64; gn_sha=778da809d9fdf636ffe3d2572cfa3590782a12a175f3374e303aec77cb339a32 ;;
  *) exit 2 ;;
esac
echo "PHASE prepare-host-tools"
timeout --kill-after=15s 5m sudo apt-get update -qq
timeout --kill-after=15s 5m sudo apt-get install -y --no-install-recommends clang-20 llvm-20 lld-20 ninja-build
export PATH="/usr/lib/llvm-20/bin:$PATH"
export NINJA_STATUS='[%f/%t %es] '
checkout="$work/source"
git init -q "$checkout"
git -C "$checkout" remote add origin https://github.com/flutter/flutter.git
echo "PHASE fetch-engine"
timeout --kill-after=15s 5m git -C "$checkout" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin "$rev"
git -C "$checkout" sparse-checkout init --cone
timeout --kill-after=15s 5m git -C "$checkout" sparse-checkout set engine/src engine/scripts bin/internal
timeout --kill-after=15s 5m git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
hash="$("$checkout"/bin/internal/content_aware_hash.sh)"
echo "engine=$rev content_hash=$hash dart=$dart skia=$skia" | tee "$out/versions.txt"
src="$checkout/engine/src"
curl -fLsS --retry 2 --max-time 120 "https://chrome-infra-packages.appspot.com/dl/gn/gn/$cipd/+/git_revision:$gn_rev" -o "$work/gn.zip"
echo "$gn_sha  $work/gn.zip" | sha256sum -c
unzip -p "$work/gn.zip" gn > "$work/gn"
chmod +x "$work/gn"
"$work/gn" --version | tee -a "$out/versions.txt"
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$work/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $work/isim.tar.gz" | sha256sum -c
tar -xzf "$work/isim.tar.gz" -C "$work" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/isim-0.36.0-linux-x86_64/sdk"
# The path is genuine but only contains compatibility headers, not Apple's
# SDK/Swift modules or library stubs. Correct device preprocessor identity.
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.original.h"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys
p=pathlib.Path(sys.argv[1]);s=p.read_text()
for name,v in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
    import re
    s,n=re.subn(r'(?m)^#define '+name+r' [01]$',f'#define {name} {v}',s)
    assert n==1,name
p.write_text(s)
PY
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.device.h"
python3 "$root/scripts/adapt-engine-device-headers.py" "$sdk" "$out/public-headers.patch"
args="target_os=\"ios\" target_cpu=\"arm64\" dart_target_arch=\"arm64\" is_debug=false flutter_runtime_mode=\"release\" use_ios_simulator=false ios_use_simulator=false buildtools_path=\"//flutter/buildtools\" enable_unittests=false is_clang=true use_rbe=false ios_sdk_path=\"$sdk\" engine_version=\"$rev\" content_hash=\"$hash\" skia_version=\"$skia\" dart_version=\"$dart\" shell_enable_metal=true skia_use_metal=true shell_enable_gl=false skia_use_gl=false slimpeller=true skia_enable_ganesh=false skia_enable_graphite=false skia_gl_standard=\"gles\""
cd "$src"
probe() {
  local name="$1"; shift; local rc=0
  echo "PROBE_START $name at $(date -u +%FT%TZ)"
  "$@" 2>&1 | tee "$out/$name.log" || rc=$?
  printf '%s\n' "$rc" > "$out/$name.exit"
  echo "PROBE $name exit=$rc"
}
# Control: exact upstream code, same arguments as the patched experiment.
: # Prior exact vanilla control already retained.
patch="$root/patches/flutter-engine-linux-host-gn.patch"
git -C "$checkout" apply --check --directory=engine/src "$patch"
git -C "$checkout" apply --directory=engine/src "$patch"
cp "$patch" "$out/applied.patch"
git -C "$checkout" diff --stat
# No fake gclient files: these are the two exact pinned Flutter DEPS defaults.
python3 - "$checkout/DEPS" <<'PY'
import ast,sys
t=ast.parse(open(sys.argv[1]).read())
a={n.targets[0].id:n.value for n in t.body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
v={k.value:x.value for k,x in zip(a['vars'].keys,a['vars'].values) if isinstance(k,ast.Constant) and isinstance(x,ast.Constant)}
assert ast.literal_eval(a['gclient_gn_args'])==['checkout_llvm','build_devtools_from_sources']
assert v['checkout_llvm'] is False and v['build_devtools_from_sources'] is False
PY
# Install the exact upstream Linux host sysroot (not an Apple target SDK).
echo "PHASE install-upstream-linux-sysroot"
timeout --kill-after=15s 5m python3 "$src/build/linux/sysroot_scripts/install-sysroot.py" --arch="$host"
# Census only. Materialize dependency trees only as needed by GN, not a full build.
for i in $(seq 1 45); do
  probe "gn-$i" "$work/gn" gen out/ios_release --script-executable="$(command -v python3)" --check --args="$args"
  if [ "$(cat "$out/gn-$i.exit")" = 0 ]; then break; fi
  python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/gn-$i.log" "$checkout/DEPS" | tee "$out/gn-fetch-$i.log"
  # This older Dart pin reads Flutter's generated gclient argument file.
  # Recreate precisely the DEPS-declared defaults (gclient's normal generated
  # output), only once the pinned Dart checkout exists. No guessed GN args.
  if [ -d "$src/flutter/third_party/dart/.git" ] && [ ! -e "$src/flutter/third_party/dart/build/config/gclient_args.gni" ]; then
    python3 - "$checkout" "$out" <<'PY'
import ast,pathlib,sys,subprocess
root,out=map(pathlib.Path,sys.argv[1:]);dep=root/"DEPS"
tree=ast.parse(dep.read_text())
a={n.targets[0].id:n.value for n in tree.body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
names=ast.literal_eval(a["gclient_gn_args"])
path=ast.literal_eval(a["gclient_gn_args_file"])
vals={k.value:v.value for k,v in zip(a["vars"].keys,a["vars"].values) if isinstance(k,ast.Constant) and isinstance(v,ast.Constant)}
assert path=="engine/src/flutter/third_party/dart/build/config/gclient_args.gni"
assert names==["checkout_llvm","build_devtools_from_sources"] and all(vals[name] is False for name in names)
dart=root/"engine/src/flutter/third_party/dart"
assert subprocess.check_output(["git","-C",str(dart),"rev-parse","HEAD"],text=True).strip()=="416e33b0ffaef062a60ec966bb8c82ed2b83f128"
dest=root/path
assert not dest.exists() and not subprocess.run(["git","-C",str(dart),"ls-files","--error-unmatch","build/config/gclient_args.gni"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
body="# Generated from the exact Flutter DEPS gclient_gn_args defaults.\n"+"".join(name+" = "+str(vals[name]).lower()+"\n" for name in names)
dest.write_text(body)
(out/"gclient_args.generated.gni").write_text(body)
print("GENERATED_EXACT_GCLIENT_DEFAULTS",path,flush=True)
PY
  fi
  if [ -d "$src/flutter/third_party/vulkan-deps/.git" ] && [ ! -f "$out/recursive-vulkan-pins.json" ]; then
    python3 "$root/engine-3479-pure-linux/populate-vulkan-deps.py" "$src" "$out"
  fi
done
test "$(cat "$out/gn-$i.exit")" = 0
echo GN_HOST_PORT_GRAPH_GENERATED_NO_BUILD > "$out/status.txt"
# The Flutter DEPS pins a distinct clang distribution for this engine revision.
clang_rev=80743bd43fd5b38fedc503308e7a652e23d3ec93
clang_dir="$src/flutter/buildtools/linux-$host/clang"
mkdir -p "$clang_dir"
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/$cipd/+/git_revision:$clang_rev" -o "$work/clang.zip"
echo "2cb1c9337ce93fc48c245377e786975873b72684870c576109c2cc0830104b09  $work/clang.zip" | sha256sum -c
sha256sum "$work/clang.zip" | tee "$out/clang-archive-sha.txt"
unzip -q "$work/clang.zip" -d "$clang_dir"
"$clang_dir/bin/clang" --version | tee -a "$out/versions.txt"
probe gn-exact-clang "$work/gn" gen out/ios_release --script-executable="$(command -v python3)" --check --args="$args linux_ios_clang_dir=\"$clang_dir/bin\""
test "$(cat "$out/gn-exact-clang.exit")" = 0
build="$src/out/ios_release"

plan="$RUNNER_TEMP/engine-3479-verified-plan"
cmp "$checkout/DEPS" "$plan/DEPS.original"
cmp "$out/public-headers.patch" "$plan/public-headers.patch"
cmp "$out/TargetConditionals.device.h" "$plan/TargetConditionals.device.h"
test "$(sha256sum "$clang_dir/bin/clang" | cut -d' ' -f1)" = a50ded9e62bb90048748f46106e31bf57f3e5262c5ab93134db9d8f082e89c4b
# Preserve the missing generated upstream Perfetto configuration as an independently reusable artifact.
ninja -C "$build" -t commands libFlutter.dylib > "$out/replayed-ninja-commands.txt"
python3 - "$plan/ninja-commands.txt" "$out/replayed-ninja-commands.txt" "$work" <<'PY'
import pathlib,sys,re
prior,actual=map(pathlib.Path,sys.argv[1:3])
old="/home/runner/work/_temp/engine-3479-pure-linux"
a=actual.read_text().replace(sys.argv[3],old)
x=prior.read_text().splitlines();y=a.splitlines()
assert len(x)==len(y)==5015
changed=[]
for i,(p,q) in enumerate(zip(x,y)):
 if p==q:continue
 assert ' /usr/bin/python3 ../../build/toolchain/darwin/swiftc.py --module-name InternalFlutterSwift' in p and ' /usr/bin/python3 ../../build/toolchain/darwin/swiftc.py --module-name InternalFlutterSwift' in q
 def norm(l):return re.sub(r'^TOOL_VERSION=(\d+) JSON_VERSION=\1 ', 'TOOL_VERSION=<generated-epoch> JSON_VERSION=<generated-epoch> ',l)
 assert norm(p)==norm(q),(i,p,q)
 changed.append(i)
assert len(changed)==2,changed
print("EXACT_OLDER_GRAPH_COMMAND_REPLAY_MATCH except two generated Swift epoch fields; no Swift targets compiled",changed)
PY
dart_dir="$src/flutter/third_party/dart"
perf="$dart_dir/third_party/perfetto/src"
test "$(git -C "$dart_dir" rev-parse HEAD)" = 416e33b0ffaef062a60ec966bb8c82ed2b83f128
test "$(git -C "$perf" rev-parse HEAD)" = 13ce0c9e13b0940d2476cd0cff2301708a9a2e2b
for pair in "flutter/third_party/dart runtime third_party/perfetto" "flutter/third_party/dart/third_party/perfetto/src include gn" "flutter/third_party/libcxx include" "flutter/third_party/libcxxabi include"; do
  read -r -a a <<< "$pair"; d="$src/${a[0]}"
  if git -C "$d" config --bool core.sparseCheckout | grep -qx true; then
    timeout 180 git -C "$d" sparse-checkout add "${a[@]:1}"
  fi
done
test "$(git hash-object "$dart_dir/third_party/perfetto/protos/perfetto/trace/trace_packet.pbzero.h")" = 372c9d0056a922fcb6b258ef166db7aace750d0b
test "$(git hash-object "$perf/gn/BUILD.gn")" = bb01ea1fd0ace705b5f897b478eeffb28583b0ad
test "$(git hash-object "$perf/gn/perfetto.gni")" = ecc7252cedbca264f419592eb61153b4d09c4920
test "$(git hash-object "$src/build_overrides/build.gni")" = 516b64ea80a8e57a809a19a9f9007a4801c67608
target=gen/flutter/third_party/dart/third_party/perfetto/src/build_config/perfetto_build_flags.h
ninja -C "$build" -t commands "$target" > "$out/perfetto-exact-flag-command.txt"
grep -Fq 'write_buildflag_header.py --out gen/flutter/third_party/dart/third_party/perfetto/src/build_config/perfetto_build_flags.h' "$out/perfetto-exact-flag-command.txt"
timeout 60 ninja -d keeprsp -C "$build" "$target"
rsp=__flutter_third_party_dart_third_party_perfetto_src_gn_gen_buildflags___build_toolchain_mac_ios_clang_arm__rule.rsp
test -s "$build/$rsp"
mkdir -p "$out/retained-generated/$(dirname "$target")"
cp "$build/$target" "$out/retained-generated/$target"
cp "$build/$rsp" "$out/perfetto-build-flags.exact.rsp"
sha256sum "$out/retained-generated/$target" "$out/perfetto-build-flags.exact.rsp" > "$out/perfetto-buildflags-sha256.txt"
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
test "$(git hash-object "$root/engine-3479-dart-lib28/prove-byteorder.py")" = 4c34ea18f704a42934485612f0f1bdc57a2f196c
python3 "$root/engine-3479-dart-lib28/prove-byteorder.py" "$evidence" "$sdk" "$dart_dir"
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
test "$(git -C "$dart_dir" diff --name-only)" = runtime/platform/utils_macos.h
python3 "$root/engine-3479-dart-lib28/compile.py" "$checkout" "$build" "$clang_dir/bin" "$plan" "$out"
