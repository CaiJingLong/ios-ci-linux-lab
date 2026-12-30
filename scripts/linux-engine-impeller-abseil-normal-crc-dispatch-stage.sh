#!/usr/bin/env bash
# Experimental upstream GN host-toolchain port. Never claim a successful
# full engine until the real iPhoneOS framework dylib is compiled and linked.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/engine-impeller-abseil-normal-crc-dispatch"
out="$root/lab-output/engine-impeller-abseil-normal-crc-dispatch"
focus="${ENGINE_GN_FOCUS:-framework}"
case "$focus" in framework|dart-aot|skia|metal-objects|boringssl) ;; *) exit 2 ;; esac
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
rev=95122026668d749d712dbdb069255e7385e5029f
dart=a1c36d80a694895d4174b7229251261d7d524d2d
skia=0e5d8d1be81b22f5529a41cf4810dd89b63527ba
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
python3 "$root/scripts/adapt-metal-device-headers.py" "$sdk" "$out/metal-public-headers.patch"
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
        echo "PHASE materialize-source-tree $d"
        timeout --kill-after=15s 3m git -C "$d" sparse-checkout disable
      fi
    done < <(find "$src" -type d -name .git -prune -print0)
    df -h "$work"

    # Build with the exact Linux host Clang toolchain from Flutter's DEPS.
    clang_rev=07d67299a15ce03b053736e2d31a668ee0576987
    clang_dir="$src/flutter/buildtools/linux-$host/clang"
    mkdir -p "$clang_dir"
    echo "PHASE download-pinned-clang"
    curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/$cipd/+/git_revision:$clang_rev" -o "$work/clang.zip"
    sha256sum "$work/clang.zip" | tee "$out/clang-archive-sha.txt"
    unzip -q "$work/clang.zip" -d "$clang_dir"
    "$clang_dir/bin/clang" --version | tee -a "$out/versions.txt"
    probe gn-exact-clang "$work/gn" gen out/ios_release --script-executable="$(command -v python3)" --check --args="$args linux_ios_clang_dir=\"$clang_dir/bin\""
    test "$(cat "$out/gn-exact-clang.exit")" = 0
    # The AOT-runtime experiment uses the same upstream graph and exact
    # pinned sources but does not depend on building Swift/Metal framework code.
    build_target=flutter_framework
    if [ "$focus" = dart-aot ]; then
      python3 "$root/scripts/adapt-dart-device-headers.py" "$sdk" "$out/dart-public-headers.patch"
      "$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -Werror -std=c++20 -c "$root/scripts/verify-dart-device-header-abi.cpp" -o "$out/dart-public-header-probe.o"
      "$clang_dir/bin/llvm-objdump" --macho --private-headers "$out/dart-public-header-probe.o" > "$out/dart-public-header-probe.macho.txt"
      grep -E 'platform[[:space:]]+ios' "$out/dart-public-header-probe.macho.txt"
      echo DART_PUBLIC_HEADER_ABI_PROBE_COMPILED_IOS_ARM64
      dart_dir="$src/flutter/third_party/dart"
      test "$(git -C "$dart_dir" rev-parse HEAD)" = "$dart"
      dart_patch="$root/patches/dart-runtime-ios-port.patch"
      git -C "$dart_dir" apply --check "$dart_patch"
      git -C "$dart_dir" apply "$dart_patch"
      cp "$dart_patch" "$out/dart-runtime-ios-port.patch"
      dart_label=//flutter/third_party/dart/runtime:libdart_aotruntime
      "$work/gn" desc out/ios_release "$dart_label" --script-executable="$(command -v python3)" > "$out/dart-aot-gn-description.txt"
      "$work/gn" desc out/ios_release "$dart_label" deps --all --script-executable="$(command -v python3)" > "$out/dart-aot-dependencies.txt"
      build_target=libdart_aotruntime
      ninja -C out/ios_release -t query "$build_target" | tee "$out/dart-aot-ninja-target.txt"
    elif [ "$focus" = skia ]; then
      python3 "$root/scripts/adapt-skia-device-headers.py" "$sdk" "$out/skia-public-headers.patch"
      "$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -Werror -std=c++20 -c "$root/scripts/verify-skia-device-header-abi.cpp" -o "$out/skia-public-header-probe.o"
      "$clang_dir/bin/llvm-objdump" --macho --private-headers "$out/skia-public-header-probe.o" > "$out/skia-public-header-probe.macho.txt"
      grep -E 'platform[[:space:]]+ios' "$out/skia-public-header-probe.macho.txt"
      echo SKIA_PUBLIC_HEADER_ABI_PROBE_COMPILED_IOS_ARM64
      skia_dir="$src/flutter/third_party/skia"
      test "$(git -C "$skia_dir" rev-parse HEAD)" = "$skia"
      skia_patch="$root/patches/skia-cf-nullptr.patch"
      git -C "$skia_dir" apply --check "$skia_patch"
      git -C "$skia_dir" apply "$skia_patch"
      cp "$skia_patch" "$out/skia-cf-nullptr.patch"
      build_target=skparagraph
      probe skparagraph-dependencies "$work/gn" desc out/ios_release //flutter/skia/modules/skparagraph:skparagraph deps --all --script-executable="$(command -v python3)"
      test "$(cat "$out/skparagraph-dependencies.exit")" = 0
      ninja -C out/ios_release -t query "$build_target" | tee "$out/skparagraph-ninja-target.txt"
    elif [ "$focus" = boringssl ]; then
      python3 "$root/scripts/adapt-boringssl-device-headers.py" "$sdk" "$out/boringssl-public-headers.patch"
      "$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -Werror -std=c++20 -c "$root/scripts/verify-boringssl-device-header-abi.cpp" -o "$out/boringssl-public-header-probe.o"
      "$clang_dir/bin/llvm-objdump" --macho --private-headers "$out/boringssl-public-header-probe.o" > "$out/boringssl-public-header-probe.macho.txt"
      grep -E 'platform[[:space:]]+ios' "$out/boringssl-public-header-probe.macho.txt"
      echo BORINGSSL_PUBLIC_HEADER_ABI_PROBE_COMPILED_IOS_ARM64
      bssl_dir="$src/flutter/third_party/boringssl/src"
      test "$(git -C "$bssl_dir" rev-parse HEAD)" = c7eb007fd10627f1abb41a3e368b85e24cd20af9
      git -C "$bssl_dir" rev-parse HEAD > "$out/boringssl-source-revision.txt"
      bssl_label=//flutter/third_party/boringssl:boringssl
      "$work/gn" desc out/ios_release "$bssl_label" --script-executable="$(command -v python3)" > "$out/boringssl-gn-description.txt"
      "$work/gn" desc out/ios_release "$bssl_label" deps --all --script-executable="$(command -v python3)" > "$out/boringssl-dependencies.txt"
      # This GN source_set has no top-level Ninja alias. Select the exact
      # generated device object outputs, including its assembler source set.
      ninja -C out/ios_release -t targets all | awk -F ': ' 'index($1,"obj/flutter/third_party/boringssl/")==1 && substr($1,length($1)-1)==".o" {print $1}' | sort -u > "$out/boringssl-device-targets.txt"
      mapfile -t bssl_targets < "$out/boringssl-device-targets.txt"
      echo "BORINGSSL_UPSTREAM_NATIVE_TARGETS ${#bssl_targets[@]}"
      test "${#bssl_targets[@]}" -gt 0
      ninja -C out/ios_release -t query "${bssl_targets[0]}" | tee "$out/boringssl-ninja-target.txt"
      build_target=boringssl-device-objects
    elif [ "$focus" = metal-objects ]; then
      test "$(git -C "$src/third_party/abseil-cpp" rev-parse HEAD)" = ff6e8ce3e932c16cebd1611c8fc42c45080a0e55
      git -C "$src/third_party/abseil-cpp" rev-parse HEAD > "$out/abseil-source-revision.txt"
      for label in crc:crc_internal; do
        probe "abseil-gn-${label//:/-}-sources" "$work/gn" desc out/ios_release "//third_party/abseil-cpp/absl/$label" sources --script-executable="$(command -v python3)"
      done
      ninja -C out/ios_release -t targets all | awk -F ': ' '$1 ~ /^obj\/third_party\/abseil-cpp\/absl\/crc\/internal\/[^:]+\.(crc_x86_arm_combined)\.o$/ {print $1}' | sort -u > "$out/metal-device-targets.txt"
      cat "$out/metal-device-targets.txt"
      test "$(wc -l < "$out/metal-device-targets.txt")" -eq 1
      mapfile -t metal_targets < "$out/metal-device-targets.txt"
      echo "METAL_UPSTREAM_NATIVE_TARGETS ${#metal_targets[@]}"
      test "${#metal_targets[@]}" -gt 0
    fi
    if [ "$focus" = metal-objects ]; then
      build_targets=("${metal_targets[@]}")
    elif [ "$focus" = boringssl ]; then
      build_targets=("${bssl_targets[@]}")
    else
      build_targets=("$build_target")
    fi
    # Resolve genuine source files referenced by Ninja but not by GN imports.
    # Both phases are bounded. Retain any unresolvable CIPD/generated-input
    # blocker, but still execute Ninja once rather than claiming it ran.
    for j in $(seq 1 25); do
      rc=0
      ninja -C out/ios_release -n "${build_targets[@]}" > "$out/ninja-dry-$j.log" 2>&1 || rc=$?
      echo "NINJA_DRY_RUN $j exit=$rc"
      tail -8 "$out/ninja-dry-$j.log"
      if [ "$rc" = 0 ]; then break; fi
      if ! python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/ninja-dry-$j.log" "$checkout/DEPS" | tee "$out/ninja-fetch-$j.log"; then
        break
      fi
    done
    # Some header-only DEPS never appeared as GN or Ninja source inputs.
    # Discover them from the actual generated compiler include paths.
    ninja -C out/ios_release -t commands "${build_targets[@]}" > "$out/ninja-commands.txt"
    python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/ninja-commands.txt" "$checkout/DEPS" --scan-include-dirs | tee "$out/header-only-deps.txt"
    if [ "$focus" = dart-aot ]; then
      probe dart-aot-ninja timeout 30m ninja -k 20 -C out/ios_release "$build_target"
      # Files in the default target toolchain only; host clang_<arch>/obj
      # is deliberately excluded. Keep samples of real upstream target objects.
      mkdir -p "$out/dart-aot-native-objects"
      find out/ios_release/obj/flutter/third_party/dart/runtime -type f -name '*.o' -print 2>/dev/null | sort > "$out/dart-aot-object-paths.txt" || true
      object_count="$(wc -l < "$out/dart-aot-object-paths.txt")"
      echo "DART_AOT_TARGET_OBJECTS $object_count"
      : > "$out/dart-aot-verified-device-objects.txt"
      verified=0
      while IFS= read -r object; do
        if file -b "$object" | grep -Eq '^LLVM (IR )?bitcode'; then
          name="$(basename "$object")"
          if "$clang_dir/bin/clang" -target arm64-apple-ios15.0 -Werror=override-module -S -emit-llvm -x ir "$object" -o "$out/dart-aot-native-objects/$name.ll" && grep -F 'target triple = "arm64-apple-ios15.0.0"' "$out/dart-aot-native-objects/$name.ll"; then
            if [ "$verified" -lt 10 ]; then cp "$object" "$out/dart-aot-native-objects/$verified-$name"; fi
            echo "LTO_IOS_ARM64 $object" >> "$out/dart-aot-verified-device-objects.txt"
            verified=$((verified+1))
          fi
          rm -f "$out/dart-aot-native-objects/$name.ll"
        elif python3 - "$object" <<'PY'
import struct, sys
b = open(sys.argv[1], 'rb').read()
if len(b) < 32 or struct.unpack_from('<II', b) != (0xfeedfacf, 0x0100000c) or struct.unpack_from('<I', b, 12)[0] != 1:
    sys.exit(1)
offset = 32
platforms = set()
for _ in range(struct.unpack_from('<I', b, 16)[0]):
    if offset + 8 > len(b):
        sys.exit(1)
    cmd, size = struct.unpack_from('<II', b, offset)
    if size < 8 or offset + size > len(b):
        sys.exit(1)
    if cmd == 0x32 and size >= 24:
        platforms.add(struct.unpack_from('<I', b, offset + 8)[0])
    offset += size
sys.exit(0 if platforms == {2} else 1)
PY
        then
          name="$(basename "$object")"
          if [ "$verified" -lt 10 ]; then cp "$object" "$out/dart-aot-native-objects/$verified-$name"; fi
          echo "MACH_O_IOS_ARM64 $object" >> "$out/dart-aot-verified-device-objects.txt"
          echo "VERIFIED_ARM64_IOS_MACH_O $object"
          verified=$((verified+1))
        fi
      done < "$out/dart-aot-object-paths.txt"
      echo "DART_AOT_VERIFIED_IOS_OBJECTS $verified / $object_count"
      test "$(cat "$out/dart-aot-ninja.exit")" = 0
      test "$verified" -gt 0
      test "$verified" = "$object_count"
      archive=out/ios_release/obj/flutter/third_party/dart/runtime/libdart_aotruntime.a
      test -s "$archive"
      "$clang_dir/bin/llvm-ar" t "$archive" > "$out/dart-aot-archive-members.txt"
      echo "DART_AOT_ARCHIVE_MEMBERS $(wc -l < "$out/dart-aot-archive-members.txt")"
      file "$archive" | tee "$out/dart-aot-archive-format.txt"
      sha256sum "$archive" | tee "$out/dart-aot-archive-sha.txt"
      # A thin archive alone is not portable; preserve the independent member
      # list and hash, not a broken archive artifact. Normal archives are saved.
      if ! file -b "$archive" | grep -iq 'thin archive'; then
        cp "$archive" "$out/libdart_aotruntime.a"
      fi
      echo DART_AOT_UPSTREAM_TARGET_BUILD_VERIFIED_NO_RUNTIME_TEST > "$out/status.txt"
      if [ "${ENGINE_DART_PACKAGE_CLOSURE:-1}" = 1 ]; then
        probe dart-closure python3 "$root/scripts/package-dart-aot-closure.py" "$src/out/ios_release" "$clang_dir/bin/clang" "$out"
        test "$(cat "$out/dart-closure.exit")" = 0
      fi
      exit 0
    fi
    if [ "$focus" = skia ]; then
      probe skparagraph-ninja timeout 30m ninja -k 20 -C out/ios_release "$build_target"
      probe skia-object-check python3 "$root/scripts/verify-skia-target-objects.py" "$src/out/ios_release" "$clang_dir/bin/clang" "$out" "$(cat "$out/skparagraph-ninja.exit")"
      test "$(cat "$out/skparagraph-ninja.exit")" = 0
      test "$(cat "$out/skia-object-check.exit")" = 0
      echo SKPARAGRAPH_UPSTREAM_TARGET_BUILD_VERIFIED_NO_RUNTIME_TEST > "$out/status.txt"
      exit 0
    fi
    if [ "$focus" = boringssl ]; then
      probe boringssl-ninja timeout --kill-after=15s 20m ninja -k 20 -C out/ios_release "${build_targets[@]}"
      probe boringssl-object-check python3 "$root/scripts/package-boringssl-source-stage.py" "$src/out/ios_release" "$clang_dir/bin/clang" "$out" "$(cat "$out/boringssl-ninja.exit")"
      test "$(cat "$out/boringssl-ninja.exit")" = 0
      test "$(cat "$out/boringssl-object-check.exit")" = 0
      echo BORINGSSL_UPSTREAM_TARGET_COMPILED_NO_RUNTIME_TEST > "$out/status.txt"
      exit 0
    fi
    if [ "$focus" = metal-objects ]; then
      cp "$out/metal-device-targets.txt" "$out/crc-candidate-targets.txt"
      probe crc-source-selection python3 "$root/scripts/select-impeller-crc-dispatch-source.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$RUNNER_TEMP/mixed" "$RUNNER_TEMP/active" "$RUNNER_TEMP/numeric" "$RUNNER_TEMP/cord" "$RUNNER_TEMP/tail" "$RUNNER_TEMP/crc"
      test "$(cat "$out/crc-source-selection.exit")" = 0
      test "$(wc -l < "$out/metal-device-targets.txt")" -eq 1
      probe impeller-deps-direct python3 "$root/scripts/compile-impeller-abseil-normal-crc-dispatch-object.py" "$src/out/ios_release" "$clang_dir/bin" "$out/metal-device-targets.txt" "$out"
      sha256sum "$clang_dir/bin/clang" "$clang_dir/bin/clang++" > "$out/clang-binary-digests.txt"
      probe dependency-package python3 "$root/scripts/package-impeller-abseil-normal-crc-dispatch-stage.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$RUNNER_TEMP/mixed" "$RUNNER_TEMP/active" "$RUNNER_TEMP/fixture" "$RUNNER_TEMP/numeric" "$RUNNER_TEMP/cord" "$RUNNER_TEMP/tail" "$RUNNER_TEMP/profile" "$RUNNER_TEMP/crc"
      test "$(cat "$out/impeller-deps-direct.exit")" = 0
      test "$(cat "$out/dependency-package.exit")" = 0
      echo IMPELLER_ABSEIL_NORMAL_CRC_DISPATCH_VERIFIED_NO_LINK_NO_RUNTIME > "$out/status.txt"
      exit 0
    fi
    # Each individual target below comes from upstream's real GN graph.
    # Run the native subset even if the full graph has a missing input.
    probe native-subset python3 "$root/scripts/verify-native-gn-subset.py" "$src/out/ios_release" "$clang_dir/bin/clang" "$out/native-subset"
    # Recheck the exact previously failing target objects in the real graph.
    header_targets=(
      obj/flutter/fml/platform/darwin/fml.paths_darwin.o
      obj/third_party/abseil-cpp/absl/base/internal/malloc_internal.low_level_alloc.o
      obj/flutter/third_party/icu/source/common/icuuc.putil.o
      obj/flutter/third_party/freetype2/src/base/libfreetype2.ftbase.o
      obj/flutter/third_party/freetype2/src/base/libfreetype2.ftglyph.o
      obj/flutter/third_party/freetype2/src/base/libfreetype2.ftbbox.o
    )
    probe header-fixes ninja -k 0 -C out/ios_release "${header_targets[@]}"
    if [ "$(cat "$out/header-fixes.exit")" = 0 ]; then
      mkdir -p "$out/header-fixes"
      for object in "${header_targets[@]}"; do
        name="$(basename "$object")"
        "$clang_dir/bin/clang" -target arm64-apple-ios15.0 -Werror=override-module -S -emit-llvm -x ir "out/ios_release/$object" -o "$out/header-fixes/$name.ll"
        grep -F 'target triple = "arm64-apple-ios15.0.0"' "$out/header-fixes/$name.ll"
        rm "$out/header-fixes/$name.ll"
        cp "out/ios_release/$object" "$out/header-fixes/$name"
      done
      echo "HEADER_FIXES_NATIVE_LTO_OBJECTS 6 / 6"
    fi
    probe ninja timeout 25m ninja -k 20 -C out/ios_release flutter_framework
    test "$(cat "$out/ninja.exit")" = 0
    test -s out/ios_release/Flutter.framework/Flutter
    file out/ios_release/Flutter.framework/Flutter
    llvm-objdump --macho --private-headers out/ios_release/Flutter.framework/Flutter > "$out/framework-load-commands.txt"
    python3 - out/ios_release/Flutter.framework/Flutter <<'PY'
import struct,sys
b=open(sys.argv[1],'rb').read(); assert struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c)
assert struct.unpack_from('<I',b,12)[0]==6
off=32; platforms=set()
for _ in range(struct.unpack_from('<I',b,16)[0]):
    c,n=struct.unpack_from('<II',b,off); assert n>=8
    if c==0x32: platforms.add(struct.unpack_from('<I',b,off+8)[0])
    off+=n
assert platforms=={2},platforms
PY
    tar -czf "$out/Flutter.framework.tar.gz" -C out/ios_release Flutter.framework
    echo FULL_ENGINE_BUILD_VERIFIED > "$out/status.txt"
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
