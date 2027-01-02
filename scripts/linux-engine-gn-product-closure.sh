#!/usr/bin/env bash
# Experimental upstream GN host-toolchain port. Never claim a successful
# full engine until the real iPhoneOS framework dylib is compiled and linked.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/engine-gn-port"
out="$root/lab-output/engine-3503-product-closure-r1"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
rev=95122026668d749d712dbdb069255e7385e5029f
dart=a1c36d80a694895d4174b7229251261d7d524d2d
skia=0e5d8d1be81b22f5529a41cf4810dd89b63527ba
gn_rev=81b24e01531ecf0eff12ec9359a555ec3944ec4e
case "$(uname -m)" in
  x86_64) host=x64; cipd=linux-amd64; gn_sha=cd330cb4f4e0d8e5c82ca3a583798ea5337fd01308952dbe227c9dd8bc51d854 ;;
  aarch64) echo "This first bounded proof is x86_64 runner only"; exit 2; host=arm64; cipd=linux-arm64; gn_sha=778da809d9fdf636ffe3d2572cfa3590782a12a175f3374e303aec77cb339a32 ;;
  *) exit 2 ;;
esac
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends clang-20 llvm-20 lld-20 ninja-build
export PATH="/usr/lib/llvm-20/bin:$PATH"
checkout="$work/source"
git init -q "$checkout"
git -C "$checkout" remote add origin https://github.com/flutter/flutter.git
git -C "$checkout" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin "$rev"
git -C "$checkout" sparse-checkout init --cone
git -C "$checkout" sparse-checkout set engine/src engine/scripts bin/internal
git -C "$checkout" checkout --detach FETCH_HEAD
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
args="target_os=\"ios\" target_cpu=\"arm64\" dart_target_arch=\"arm64\" is_debug=false flutter_runtime_mode=\"release\" dart_runtime_mode=\"release\" dart_lib_export_symbols=false use_ios_simulator=false ios_use_simulator=false buildtools_path=\"//flutter/buildtools\" enable_unittests=false is_clang=true use_rbe=false ios_sdk_path=\"$sdk\" engine_version=\"$rev\" content_hash=\"$hash\" skia_version=\"$skia\" dart_version=\"$dart\" shell_enable_metal=true skia_use_metal=true shell_enable_gl=false skia_use_gl=false slimpeller=true skia_enable_ganesh=false skia_enable_graphite=false skia_gl_standard=\"gles\""
cd "$src"
probe() {
  local name="$1"; shift; local rc=0
  "$@" > "$out/$name.log" 2>&1 || rc=$?
  cat "$out/$name.log"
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
python3 "$src/build/linux/sysroot_scripts/install-sysroot.py" --arch="$host"
for i in $(seq 1 35); do
  df -h "$work"
  probe "gn-$i" "$work/gn" gen out/ios_release --script-executable="$(command -v python3)" --check --args="$args"
  if [ "$(cat "$out/gn-$i.exit")" = 0 ]; then
    echo FULL_GN_GRAPH_GENERATED > "$out/status.txt"
    cp out/ios_release/args.gn "$out/actual-args.gn"
    "$work/gn" desc out/ios_release //flutter/shell/platform/darwin/ios:flutter_framework deps --all --script-executable="$(command -v python3)" > "$out/framework-dependencies.txt"
    grep -n -m1 '^build flutter_framework:' out/ios_release/build.ninja | tee "$out/ninja-target.txt"
    # Source dependencies were sparse while discovering the graph; now
    # materialize their actual tracked trees before starting compilation.
    while IFS= read -r -d '' gitdir; do
      d="${gitdir%/.git}"
      if git -C "$d" config --bool core.sparseCheckout | grep -qx true; then
        git -C "$d" sparse-checkout disable
      fi
    done < <(find "$src" -type d -name .git -prune -print0)
    df -h "$work"

    # Build with the exact Linux host Clang toolchain from Flutter's DEPS.
    clang_rev=07d67299a15ce03b053736e2d31a668ee0576987
    clang_dir="$src/flutter/buildtools/linux-$host/clang"
    mkdir -p "$clang_dir"
    curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/$cipd/+/git_revision:$clang_rev" -o "$work/clang.zip"
    echo "6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3  $work/clang.zip" | sha256sum -c
    sha256sum "$work/clang.zip" | tee "$out/clang-archive-sha.txt"
    unzip -q "$work/clang.zip" -d "$clang_dir"
    "$clang_dir/bin/clang" --version | tee -a "$out/versions.txt"
    probe gn-exact-clang "$work/gn" gen out/ios_release --script-executable="$(command -v python3)" --check --args="$args linux_ios_clang_dir=\"$clang_dir/bin\""
    test "$(cat "$out/gn-exact-clang.exit")" = 0


    proof="$root/engine-3503-product-closure-r1"
    config="$proof/product-closure-config.json"
    cp out/ios_release/args.gn "$out/product-args.gn"
    ninja -C out/ios_release -t commands flutter_framework > "$out/product-framework-commands.txt"
    ninja -C out/ios_release -t commands libdart_aotruntime > "$out/product-dart-commands.txt"
    # The prior real PRODUCT graph is immutable and independently restored.
    # Exact file bytes require a genuinely matching source/toolchain/argv.
    python3 "$proof/closure_receipt.py" preflight "$config" "$out"
    curl -fLsS --retry 2 --max-time 120 https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-pure-linux-build-cache-r1/current-cache-canonical-target-map.json -o "$out/historical-canonical-map.json"
    echo "effe7dcdb92872aafb3d3e32c31eee9443091bd7e3a55611aed30fb1cdbf9d1d  $out/historical-canonical-map.json" | sha256sum -c
    # Fresh actual Ninja solink edge, RSP expansion and all six archive
    # member orders; no link or shader work is performed.
    probe product-rsp python3 "$proof/fresh_rsp.py" out/ios_release "$out" "$out/historical-canonical-map.json" "$config"
    # The scoped compiler proof remains independently useful even if link-order
    # introspection fails. Never accept a final framework without a green RSP gate.
    if [ "$(cat "$out/product-rsp.exit")" = 0 ]; then
      echo PRODUCT_FRESH_GN_RSP_VERIFIED_NO_LINK > "$out/status.txt"
    else
      echo PRODUCT_FRESH_GN_RSP_DIAGNOSTIC_FAILED_NO_LINK > "$out/status.txt"
    fi
    python3 "$root/scripts/adapt-dart-device-headers.py" "$sdk" "$out/dart-public-headers.patch"
    "$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -Werror -std=c++20 -c "$root/scripts/verify-dart-device-header-abi.cpp" -o "$out/dart-public-header-probe.o"
    dart_dir="$src/flutter/third_party/dart"
    test "$(git -C "$dart_dir" rev-parse HEAD)" = "$dart"
    dart_patch="$root/patches/dart-runtime-ios-port.patch"
    git -C "$dart_dir" apply --check "$dart_patch"
    git -C "$dart_dir" apply "$dart_patch"
    cp "$dart_patch" "$out/dart-runtime-ios-port.patch"
    dart_label=//flutter/third_party/dart/runtime:libdart_aotruntime
    "$work/gn" desc out/ios_release "$dart_label" --script-executable="$(command -v python3)" > "$out/dart-aot-gn-description.txt"
    "$work/gn" desc out/ios_release "$dart_label" deps --all --script-executable="$(command -v python3)" > "$out/dart-aot-dependencies.txt"
    ninja -C out/ios_release -t query libdart_aotruntime > "$out/dart-aot-ninja-target.txt"
    for j in $(seq 1 25); do
      probe "product-closure-dry-$j" ninja -C out/ios_release -n libdart_aotruntime
      if [ "$(cat "$out/product-closure-dry-$j.exit")" = 0 ]; then break; fi
      if ! python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/product-closure-dry-$j.log" "$checkout/DEPS"; then break; fi
    done
    cp "$out/product-dart-commands.txt" "$out/ninja-commands.txt"
    python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/ninja-commands.txt" "$checkout/DEPS" --scan-include-dirs | tee "$out/product-header-only-deps.txt"
    # Clean coherent product closure. Do not silently hydrate an earlier
    # non-PRODUCT object or archive. Rebuild on this fresh graph, then compare
    # raw hashes for possible future deduplication.
    probe product-closure-ninja timeout 30m ninja -C out/ios_release -j 4 -k 20 libdart_aotruntime
    if [ "$(cat "$out/product-closure-ninja.exit")" != 0 ]; then
      python3 "$proof/closure_receipt.py" partial "$config" "$out" out/ios_release || true
      echo PRODUCT_DART_CLOSURE_FAILED_PARTIAL_EVIDENCE_ONLY > "$out/status.txt"
      exit 1
    fi
    test -s out/ios_release/obj/flutter/third_party/dart/runtime/libdart_aotruntime.a
    probe product-closure-package python3 "$root/scripts/package-dart-aot-closure.py" "$src/out/ios_release" "$clang_dir/bin/clang" "$out"
    test "$(cat "$out/product-closure-package.exit")" = 0
    python3 "$proof/closure_receipt.py" final "$config" "$out" out/ios_release
    # Reconfirm actual PRODUCT FeaturesString and ClassTable in full closure,
    # independently of whether optimization changes other target hashes.
    mkdir -p "$out/two-objects"
    targets=(obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.class_table.o obj/flutter/third_party/dart/runtime/vm/libdart_vm_aotruntime.dart.o)
    for target in "${targets[@]}"; do
      name="$(basename "$target")";p="out/ios_release/$target"
      cp "$p" "$out/two-objects/$name"
      "$clang_dir/bin/clang" -target arm64-apple-ios15.0 -Werror=override-module -S -emit-llvm -x ir "$p" -o "$out/two-objects/$name.ll"
      "$clang_dir/bin/llvm-nm" "$p" > "$out/two-objects/$name.nm.txt"
    done
    python3 "$root/engine-3503-product-graph-r1/verify_product.py" "$out/two-objects" "$out/product-two-proof.json"
    # Raw copies of these two targets already included in full tar.
    rm "$out/two-objects/"*.ll "$out/two-objects/"*.o
    echo PRODUCT_DART_AOT_CLOSURE_BUILD_VERIFIED_NO_ENGINE_LINK_OR_DEVICE > "$out/status.txt"
    test "$(cat "$out/product-rsp.exit")" = 0
    exit 0
  fi
  # Resolve only actual missing GN input repositories, using exact DEPS URLs
  # and revisions, with a bounded count. Don't download arbitrary URLs or
  # fabricate missing generated headers/toolchain files.
  if ! python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/gn-$i.log" "$checkout/DEPS" | tee "$out/fetch-$i.log"; then
    echo "FULL_ENGINE_GN_BLOCKED at iteration $i" | tee "$out/status.txt"
    exit 1
  fi
  gclient="$src/flutter/third_party/dart/build/config/gclient_args.gni"
  if [ -d "$(dirname "$gclient")" ] && [ ! -e "$gclient" ]; then
    printf '# Generated from pinned Flutter DEPS defaults.\ncheckout_llvm = false\nbuild_devtools_from_sources = false\n' > "$gclient"
    cp "$gclient" "$out/gclient_args.gni"
  fi
done
echo "FULL_ENGINE_GN_BLOCKED: dependency resolution iteration limit reached" | tee "$out/status.txt"
exit 1
