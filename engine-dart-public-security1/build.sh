#!/usr/bin/env bash
# Experimental upstream GN host-toolchain port. Never claim a successful
# full engine until the real iPhoneOS framework dylib is compiled and linked.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
group=dart-public-security-direct-leaf-port
work="${RUNNER_TEMP:?}/engine-dart-public-security1"
out="$root/lab-output/engine-dart-public-security1"
mkdir -p "$work" "$out"
helper="$work/pinned-helper"
helper_rev=8d9332dd849456ececc4b8ab550db859e9383554
while read -r path sha; do
  mkdir -p "$helper/$(dirname "$path")"
  git -C "$root" show "$helper_rev:$path" > "$helper/$path"
  test "$(git hash-object "$helper/$path")" = "$sha"
done <<'LIST'
scripts/adapt-engine-device-headers.py a6fc52d069dfdaa24a88057636627f08b488744a
scripts/adapt-metal-device-headers.py e1b178387149ab19771ecf86f1efbc4462592b17
scripts/gn-port-fetch-deps.py c7571866b6f3127fa677b940a1d4c19cd7c3db30
patches/flutter-engine-linux-host-gn.patch ad5d2e9ec62fa0539562c76979aba6712b685673
LIST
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
cmp "$out/TargetConditionals.original.h" "$RUNNER_TEMP/dart-old/TargetConditionals.original.h"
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
cmp "$out/TargetConditionals.device.h" "$RUNNER_TEMP/dart-old/TargetConditionals.device.h"
python3 "$helper/scripts/adapt-engine-device-headers.py" "$sdk" "$out/public-headers.patch"
cmp "$out/public-headers.patch" "$RUNNER_TEMP/dart-old/public-headers.patch"
test "$(git -C "$root" hash-object scripts/adapt-dart-device-headers.py)" = 652727d64113f32cf0f316db0235c3c8b6bb7a43
python3 "$root/scripts/adapt-dart-device-headers.py" "$sdk" "$out/dart-public-headers.patch"
cmp "$out/dart-public-headers.patch" "$RUNNER_TEMP/dart-old/dart-public-headers.patch"
# Exact public Apple OSS Security source header bodies, not proprietary SDK.
evidence="$out/public-security-evidence"; mkdir -p "$evidence"
while read -r pin file blob dest; do
  curl -fLsS --retry 2 --max-time 120 "https://raw.githubusercontent.com/apple-oss-distributions/Security/$pin/$file" -o "$evidence/$dest"
  test "$(git hash-object "$evidence/$dest")" = "$blob"
  sha256sum "$evidence/$dest"
done <<'PUBLIC'
efe2b07be0b32e50642a36bf5db3e23b256d4786 OSX/libsecurity_ssl/lib/SecureTransport.h f884dee9e1cfe79255ad06290044e1e84f1ae08d SecureTransport.h
efe2b07be0b32e50642a36bf5db3e23b256d4786 OSX/libsecurity_ssl/lib/CipherSuite.h 8d352897cf29dbc6bee757e6ec7c3495c55c8e02 CipherSuite.h
efe2b07be0b32e50642a36bf5db3e23b256d4786 trust/SecTrust.h 3783409e8c628acdbd851b0793709b0b83ddecae SecTrust.h
efe2b07be0b32e50642a36bf5db3e23b256d4786 trust/SecCertificate.h d3c1971167f3e62a08285cc9bd9da2da1f101abe SecCertificate.h
efe2b07be0b32e50642a36bf5db3e23b256d4786 trust/SecPolicy.h 04b25e74a9934e7d6adc8dec1dd86f7a86c161ba SecPolicy.h
efe2b07be0b32e50642a36bf5db3e23b256d4786 base/SecBase.h f8808db602f7478f288b1544cec308a4981ec4e8 SecBase.h
db15acbe6a7f257a859ad9a3bb86097bfe0679d9 OSX/libsecurity_ssl/lib/SecureTransport.h 7dbf0d4cce5811cb3e14120db39647263190ade1 current-SecureTransport.h
db15acbe6a7f257a859ad9a3bb86097bfe0679d9 trust/headers/SecTrust.h 70c966b5d1b48712954af39742787720f48e1d27 current-SecTrust.h
db15acbe6a7f257a859ad9a3bb86097bfe0679d9 trust/headers/SecPolicy.h 98f9cbc59638a8abe9b18b8f653809e71a12c347 current-SecPolicy.h
db15acbe6a7f257a859ad9a3bb86097bfe0679d9 trust/headers/SecCertificate.h 9f9a2d088a3208abc5ee6b87364d240ca16e3aeb current-SecCertificate.h
PUBLIC
curl -fLsS --retry 2 --max-time 120 "https://raw.githubusercontent.com/swiftlang/swift-corelibs-foundation/a8b50edda6d730571f491f5889bace2c6d4fece4/Sources/CoreFoundation/include/CFAvailability.h" -o "$evidence/CFAvailability-public.h"
test "$(git hash-object "$evidence/CFAvailability-public.h")" = c74e8cbe23064b285ac4062ff572f79e22350a5d
sha256sum "$evidence/CFAvailability-public.h"
# Public APSL CarbonHeaders source supplies the exact legacy DEPRECATED_ATTRIBUTE
# dependency of SecBase.h. It is not a modern iOS Availability.h replacement.
curl -fLsS --retry 2 --max-time 120 https://raw.githubusercontent.com/apple-oss-distributions/CarbonHeaders/214a9ae7ab3c0c78ddb50328ca226e6313c4c782/AvailabilityMacros.h -o "$evidence/AvailabilityMacros.h"
test "$(git hash-object "$evidence/AvailabilityMacros.h")" = 9f045d8bf5d517d48954e3c3b2b065507e8ea5de
sha256sum "$evidence/AvailabilityMacros.h"
# Pin public Apple AvailabilityVersions sources and use its generator directly.
avsrc="$work/public-availability-source"
avgen="$work/public-availability-generated"
mkdir -p "$avsrc/templates" "$avgen/os"
while read -r path blob; do
  curl -fLsS --retry 2 --max-time 120 "https://raw.githubusercontent.com/apple-oss-distributions/AvailabilityVersions/149b1777f3e8c2133042d8e188f72e3adf6a7110/$path" -o "$avsrc/$path"
  test "$(git hash-object "$avsrc/$path")" = "$blob"
done <<'AVSRC'
availability 1abd7116f72a0be9cb867d5c2a53661d2205a725
availability.dsl 385b9b453170fd68294044b133010e4143a5598b
templates/Availability.h 39624e1bfc2e00e1ed979713a52afe42c14b9a63
templates/AvailabilityInternal.h d95c8486474eee843e3903a35791de5c89612b5f
templates/AvailabilityInternalLegacy.h 9e91f2ddc97cdbc0b664ab5d5028c6e3799c546e
templates/AvailabilityMacros.h 37fed18a4a2c5a86b0ea1e4991b8325be034064b
templates/AvailabilityVersions.h aa657d1990b21abddcefac9e8fc3df4fe01c7940
templates/os_availability.h b3fc5017223b941f05512318dc5db33db3086723
AVSRC
python3 "$avsrc/availability" --preprocess "$avsrc/availability" "$avgen/availability"
# The previous green portable-originals run generated these exact two public headers.
cp "$RUNNER_TEMP/availability-prior/AvailabilityMacros.h" "$RUNNER_TEMP/availability-prior/AvailabilityVersions.h" "$avgen/"
for n in Availability.h AvailabilityInternal.h AvailabilityInternalLegacy.h; do
  python3 "$avgen/availability" --preprocess "$avsrc/templates/$n" "$avgen/$n"
done
python3 "$avgen/availability" --preprocess "$avsrc/templates/os_availability.h" "$avgen/os/availability.h"
curl -fLsS --retry 2 --max-time 120 https://raw.githubusercontent.com/swiftlang/swift-corelibs-foundation/a8b50edda6d730571f491f5889bace2c6d4fece4/Sources/CoreFoundation/include/CFBase.h -o "$evidence/CFBase-public.h"
test "$(git hash-object "$evidence/CFBase-public.h")" = 24010055d060478e9abf10c7a540d6f555018b28
curl -fLsS --retry 2 --max-time 120 https://raw.githubusercontent.com/apple-oss-distributions/CarbonHeaders/214a9ae7ab3c0c78ddb50328ca226e6313c4c782/MacTypes.h -o "$evidence/MacTypes-public.h"
test "$(git hash-object "$evidence/MacTypes-public.h")" = 4c308f0c401763035caac959f2960c654047eaa1
python3 "$root/engine-dart-public-security1/public-security.py" "$sdk" "$evidence" "$out"
python3 "$root/engine-dart-public-security1/availability-closure.py" "$sdk" "$evidence" "$avgen" "$out"
# Narrow source port: use direct current public leaf headers, not broad Security umbrella.
curl -fLsS --retry 2 --max-time 120 https://raw.githubusercontent.com/apple-oss-distributions/CF/dc54c6bb1c1e5e0b9486c1d26dd5bef110b20bf3/CFDictionary.h -o "$evidence/CFDictionary-public.h"
test "$(git hash-object "$evidence/CFDictionary-public.h")" = b5c6194bd7ce6eea8774e6574413b46f998c9094
curl -fLsS --retry 2 --max-time 120 https://raw.githubusercontent.com/apple-oss-distributions/CF/dc54c6bb1c1e5e0b9486c1d26dd5bef110b20bf3/CFArray.h -o "$evidence/CFArray-public.h"
test "$(git hash-object "$evidence/CFArray-public.h")" = 96d98febdb012fd46a4975784125b7699fcf7eb5
curl -fLsS --retry 2 --max-time 120 https://raw.githubusercontent.com/apple-oss-distributions/CF/dc54c6bb1c1e5e0b9486c1d26dd5bef110b20bf3/CFBase.h -o "$evidence/CFBase-array-public.h"
test "$(git hash-object "$evidence/CFBase-array-public.h")" = aaca68ba7a1beaa6e6f1672b11a6f43cb7eda83a
curl -fLsS --retry 2 --max-time 120 https://raw.githubusercontent.com/apple-oss-distributions/Security/db15acbe6a7f257a859ad9a3bb86097bfe0679d9/base/SecBase.h -o "$evidence/current-SecBase.h"
test "$(git hash-object "$evidence/current-SecBase.h")" = 84fd5386f80fb9a2ea240198762353323d410c39
curl -fLsS --retry 2 --max-time 120 https://raw.githubusercontent.com/dart-lang/sdk/a1c36d80a694895d4174b7229251261d7d524d2d/runtime/bin/security_context_macos.cc -o "$evidence/security_context_macos.cc"
test "$(git hash-object "$evidence/security_context_macos.cc")" = 6cb3374f9a036ed52702327257cd9be2e653bf27
python3 "$root/engine-dart-public-security1/direct-leaf-port.py" "$sdk" "$evidence" "$out"
# Bounded header-only (host Clang) preflight before GN/dependency materialization.
# The original compiler/CC1 and ABI checks are repeated by package.py later.
echo PHASE public-security-header-only-preflight
proof="$out/public-abi-proofs"
cxx="$(command -v clang++ )"
common=(-target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -std=c++20 -fsyntax-only)
"$cxx" "${common[@]}" -Werror "$proof/security_context_macos.cpp" 2>&1 | tee "$proof/early-positive.log"
if "$cxx" "${common[@]}" -Werror=deprecated-declarations "$proof/security-deprecation-negative.cpp" > "$proof/early-deprecation-negative.log" 2>&1; then echo UNEXPECTED_ACCEPTANCE_DEPRECATED; exit 1; fi
grep -F 'public_security_deprecation_fixture' "$proof/early-deprecation-negative.log"
grep -F 'deprecated-declarations' "$proof/early-deprecation-negative.log"
if "$cxx" "${common[@]}" -Werror=unguarded-availability "$proof/security-availability-negative.cpp" > "$proof/early-availability-negative.log" 2>&1; then echo UNEXPECTED_ACCEPTANCE_UNGUARDED; exit 1; fi
grep -F 'public_security_future_fixture' "$proof/early-availability-negative.log"
grep -F 'unguarded-availability' "$proof/early-availability-negative.log"
if "$cxx" "${common[@]}" -Werror=deprecated-declarations "$proof/security-direct-modern-deprecation-negative.cpp" > "$proof/early-modern-deprecation-negative.log" 2>&1; then echo UNEXPECTED_ACCEPTANCE_MODERN_DEPRECATED; exit 1; fi
grep -F 'SecCertificateCopySerialNumber' "$proof/early-modern-deprecation-negative.log"
grep -F 'deprecated-declarations' "$proof/early-modern-deprecation-negative.log"
echo PUBLIC_SECURITY_DIRECT_LEAF_PORT_EARLY_GATE_PASS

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
echo "PHASE exact-public-XNU-body-replay"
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
    case "$host" in x64) expected=6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3;; arm64) expected=d9184447ddffff3697036c312e6faf884f27ccb6889475737ee3e6d1e7603861;; esac
    echo "$expected  $work/clang.zip" | sha256sum -c
    sha256sum "$work/clang.zip" | tee "$out/clang-archive-sha.txt"
    unzip -q "$work/clang.zip" -d "$clang_dir"
    "$clang_dir/bin/clang" --version | tee -a "$out/versions.txt"
    probe gn-exact-clang "$work/gn" gen out/ios_release --script-executable="$(command -v python3)" --check --args="$args linux_ios_clang_dir=\"$clang_dir/bin\""
    test "$(cat "$out/gn-exact-clang.exit")" = 0
    # Fetch only actual pinned dependencies for the libcxx source set.
    for pair in "libcxx bd557f6f764d1e40b62528a13b124ce740624f8f" "libcxxabi a4dda1589d37a7e4b4f7a81ebad01b1083f2e726" "llvm_libc 5af39a19a1ad51ce93972cdab206dcd3ff9b6afa"; do
      read -r dir sha <<< "$pair"
      path="$src/flutter/third_party/$dir"
      upstream="$dir"; if [ "$dir" = llvm_libc ]; then upstream=libc; fi
      if [ ! -d "$path/.git" ]; then
        mkdir -p "$path"
        git -C "$path" init -q
        git -C "$path" -c protocol.version=2 fetch --depth 1 "https://llvm.googlesource.com/llvm-project/$upstream" "$sha"
        git -C "$path" checkout --detach FETCH_HEAD
      fi
      test "$(git -C "$path" rev-parse HEAD)" = "$sha"
      printf '%s %s\n' "$dir" "$sha" >> "$out/runtime-source-revisions.txt"
    done
    # Exact historical Dart AOT source overlay, no new edits to Dart IO.
    test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
    dartdir="$src/flutter/third_party/dart"
    test "$(git -C "$dartdir" rev-parse HEAD)" = "$dart"
    test "$(git -C "$root" hash-object patches/dart-runtime-ios-port.patch)" = 9ee2aa4a84ccd89d701bf8f332753e7873d073b5
    cmp "$root/patches/dart-runtime-ios-port.patch" "$RUNNER_TEMP/dart-old/dart-runtime-ios-port.patch"
    git -C "$dartdir" apply --check "$RUNNER_TEMP/dart-old/dart-runtime-ios-port.patch"
    git -C "$dartdir" apply "$RUNNER_TEMP/dart-old/dart-runtime-ios-port.patch"
    git -C "$dartdir" diff --name-only > "$out/dart-overlay-changed-files.txt"
    test -z "$(grep '^runtime/bin/' "$out/dart-overlay-changed-files.txt" || true)"
    cp "$RUNNER_TEMP/dart-old/dart-runtime-ios-port.patch" "$out/dart-runtime-ios-port.patch"
    test "$(git hash-object "$dartdir/runtime/bin/security_context_macos.cc")" = 6cb3374f9a036ed52702327257cd9be2e653bf27
    git -C "$dartdir" apply --check "$out/dart-security-direct-leaf-port.patch"
    git -C "$dartdir" apply "$out/dart-security-direct-leaf-port.patch"
    cmp "$dartdir/runtime/bin/security_context_macos.cc" "$out/security_context_macos.modified.cc"
    git -C "$dartdir" diff --name-only -- runtime/bin > "$out/modified-port-dart-source-files.txt"
    grep -x 'runtime/bin/security_context_macos.cc' "$out/modified-port-dart-source-files.txt"
    test "$(wc -l < "$out/modified-port-dart-source-files.txt")" = 1
    printf 'engine %s\ndart %s\n' "$rev" "$dart" > "$out/source-revision.txt"
    "$work/gn" desc out/ios_release "//flutter/third_party/dart/runtime/bin:common_embedder_dart_io" --script-executable="$(command -v python3)" > "$out/gn-description.txt"
    "$work/gn" desc out/ios_release "//flutter/third_party/dart/runtime/bin:common_embedder_dart_io" deps --all --script-executable="$(command -v python3)" > "$out/gn-dependencies.txt"
    cp "$dartdir/runtime/bin/BUILD.gn" "$out/source-set.BUILD.gn"
    cp flutter/build/secondary/flutter/third_party/libcxx/config/__config_site "$out/libcxx.__config_site"
    grep -F '#define _LIBCPP_ABI_NAMESPACE __fl' "$out/libcxx.__config_site"
    ninja -C out/ios_release -t targets all | awk -F ': ' '$1 ~ /^obj\/flutter\/third_party\/dart\/runtime\/bin\// && $1 ~ /\/(common_embedder_dart_io|libdart_builtin)\.[^/]+\.o$/ {print $1}' | sort -u > "$out/all-generated-group-device-targets.txt"
    # Exact original Dart TUs stay unchanged; no other production source is compiled.
    python3 "$root/engine-dart-public-security1/package.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$RUNNER_TEMP/coverage" "$group" "$root" "$sdk"
    exit 0
  fi
  # Resolve only actual missing GN input repositories, using exact DEPS URLs
  # and revisions, with a bounded count. Don't download arbitrary URLs or
  # fabricate missing generated headers/toolchain files.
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
