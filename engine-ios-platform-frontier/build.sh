#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-ios-platform-frontier-$FRONTIER_GROUP"
out="$root/lab-output/engine-ios-platform-frontier-$FRONTIER_GROUP"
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
echo "PHASE exact public historical accessibility provenance"
port="$root/swift-accessibility-sourceport"
ios="$src/flutter/shell/platform/darwin/ios/framework"
common="$src/flutter/shell/platform/darwin/common/framework"
old=f00416086506bc5c2036ecf8376c69d6e4351ff2
curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$old/engine/src/flutter/shell/platform/darwin/ios/framework/Source/FlutterViewController.mm" -o "$out/historical-FlutterViewController.mm"
test "$(git hash-object "$out/historical-FlutterViewController.mm")" = 48480ec61cd9da8b74a03e12610d20766bdf3300
test "$(git hash-object "$ios/Source/AccessibilityFeatures.swift")" = de21e82711472d4a568c82cdbfef141b84786774
test "$(git hash-object "$ios/Source/KeyboardInsetManager.swift")" = f21fd8df6b9b5ff8a6780a88e448f98f562f4f4c
cp "$ios/Source/AccessibilityFeatures.swift" "$ios/Source/KeyboardInsetManager.swift" "$src/flutter/LICENSE" "$out/"
cp "$port/FlutterAccessibilityFeatures.h" "$port/FlutterAccessibilityFeatures.m" "$port/PublicAccessibilityImports.h" "$port/KeyboardInsetConsumerDeclarations.h" "$out/"
cp "$port/FlutterAccessibilityFeatures.h" "$port/KeyboardInsetConsumerDeclarations.h" "$ios/Source/"
while read -r ref folder name blob; do
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/CaiJingLong/ios-ci-linux-lab/$ref/$folder/$name" -o "$ios/Source/$name"
  test "$(git hash-object "$ios/Source/$name")" = "$blob"
  cp "$ios/Source/$name" "$out/"
done <<'PORT_HEADERS'
050aad7ec824d651765811b060d136661cd24a49 swift-logger-port FlutterLogger.h bbc4171cf036bf47cf42d370cd1579de389047aa
419b100072a9194ac1e396c62bd7cbb69e849c2a swift-display-link-port FlutterDisplayLinkManager.h e46f094b3b7c5523b28d73e12652a32d336877ac
ceb28931aee1b6a209ae8259b31bafbf5cf95fcd swift-splash-port FlutterSplashScreenManager.h acbcdccabf5a05335807072c4599361c6fe68d13
PORT_HEADERS
echo "PHASE restore two exact public compatibility header details, source bodies unchanged"
uikit="$sdk/System/Library/Frameworks/UIKit.framework/Headers/UIKit.h"
cp "$uikit" "$out/UIKit.before-viewcontroller.h"
# Original FlutterViewController.h declares actual gesture conformance when
# the real public __IPHONE_13_4 constant is exposed. Reuse exactly the
# generated Apple public AvailabilityVersions release value, not a guess.
macro=$(awk '$1=="#define" && $2=="__IPHONE_13_4" && $3=="130400" {print}' "$out/public-availability-generated/AvailabilityVersions.h")
test -n "$macro"
printf '\n#ifndef __IPHONE_13_4\n%s\n#endif\n' "$macro" >> "$uikit"
cp "$uikit" "$out/UIKit.after-viewcontroller.h"
nsprocess="$sdk/System/Library/Frameworks/Foundation.framework/Headers/NSProcessInfo.h"
cp "$nsprocess" "$out/NSProcessInfo.before-viewcontroller.h"
python3 - "$nsprocess" <<'PY'
import pathlib,sys
p=pathlib.Path(sys.argv[1]);s=p.read_text()
old="@property (readonly) BOOL isiOSAppOnMac;"
new="@property (readonly, getter=isiOSAppOnMac) BOOL iOSAppOnMac;"
assert s.count(old)==1
# Apple's public ObjC docs specify property spelling and getter exactly:
# https://developer.apple.com/documentation/foundation/processinfo/isiosapponmac?language=objc
p.write_text(s.replace(old,new))
PY
cp "$nsprocess" "$out/NSProcessInfo.after-viewcontroller.h"
echo "PHASE reuse earlier exact generated declaration-only shader header evidence (no payload)"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18323794482/zip" > "$work/metal-declarations.zip"
echo "911ab2a48fc2a51f5612cb5573fb1b5334c0049c40fabd11a0234547f1b1615e  $work/metal-declarations.zip" | sha256sum -c
gen="$src/out/ios_release/gen/flutter/impeller/entity/mtl"
mkdir -p "$gen" "$out/shader-declaration-evidence"
while read -r n sha; do
  unzip -p "$work/metal-declarations.zip" "exact-declaration-only-headers/$n.h" > "$gen/$n.h"
  echo "$sha  $gen/$n.h" | sha256sum -c
  cp "$gen/$n.h" "$out/shader-declaration-evidence/"
done <<'HEADERS'
entity_shaders 1a9506636862c02bd27d69ab9a817b7493e023f6e8cf49a98414583cf8f54dae
framebuffer_blend_shaders a66eb6bc8d4ec7b8ec9a6f4e1e31a55166a7c293564e5f6a62549d9df02fb5d1
modern_shaders f3a5ebc5e244def4fa3d58767efa64a0cdc0bae3b6a944eca63b61e2e52cc444
HEADERS
unzip -p "$work/metal-declarations.zip" exact-shader-declaration-header-proof.json > "$out/shader-declaration-evidence/proof.json"
unzip -p "$work/metal-declarations.zip" shader-consumer-unresolved-imports.json > "$out/shader-declaration-evidence/prior-unresolved-imports.json"

echo "PHASE reuse exact previously verified CoreVideo/cache compatibility and CAMetalLayer headers"
python3 - "$sdk" "$out" <<'PY'
import pathlib,sys,re,difflib,subprocess
sdk,out=map(pathlib.Path,sys.argv[1:]); cv=sdk/'System/Library/Frameworks/CoreVideo.framework/Headers'; cm=sdk/'System/Library/Frameworks/CoreMedia.framework/Headers/CoreMedia.h'
expected={'CVPixelBuffer.h':'a54877f1bfa387fb0deb7db9af4e73b2fa1b6fa7','CVImageBuffer.h':'880c9840fbf652c286813c0113e8f577c9c4c58c','CVBuffer.h':'66018670886758140758b53a8fc84315331b7199'}
for name,sha in expected.items():
    p=cv/name; assert p.is_file()
    assert subprocess.check_output(['git','hash-object',str(p)],text=True).strip()==sha,(name,sha)
    (out/(name+'.public-isim')).write_bytes(p.read_bytes())
assert 'typedef CVImageBufferRef CVPixelBufferRef;' in (cv/'CVPixelBuffer.h').read_text()
assert 'typedef CVBufferRef CVImageBufferRef;' in (cv/'CVImageBuffer.h').read_text()
assert 'typedef struct CV_BRIDGED_TYPE(id) __CVBuffer *CVBufferRef;' in (cv/'CVBuffer.h').read_text()
# No duplicate, guessed or competing definition of Apple's opaque cache type.
cache=cv/'CVMetalTextureCache.h'; assert not cache.exists(),cache
assert not any(re.search(r'typedef[^;]+\bCVMetalTextureCacheRef\s*;',p.read_text(errors='replace')) for p in cv.glob('*.h'))
cache_text='''#pragma once
// Apple CoreVideo public declared function signatures and nominal opaque reference;
// no implementations or private object layout.
// https://developer.apple.com/documentation/corevideo/cvmetaltexturecache?language=objc
#include <CoreVideo/CVImageBuffer.h>
typedef struct __CVMetalTextureCache * CVMetalTextureCacheRef;
#ifdef __OBJC__
#import <Metal/Metal.h>
typedef CVImageBufferRef CVMetalTextureRef;
__BEGIN_DECLS
CV_EXPORT void CVMetalTextureCacheFlush(CVMetalTextureCacheRef textureCache, CVOptionFlags options);
CV_EXPORT CVReturn CVMetalTextureCacheCreateTextureFromImage(CFAllocatorRef allocator,
    CVMetalTextureCacheRef textureCache, CVImageBufferRef sourceImage,
    CFDictionaryRef textureAttributes, MTLPixelFormat pixelFormat, size_t width,
    size_t height, size_t planeIndex, CVMetalTextureRef* textureOut);
CV_EXPORT id<MTLTexture> CVMetalTextureGetTexture(CVMetalTextureRef image);
__END_DECLS
#endif
'''
cache.write_text(cache_text)
s=cm.read_text();new=s+'\n// Explicit CoreVideo imports for original public FlutterTexture protocol.\n#include <CoreVideo/CVPixelBuffer.h>\n#include <CoreVideo/CVMetalTextureCache.h>\n'
cm.write_text(new)
patch=''.join(difflib.unified_diff(s.splitlines(True),new.splitlines(True),'CoreMedia.before.h','CoreMedia.after.h'))+''.join(difflib.unified_diff([],cache_text.splitlines(True),'/dev/null','CVMetalTextureCache.h'))
(out/'public-corevideo-opaque-import.patch').write_text(patch)
(out/'public-corevideo-evidence.txt').write_text('Existing source-pinned isim v0.36.0 CVBuffer.h, CVImageBuffer.h, CVPixelBuffer.h. Apple developer public exact nominal typedef docs:\nhttps://developer.apple.com/documentation/CoreVideo/CVPixelBuffer?changes=l_2&language=objc\nhttps://developer.apple.com/documentation/corevideo/cvimagebuffer?language=objc\nhttps://developer.apple.com/documentation/corevideo/cvmetaltexturecache?changes=lat_7_5_6&language=objc\nhttps://developer.apple.com/documentation/corevideo/cvmetaltexture?language=objc\nhttps://developer.apple.com/documentation/corevideo/cvmetaltexturecacheflush%28_%3A_%3A%29?language=objc\nhttps://developer.apple.com/documentation/corevideo/cvmetaltexturecachecreatetexturefromimage%28_%3A_%3A_%3A_%3A_%3A_%3A_%3A_%3A_%3A%29?language=objc\nhttps://developer.apple.com/documentation/corevideo/cvmetaltexturegettexture%28_%3A%29?language=objc\nExisting original Flutter source and imports are unchanged. Only public declarations, no implementation or private layout.\n')
print('COREVIDEO_PUBLIC_ALIASES_RESTORED',flush=True)
PY
unzip -p "$work/metal-declarations.zip" public-corevideo-create-declaration.json > "$out/public-corevideo-create-declaration.json"
unzip -p "$work/metal-declarations.zip" public-corevideo-create-declaration.patch > "$out/public-corevideo-create-declaration.patch"
python3 - "$sdk" "$out" <<'PY'
import difflib,json,pathlib,re,subprocess,sys
sdk,out=map(pathlib.Path,sys.argv[1:])
doc=json.loads((out/"public-corevideo-create-declaration.json").read_text());decl=doc["actual_objc_declaration"]
assert doc["precise_identifier"]=="c:@F@CVMetalTextureCacheCreate" and doc["no_implementation"] is True
assert decl.endswith(";") and "{" not in decl and decl.count("CVMetalTextureCacheCreate")==1
cache=sdk/"System/Library/Frameworks/CoreVideo.framework/Headers/CVMetalTextureCache.h"
before=cache.read_text();assert "CVMetalTextureCacheCreate(" not in before
anchor="CV_EXPORT void CVMetalTextureCacheFlush";assert before.count(anchor)==1
after=before.replace(anchor,decl+"\n"+anchor)
# Exact earlier producer patch content (same before and after) recovered from hash-pinned public metadata.
old_patch="".join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile="prior-public-compatibility",tofile="documented-cache-create"))
assert old_patch==(out/"public-corevideo-create-declaration.patch").read_text()
cache.write_text(after)
cam=sdk/"System/Library/Frameworks/QuartzCore.framework/Headers/CAMetalLayer.h"
assert subprocess.check_output(["git","hash-object",str(cam)],text=True).strip()=="fa0b35686c9b51dd4f0dc7f3a01c6727b3913d82"
(out/"CAMetalLayer.public.h").write_bytes(cam.read_bytes())
for framework in ["UIKit","QuartzCore"]:
 p=sdk/f"System/Library/Frameworks/{framework}.framework/Headers/{framework}.h"
 before=p.read_text();anchor="#import <QuartzCore/CAMetalLayer.h>"
 if anchor not in before:p.write_text(before+"\n"+anchor+"\n")
 (out/(framework+".CAMetalLayer-import.patch")).write_text("".join(difflib.unified_diff(before.splitlines(True),p.read_text().splitlines(True),fromfile="before",tofile="compat")))
PY


if [ "$FRONTIER_GROUP" = rendering ]; then
  echo "PHASE exact open source Metal public enum ABI and Apple public constant"
  curl -fLsS --retry 2 --max-time 60 https://raw.githubusercontent.com/gfx-rs/metal-rs/e47bc888d3837f85ea8b01c9e66ccf73236293b9/src/device.rs -o "$out/metal-rs-device.rs"
  test "$(git hash-object "$out/metal-rs-device.rs")" = 7873f4b3117a2c92c9e141363e5e5dd9aed06368
  curl -fLsS --retry 2 --max-time 60 https://developer.apple.com/documentation/metal/mtlfeatureset/ios_gpufamily1_v3.md -o "$out/apple-metal-feature-public.md"
  python3 - "$sdk" "$out" <<'PY'
import difflib,json,pathlib,re,sys
sdk,out=map(pathlib.Path,sys.argv[1:])
src=(out/"metal-rs-device.rs").read_text()
doc=(out/"apple-metal-feature-public.md").read_text()
assert re.search(r"(?s)#\[repr\(usize\)\].{0,300}pub enum MTLFeatureSet\s*\{[^}]*\biOS_GPUFamily1_v3\s*=\s*5,",src)
assert "iOS_GPUFamily1_v3" in doc or "MTLFeatureSet_iOS_GPUFamily1_v3" in doc
assert "iOS 10" in doc or "iOS: 10" in doc or "iOS: 10.0" in doc
p=sdk/"System/Library/Frameworks/Metal.framework/Headers/MTLDevice.h"
before=p.read_text()
assert "MTLFeatureSet_iOS_GPUFamily1_v3" not in before
match=re.search(r"(?s)(typedef\s+NS_ENUM\(\s*NSUInteger\s*,\s*MTLFeatureSet\s*\)\s*\{)(.*?)(\};)",before)
assert match,"expected existing public compatible MTLFeatureSet enum"
body=match.group(2)
# An enum's numeric alias is source-backed. No function, runtime implementation, or SDK.
replacement=match.group(1)+"\n    MTLFeatureSet_iOS_GPUFamily1_v3 = 5, // public Metal feature set, source-backed"+body+match.group(3)
after=before[:match.start()]+replacement+before[match.end():]
p.write_text(after)
(out/"metal-feature-enum.patch").write_text("".join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),"public-compatibility-original","source-backed-enum")))
(out/"metal-feature-evidence.json").write_text(json.dumps({"source_pin":"e47bc888d3837f85ea8b01c9e66ccf73236293b9","source_blob":"7873f4b3117a2c92c9e141363e5e5dd9aed06368","source_type":"repr(usize)","doc_url":"https://developer.apple.com/documentation/metal/mtlfeatureset/ios_gpufamily1_v3.md","name":"MTLFeatureSet_iOS_GPUFamily1_v3","value":5,"no_implementation":True},indent=2)+"\n")
PY
fi

echo "PHASE exact current iOS integration implementation group $FRONTIER_GROUP"
python3 -u "$root/engine-ios-platform-frontier/compile.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$work" "$FRONTIER_GROUP"
