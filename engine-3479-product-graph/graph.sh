#!/usr/bin/env bash
# Experimental upstream GN host-toolchain port. Never claim a successful
# full engine until the real iPhoneOS framework dylib is compiled and linked.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/engine-3479-pure-linux"
out="$root/lab-output/engine-3479-product-graph"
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
probe vanilla "$work/gn" gen out/vanilla --script-executable="$(command -v python3)" --check --args="$args"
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
# Both profiles are generated from exact pinned source and toolchain in same build
# directory, without compiling any old profile objects. This is a graph delta,
# not a claim that old artifacts with unchanged command lines are safe to reuse.
snapshot() {
  local dir="$1";mkdir -p "$dir"
  cp "$build/args.gn" "$dir/actual-args.gn"
  "$work/gn" desc "$build" //flutter/shell/platform/darwin/ios:flutter_framework deps --all --script-executable="$(command -v python3)" > "$dir/framework-dependencies.txt"
  "$work/gn" args "$build" --script-executable="$(command -v python3)" --list=dart_runtime_mode --short > "$dir/dart-runtime-mode.txt"
  "$work/gn" args "$build" --script-executable="$(command -v python3)" --list=dart_lib_export_symbols --short > "$dir/dart-lib-export-symbols.txt"
  "$work/gn" args "$build" --script-executable="$(command -v python3)" --list=dart_component_kind --short > "$dir/dart-component-kind.txt"
  "$work/gn" args "$build" --script-executable="$(command -v python3)" --list=dart_support_perfetto --short > "$dir/dart-support-perfetto.txt"
  ninja -C "$build" -t query libFlutter.dylib > "$dir/link-query.txt"
  ninja -C "$build" -t commands -s libFlutter.dylib > "$dir/link-command.txt"
  ninja -C "$build" -t commands libFlutter.dylib > "$dir/ninja-commands.txt"
  python3 "$root/engine-3479-pure-linux/audit.py" "$build" "$dir"
}
snapshot "$out/develop"
# Fail closed before corrected generation if regenerated baseline does not exactly
# reproduce original historical census and actual old linked input order.
python3 "$root/engine-3479-product-graph/compare.py" baseline "$out/develop" "$RUNNER_TEMP/old-census.zip" "$work" "$out"
product_args="$args linux_ios_clang_dir=\"$clang_dir/bin\" dart_runtime_mode=\"release\" dart_lib_export_symbols=false dart_component_kind=\"static_library\""
for j in $(seq 1 12); do
  probe "gn-product-$j" "$work/gn" gen out/ios_release --script-executable="$(command -v python3)" --check --args="$product_args"
  if [ "$(cat "$out/gn-product-$j.exit")" = 0 ]; then break; fi
  python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/gn-product-$j.log" "$checkout/DEPS" | tee "$out/gn-product-fetch-$j.log"
done
test "$(cat "$out/gn-product-$j.exit")" = 0
snapshot "$out/product"
python3 "$root/engine-3479-product-graph/compare.py" delta "$out/develop" "$out/product" "$work" "$out"
echo PRODUCT_GRAPH_DELTA_VERIFIED > "$out/status.txt"
# Probe first two real GN AOT VM target objects on corrected graph only.
# No old ABI objects are downloaded or reused; no link or full build.
python3 "$root/scripts/adapt-dart-device-headers.py" "$sdk" "$out/dart-public-headers.patch"
dart_src="$src/flutter/third_party/dart"
git -C "$dart_src" rev-parse HEAD | tee "$out/dart-pin.txt"
# Preserve source SHA, exact command and failure logs even if target dependencies
# still need more public header adaptations. Do not suppress diagnostics.
for name in class_table dart; do
  target="obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.$name.o"
  test ! -f "$build/$target"
  sha256sum "$dart_src/runtime/vm/$name.cc" > "$out/$name.source.sha256"
  ninja -C "$build" -t commands -s "$target" > "$out/$name.product-command.txt"
  grep -F -- '-DPRODUCT' "$out/$name.product-command.txt"
  if grep -Eq -- '-D(DART_SHARED_LIB|SUPPORT_PERFETTO)( |$)' "$out/$name.product-command.txt"; then
     echo "unexpected product VM flag";exit 1
  fi
  ninja -C "$build" -n "$target" > "$out/$name.dry-run.txt"
  lines=$(wc -l < "$out/$name.dry-run.txt")
  if [ "$lines" -gt 120 ]; then
    echo "Refusing unbounded probe dependency closure: $lines lines" | tee "$out/$name.probe-blocked.txt"
    continue
  fi
  probe "$name-product-compile" timeout --kill-after=15s 8m ninja -C "$build" -j2 "$target"
  if [ "$(cat "$out/$name-product-compile.exit")" != 0 ]; then continue; fi
  test -s "$build/$target"
  cp "$build/$target" "$out/$name.product.o"
  sha256sum "$out/$name.product.o" > "$out/$name.product.sha256"
  "$clang_dir/bin/llvm-nm" "$out/$name.product.o" > "$out/$name.product.symbols.txt"
  "$clang_dir/bin/llvm-dis" "$out/$name.product.o" -o "$out/$name.product.ll"
  grep -E '^target triple = "arm64-apple-ios' "$out/$name.product.ll"
  if [ "$name" = class_table ]; then
    if grep -F 'AllocationProfilePrintJSON' "$out/$name.product.symbols.txt"; then exit 1; fi
  else
    python3 "$root/engine-3479-product-graph/verify_features.py" "$out/$name.product.ll" "$out/$name.features.json"
  fi
  # Large raw IR debug text is not retained, only exact hash and extracted proof.
  sha256sum "$out/$name.product.ll" > "$out/$name.product.ll.sha256"
  rm "$out/$name.product.ll"
done
if [ -f "$out/dart.features.json" ] && [ -f "$out/class_table.product.o" ]; then
  echo PRODUCT_TWO_OBJECTS_AND_FEATURES_VERIFIED_NO_LINK > "$out/status.txt"
else
  echo PRODUCT_GRAPH_VERIFIED_OBJECT_PROBE_INCOMPLETE_NO_LINK > "$out/status.txt"
  exit 1
fi
