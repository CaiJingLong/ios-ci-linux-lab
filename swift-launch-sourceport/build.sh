#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/swift-launch-sourceport"
out="$root/lab-output/swift-launch-sourceport"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
rev=95122026668d749d712dbdb069255e7385e5029f
test "$(uname -m)" = x86_64
echo "PHASE verify original historical GN command inventory"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18293510875" > "$out/input-metadata.json"
jq -e '.id==18293510875 and .expired==false and .workflow_run.id==52876076194 and .digest=="sha256:739c15b5bf5c12c8428685854015b9c40f8865ff07f67fa30471bf702ecc024e"' "$out/input-metadata.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18293510875/zip" > "$work/inventory.zip"
echo "739c15b5bf5c12c8428685854015b9c40f8865ff07f67fa30471bf702ecc024e  $work/inventory.zip" | sha256sum -c
unzip -p "$work/inventory.zip" manifest.json > "$out/darwin-common-exact-missing.json"
echo "PHASE fetch exact Engine source headers and one current consumer TU, no GN rebuild"
checkout="$work/source"
git init -q "$checkout"
git -C "$checkout" remote add origin https://github.com/flutter/flutter.git
timeout 4m git -C "$checkout" -c protocol.version=2 fetch --filter=blob:none --depth 1 origin "$rev"
git -C "$checkout" sparse-checkout init --cone
git -C "$checkout" sparse-checkout set engine/src/flutter
timeout 3m git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
echo "$rev" > "$out/engine-source-revision.txt"
src="$checkout/engine/src"
mkdir -p "$src/out/ios_release/gen"
# Exact public checked-in C++ dependency headers from the Flutter DEPS pins.
for pair in "libcxx bd557f6f764d1e40b62528a13b124ce740624f8f libcxx" "libcxxabi a4dda1589d37a7e4b4f7a81ebad01b1083f2e726 libcxxabi" "llvm_libc 5af39a19a1ad51ce93972cdab206dcd3ff9b6afa libc"; do
  read -r name sha upstream <<< "$pair"
  p="$src/flutter/third_party/$name";mkdir -p "$p"
  git -C "$p" init -q
  timeout 3m git -C "$p" -c protocol.version=2 fetch --depth 1 "https://llvm.googlesource.com/llvm-project/$upstream" "$sha"
  git -C "$p" checkout --detach FETCH_HEAD
  test "$(git -C "$p" rev-parse HEAD)" = "$sha"
  echo "$name $sha" >> "$out/runtime-source-revisions.txt"
done
# Exact public Skia/Dart headers transitively required by current FlutterSceneLifeCycle.
for pair in "skia 0e5d8d1be81b22f5529a41cf4810dd89b63527ba https://skia.googlesource.com/skia.git include src modules third_party" "dart a1c36d80a694895d4174b7229251261d7d524d2d https://github.com/dart-lang/sdk.git runtime"; do
  read -r name sha url paths <<< "$pair"
  p="$src/flutter/third_party/$name";mkdir -p "$p"
  git -C "$p" init -q
  git -C "$p" remote add origin "$url"
  timeout 3m git -C "$p" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin "$sha"
  git -C "$p" sparse-checkout init --cone
  git -C "$p" sparse-checkout set $paths
  timeout 3m git -C "$p" checkout --detach FETCH_HEAD
  test "$(git -C "$p" rev-parse HEAD)" = "$sha"
  echo "$name $sha" >> "$out/runtime-source-revisions.txt"
done
# Exact public Abseil dependency pin from Flutter 3.50.3 DEPS.
absl="$src/third_party/abseil-cpp"
mkdir -p "$absl"
git -C "$absl" init -q
timeout 3m git -C "$absl" fetch --depth 1 https://chromium.googlesource.com/chromium/src/third_party/abseil-cpp ff6e8ce3e932c16cebd1611c8fc42c45080a0e55
git -C "$absl" checkout --detach FETCH_HEAD
test "$(git -C "$absl" rev-parse HEAD)" = ff6e8ce3e932c16cebd1611c8fc42c45080a0e55
echo 'abseil-cpp ff6e8ce3e932c16cebd1611c8fc42c45080a0e55' >> "$out/runtime-source-revisions.txt"
# Batch all known relevant public test/text/serialization header dependencies
# from the exact Flutter DEPS pin; no broad compilation.
fetch_public_dep() {
  local name="$1" sha="$2" remote="$3" paths="$4"
  local p="$src/flutter/third_party/$name"
  mkdir -p "$p"
  git -C "$p" init -q
  git -C "$p" remote add origin "$remote"
  timeout 3m git -C "$p" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin "$sha"
  git -C "$p" sparse-checkout init --cone
  git -C "$p" sparse-checkout set $paths
  timeout 3m git -C "$p" checkout --detach FETCH_HEAD
  test "$(git -C "$p" rev-parse FETCH_HEAD)" = "$sha"
  test "$(git -C "$p" rev-parse HEAD)" = "$(git -C "$p" rev-parse "$sha^{commit}")"
  echo "$name $sha $(git -C "$p" cat-file -t "$sha") $(git -C "$p" rev-parse HEAD)" > "$work/pin-$name.txt"
}
fetch_public_dep googletest e9907112b47255d50b4d343e7e2160bce8dc85d1 https://chromium.googlesource.com/external/github.com/google/googletest 'googletest/include googlemock/include' &
p1=$!
fetch_public_dep rapidjson 47253cab97e9cfe99dbd6b90836fc11589d7d802 https://flutter.googlesource.com/third_party/rapidjson 'include' &
p2=$!
fetch_public_dep flatbuffers 067bfdbde9b10c1beb5d6b02d67ae9db8b96f736 https://chromium.googlesource.com/external/github.com/google/flatbuffers 'include' &
p3=$!
wait "$p1"; wait "$p2"; wait "$p3"
fetch_public_dep icu 5aa526207171ecadf31597f0980a7b7ad8872f33 https://chromium.googlesource.com/chromium/deps/icu.git 'source/common source/i18n' &
p1=$!
fetch_public_dep harfbuzz 49844c32a7a3f6be371355a1213c952a3f4a44e7 https://flutter.googlesource.com/third_party/harfbuzz 'src' &
p2=$!
fetch_public_dep freetype2 db7276fd53cda30c7f0fcd6b11e2e8f43b4b5e82 https://flutter.googlesource.com/third_party/freetype2 'include' &
p3=$!
wait "$p1"; wait "$p2"; wait "$p3"
cat "$work"/pin-*.txt >> "$out/runtime-source-revisions.txt"
tudir="$src/flutter/shell/platform/darwin/ios/framework/Source"
test "$(git hash-object "$root/swift-uipress-sourceport/FlutterUIPressProxy.h")" = 7c3300fa442d2888cf188ce05b69f81b45c58084
cp "$root/swift-uipress-sourceport/FlutterUIPressProxy.h" "$tudir/"
cp "$tudir/FlutterUIPressProxy.h" "$out/"
echo "PHASE reproduce previous public compatibility-header profile"
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$work/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $work/isim.tar.gz" | sha256sum -c
tar -xzf "$work/isim.tar.gz" -C "$work" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/isim-0.36.0-linux-x86_64/sdk"
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.original.h"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys,re
p=pathlib.Path(sys.argv[1]);s=p.read_text()
for name,v in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
    s,n=re.subn(r'(?m)^#define '+name+r' [01]$',f'#define {name} {v}',s);assert n==1,name
p.write_text(s)
PY
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.device.h"
helper="$work/pinned-helper";mkdir -p "$helper"
while read -r name blob; do
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/CaiJingLong/ios-ci-linux-lab/91b69f91fb93e1cc790208fe3d2e1d3c08aa192a/scripts/$name" -o "$helper/$name"
  test "$(git hash-object "$helper/$name")" = "$blob"
done <<'LIST'
adapt-engine-device-headers.py a6fc52d069dfdaa24a88057636627f08b488744a
adapt-metal-device-headers.py e1b178387149ab19771ecf86f1efbc4462592b17
LIST
python3 "$helper/adapt-engine-device-headers.py" "$sdk" "$out/public-headers.patch"
python3 "$helper/adapt-metal-device-headers.py" "$sdk" "$out/metal-public-headers.patch"
avail="$work/availability-oss"
git init -q "$avail"
git -C "$avail" remote add origin https://github.com/apple-oss-distributions/AvailabilityVersions.git
timeout 3m git -C "$avail" fetch --depth 1 origin 149b1777f3e8c2133042d8e188f72e3adf6a7110
git -C "$avail" checkout --detach FETCH_HEAD
test "$(git -C "$avail" rev-parse HEAD)" = 149b1777f3e8c2133042d8e188f72e3adf6a7110
mkdir -p "$out/public-availability-generated"
python3 "$avail/availability" --preprocess "$avail/availability" "$work/availability-generated"
for name in AvailabilityVersions.h AvailabilityMacros.h; do
  python3 "$work/availability-generated" --preprocess "$avail/templates/$name" "$out/public-availability-generated/$name"
  test -s "$out/public-availability-generated/$name"
  if ! test -e "$sdk/usr/include/$name"; then cp "$out/public-availability-generated/$name" "$sdk/usr/include/$name"; fi
done
sha256sum "$out/public-availability-generated/"* "$sdk/usr/include/AvailabilityVersions.h" "$sdk/usr/include/AvailabilityMacros.h" > "$out/availability-header-shas.txt"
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
# Pin actual APSL CoreFoundation source declarations separately for audit;
# no runtime library or fake implementation is linked.
mkdir -p "$out/public-cf-source"
cf=dc54c6bb1c1e5e0b9486c1d26dd5bef110b20bf3
while read -r header blob; do
  curl -fsSL --retry 2 --max-time 60 "https://raw.githubusercontent.com/apple-oss-distributions/CF/$cf/$header" -o "$out/public-cf-source/$header"
  test "$(git hash-object "$out/public-cf-source/$header")" = "$blob"
  printf '%s %s %s\n' "$cf" "$header" "$blob" >> "$out/public-cf-source/pins.txt"
done <<'HEADERS'
CFBase.h aaca68ba7a1beaa6e6f1672b11a6f43cb7eda83a
CFData.h ee436ca86c2590539571a16e72d25b973704b4b2
CFNumber.h e97511375d0a0dbfb869ec4b0c12d80f9cca0756
CFString.h 9aaa942f2609bdb061fb3096f9d6531716a057be
CFDictionary.h b5c6194bd7ce6eea8774e6574413b46f998c9094
CFArray.h 96d98febdb012fd46a4975784125b7699fcf7eb5
HEADERS
# Retain the real public-compatible headers used for ABI review, not an Apple SDK.
find "$sdk" -name 'CoreFoundation.h' -o -name 'CFBase.h' -o -name 'CFData.h' -o -name 'CFString.h' -o -name 'CFNumber.h' -o -name 'CFDictionary.h' -o -name 'CFArray.h' -o -name 'CFPropertyList.h' -o -name 'NSDateFormatter.h' -o -name 'NSLocale.h' -o -name 'NSData.h' -o -name 'NSProcessInfo.h' | sort > "$out/compat-header-paths.txt"
mkdir -p "$out/compat-header-evidence"
while read -r p; do
  dest="$out/compat-header-evidence/${p#"$sdk/"}"
  mkdir -p "$(dirname "$dest")"; cp "$p" "$dest"
done < "$out/compat-header-paths.txt"
# This protocol header is an independently authored subset of publicly documented
# types, with no implementation. Exact Flutter sources remain unchanged.
notifications="$sdk/System/Library/Frameworks/UserNotifications.framework/Headers"
mkdir -p "$notifications"
test ! -e "$notifications/UNUserNotificationCenter.h"
cp "$root/engine-scene-lifecycle-exact/UNUserNotificationCenter.h" "$notifications/"
cp "$notifications/UNUserNotificationCenter.h" "$out/"
# Exact public-compatible CoreVideo umbrella is already part of the pinned
# open source compatibility release, no SDK synthesized. UIKit's compatible
# umbrella omitted this transitive type; restore the import and public forwards.
test -s "$sdk/System/Library/Frameworks/CoreVideo.framework/Headers/CoreVideo.h"
cp "$sdk/System/Library/Frameworks/CoreVideo.framework/Headers/CoreVideo.h" "$out/CoreVideo.public.h"
uikit="$sdk/System/Library/Frameworks/UIKit.framework/Headers/UIKit.h"
cp "$uikit" "$out/UIKit.before.h"
cat >> "$uikit" <<'HEADER'
#import <CoreVideo/CoreVideo.h>
// Public UIKit class names only; no local implementation.
// https://developer.apple.com/documentation/uikit/uiusernotificationsettings?language=objc
// https://developer.apple.com/documentation/uikit/uilocalnotification?language=objc
@class UIUserNotificationSettings, UILocalNotification;
#ifndef NS_EXTENSION_UNAVAILABLE_IOS
#define NS_EXTENSION_UNAVAILABLE_IOS(reason) __attribute__((availability(ios_app_extension, unavailable, message=reason)))
#endif
HEADER
cp "$uikit" "$out/UIKit.after.h"
echo "PHASE reuse prior verified real Impeller schemas without regenerating flatc"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18322523562" > "$out/scene-schema-artifact-metadata.json"
jq -e '.id==18322523562 and .expired==false and .workflow_run.id==52948977333 and .digest=="sha256:da3fa06fabbc9252ecb1703196237607e9735857358893efc7f2fec75bc09c3e"' "$out/scene-schema-artifact-metadata.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18322523562/zip" > "$work/scene-schema.zip"
echo "da3fa06fabbc9252ecb1703196237607e9735857358893efc7f2fec75bc09c3e  $work/scene-schema.zip" | sha256sum -c
gen="$src/out/ios_release/gen/flutter/impeller/runtime_stage"
mkdir -p "$gen" "$out/generated"
unzip -p "$work/scene-schema.zip" generated-sha256.txt > "$out/scene-generated-original-shas.txt"
for n in runtime_stage_types_flatbuffers.h runtime_stage_flatbuffers.h; do
  unzip -p "$work/scene-schema.zip" "generated/$n" > "$gen/$n"
  expected=$(awk -v n="$n" '$2 ~ ("/" n "$") {print $1}' "$out/scene-generated-original-shas.txt")
  test -n "$expected"
  echo "$expected  $gen/$n" | sha256sum -c
  cp "$gen/$n" "$out/generated/"
done
echo "PHASE exact pinned Flutter Clang driver"
clang_rev=07d67299a15ce03b053736e2d31a668ee0576987
clang_dir="$src/flutter/buildtools/linux-x64/clang"
mkdir -p "$clang_dir"
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:$clang_rev" -o "$work/clang.zip"
echo "6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$clang_dir"
"$clang_dir/bin/clang" --version | tee "$out/clang-version.txt"
echo "PHASE exact historic Objective-C LaunchEngine provenance and actual current public API"
port="$root/swift-launch-sourceport"
old=c5e3c2f1cc6df4bc9ce96c5fb11cba44b4f64c20
mkdir -p "$out/historical"
for pair in 'FlutterLaunchEngine.h 5a054f47194221909da888bfc43deaced87c22a7' 'FlutterLaunchEngine.m 6dbb6a0b93311a4ea673a294e5e00eda38a78518' 'FlutterLaunchEngineTest.mm e3a28edac0daaa03fa622900e040504b8f7f0cba'; do
  read -r n sha <<< "$pair"
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$old/engine/src/flutter/shell/platform/darwin/ios/framework/Source/$n" -o "$out/historical/$n"
  test "$(git hash-object "$out/historical/$n")" = "$sha"
done
ios="$src/flutter/shell/platform/darwin/ios/framework"
common="$src/flutter/shell/platform/darwin/common/framework"
test "$(git hash-object "$ios/Source/LaunchEngine.swift")" = b1468a44e6636c32e2013e8b62bada12aa2517a6
test "$(git hash-object "$ios/Headers/FlutterEngine.h")" = 16f0849f05182ef3547ea9fb71e6dc4720097d98
test "$(git hash-object "$common/Headers/FlutterDartProject.h")" = c1fd8db5053b82b9e474daff07b30aa3e144f21b
cp "$ios/Source/LaunchEngine.swift" "$ios/Headers/FlutterEngine.h" "$common/Headers/FlutterDartProject.h" "$out/"
cp "$port/FlutterLaunchEngine.h" "$port/FlutterLaunchEngine.m" "$out/"
cp "$src/flutter/LICENSE" "$out/UPSTREAM-LICENSE"
cp "$port/FlutterLaunchEngine.h" "$ios/Source/"
curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/CaiJingLong/ios-ci-linux-lab/050aad7ec824d651765811b060d136661cd24a49/swift-logger-port/FlutterLogger.h" -o "$ios/Source/FlutterLogger.h"
test "$(git hash-object "$ios/Source/FlutterLogger.h")" = bbc4171cf036bf47cf42d370cd1579de389047aa
cp "$ios/Source/FlutterLogger.h" "$out/"
echo "PHASE compile actual LaunchEngine port against original Flutter Engine public APIs"
"$clang_dir/bin/clang" -target arm64-apple-ios15.0 -isysroot "$sdk" -fobjc-arc -fblocks -Wall -Werror -I "$ios/Headers" -I "$common/Headers" -I "$port" -I "$src/flutter" -I "$src" -c "$port/FlutterLaunchEngine.m" -o "$out/FlutterLaunchEngine.o"
"$clang_dir/bin/llvm-objdump" --macho --private-headers "$out/FlutterLaunchEngine.o" > "$out/LaunchEngine.load-commands.txt"
"$clang_dir/bin/llvm-nm" --format=posix "$out/FlutterLaunchEngine.o" > "$out/LaunchEngine.symbols.txt"
python3 - "$out/FlutterLaunchEngine.o" <<'PY'
import sys,struct,pathlib
p=pathlib.Path(sys.argv[1]); b=p.read_bytes()
assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
assert struct.unpack_from("<I",b,12)[0]==1
off=32;platforms=[]
for _ in range(struct.unpack_from("<I",b,16)[0]):
 c,s=struct.unpack_from("<II",b,off);assert s>=8 and off+s<=len(b)
 if c==0x32: platforms.append(struct.unpack_from("<II",b,off+8))
 off+=s
assert platforms==[(2,0xf0000)],platforms
for sel in [b"acquireEngine\0",b"takeEngine\0",b"initWithName:project:allowHeadlessExecution:restorationEnabled:\0",b"run\0",b"isMainThread\0"]:
 assert sel in b,sel
PY
grep -Eq '^_OBJC_CLASS_\$_FlutterLaunchEngine [SD] ' "$out/LaunchEngine.symbols.txt"
grep -Eq '^_OBJC_CLASS_\$_FlutterEngine U ' "$out/LaunchEngine.symbols.txt"
grep -Eq '^_OBJC_CLASS_\$_FlutterDartProject U ' "$out/LaunchEngine.symbols.txt"
sha256sum "$out/FlutterLaunchEngine.o" | tee "$out/launch-native-sha.txt"
echo "PHASE behavior tests using explicitly isolated Flutter dependency double"
mkdir -p "$work/compatibility-runtime"
tar -xzf "$work/isim.tar.gz" -C "$work/compatibility-runtime"
isim="$work/compatibility-runtime/isim-0.36.0-linux-x86_64/bin/isim"
export PATH="$clang_dir/bin:$PATH" ISIM_DATA="$work/device" ISIM_HEADLESS=1 ISIM_STANDALONE=1 SDL_AUDIO_DRIVER=dummy
"$isim" cc -fobjc-arc -fblocks -Wall -Werror -I "$port/test-double" -I "$port" "$port/FlutterLaunchEngine.m" "$port/test_compatibility.m" -framework Foundation -o "$work/TestLaunch"
timeout 60s "$isim" run "$work/TestLaunch" --headless 2>&1 | tee "$out/launch-compatibility-tests.txt"
grep -Fxq 'LAUNCH_COMPATIBILITY_TEST_PASS 17 assertions' "$out/launch-compatibility-tests.txt"
echo "PHASE actual FlutterAppDelegate historical GN consumer"
python3 -u "$root/swift-launch-sourceport/compile.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$work" 
