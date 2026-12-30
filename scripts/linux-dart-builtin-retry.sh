#!/usr/bin/env bash
# Experimental upstream GN host-toolchain port. Never claim a successful
# full engine until the real iPhoneOS framework dylib is compiled and linked.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/engine-dart-builtin-retry"
out="$root/lab-output/engine-dart-builtin-retry"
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
test "$(git -C "$helper" hash-object scripts/adapt-dart-device-headers.py)" = 652727d64113f32cf0f316db0235c3c8b6bb7a43
python3 "$helper/scripts/adapt-dart-device-headers.py" "$sdk" "$out/dart-public-headers.patch"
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
    git -C "$checkout" diff --exit-code -- engine/src/flutter/third_party/dart/runtime/bin
    # Audit the exact owner from actual globally missing source mappings.
    # The pinned Dart builtin_impl_sources.gni independently establishes the 35 complete original TUs.
    test "$(git -C "$src/flutter/third_party/dart" rev-parse HEAD)" = "$dart"
    git -C "$src/flutter/third_party/dart" diff --exit-code -- runtime/bin
    cp "$src/flutter/third_party/dart/runtime/bin/builtin_impl_sources.gni" "$out/"
    sha256sum "$out/builtin_impl_sources.gni" "$src/flutter/third_party/dart/runtime/bin/BUILD.gn" | tee "$out/builtin-original-gn-source-shas.txt"
    ninja -C out/ios_release -t targets all | awk -F ': ' '$1 ~ /^obj\/flutter\/third_party\/dart\/runtime\/bin\/libdart_builtin(_product)?\.[A-Za-z0-9_]+\.o$/ {print $1}' | sort -u > "$out/dart-builtin-all-candidate-targets.txt"
    python3 - "$out" "$RUNNER_TEMP/dart-builtin-global-index" <<'PY'
import csv, json, pathlib, re, sys
out, global_index = map(pathlib.Path,sys.argv[1:])
pattern=re.compile(r"^obj/flutter/third_party/dart/runtime/bin/(libdart_builtin(?:_product)?)\.([A-Za-z0-9_]+)\.o$")
rows=[r for r in csv.DictReader((global_index/"baseline-missing-valid-payload.csv").open()) if pattern.fullmatch(r["target"])]
owners={pattern.fullmatch(r["target"])[1] for r in rows}
assert len(owners)==1 and len(rows)==35,(len(rows),owners,rows)
owner=owners.pop()
source_text=(out/"builtin_impl_sources.gni").read_text().split("builtin_impl_tests",1)[0]
sources=set(re.findall(r'"([^"]+\.cc)"',source_text))
assert len(sources)==35
expected={"obj/flutter/third_party/dart/runtime/bin/"+owner+"."+s.removesuffix(".cc")+".o" for s in sources}
assert all(pathlib.PurePosixPath(r["source"]).name==pattern.fullmatch(r["target"])[2]+".cc" for r in rows)
assert {r["target"] for r in rows}==expected
actual={t for t in (out/"dart-builtin-all-candidate-targets.txt").read_text().splitlines() if pattern.fullmatch(t)[1]==owner}
assert actual==expected,(len(actual),sorted(expected-actual),sorted(actual-expected))
(out/"dart-builtin-device-targets.txt").write_text("\n".join(sorted(expected))+"\n")
(out/"selected-missing-targets.json").write_text(json.dumps({"owner":owner,"rows":rows},indent=2)+"\n")
print("AUDITED_DART_BUILTIN_OWNER",owner,"MISSING_ORIGINAL_TARGETS",len(expected),"ZERO_OTHER_OWNER_TARGETS",flush=True)
for t in sorted(expected): print(t)
PY
    # Scope retry only actual prior failures. Retain all 19 previous objects
    # exactly and leave the actual missing Mach trap dependency unmodified.
    cp "$out/selected-missing-targets.json" "$out/full-original-selection.json"
    python3 - "$out" "$RUNNER_TEMP/dart-builtin-prior" <<'PY'
import json,pathlib,sys
out,prior=map(pathlib.Path,sys.argv[1:])
orig=json.loads((out/"full-original-selection.json").read_text())
p=json.loads((prior/"manifest.json").read_text())
assert p["requested"]==35 and p["native_verified"]==19 and p["driver_equal"]==35
records={r["target"]:r for r in p["objects"]}; assert len(records)==35
assert set(records)=={r["target"] for r in orig["rows"]}
failed=[r for r in records.values() if r["status"]!="verified-native"]
assert len(failed)==16
bswap=[r for r in failed if "sys/_types.h" in r.get("error","")]
ioctl=[r for r in failed if "fdutils_macos.o" in r["target"] and "different language linkage" in r.get("error","")]
trap=[r for r in failed if "thread_macos.o" in r["target"] and "mach/mach_traps.h" in r.get("error","")]
assert len(bswap)==14 and len(ioctl)==1 and len(trap)==1
chosen={r["target"] for r in bswap+ioctl}; assert len(chosen)==15
(out/"dart-builtin-device-targets.txt").write_text("\n".join(sorted(chosen))+"\n")
(out/"selected-missing-targets.json").write_text(json.dumps({"owner":orig["owner"],"rows":[r for r in orig["rows"] if r["target"] in chosen]},indent=2)+"\n")
print("RETRY_ACTUAL_FAILED_TARGETS",len(chosen),"BYTEORDER",len(bswap),"IOCTL",len(ioctl),"MACH_TRAP_NOT_RETRIED",trap[0]["target"],flush=True)
PY
    mapfile -t targets < "$out/dart-builtin-device-targets.txt"
    ninja -C out/ios_release -t commands "${targets[@]}" > "$out/dart-builtin-ninja-commands.txt"
    python3 "$helper/scripts/gn-port-fetch-deps.py" "$src" "$out/dart-builtin-ninja-commands.txt" "$checkout/DEPS" --scan-include-dirs | tee "$out/header-only-deps.txt"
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
    # The earlier proven Dart AOT header portability hunk applies only when
    # the public compatibility snapshot does not have a usable libkern header.
    # Do not install the broad XNU include graph that failed this prior run.
    test ! -e "$sdk/usr/include/libkern/OSByteOrder.h"
    dart_dir="$src/flutter/third_party/dart"
    test "$(git -C "$dart_dir" hash-object runtime/platform/utils_macos.h)" = cae3427e69d5fd135a91ad02b6cb17dc26ffe311
    test "$(git -C "$helper" hash-object patches/dart-runtime-ios-port.patch)" = 9ee2aa4a84ccd89d701bf8f332753e7873d073b5
    # Use ONLY the unchanged first hunk/file from the exact prior patch;
    # no VM/thread or target TU changes.
    sed '/^--- a\/runtime\/vm\/os_thread_macos.cc$/,$d' "$helper/patches/dart-runtime-ios-port.patch" > "$out/exact-prior-dart-byteorder-header.patch"
    git -C "$dart_dir" apply --check "$out/exact-prior-dart-byteorder-header.patch"
    git -C "$dart_dir" apply "$out/exact-prior-dart-byteorder-header.patch"
    test "$(git -C "$dart_dir" diff --name-only)" = runtime/platform/utils_macos.h
    git -C "$dart_dir" diff --exit-code -- runtime/bin
    sha256sum "$out/exact-prior-dart-byteorder-header.patch" "$dart_dir/runtime/platform/utils_macos.h" | tee "$out/byteorder-profile-shas.txt"
    # Prove the actual public source formulas, not a replacement system header.
    evidence="$out/public-byteorder-c-linkage-evidence"; mkdir -p "$evidence"
    while read -r source dest blob; do
      curl -fLsS --retry 2 --max-time 120 "https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/$source" -o "$evidence/$dest"
      test "$(git hash-object "$evidence/$dest")" = "$blob"
      sha256sum "$evidence/$dest"
    done <<'PUBLIC'
libkern/libkern/OSByteOrder.h OSByteOrder.h 63d67d449677ef1eb72874ae9400383fbcd7efb8
libkern/libkern/_OSByteOrder.h _OSByteOrder.h 06232695d4c881e43bf1e15ead7da3ae7fe74a00
libkern/libkern/arm/_OSByteOrder.h arm-_OSByteOrder.h ad76091822d358124cb5eaffaec30d2826e6ddb5
bsd/sys/ioctl.h ioctl.xnu.h b5482799a6c13be3d1b7b025a6efb8806cb61807
PUBLIC
    python3 "$root/scripts/prove-dart-builtin-byteorder.py" "$evidence" "$sdk" "$dart_dir"
    "$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -std=c++20 -O2 -S -emit-llvm "$evidence/public-byteorder-proof.cpp" -o "$evidence/public-byteorder-proof.ll"
    python3 - "$evidence/public-byteorder-proof.ll" <<'PY'
import pathlib,re,sys
s=pathlib.Path(sys.argv[1]).read_text()
assert 'target triple = "arm64-apple-ios15.0.0"' in s
for bits in (16,32,64):
    for name in ("swap","little"):
        a=re.search(r"(?ms)^define[^\n]*@public_"+name+str(bits)+r"\([^\n]*\) [^\n]*\{\n(.*?)^\}",s)
        b=re.search(r"(?ms)^define[^\n]*@fallback_"+name+str(bits)+r"\([^\n]*\) [^\n]*\{\n(.*?)^\}",s)
        assert a and b,(bits,name)
        assert a.group(1)==b.group(1),(bits,name,a.group(1),b.group(1))
    print("ACTUAL_PUBLIC_BYTEORDER_BODY_EQUIVALENT",bits,"ARM64_IOS_LLVM_IR",flush=True)
PY
    "$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -std=c++20 -c "$evidence/ioctl-c-linkage-proof.cpp" -o "$evidence/ioctl-c-linkage-proof.o"
    "$clang_dir/bin/llvm-nm" --undefined-only "$evidence/ioctl-c-linkage-proof.o" | tee "$evidence/ioctl-c-linkage-proof.nm.txt"
    grep -E '[[:space:]]U[[:space:]]+_ioctl$' "$evidence/ioctl-c-linkage-proof.nm.txt"
    ! grep -E '__Z.*ioctl' "$evidence/ioctl-c-linkage-proof.nm.txt"
    # Entire selected production .cc source files remain unchanged; profile
    # records the narrowly ported include and C linkage metadata separately.
    git -C "$dart_dir" diff --exit-code -- runtime/bin
    test "$(git -C "$dart_dir" rev-parse HEAD)" = "$dart"
    # Recheck exact previously validated public Dart declaration ABI (not a target source).
    "$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -Werror -std=c++20 -c "$helper/scripts/verify-dart-device-header-abi.cpp" -o "$out/dart-public-header-probe.o"
    "$clang_dir/bin/llvm-objdump" --macho --private-headers "$out/dart-public-header-probe.o" > "$out/dart-public-header-probe.macho.txt"
    grep -E 'platform[[:space:]]+ios' "$out/dart-public-header-probe.macho.txt"
    # Scope exact original complete source files only. No other source or
    # generated-code dependency compilation; missing genuine generated inputs
    # remain an explicit diagnostic to be resolved by artifact reuse.
    test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
    git -C "$checkout" diff --exit-code -- engine/src/flutter/third_party/dart/runtime/bin
    python3 "$root/scripts/compile-dart-builtin-retry.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$RUNNER_TEMP/dart-builtin-global-index" "$RUNNER_TEMP/dart-builtin-historical-plan" "$RUNNER_TEMP/dart-builtin-prior"
    echo ALL_15_SELECTED_RETRY_TUS_NATIVE_VERIFIED_WITH_19_PRIOR_NO_LINK > "$out/status.txt"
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
