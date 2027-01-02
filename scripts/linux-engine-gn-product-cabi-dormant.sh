#!/usr/bin/env bash
# Experimental upstream GN host-toolchain port. Never claim a successful
# full engine until the real iPhoneOS framework dylib is compiled and linked.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/engine-gn-port"
out="$root/lab-output/engine-3503-product-cabi-dormant-r1"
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
    # Link-order receipt is independently handled by the Dart closure lane.
    echo PRODUCT_IO_EXACT_GRAPH_VERIFIED_NO_LINK > "$out/status.txt"
    python3 "$root/scripts/adapt-dart-device-headers.py" "$sdk" "$out/dart-public-headers.patch"
    "$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -Werror -std=c++20 -c "$root/scripts/verify-dart-device-header-abi.cpp" -o "$out/dart-public-header-probe.o"
    dart_dir="$src/flutter/third_party/dart"
    test "$(git -C "$dart_dir" rev-parse HEAD)" = "$dart"
    dart_patch="$root/patches/dart-runtime-ios-port.patch"
    git -C "$dart_dir" apply --check "$dart_patch"
    git -C "$dart_dir" apply "$dart_patch"
    cp "$dart_patch" "$out/dart-runtime-ios-port.patch"
    lane="$root/engine-3503-product-cabi-dormant-r1"
    python3 "$lane/inputs.py" "$lane/config.json" "$work/cabi-inputs" "$out" "$clang_dir/bin"
    # Exact public declarations (no SDK, no provider implementation).
    time_evidence="$out/time-realpath-evidence"
    mkdir -p "$time_evidence"
    while read -r repo pin file blob; do
      mkdir -p "$time_evidence/$(dirname "$file")"
      curl -fLsS --retry 2 --max-time 120 "https://raw.githubusercontent.com/$repo/$pin/$file" -o "$time_evidence/$file"
      test "$(git hash-object "$time_evidence/$file")" = "$blob"
    done <<'ABI'
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/time.h cf5e3d39a20fe64623ae71fff6871e6d64709156
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/cdefs.h 8b810050fab1aaf227de97edcfd0e55f6ae3fc2b
apple-oss-distributions/Libc 71bbe350ab79eef58113991d817ccc6165061a64 include/_stdlib.h 4745c3154f9d7241101fb7b21631b1c05c7377bf
ABI
    # Exact base header profile for dormant ICU putil and Dart platform source.
    mkdir -p "$out/base-cabi"
    python3 "$lane/repair-time.py" "$sdk" "$time_evidence" "$out/base-cabi"
    python3 "$lane/repair-realpath.py" "$sdk" "$time_evidence" "$out/base-cabi"
    # Fetch two hash-pinned actual public XNU source releases; only measured missing signal names.
    evidence="$out/public-signal-evidence"
    mkdir -p "$evidence"
    while read -r pin blob dest; do
      curl -fLsS --retry 2 --max-time 120 "https://raw.githubusercontent.com/apple-oss-distributions/xnu/$pin/bsd/sys/signal.h" -o "$evidence/$dest"
      test "$(git hash-object "$evidence/$dest")" = "$blob"
      sha256sum "$evidence/$dest"
    done <<'PUBLIC'
f6217f891ac0bb64f3d375211650a4c1ff8ca1ea 9ecad9af653c7167650ce23a5066f2041d41e69c current-signal.h
e7776783b89a353188416a9a346c6cdb4928faad 594d6a67049bf9df024fc002d9cf1ab57b096dd2 old-signal.h
PUBLIC
    python3 "$root/engine-dart-public-platform-signal1/public-signal.py" "$sdk" "$evidence" "$out"

    targets=(obj/flutter/third_party/icu/source/common/icuuc.putil.o obj/flutter/third_party/dart/runtime/bin/common_embedder_dart_io.platform_macos.o)
    ninja -C out/ios_release -t commands "${targets[@]}" > "$out/product-cabi-commands.txt"
    python3 "$lane/receipt.py" preflight "$out" out/ios_release "$clang_dir/bin"
    for j in $(seq 1 25); do
      probe "cabi-dry-$j" ninja -C out/ios_release -n "${targets[@]}"
      if [ "$(cat "$out/cabi-dry-$j.exit")" = 0 ]; then break; fi
      if ! python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/cabi-dry-$j.log" "$checkout/DEPS"; then break; fi
    done
    python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/product-cabi-commands.txt" "$checkout/DEPS" --scan-include-dirs | tee "$out/product-header-only-deps.txt"
    probe cabi-dormant-ninja timeout 10m ninja -C out/ios_release -j 2 -k 0 "${targets[@]}"
    test "$(cat "$out/cabi-dormant-ninja.exit")" = 0
    python3 "$lane/receipt.py" final "$out" out/ios_release "$clang_dir/bin"
    echo PRODUCT_CABI_EXACT_TWO_DORMANT_TARGETS_VERIFIED > "$out/status.txt"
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
