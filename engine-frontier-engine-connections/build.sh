#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-frontier-engine-connections"
out="$root/lab-output/engine-frontier-engine-connections"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
echo "PHASE exact previous native/provider behavior and complete compiler diagnostic preflight"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18325507481/zip" > "$work/prior-engine.zip"
echo "cddc14fc72843a0c2e0f8332a4128d82d155c1b48776fe15c923afccb8a9daaf  $work/prior-engine.zip" | sha256sum -c
python3 - "$work/prior-engine.zip" "$out" <<'PY'
import pathlib,sys,zipfile,re,hashlib
z=zipfile.ZipFile(sys.argv[1]);out=pathlib.Path(sys.argv[2])
for n in ("FlutterConnectionCollection.o","ConnectionCollection.symbols.txt","ConnectionCollection.load-commands.txt","connection-compatibility-tests.txt"):
 b=z.read(n);(out/n).write_bytes(b)
assert hashlib.sha256((out/"FlutterConnectionCollection.o").read_bytes()).hexdigest()=="2f485f4e1f65ac7252c0e7842ea3c99f21429dd2001762e799183d5b3116ebdf"
assert "CONNECTION_COLLECTION_COMPATIBILITY_TEST_PASS 15 assertions" in (out/"connection-compatibility-tests.txt").read_text()
p=[n for n in z.namelist() if n.endswith("/compile.log")];assert len(p)==1
raw=z.read(p[0]).decode();plain=re.sub(r"\x1b\[[0-9;]*m","",raw)
(out/"previous-complete-engine-compiler.log").write_text(plain)
errors=[l for l in plain.splitlines() if "error:" in l]
print("FULL_PRIOR_ENGINE_ERRORS",len(errors),flush=True)
for l in errors:print(l,flush=True)
# No broad retry unless every error is the measured upstream deprecation warning.
allowed=("pthread_set_qos_class_self_np","pthread_getschedparam","pthread_setschedparam")
dep=[l for l in errors if "[-Werror,-Wdeprecated-declarations]" in l]
pthread=[l for l in errors if any("use of undeclared identifier '"+n+"'" in l for n in allowed)]
assert len(errors)==10 and len(dep)==5 and len(pthread)==5
assert sum("pthread_set_qos_class_self_np" in l for l in pthread)==3
assert sum("pthread_getschedparam" in l for l in pthread)==1 and sum("pthread_setschedparam" in l for l in pthread)==1
assert len(dep)+len(pthread)==len(errors)

PY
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
echo "PHASE preserve prior actual accessibility native object and behavior, no recompile"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18323427609" > "$out/accessibility-input-metadata.json"
jq -e '.id==18323427609 and .expired==false and .workflow_run.id==52951108566 and .digest=="sha256:f9054d8ace523301c0dcdab95b3746e85fe968ddc53acb6ea1d9e7496a71cae6"' "$out/accessibility-input-metadata.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18323427609/zip" > "$work/accessibility-input.zip"
echo "f9054d8ace523301c0dcdab95b3746e85fe968ddc53acb6ea1d9e7496a71cae6  $work/accessibility-input.zip" | sha256sum -c
for n in FlutterAccessibilityFeatures.o Accessibility.load-commands.txt Accessibility.symbols.txt Accessibility.weak-symbols.txt accessibility-native-sha.txt policy-17.log policy-18.log; do
 unzip -p "$work/accessibility-input.zip" "$n" > "$out/$n"
 test -s "$out/$n"
done
echo "0fcda5a8434f1ca93f215bd4416c4ae62ab1d24da91f9d7f6854ff18eb8365a4  $out/FlutterAccessibilityFeatures.o" | sha256sum -c
grep -Fxq 'ACCESSIBILITY_TEST_PASS version 17 all 2048 combinations, 9 notifications' "$out/policy-17.log"
grep -Fxq 'ACCESSIBILITY_TEST_PASS version 18 all 2048 combinations, 11 notifications' "$out/policy-18.log"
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
echo "PHASE exact public libpthread declaration-only ABI profile for five measured missing calls"
mkdir -p "$out/pthread-public-source"
pin=42d026df5b07825070f60134b980a1ec2552dfee
while read -r source blob; do
  dst="$out/pthread-public-source/$source"
  mkdir -p "$(dirname "$dst")"
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/apple-oss-distributions/libpthread/$pin/$source" -o "$dst"
  test "$(git hash-object "$dst")" = "$blob"
done <<'PTHREAD'
include/pthread/pthread.h 5cc8ada7844753fbc53cb9a1b367f902acb0b676
include/pthread/qos.h 9c1bfd8a2bbf45994ad1bed87ac4f5b55713cb8f
include/pthread/sched.h 2ef6e2b8ab7c1a2ad0b52b341eba4f8f783fddb1
include/pthread/pthread_impl.h 35d32d30216b423282d98aa481c0b54f8e5d9d0d
include/sys/qos.h 2aa7dcd5c65306d9f3fe1578c9153ce14344728a
include/sys/_pthread/_pthread_types.h 123c31a583181e3014ade7bdb7ad9b9fe91fba81
PTHREAD
python3 - "$sdk" "$out" <<'PY'
import pathlib,sys,re,difflib
sdk,out=map(pathlib.Path,sys.argv[1:3]);root=out/"pthread-public-source/include";usr=sdk/"usr/include"
pthread=(root/"pthread/pthread.h").read_text()
qos=(root/"pthread/qos.h").read_text()
sched=(root/"pthread/sched.h").read_text()
impl=(root/"pthread/pthread_impl.h").read_text()
types=(root/"sys/_pthread/_pthread_types.h").read_text()
qostypes=(root/"sys/qos.h").read_text()
assert re.search(r"#define\s+__SCHED_PARAM_SIZE__\s+4\b",impl)
body=re.search(r"struct sched_param\s*\{\s*int sched_priority;\s*char __opaque\[__SCHED_PARAM_SIZE__\];\s*\};",sched);assert body
assert "typedef struct _opaque_pthread_t *__darwin_pthread_t;" in types
assert "__QOS_ENUM(qos_class, unsigned int," in qostypes
for n,v in (("USER_INTERACTIVE","21"),("DEFAULT","15"),("BACKGROUND","09")):
 assert re.search(r"QOS_CLASS_"+n+r"\s+__QOS_CLASS_AVAILABLE\(macos\(10\.10\), ios\(8\.0\)\)\s*=\s*0x"+v,qostypes)
def guarded_decl(source,pattern):
 m=re.search(pattern,source,re.M);assert m,pattern
 start=m.start()
 assert source.rfind("__BEGIN_DECLS",0,start)>source.rfind("__END_DECLS",0,start)
 return m.group(0)
decls=[
guarded_decl(pthread,r"^int pthread_getschedparam\(pthread_t , int \* _Nullable __restrict,\s*struct sched_param \* _Nullable __restrict\);"),
guarded_decl(pthread,r"^int pthread_setschedparam\(pthread_t, int, const struct sched_param \*\);"),
guarded_decl(qos,r"^int\npthread_set_qos_class_self_np\(qos_class_t __qos_class,\s*int __relative_priority\);")]
# Replace only the measured compatibility sched_param definition with exact
# public layout (macro normalized from public pthread_impl.h value 4).
candidates=[]
for f in usr.rglob("*.h"):
 try:s=f.read_text()
 except UnicodeError:continue
 matches=list(re.finditer(r"\bstruct\s+sched_param\s*\{[^{}]*\}\s*;",s))
 if matches:candidates.append((f,s,matches))
assert len(candidates)==1 and len(candidates[0][2])==1,[(str(f),len(ms)) for f,_,ms in candidates]
f,old,ms=candidates[0];m=ms[0]
# Prior fixture evidence established compatibility sched.h already has exact
# Darwin layout. Verify exact normalized declaration and leave it intact.
assert re.sub(r"\s+","",m.group(0))==re.sub(r"\s+","",body.group(0).replace("__SCHED_PARAM_SIZE__","4"))
new=old
assert f==usr/"sched.h"
(out/"sched-param-layout-reuse.txt").write_text(m.group(0)+"\npublic matched size8/align4\n")
(out/"sched-param-public-layout.patch").write_text("".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="compat/"+str(f.relative_to(usr)),tofile="public-layout/"+str(f.relative_to(usr)))))
# Declaration-only addition, actual public C linkage, no source implementation.
p=usr/"pthread.h";assert p.is_file()
old=p.read_text();assert not any(re.search(r"\b"+n+r"\s*\(",old) for n in ("pthread_getschedparam","pthread_setschedparam","pthread_set_qos_class_self_np"))
# The public libpthread header explicitly has a C ABI fallback typedef
# (enum constants + unsigned int), used only if compatibility has no type.
# Existing compatibility constant definitions are deliberately not synthesized.
assert re.search(r"#define __QOS_ENUM\(name, type, \.\.\.\) enum \{ __VA_ARGS__ \}; typedef type name##_t",qostypes)
qos_defs=[];qos_refs=[]
for h in sdk.rglob("*.h"):
 try:s=h.read_text()
 except UnicodeError:continue
 if re.search(r"(?m)^\s*typedef[^\n;]*\bqos_class_t\s*;|^\s*}\s*qos_class_t\s*;|__QOS_ENUM\(qos_class,",s):
    qos_defs.append(h)
 if "QOS_CLASS_USER_INTERACTIVE" in s:
    qos_refs.append(str(h.relative_to(sdk)))
assert len(qos_defs)<=1,[str(h.relative_to(sdk)) for h in qos_defs]
if qos_defs:
    assert qos_defs[0].is_relative_to(usr),str(qos_defs[0])
    qos_type='#include <'+str(qos_defs[0].relative_to(usr))+'>\n'
    type_profile="existing compatible header retained, explicit include"
else:
    qos_type='typedef unsigned int qos_class_t;\n'
    type_profile="exact public C ABI typedef branch (unsigned int), no implementation"
(out/"qos-public-type-profile.txt").write_text(type_profile+"\nexisting type headers: "+repr([str(h.relative_to(sdk)) for h in qos_defs])+"\nexisting constant headers: "+repr(qos_refs)+"\n")
new=old+"\n#include <sys/cdefs.h>\n#include <sched.h>\n"+qos_type+"__BEGIN_DECLS\n"+"\n".join(decls)+"\n__END_DECLS\n";p.write_text(new)
(out/"pthread-public-declarations.patch").write_text("".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="compat/pthread.h",tofile="public/pthread.h")))
PY
cat > "$out/pthread-public-abi-probe.mm" <<'CPP'
#import <UIKit/UIKit.h>
#include <pthread.h>
#include <sched.h>
#include <stddef.h>
static_assert(sizeof(pthread_t)==8 && __is_pointer(pthread_t));
static_assert(sizeof(sched_param)==8 && alignof(sched_param)==4 && offsetof(sched_param,sched_priority)==0);
static_assert(sizeof(qos_class_t)==4 && QOS_CLASS_USER_INTERACTIVE==0x21 && QOS_CLASS_DEFAULT==0x15 && QOS_CLASS_BACKGROUND==0x09);
using Get=int(*)(pthread_t,int*,sched_param*);
using Set=int(*)(pthread_t,int,const sched_param*);
using Qos=int(*)(qos_class_t,int);
static_assert(__is_same(decltype(&pthread_getschedparam),Get) && __is_same(decltype(&pthread_setschedparam),Set) && __is_same(decltype(&pthread_set_qos_class_self_np),Qos));
int actual_pthread_api_calls(pthread_t t, qos_class_t q, int* policy, sched_param* p) {
 return pthread_getschedparam(t,policy,p)+pthread_setschedparam(t,*policy,p)+pthread_set_qos_class_self_np(q,0);
}
CPP
"$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -std=c++20 -fno-exceptions -fno-rtti -fno-stack-protector -Werror -c "$out/pthread-public-abi-probe.mm" -o "$out/pthread-public-abi-probe.o"
"$clang_dir/bin/llvm-nm" --undefined-only --format=posix "$out/pthread-public-abi-probe.o" > "$out/pthread-public-abi-probe.imports"
python3 - "$out/pthread-public-abi-probe.imports" <<'PY'
import pathlib,sys
names={l.split()[0] for l in pathlib.Path(sys.argv[1]).read_text().splitlines() if l.split()}
assert names=={"_pthread_getschedparam","_pthread_setschedparam","_pthread_set_qos_class_self_np"},names
print("EXACT_PUBLIC_PTHREAD_CALL_SURFACE",sorted(names),flush=True)
PY
echo "PHASE reuse genuine tested ConnectionCollection native object and host tests, no recompile"
port="$root/engine-frontier-engine-connections"
test "$(git hash-object "$ios/Source/ConnectionCollection.swift")" = 686bd7d8c278f765ba48854fc7b0e604c38ab3cf
cp "$ios/Source/ConnectionCollection.swift" "$out/"
cp "$port/FlutterConnectionCollection.h" "$port/FlutterConnectionCollection.m" "$out/"
cp "$port/FlutterConnectionCollection.h" "$ios/Source/"
"$clang_dir/bin/llvm-nm" --defined-only --format=posix "$out/FlutterConnectionCollection.o" > "$out/ConnectionCollection.verified-defined.txt"
grep -Fq '_OBJC_CLASS_$_FlutterConnectionCollection' "$out/ConnectionCollection.verified-defined.txt"
grep -Fq '_OBJC_METACLASS_$_FlutterConnectionCollection' "$out/ConnectionCollection.verified-defined.txt"
echo "PHASE actual original FlutterEngine historical GN consumer"
python3 -u "$root/engine-frontier-engine-connections/compile.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$work"
