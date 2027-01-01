#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-3479-pure-linux"
out="$root/lab-output/engine-3479-dart-io-residual8"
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
python3 "$root/engine-3479-dart-io-residual8/fetch-deps.py" "$checkout" "$out"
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
test "$(git hash-object "$root/engine-3479-dart-io-residual8/prove-byteorder.py")" = 4c34ea18f704a42934485612f0f1bdc57a2f196c
python3 "$root/engine-3479-dart-io-residual8/prove-byteorder.py" "$evidence" "$sdk" "$dart_dir"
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

# Re-run the exact previously source-backed public declaration adapters against the older compiler/profile.
test "$(git hash-object "$root/engine-3479-dart-io-residual8/public-headers.py")" = ea4db52080768ff69daf93bce2f234c6b17bd8c9
test "$(git hash-object "$root/engine-3479-dart-io-residual8/public-next.py")" = f603eda93dbf1e153820dc081e39c2244b1f431c
test "$(git hash-object "$root/engine-3479-dart-io-residual8/public-signal.py")" = a27b6970ade44349e723e57025e742191fbdc916
# Pin actual public Apple XNU source texts; no SDK or image download.
evidence="$out/public-xnu-source-evidence"
mkdir -p "$evidence"
while read -r file blob; do
  mkdir -p "$evidence/$(dirname "$file")"
  curl -fLsS --retry 2 --max-time 120 "https://raw.githubusercontent.com/apple-oss-distributions/xnu/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/$file" -o "$evidence/$file"
  test "$(git hash-object "$evidence/$file")" = "$blob"
  sha256sum "$evidence/$file"
done <<'PUBLIC'
bsd/sys/syslimits.h 2953c2f5c60748e8eacb7b70fd03c658902121f1
bsd/sys/stat.h 23b01a1fe3f447d30b3ff023f3d623e97e665a8d
bsd/sys/_types/_u_int.h 161b3baf14192e3b90c355409581d89dd83f1457
bsd/sys/_types/_s_ifmt.h 1139cb25b76e22215df0f6b98905a85f2f76015f
bsd/netinet6/in6.h b9f255f5e925d517a9228769058a8e16d2e021d5
bsd/sys/socket.h 2dcc0c0bde60a4776c310dd406affdeca2d3b23b
bsd/sys/ttycom.h da2afe5069eae9f85416887b59ffb97bca8f3659
bsd/sys/ioccom.h f9d23260e300cdf39ea874db89969877068483dc
bsd/sys/_types.h 5aa02f270135bca45af4d073df9ca7279091ef6e
bsd/arm/_types.h 51cc23c7cf756e56652cdcf3c0149e22329f10dd
PUBLIC
python3 "$root/engine-3479-dart-io-residual8/public-headers.py" "$sdk" "$evidence" "$out"
extra="$out/public-file-socket-evidence"
mkdir -p "$extra"
while read -r repo pin file blob dest; do
  mkdir -p "$extra/$(dirname "$dest")"
  curl -fLsS --retry 2 --max-time 120 "https://raw.githubusercontent.com/$repo/$pin/$file" -o "$extra/$dest"
  test "$(git hash-object "$extra/$dest")" = "$blob"
  sha256sum "$extra/$dest"
done <<'PUBLIC_NEXT'
apple-oss-distributions/copyfile f4dd71b87416a556494aaefec8df22e8780d6f88 copyfile.h 1e98a995190e2b207dc64f04fb50c4e3f084bf79 copyfile-166.h
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/ioctl.h b5482799a6c13be3d1b7b025a6efb8806cb61807 new/ioctl.h
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/filio.h 27257d82cc4656f0aa88dc4a41258110aac44b00 new/filio.h
apple-oss-distributions/xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/sys/socket.h 39fb2f9916d6a01f1c6df63e70a7fe1b7578d7f3 old/socket.h
apple-oss-distributions/xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/sys/_types/_iovec_t.h f89c7306f2000b99c9ba7427003cae75b71ea87f old/iovec.h
apple-oss-distributions/xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/sys/fcntl.h 67c657679f328103751e19e95932f3d5b6b26db2 old/fcntl.h
apple-oss-distributions/xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/sys/cdefs.h 84d5aecf9a5e7651c52c44928df1f9c145776bc7 old/cdefs.h
apple-oss-distributions/xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/arm/_param.h a11527191954f37c7721ed75e05eae1bfd74ec27 old/arm-param.h
apple-oss-distributions/xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/arm/_types.h 44575038a90992ab4960f58baf8d497dd3ae3263 old/arm-types.h
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/fcntl.h 0fceed9045da36a4295fd318715b8bd06212164a new/fcntl.h
apple-oss-distributions/Libc dbde50970329ace8793fca2b63d708d280c33d88 include/utime.h 106e494940b9ad03d9749cfab0fa09d6d2f9e322 utime-1507.h
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/mman.h c40ffd34a63b1c690afd386c8cd30a7c06bda9f9 new/mman.h
apple-oss-distributions/xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/sys/mman.h 4ec0f06f3c14f66aa59ffd1ca085b1d39712ce70 old/mman.h
PUBLIC_NEXT
python3 "$root/engine-3479-dart-io-residual8/public-next.py" "$sdk" "$evidence" "$extra" "$out"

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
python3 "$root/engine-3479-dart-io-residual8/public-signal.py" "$sdk" "$evidence" "$out"

for proof in "$out/public-abi-proofs/"*.cpp; do
  "$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -std=c++20 -Werror -c "$proof" -o "$proof.o"
  "$clang_dir/bin/llvm-objdump" --macho --private-headers "$proof.o" | grep -Eq 'platform[[:space:]]+ios'
done
build="$src/out/ios_release";mkdir -p "$build/gen"
test "$(git -C "$dart_dir" diff --name-only)" = runtime/platform/utils_macos.h
python3 "$root/engine-3479-dart-io-residual8/compile.py" "$checkout" "$build" "$clang_dir/bin" "$plan" "$out"
