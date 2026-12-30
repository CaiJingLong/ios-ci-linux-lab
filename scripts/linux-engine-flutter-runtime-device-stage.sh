#!/usr/bin/env bash
# Experimental upstream GN host-toolchain port. Never claim a successful
# full engine until the real iPhoneOS framework dylib is compiled and linked.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/engine-flutter-runtime-device-stage"
out="$root/lab-output/engine-flutter-runtime-device-stage"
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
    case "$host" in x64) clang_sha=6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3 ;; arm64) clang_sha=d9184447ddffff3697036c312e6faf884f27ccb6889475737ee3e6d1e7603861 ;; esac
    echo "$clang_sha  $work/clang.zip" | sha256sum -c
    sha256sum "$work/clang.zip" | tee "$out/clang-archive-sha.txt"
    unzip -q "$work/clang.zip" -d "$clang_dir"
    "$clang_dir/bin/clang" --version | tee -a "$out/versions.txt"
    probe gn-exact-clang "$work/gn" gen out/ios_release --script-executable="$(command -v python3)" --check --args="$args linux_ios_clang_dir=\"$clang_dir/bin\""
    test "$(cat "$out/gn-exact-clang.exit")" = 0
    test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
    git -C "$checkout" rev-parse HEAD > "$out/flutter-runtime-source-revision.txt"
    git -C "$checkout" diff --exit-code -- engine/src/flutter/runtime
    test "$(git -C "$src/flutter/third_party/dart" rev-parse HEAD)" = "$dart"
    git -C "$src/flutter/third_party/dart" rev-parse HEAD > "$out/dart-source-revision.txt"
    ninja -C out/ios_release -t targets all | awk -F ': ' '$1 ~ /^obj\/flutter\/runtime\/.*\.o$/ {print $1}' | sort -u > "$out/flutter-runtime-all-device-targets.txt"
    python3 - "$RUNNER_TEMP/flutter-runtime-inventory/coverage-targets.csv" "$out" <<'PY'
import csv,json,pathlib,sys
p,out=map(pathlib.Path,sys.argv[1:]);rows=[r for r in csv.DictReader(p.open()) if r["target"].startswith("obj/flutter/runtime/")]
wanted={r["target"] for r in rows};actual=set((out/"flutter-runtime-all-device-targets.txt").read_text().splitlines())
assert len(wanted)==19 and wanted<=actual,(len(wanted),wanted-actual)
missing={r["target"] for r in rows if r["status"]=="missing-retained-target-evidence"}
retained=wanted-missing
assert len(missing)==19 and not retained,(len(missing),retained)
(out/"flutter-runtime-device-targets.txt").write_text("\n".join(sorted(missing))+"\n")
(out/"flutter-runtime-retained-targets.txt").write_text("\n".join(sorted(retained))+"\n")
(out/"flutter-runtime-coverage-input.json").write_text(json.dumps(rows,indent=2)+"\n")
print("EXCLUDED_NON_FRAMEWORK_FLUTTER_RUNTIME_TARGETS",sorted(actual-wanted))
print("FLUTTER_RUNTIME_TARGETS_MISSING",len(missing),"ALREADY_RETAINED",len(retained),sorted(retained))
PY
    cat "$out/flutter-runtime-device-targets.txt"
    test "$(wc -l < "$out/flutter-runtime-device-targets.txt")" -eq 19
    mapfile -t targets < "$out/flutter-runtime-device-targets.txt"
    ninja -C out/ios_release -t commands "${targets[@]}" > "$out/flutter-runtime-ninja-commands.txt"
    python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/flutter-runtime-ninja-commands.txt" "$checkout/DEPS" --scan-include-dirs | tee "$out/header-only-deps.txt"
    # Fetch only the exact public tracked googletest header dependency via
    # existing DEPS resolver. No stub header or simulated VM ABI.
    test "$(git -C "$src/flutter/third_party/flatbuffers" rev-parse HEAD)" = 067bfdbde9b10c1beb5d6b02d67ae9db8b96f736
    if ! test -f "$src/flutter/third_party/googletest/googletest/include/gtest/gtest_prod.h"; then
      python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/flutter-runtime-ninja-commands.txt" "$checkout/DEPS" --include-root flutter/third_party/googletest
    fi
    test "$(git -C "$src/flutter/third_party/googletest" rev-parse HEAD)" = e9907112b47255d50b4d343e7e2160bce8dc85d1
    test -f "$src/flutter/third_party/googletest/googletest/include/gtest/gtest_prod.h"
    sha256sum "$src/flutter/third_party/googletest/googletest/include/gtest/gtest_prod.h" > "$out/gtest-prod-sha.txt"
    # Only actual device generated flatbuffers schema actions. Their real
    # prerequisites are the pinned Linux-host flatc; no device shader jobs.
    ninja -C out/ios_release -t targets all | awk -F ': ' '$1 ~ /^gen\/flutter\/impeller\/runtime_stage\/runtime_stage(_types)?_flatbuffers\.h$/ {print $1}' | sort -u > "$out/runtime-schema-targets.txt"
    cat "$out/runtime-schema-targets.txt"
    test "$(wc -l < "$out/runtime-schema-targets.txt")" -eq 2
    mapfile -t schemata < "$out/runtime-schema-targets.txt"
    ninja -C out/ios_release -t commands "${schemata[@]}" > "$out/runtime-schema-ninja-commands.txt"
    python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/runtime-schema-ninja-commands.txt" "$checkout/DEPS" --scan-include-dirs | tee "$out/schema-header-deps.txt"
    ninja -C out/ios_release -n "${schemata[@]}" | tee "$out/runtime-schema-dry-run.txt"
    # The actual build must not compile any previously completed iPhoneOS
    # objects. Only host flatc and schema generation are requested.
    if grep -E '(^|[[:space:]])obj/flutter/.*\.o([[:space:]]|$)' "$out/runtime-schema-dry-run.txt"; then
      echo "Unexpected device source compile in schema generation"; exit 1
    fi
    timeout --kill-after=15s 8m ninja -C out/ios_release -j 4 "${schemata[@]}" | tee "$out/runtime-schema-generation.log"
    mkdir -p "$out/generated-schema-headers"
    for t in "${schemata[@]}"; do
      test -s "out/ios_release/$t"
      cp "out/ios_release/$t" "$out/generated-schema-headers/"
    done
    sha256sum "$out/generated-schema-headers/"* > "$out/runtime-schema-generated-shas.txt"
    sha256sum "$src/flutter/impeller/runtime_stage/"*.fbs > "$out/runtime-schema-input-shas.txt"
    python3 "$root/scripts/package-flutter-runtime-device-stage.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$RUNNER_TEMP/flutter-runtime-inventory" "$RUNNER_TEMP/flutter-runtime-baseline" "$RUNNER_TEMP/flutter-runtime-prior"
    echo FLUTTER_RUNTIME_UPSTREAM_DEVICE_19_NATIVE_OBJECTS_VERIFIED_NO_IOS_RUNTIME > "$out/status.txt"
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
