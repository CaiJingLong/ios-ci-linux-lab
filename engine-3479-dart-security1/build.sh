#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-3479-pure-linux"
out="$root/lab-output/engine-3479-dart-security1"
plan="$RUNNER_TEMP/engine-3479-verified-plan"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
test "$(uname -m)" = x86_64
rev=89c39edfdfae2949f6806e4a315c0c08522238b7
checkout="$work/source"
git init -q "$checkout"
git -C "$checkout" remote add origin https://github.com/flutter/flutter.git
timeout 180 git -C "$checkout" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin "$rev"
git -C "$checkout" sparse-checkout init --cone
git -C "$checkout" sparse-checkout set engine/src/flutter/build/secondary/flutter/third_party/libcxx/config
timeout 180 git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
cmp "$checkout/DEPS" "$plan/DEPS.original"
src="$checkout/engine/src"
test "$(git hash-object "$src/flutter/build/secondary/flutter/third_party/libcxx/config/__config_site")" = f5696925ff8a0b82b82b9ada99bf3c9009cef7bb
python3 "$root/engine-3479-dart-security1/fetch-deps.py" "$checkout" "$out"
# Restore the exact open-source header profile from the older graph artifact.
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$work/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $work/isim.tar.gz" | sha256sum -c
tar -xzf "$work/isim.tar.gz" -C "$work" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/isim-0.36.0-linux-x86_64/sdk"
cmp "$sdk/usr/include/TargetConditionals.h" "$plan/TargetConditionals.original.h"
cp "$plan/TargetConditionals.device.h" "$sdk/usr/include/TargetConditionals.h"
test "$(git hash-object "$root/scripts/adapt-engine-device-headers.py")" = a6fc52d069dfdaa24a88057636627f08b488744a
python3 "$root/scripts/adapt-engine-device-headers.py" "$sdk" "$out/public-headers.patch"
cmp "$out/public-headers.patch" "$plan/public-headers.patch"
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
test "$(git hash-object "$root/engine-3479-dart-security1/prove-byteorder.py")" = 4c34ea18f704a42934485612f0f1bdc57a2f196c
python3 "$root/engine-3479-dart-security1/prove-byteorder.py" "$evidence" "$sdk" "$dart_dir"
clang_rev=80743bd43fd5b38fedc503308e7a652e23d3ec93
clang_dir="$src/flutter/buildtools/linux-x64/clang"
mkdir -p "$clang_dir"
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:$clang_rev" -o "$work/clang.zip"
echo "2cb1c9337ce93fc48c245377e786975873b72684870c576109c2cc0830104b09  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$clang_dir"
"$clang_dir/bin/clang" --version | tee "$out/compiler-version.txt"
grep -Fq "$clang_rev" "$out/compiler-version.txt"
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
test "$(git hash-object "$root/engine-3479-dart-security1/public-security.py")" = bdb3737a36600924d9911bece33bcb57fcccf393
test "$(git hash-object "$root/engine-3479-dart-security1/availability-closure.py")" = 49ba4190148967e00f7cc01157866d5aa3c445e3
test "$(git hash-object "$root/engine-3479-dart-security1/direct-leaf-port.py")" = 3a76625df513527d4008e77c8725eab1016b27ae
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
cp "$out/public-availability-generated/AvailabilityMacros.h" "$out/public-availability-generated/AvailabilityVersions.h" "$avgen/"
for n in Availability.h AvailabilityInternal.h AvailabilityInternalLegacy.h; do
  python3 "$avgen/availability" --preprocess "$avsrc/templates/$n" "$avgen/$n"
done
python3 "$avgen/availability" --preprocess "$avsrc/templates/os_availability.h" "$avgen/os/availability.h"
curl -fLsS --retry 2 --max-time 120 https://raw.githubusercontent.com/swiftlang/swift-corelibs-foundation/a8b50edda6d730571f491f5889bace2c6d4fece4/Sources/CoreFoundation/include/CFBase.h -o "$evidence/CFBase-public.h"
test "$(git hash-object "$evidence/CFBase-public.h")" = 24010055d060478e9abf10c7a540d6f555018b28
curl -fLsS --retry 2 --max-time 120 https://raw.githubusercontent.com/apple-oss-distributions/CarbonHeaders/214a9ae7ab3c0c78ddb50328ca226e6313c4c782/MacTypes.h -o "$evidence/MacTypes-public.h"
test "$(git hash-object "$evidence/MacTypes-public.h")" = 4c308f0c401763035caac959f2960c654047eaa1
python3 "$root/engine-3479-dart-security1/public-security.py" "$sdk" "$evidence" "$out"
python3 "$root/engine-3479-dart-security1/availability-closure.py" "$sdk" "$evidence" "$avgen" "$out"
# Narrow source port: use direct current public leaf headers, not broad Security umbrella.
curl -fLsS --retry 2 --max-time 120 https://raw.githubusercontent.com/apple-oss-distributions/CF/dc54c6bb1c1e5e0b9486c1d26dd5bef110b20bf3/CFDictionary.h -o "$evidence/CFDictionary-public.h"
test "$(git hash-object "$evidence/CFDictionary-public.h")" = b5c6194bd7ce6eea8774e6574413b46f998c9094
curl -fLsS --retry 2 --max-time 120 https://raw.githubusercontent.com/apple-oss-distributions/CF/dc54c6bb1c1e5e0b9486c1d26dd5bef110b20bf3/CFArray.h -o "$evidence/CFArray-public.h"
test "$(git hash-object "$evidence/CFArray-public.h")" = 96d98febdb012fd46a4975784125b7699fcf7eb5
curl -fLsS --retry 2 --max-time 120 https://raw.githubusercontent.com/apple-oss-distributions/CF/dc54c6bb1c1e5e0b9486c1d26dd5bef110b20bf3/CFBase.h -o "$evidence/CFBase-array-public.h"
test "$(git hash-object "$evidence/CFBase-array-public.h")" = aaca68ba7a1beaa6e6f1672b11a6f43cb7eda83a
curl -fLsS --retry 2 --max-time 120 https://raw.githubusercontent.com/apple-oss-distributions/Security/db15acbe6a7f257a859ad9a3bb86097bfe0679d9/base/SecBase.h -o "$evidence/current-SecBase.h"
test "$(git hash-object "$evidence/current-SecBase.h")" = 84fd5386f80fb9a2ea240198762353323d410c39
curl -fLsS --retry 2 --max-time 120 https://raw.githubusercontent.com/dart-lang/sdk/416e33b0ffaef062a60ec966bb8c82ed2b83f128/runtime/bin/security_context_macos.cc -o "$evidence/security_context_macos.cc"
test "$(git hash-object "$evidence/security_context_macos.cc")" = 6cb3374f9a036ed52702327257cd9be2e653bf27
python3 "$root/engine-3479-dart-security1/direct-leaf-port.py" "$sdk" "$evidence" "$out"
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


cmp "$evidence/security_context_macos.cc" "$dart_dir/runtime/bin/security_context_macos.cc"
cp "$out/security_context_macos.modified.cc" "$dart_dir/runtime/bin/security_context_macos.cc"
build="$src/out/ios_release";mkdir -p "$build/gen"
test "$(git -C "$dart_dir" diff --name-only | sort | tr '\n' ' ')" = "runtime/bin/security_context_macos.cc runtime/platform/utils_macos.h "
python3 "$root/engine-3479-dart-security1/compile.py" "$checkout" "$build" "$clang_dir/bin" "$plan" "$out"
