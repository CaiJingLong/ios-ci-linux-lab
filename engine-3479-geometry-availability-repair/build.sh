#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-3479-pure-linux"
out="$root/lab-output/engine-3479-geometry-availability-repair"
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
git -C "$checkout" sparse-checkout set engine/src/build engine/src/flutter/fml engine/src/flutter/impeller engine/src/flutter/display_list engine/src/flutter/flow engine/src/flutter/lib engine/src/flutter/runtime engine/src/flutter/assets engine/src/flutter/txt engine/src/flutter/shell engine/src/flutter/third_party/tonic engine/src/flutter/third_party/spring_animation engine/src/flutter/testing engine/src/flutter/build/secondary/flutter/third_party/libcxx/config engine/src/flutter/common
timeout 180 git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
cmp "$checkout/DEPS" "$plan/DEPS.original"
src="$checkout/engine/src"
test "$(git hash-object "$src/flutter/build/secondary/flutter/third_party/libcxx/config/__config_site")" = f5696925ff8a0b82b82b9ada99bf3c9009cef7bb
python3 "$root/engine-3479-native-shell-ui-resume/fetch-deps.py" "$checkout" "$out"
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
# Reuse source-backed public Metal and Objective-C declarations previously built and audited.
test "$(git hash-object "$root/engine-3479-native-darwin65/adapt-metal-device-headers.py")" = e1b178387149ab19771ecf86f1efbc4462592b17
python3 "$root/engine-3479-native-darwin65/adapt-metal-device-headers.py" "$sdk" "$out/metal-public-headers.patch"
mkdir -p "$out/public-cf-source" "$out/public-foundation-declarations"
while read -r header blob; do
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/apple-oss-distributions/CF/dc54c6bb1c1e5e0b9486c1d26dd5bef110b20bf3/$header" -o "$out/public-cf-source/$header"
  test "$(git hash-object "$out/public-cf-source/$header")" = "$blob"
done <<'CF'
CFBase.h aaca68ba7a1beaa6e6f1672b11a6f43cb7eda83a
CFDictionary.h b5c6194bd7ce6eea8774e6574413b46f998c9094
CFData.h ee436ca86c2590539571a16e72d25b973704b4b2
CFString.h 9aaa942f2609bdb061fb3096f9d6531716a057be
CFPropertyList.h d07fa4a81148568c38b04f5cd8dd2f52bde71706
CFError.h 0b5ff491c0cd3ae9900ee9575bec7052222001e4
CF
while read -r header blob; do
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/gnustep/libs-base/09bf5dc2c0b648f27c52a601f30033e06feb2b99/Headers/Foundation/$header" -o "$out/public-foundation-declarations/$header"
  test "$(git hash-object "$out/public-foundation-declarations/$header")" = "$blob"
done <<'FOUNDATION'
NSBundle.h 61b8f47fa66e700f43a2527c76bda5e2e66aa719
NSURL.h ef166a7d21d679ed0a9f37c464c66ed81a9e476e
FOUNDATION
python3 "$root/engine-3479-native-darwin65/patch-objc-public.py" "$sdk" "$out"


curl -fLsS --max-time 60 https://raw.githubusercontent.com/apple-oss-distributions/objc4/objc4-818.2/runtime/objc.h -o "$out/apple-APSL-objc4-818.2-objc.h"
test "$(git hash-object "$out/apple-APSL-objc4-818.2-objc.h")" = 9e22d909ab5a0c8bda41ed3062b36c947d02d659
python3 "$root/engine-3479-native-embedder-retry5/apply-public-compat.py" "$sdk" "$out" "$RUNNER_TEMP/prior-metal-consumer-public.zip"

# Source-backed public declarations only: historical current runtime needed actual public generator+OSByteOrder.
# Use official open-source repositories; never copy a proprietary SDK or invent platform declarations.
avail="$work/availability-oss"
git init -q "$avail"
git -C "$avail" remote add origin https://github.com/apple-oss-distributions/AvailabilityVersions.git
timeout 180 git -C "$avail" fetch --depth 1 origin 149b1777f3e8c2133042d8e188f72e3adf6a7110
git -C "$avail" checkout --detach FETCH_HEAD
test "$(git -C "$avail" rev-parse HEAD)" = 149b1777f3e8c2133042d8e188f72e3adf6a7110
python3 "$avail/availability" --preprocess "$avail/availability" "$work/availability-generated"
for n in AvailabilityVersions.h AvailabilityMacros.h; do
  if ! test -e "$sdk/usr/include/$n"; then
    python3 "$work/availability-generated" --preprocess "$avail/templates/$n" "$sdk/usr/include/$n"
    test -s "$sdk/usr/include/$n"
    sha256sum "$sdk/usr/include/$n" >> "$out/availability-header-shas.txt"
  fi
done

mkdir -p "$out/public-availability-generated"
python3 "$work/availability-generated" --preprocess "$avail/templates/AvailabilityVersions.h" "$out/public-availability-generated/AvailabilityVersions.h"
cp "$avail/templates/Availability.h" "$out/availability-public-source.h"
python3 "$root/engine-3479-native-darwin-retry41/patch-public-retry.py" "$sdk" "$out" "$RUNNER_TEMP/prior-iosurface-docs.zip" "$root/engine-3479-native-darwin-retry41/UNUserNotificationCenter.h"

# OSS byteorder headers are evidence only. Do not import broad sys/_types or
# override the pre-existing __mbstate_t ABI. Use the already validated exact
# old Dart dependency-header source port, narrowly activated on iOS ARM64.
test ! -e "$sdk/usr/include/libkern/OSByteOrder.h"
dart_dir="$src/flutter/third_party/dart"
test "$(git hash-object "$dart_dir/runtime/platform/utils_macos.h")" = cae3427e69d5fd135a91ad02b6cb17dc26ffe311
test "$(git hash-object "$root/engine-3479-flutter-runtime-native/dart-runtime-ios-port.patch")" = 9ee2aa4a84ccd89d701bf8f332753e7873d073b5
sed '/^--- a\/runtime\/vm\/os_thread_macos.cc$/,$d' "$root/engine-3479-flutter-runtime-native/dart-runtime-ios-port.patch" > "$out/exact-byteorder-header-port.patch"
git -C "$dart_dir" apply --check "$out/exact-byteorder-header-port.patch"
git -C "$dart_dir" apply "$out/exact-byteorder-header-port.patch"
test "$(git -C "$dart_dir" diff --name-only)" = runtime/platform/utils_macos.h
git hash-object "$dart_dir/runtime/platform/utils_macos.h" > "$out/modified-dependency-blob.txt"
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
clang_rev=80743bd43fd5b38fedc503308e7a652e23d3ec93
clang_dir="$src/flutter/buildtools/linux-x64/clang"
mkdir -p "$clang_dir"
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:$clang_rev" -o "$work/clang.zip"
echo "2cb1c9337ce93fc48c245377e786975873b72684870c576109c2cc0830104b09  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$clang_dir"
"$clang_dir/bin/clang" --version | tee "$out/compiler-version.txt"
grep -Fq "$clang_rev" "$out/compiler-version.txt"
test "$(git hash-object "$root/engine-3479-flutter-runtime-native/prove-byteorder.py")" = 4c34ea18f704a42934485612f0f1bdc57a2f196c
python3 "$root/engine-3479-flutter-runtime-native/prove-byteorder.py" "$evidence" "$sdk" "$dart_dir"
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
build="$src/out/ios_release";mkdir -p "$build/gen"
python3 "$root/engine-3479-flutter-runtime-native/restore-generated.py" "$build" "$out" "$RUNNER_TEMP/older-msl.zip" "$RUNNER_TEMP/older-flatc.zip" "$plan" "$checkout" "$RUNNER_TEMP/older-runtime18.zip"
test "$(git -C "$dart_dir" diff --name-only)" = runtime/platform/utils_macos.h
python3 "$root/engine-3479-native-embedder-gpu34/restore-embed-headers.py" "$build" "$out" "$RUNNER_TEMP"
python3 "$root/engine-3479-native-darwin65/restore-swift-headers.py" "$build" "$out" "$RUNNER_TEMP"
git -C "$checkout" diff --exit-code -- engine/src/flutter/shell
python3 "$root/engine-3479-native-darwin-swift-consumers15/restore-actual-swift.py" "$sdk" "$build" "$out" "$RUNNER_TEMP/prior-old-swift-press-launch.zip"
test "$(git hash-object "$src/flutter/third_party/spring_animation/spring_animation.h")" = 9d200af90e8a192ec179687b90c92aad8cffa733
mkdir -p "$out/public-tail-sources"
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/gfx-rs/metal-rs/e47bc888d3837f85ea8b01c9e66ccf73236293b9/src/device.rs -o "$out/public-tail-sources/metal-device.rs"
test "$(git hash-object "$out/public-tail-sources/metal-device.rs")" = 7873f4b3117a2c92c9e141363e5e5dd9aed06368
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/burtonageo/MacTypes-sys/31b0f6bef264fe1475af5a19ed2d32ed34bf4a16/src/lib.rs -o "$out/public-tail-sources/mactypes.rs"
test "$(git hash-object "$out/public-tail-sources/mactypes.rs")" = 77417fe6b283c2acc0952cadb30e8bc7247c7537
while read -r header blob; do
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/apple-oss-distributions/libpthread/42d026df5b07825070f60134b980a1ec2552dfee/include/pthread/$header" -o "$out/public-tail-sources/$header"
  test "$(git hash-object "$out/public-tail-sources/$header")" = "$blob"
done <<'PTHREAD'
pthread.h 5cc8ada7844753fbc53cb9a1b367f902acb0b676
qos.h 9c1bfd8a2bbf45994ad1bed87ac4f5b55713cb8f
PTHREAD
curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/apple-oss-distributions/libpthread/42d026df5b07825070f60134b980a1ec2552dfee/include/sys/qos.h -o "$out/public-tail-sources/sys-qos.h"
test "$(git hash-object "$out/public-tail-sources/sys-qos.h")" = 2aa7dcd5c65306d9f3fe1578c9153ce14344728a
python3 "$root/engine-3479-native-darwin-last11/patch-public-and-source.py" "$sdk" "$checkout" "$out"
python3 "$root/engine-3479-native-darwin-last11/restore-actual-tail-swift.py" "$build" "$out" "$RUNNER_TEMP" "$checkout"
mkdir -p "$out/geometry-availability-docs"
while read -r name url digest; do
  curl -fLsS --retry 2 --max-time 60 "$url" -o "$out/geometry-availability-docs/$name.json"
  echo "$digest  $out/geometry-availability-docs/$name.json" | sha256sum -c
  jq -e '.metadata.platforms[] | select(.name=="iOS" and .introducedAt=="16.0")' "$out/geometry-availability-docs/$name.json" >/dev/null
done <<'DOCS'
UIEditMenuInteraction https://developer.apple.com/tutorials/data/documentation/uikit/uieditmenuinteraction.json d61725142e96d55293b9b118fc0c631607977c2b6870fd455f9299e489f9a6d4
UIEditMenuConfiguration https://developer.apple.com/tutorials/data/documentation/uikit/uieditmenuconfiguration.json 7e9826274cd7cb3f6bb4f6b531dab93cdf4b089d0af9895dbbca9577142618d5
UIWindowSceneGeometryPreferencesIOS https://developer.apple.com/tutorials/data/documentation/uikit/uiwindowscene/geometrypreferences/ios.json e76727f9b05b679bca9942be93fef21beab2621735822d3f4fdccc7f47bff59a
DOCS
shell_rc=0
python3 "$root/engine-3479-geometry-availability-repair/compile.py" "$checkout" "$build" "$clang_dir/bin" "$plan" "$out" "$sdk" "$RUNNER_TEMP" shell || shell_rc=$?
# Reconstruct exactly the original old Skia public-header profile separately,
# using the original selected producer's verified header patches, never use its prior objects.
mv "$sdk" "$work/previous-shell-sdk"
tar -xzf "$work/isim.tar.gz" -C "$work" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
test -d "$sdk"
cmp "$sdk/usr/include/TargetConditionals.h" "$plan/TargetConditionals.original.h"
cp "$plan/TargetConditionals.device.h" "$sdk/usr/include/TargetConditionals.h"
python3 "$root/scripts/adapt-engine-device-headers.py" "$sdk" "$out/skia-base-public-headers.patch"
cmp "$out/skia-base-public-headers.patch" "$plan/public-headers.patch"
python3 "$root/engine-3479-geometry-availability-repair/restore-skia-profile.py" "$sdk" "$out" "$RUNNER_TEMP/prior-geometry-skia.zip"
skia_rc=0
python3 "$root/engine-3479-geometry-availability-repair/compile.py" "$checkout" "$build" "$clang_dir/bin" "$plan" "$out" "$sdk" "$RUNNER_TEMP" skia || skia_rc=$?
echo "FINAL_GEOMETRY_AVAILABILITY_SOURCE_RECOMPILE_STATUS shell=$shell_rc skia=$skia_rc"
test "$shell_rc" = 0 && test "$skia_rc" = 0

