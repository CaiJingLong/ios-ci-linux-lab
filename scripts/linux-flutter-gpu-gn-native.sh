#!/usr/bin/env bash
# Experimental upstream GN host-toolchain port. Never claim a successful
# full engine until the real iPhoneOS framework dylib is compiled and linked.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/engine-flutter-gpu-gn-native"
out="$root/lab-output/engine-flutter-gpu-gn-native"
helper="$root/pinned-helpers"
test "$(git -C "$helper" rev-parse HEAD)" = 98ccfece9d06b75f619f23cfbcf11b68d81422fa
test "$(uname -m)" = x86_64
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
python3 "$helper/scripts/adapt-engine-device-headers.py" "$sdk" "$out/public-headers.patch"
python3 "$helper/scripts/adapt-metal-device-headers.py" "$sdk" "$out/metal-public-headers.patch"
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
patch="$helper/patches/flutter-engine-linux-host-gn.patch"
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
    case "$host" in x64) clang_sha=6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3 ;; arm64) clang_sha=d9184447ddffff3697036c312e6faf884f27ccb6889475737ee3e6d1e7603861 ;; esac
    echo "$clang_sha  $work/clang.zip" | sha256sum -c
    sha256sum "$work/clang.zip" | tee "$out/clang-archive-sha.txt"
    unzip -q "$work/clang.zip" -d "$clang_dir"
    "$clang_dir/bin/clang" --version | tee -a "$out/versions.txt"
    probe gn-exact-clang "$work/gn" gen out/ios_release --script-executable="$(command -v python3)" --check --args="$args linux_ios_clang_dir=\"$clang_dir/bin\""
    test "$(cat "$out/gn-exact-clang.exit")" = 0
    test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
    git -C "$checkout" diff --exit-code -- engine/src/flutter/lib/gpu
    # The global valid-payload index records all 12 target identities as missing.
    ninja -C out/ios_release -t targets all | awk -F ': ' 'index($1,"obj/flutter/lib/gpu/")==1 && $1 ~ /\.o$/ {print $1}' | sort -u > "$out/flutter-gpu-device-targets.txt"
    test "$(wc -l < "$out/flutter-gpu-device-targets.txt")" -eq 12
    mapfile -t targets < "$out/flutter-gpu-device-targets.txt"
    ninja -C out/ios_release -t commands "${targets[@]}" > "$out/flutter-gpu-ninja-commands.txt"
    python3 "$helper/scripts/gn-port-fetch-deps.py" "$src" "$out/flutter-gpu-ninja-commands.txt" "$checkout/DEPS" --scan-include-dirs | tee "$out/header-only-deps.txt"
    # Exact public Skia dependency from the pinned Flutter DEPS, never compile it here.
    test "$(git -C "$src/flutter/third_party/skia" rev-parse HEAD)" = "$skia"
    git -C "$src/flutter/third_party/skia" rev-parse HEAD > "$out/skia-source-revision.txt"
    for pair in "libcxx bd557f6f764d1e40b62528a13b124ce740624f8f" "libcxxabi a4dda1589d37a7e4b4f7a81ebad01b1083f2e726" "llvm_libc 5af39a19a1ad51ce93972cdab206dcd3ff9b6afa"; do
      read -r dir sha <<< "$pair"
      path="$src/flutter/third_party/$dir"
      upstream="$dir"; if [ "$dir" = llvm_libc ]; then upstream=libc; fi
      if [ ! -d "$path/.git" ]; then
        mkdir -p "$path"
        git -C "$path" init -q
        timeout --kill-after=15s 3m git -C "$path" -c protocol.version=2 fetch --depth 1 "https://llvm.googlesource.com/llvm-project/$upstream" "$sha"
        git -C "$path" checkout --detach FETCH_HEAD
      fi
      test "$(git -C "$path" rev-parse HEAD)" = "$sha"
      printf '%s %s\n' "$dir" "$sha" >> "$out/runtime-source-revisions.txt"
    done
    # Ensure the real public source dependency used by Impeller/Flutter GPU headers.
    if ! test -f "$src/flutter/third_party/googletest/googletest/include/gtest/gtest_prod.h"; then
      python3 "$helper/scripts/gn-port-fetch-deps.py" "$src" "$out/flutter-gpu-ninja-commands.txt" "$checkout/DEPS" --include-root flutter/third_party/googletest
    fi
    test "$(git -C "$src/flutter/third_party/googletest" rev-parse HEAD)" = e9907112b47255d50b4d343e7e2160bce8dc85d1
    # Reuse real previous GN host flatc-generated outputs; never rerun the
    # successfully archived host generator or existing device objects.
    mkdir -p "$out/generated-schema-headers" out/ios_release/gen/flutter/impeller/runtime_stage
    python3 - "$RUNNER_TEMP/flutter-gpu-runtime-prior" "$out" "out/ios_release" <<'PY'
import hashlib,pathlib,shutil,sys
prior,out,build=map(pathlib.Path,sys.argv[1:])
lines=(prior/"runtime-schema-generated-shas.txt").read_text().splitlines()
hashes={pathlib.Path(x.split(None,1)[1]).name:x.split()[0] for x in lines}
assert len(hashes)==2 and set(hashes)=={"runtime_stage_types_flatbuffers.h","runtime_stage_flatbuffers.h"}
for name,sha in hashes.items():
    p=prior/"generated-schema-headers"/name
    assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
    shutil.copyfile(p,build/"gen/flutter/impeller/runtime_stage"/name)
    shutil.copyfile(p,out/"generated-schema-headers"/name)
sourcehashes={pathlib.Path(x.split(None,1)[1]).name:x.split()[0] for x in (prior/"runtime-schema-input-shas.txt").read_text().splitlines()}
assert len(sourcehashes)==2
for name,sha in sourcehashes.items():
    p=build.parent.parent/"flutter/impeller/runtime_stage"/name
    assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
print("REUSED_GENUINE_GN_SCHEMA_HEADERS",hashes)
PY
    cp "$RUNNER_TEMP/flutter-gpu-runtime-prior/runtime-schema-generated-shas.txt" "$out/runtime-schema-generated-shas.txt"
    cp "$RUNNER_TEMP/flutter-gpu-runtime-prior/runtime-schema-input-shas.txt" "$out/runtime-schema-input-shas.txt"
    # Genuine Apple Public Source License repository, not an SDK download.
    # Use upstream's own Python/DSL generator to create missing public
    # availability headers. No availability or target-identity macro override.
    avail="$work/availability-oss"
    git init -q "$avail"
    git -C "$avail" remote add origin https://github.com/apple-oss-distributions/AvailabilityVersions.git
    timeout --kill-after=15s 3m git -C "$avail" fetch --depth 1 origin 149b1777f3e8c2133042d8e188f72e3adf6a7110
    git -C "$avail" checkout --detach FETCH_HEAD
    test "$(git -C "$avail" rev-parse HEAD)" = 149b1777f3e8c2133042d8e188f72e3adf6a7110
    mkdir -p "$out/public-availability-generated"
    python3 "$avail/availability" --preprocess "$avail/availability" "$work/availability-generated"
    for name in AvailabilityVersions.h AvailabilityMacros.h; do
      python3 "$work/availability-generated" --preprocess "$avail/templates/$name" "$out/public-availability-generated/$name"
      test -s "$out/public-availability-generated/$name"
      if ! test -e "$sdk/usr/include/$name"; then
        cp "$out/public-availability-generated/$name" "$sdk/usr/include/$name"
      fi
    done
    sha256sum "$out/public-availability-generated/"* "$sdk/usr/include/AvailabilityVersions.h" "$sdk/usr/include/AvailabilityMacros.h" > "$out/availability-header-shas.txt"
    # If the next directly included public header is absent, source the
    # real platform bit-order inline headers from the same pinned APSL XNU
    # release already used in earlier compatibility work; no replacement code.
    if ! test -f "$sdk/usr/include/libkern/OSByteOrder.h"; then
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
HEADERS
    fi
    # ShaderLibrary includes a generated public FlatBuffers schema. No exact
    # existing retained shader_bundle header is known; use its actual upstream
    # GN schema target and exact pinned Linux-host flatc prerequisites only.
    test "$(git -C "$src/flutter/third_party/flatbuffers" rev-parse HEAD)" = 067bfdbde9b10c1beb5d6b02d67ae9db8b96f736
    schema=gen/flutter/impeller/shader_bundle/shader_bundle_flatbuffers.h
    ninja -C out/ios_release -t targets all | awk -F ': ' '$1=="gen/flutter/impeller/shader_bundle/shader_bundle_flatbuffers.h" {print $1}' | sort -u > "$out/shader-bundle-schema-targets.txt"
    sha256sum "$src/flutter/impeller/shader_bundle/shader_bundle.fbs" | tee "$out/shader-bundle-input-sha.txt"
    schema_rc=1
    if test "$(wc -l < "$out/shader-bundle-schema-targets.txt")" -eq 1; then
      ninja -C out/ios_release -t commands "$schema" > "$out/shader-bundle-schema-ninja-commands.txt"
      python3 "$helper/scripts/gn-port-fetch-deps.py" "$src" "$out/shader-bundle-schema-ninja-commands.txt" "$checkout/DEPS" --scan-include-dirs | tee "$out/shader-bundle-schema-header-deps.txt"
      if ninja -C out/ios_release -n "$schema" | tee "$out/shader-bundle-schema-dry-run.txt" && ! grep -E '(^|[[:space:]])obj/flutter/.*\.o([[:space:]]|$)' "$out/shader-bundle-schema-dry-run.txt"; then
        # Actual upstream public schema generator only; absolutely no device
        # rendering targets or existing device sources.
        schema_rc=0
        timeout --kill-after=15s 8m ninja -C out/ios_release -j 4 "$schema" | tee "$out/shader-bundle-schema-generation.log" || schema_rc=$?
      else
        echo "Unexpected device compile or failed schema dry-run; not executed" | tee "$out/shader-bundle-schema-generation.log"
      fi
    fi
    echo "$schema_rc" > "$out/shader-bundle-schema.exit"
    if [ "$schema_rc" -eq 0 ] && test -s "out/ios_release/$schema"; then
      cp "out/ios_release/$schema" "$out/generated-schema-headers/"
      sha256sum "$out/generated-schema-headers/shader_bundle_flatbuffers.h" | tee "$out/shader-bundle-generated-sha.txt"
      test -x out/ios_release/clang_x64/flatc
      sha256sum out/ios_release/clang_x64/flatc | tee "$out/shader-bundle-host-flatc-sha.txt"
      out/ios_release/clang_x64/flatc --version | tee "$out/shader-bundle-host-flatc-version.txt"
      echo VERIFIED_REAL_GN_SHADER_BUNDLE_GENERATED "$schema"
    else
      echo SHADER_BUNDLE_GENERATION_BLOCKED_RETAIN_OTHER_ORIGINAL_GPU_EVIDENCE
    fi
    # Scope exact original complete source files only. No other source or
    # generated-code dependency compilation; missing genuine generated inputs
    # remain an explicit diagnostic to be resolved by artifact reuse.
    test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
    git -C "$checkout" diff --exit-code -- engine/src/flutter/lib/gpu
    python3 "$root/scripts/compile-flutter-gpu-gn-targets.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$RUNNER_TEMP/flutter-gpu-global-index" "$RUNNER_TEMP/flutter-gpu-historical-plan"
    echo ALL_12_ORIGINAL_FLUTTER_GPU_TUS_NATIVE_VERIFIED_NO_LINK > "$out/status.txt"
    exit 0
  fi
  # Resolve only actual missing GN input repositories, using exact DEPS URLs
  # and revisions; do not invent generated headers or platform libraries.
  if ! python3 "$helper/scripts/gn-port-fetch-deps.py" "$src" "$out/gn-$i.log" "$checkout/DEPS" | tee "$out/fetch-$i.log"; then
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
