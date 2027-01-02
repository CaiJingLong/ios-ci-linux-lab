#!/usr/bin/env bash
# Experimental upstream GN host-toolchain port. Never claim a successful
# full engine until the real iPhoneOS framework dylib is compiled and linked.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/engine-gn-port"
profile="${REPAIR_PROFILE:?}"
case "$profile" in security|thread) ;; *) exit 2;; esac
out="$root/lab-output/engine-3503-product-io-leaf-r1/$profile"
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
    lane="$root/engine-3503-product-io-leaf-r1"
    repair="$lane/$profile.json"
    mapfile -t targets < <(python3 -c 'import json,sys;print("\n".join(json.load(open(sys.argv[1]))))' "$repair")
    test "${#targets[@]}" = 1
    ninja -C out/ios_release -t commands "${targets[@]}" > "$out/product-io-commands.txt"
    python3 "$lane/repair_receipt.py" preflight "$repair" "$out" out/ios_release
    if [ "$profile" = security ]; then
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
cxx="$clang_dir/bin/clang++"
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


      test "$(git hash-object "$dart_dir/runtime/bin/security_context_macos.cc")" = 6cb3374f9a036ed52702327257cd9be2e653bf27
      git -C "$dart_dir" apply --check "$out/dart-security-direct-leaf-port.patch"
      git -C "$dart_dir" apply "$out/dart-security-direct-leaf-port.patch"
      cmp "$dart_dir/runtime/bin/security_context_macos.cc" "$out/security_context_macos.modified.cc"
    else
      (cd "$root"; python3 "$lane/thread-transform.py")
    # Exact public XNU and libpthread source headers; never generate empty compatibility headers.
    evidence="$out/public-thread-evidence"; mkdir -p "$evidence"
    while read -r repo pin file blob dest; do
      mkdir -p "$evidence/$(dirname "$dest")"
      curl -fLsS --retry 2 --max-time 120 "https://raw.githubusercontent.com/apple-oss-distributions/$repo/$pin/$file" -o "$evidence/$dest"
      test "$(git hash-object "$evidence/$dest")" = "$blob"
      sha256sum "$evidence/$dest"
    done <<'PUBLIC'
xnu e7776783b89a353188416a9a346c6cdb4928faad osfmk/mach/mach_traps.h 7341d83d24984c8072809ca08095def664d1a7ee mach/mach_traps.h
xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea osfmk/mach/mach_traps.h 69280efb98d017a8d9793c4204b6f2b3cd8684b3 current-mach_traps.h
xnu e7776783b89a353188416a9a346c6cdb4928faad osfmk/mach/std_types.h 5815302d424fa4f1a955ebcc95ff2aaafb3a1df0 mach/std_types.h
xnu e7776783b89a353188416a9a346c6cdb4928faad osfmk/mach/clock_types.h 9b3d49a94b7847f3442d3b266df535166cd3370e mach/clock_types.h
xnu e7776783b89a353188416a9a346c6cdb4928faad osfmk/mach/time_value.h 8cfd37d74051c8139046081841ae38a7421393d7 mach/time_value.h
xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/arm/endian.h f5e555fe4eb19abfe7a082820f837de2d763860f machine/endian.h
xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/sys/_endian.h 79fa016695bc0214e9970eeb54a1f6116ebdd223 sys/_endian.h
xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/sys/_types.h 1d63f5c85ab8fb2a3a27d0bfc804c181f7a976b1 sys/_types.h
xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/arm/_types.h 44575038a90992ab4960f58baf8d497dd3ae3263 machine/_types.h
libpthread 42d026df5b07825070f60134b980a1ec2552dfee include/sys/_pthread/_pthread_types.h 123c31a583181e3014ade7bdb7ad9b9fe91fba81 sys/_pthread/_pthread_types.h
xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/sys/_types/_uuid_t.h 66e7da794913c541476cf4aaafb8dd87f5882100 sys/_types/_uuid_t.h
libpthread 42d026df5b07825070f60134b980a1ec2552dfee include/pthread/pthread.h 5cc8ada7844753fbc53cb9a1b367f902acb0b676 pthread-source.h
libpthread 42d026df5b07825070f60134b980a1ec2552dfee include/sys/_pthread/_pthread_types.h 123c31a583181e3014ade7bdb7ad9b9fe91fba81 pthread-types-source.h
xnu e7776783b89a353188416a9a346c6cdb4928faad osfmk/mach/vm_purgable.h 80ea756d9d63c4e1800c4f7da94b2d35ea413061 mach/vm_purgable.h
xnu e7776783b89a353188416a9a346c6cdb4928faad osfmk/mach/mach_voucher_types.h 65f9ac777612341c4411a4c4120e039bf6976347 mach/mach_voucher_types.h
xnu e7776783b89a353188416a9a346c6cdb4928faad osfmk/mach/mach_types.h 1bd7bac196022ae95f328198546de364c033de06 public-mach_types.h
xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/sys/cdefs.h 84d5aecf9a5e7651c52c44928df1f9c145776bc7 public-cdefs.h
xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/sys/errno.h 502fabcd0cbb57ce09ee4aa501b92c96929bb70e sys/errno.h
PUBLIC
    python3 "$root/engine-dart-public-thread1/public-thread.py" "$sdk" "$evidence" "$out"

      for probe_src in "$out"/public-abi-proofs/*.cpp; do
        "$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -Werror -std=c++20 -fsyntax-only "$probe_src"
      done
    fi
    for j in $(seq 1 25); do
      probe "product-io-dry-$j" ninja -C out/ios_release -n "${targets[@]}"
      if [ "$(cat "$out/product-io-dry-$j.exit")" = 0 ]; then break; fi
      if ! python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/product-io-dry-$j.log" "$checkout/DEPS"; then break; fi
    done
    python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/product-io-commands.txt" "$checkout/DEPS" --scan-include-dirs | tee "$out/product-header-only-deps.txt"
    probe product-io-ninja timeout 12m ninja -C out/ios_release -j 2 -k 0 "${targets[@]}"
    python3 "$lane/repair_receipt.py" final "$repair" "$out" out/ios_release "$clang_dir/bin/clang"
    test "$(cat "$out/product-io-ninja.exit")" = 0
    echo PRODUCT_IO_LEAF_TARGET_VERIFIED_NO_ENGINE_LINK > "$out/status.txt"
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
