#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-darwin-ios-scene-delegate-public-profile"
out="$root/lab-output/engine-darwin-ios-scene-delegate-public-profile"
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
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18293620719/zip" > "$work/prior-four.zip"
echo "5bebc53b23040c43b9b37efd0396bbb0c6fa6b9af360fd4633e7bd631e28a2a8  $work/prior-four.zip" | sha256sum -c
unzip -p "$work/prior-four.zip" manifest.json > "$out/prior-four-manifest.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18293635368/zip" > "$work/prior-three.zip"
echo "2d1fcf8d98efd6e832d56d3ed6c15ba489205f753b60f37240072de140d95aa8  $work/prior-three.zip" | sha256sum -c
unzip -p "$work/prior-three.zip" manifest.json > "$out/prior-three-manifest.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18292827997/zip" > "$work/prior-keyscene.zip"
echo "84066553b8d95740a2df5791a9f5c13f5acab3aeafa6199c625ed86dc87bf86c  $work/prior-keyscene.zip" | sha256sum -c
unzip -p "$work/prior-keyscene.zip" manifest.json > "$out/prior-keyscene-manifest.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18293391949/zip" > "$work/prior-sharedapp.zip"
echo "a71ecd2cf5abc9351c634b49f2dbed588989bdf5cbe884c9bab7de1f5d46c8f8  $work/prior-sharedapp.zip" | sha256sum -c
unzip -p "$work/prior-sharedapp.zip" manifest.json > "$out/prior-sharedapp-manifest.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18293664355/zip" > "$work/current-index.zip"
echo "dedc0c865ac731aa47cceee70ace70dead46f49e81451f5b29d9b406d1591191  $work/current-index.zip" | sha256sum -c
unzip -p "$work/current-index.zip" link-required-map.json > "$work/current-link-required-map.json"
python3 - "$work/current-link-required-map.json" <<'PY'
import json,sys
r=json.load(open(sys.argv[1]));assert len(r)==3077 and sum(bool(x['candidates']) for x in r)==3013
t=[x for x in r if x['target']=='obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterSceneDelegate.o']
assert len(t)==1 and t[0]['scope']=='device-object' and not t[0]['candidates']
PY
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18293522807/zip" > "$work/prior-scene-failure.zip"
echo "8dc00bd55c466d743f931c5ad9cccaeac85278573c157ecba2a3e2556d159048  $work/prior-scene-failure.zip" | sha256sum -c
unzip -p "$work/prior-scene-failure.zip" manifest.json > "$out/prior-scene-failure-manifest.json"
echo "PHASE fetch exact Engine source headers and TUs, no GN rebuild"
checkout="$work/source"
git init -q "$checkout"
git -C "$checkout" remote add origin https://github.com/flutter/flutter.git
timeout 4m git -C "$checkout" -c protocol.version=2 fetch --filter=blob:none --depth 1 origin "$rev"
git -C "$checkout" sparse-checkout init --cone
git -C "$checkout" sparse-checkout set engine/src/flutter/fml engine/src/flutter/common engine/src/flutter/lib/ui/window engine/src/flutter/lib/ui/plugins engine/src/flutter/shell/common engine/src/flutter/shell/platform/darwin/common engine/src/flutter/shell/platform/darwin/ios engine/src/flutter/build/secondary/flutter/third_party/libcxx/config
timeout 3m git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
echo "$rev" > "$out/engine-source-revision.txt"
src="$checkout/engine/src"
mkdir -p "$src/out/ios_release/gen"
dartrev=a1c36d80a694895d4174b7229251261d7d524d2d
dir="$src/flutter/third_party/dart/runtime/include"
mkdir -p "$dir"
while read -r header hash; do
  curl -fLsS --retry 2 --max-time 90 "https://raw.githubusercontent.com/dart-lang/sdk/$dartrev/runtime/include/$header" -o "$dir/$header"
  test "$(git hash-object "$dir/$header")" = "$hash"
  printf '%s %s %s\n' "$dartrev" "$header" "$hash" >> "$out/dart-public-header-pins.txt"
done <<'HEADERS'
dart_tools_api.h 6fa9d4e7fb0aa37e4cc68a367f1751890e26272f
dart_api.h c32600494bd17f5945beb889d71def3086c66872
dart_native_api.h 46161beb2c0b72e8c07ff3e4c9d4b04588d1b767
HEADERS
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
test "$(git hash-object "$root/scripts/adapt-engine-device-headers.py")" = a6fc52d069dfdaa24a88057636627f08b488744a
python3 "$root/scripts/adapt-engine-device-headers.py" "$sdk" "$out/public-headers.patch"
python3 "$root/scripts/adapt-metal-device-headers.py" "$sdk" "$out/metal-public-headers.patch"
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
# Repeat only independently verified plugin umbrella forwarding profile; no new Apple declarations.
echo "PHASE public UserNotifications header forwarding from verified plugin profile"
evidence="$out/plugin-umbrella-profile"
mkdir -p "$evidence"
pin=ced7687fdec15dbe4743c6373695b432edd7a003
while read -r path dest blob; do
  curl -fsSL --retry 2 --max-time 90 "https://raw.githubusercontent.com/CaiJingLong/ios-ci-linux-flutter-plugin-check/$pin/$path" -o "$evidence/$dest"
  test "$(git hash-object "$evidence/$dest")" = "$blob"
  echo "$pin $path $blob" >> "$evidence/adapter-pins.txt"
done <<'HEADERS'
compat/flutter-umbrella/UserNotifications/UNUserNotificationCenter.h UNUserNotificationCenter.h 17a7a9a2414a3f8fa802c7649769813a66da94eb
compat/flutter-umbrella/prelude.h prelude.h 1f4cc2351c304d2ebfbf41317e732a9169534389
compat/flutter-umbrella/sys/cdefs.h cdefs.h 4eb947fdc91021b5983665fb03de1ef3140ed3d2
HEADERS
isimrev=a9d8a1b82ef570e925c3d950706c8e8447f59a91
while read -r path localfile dest blob; do
  curl -fsSL --retry 2 --max-time 90 "https://raw.githubusercontent.com/kolabs-dev/isim/$isimrev/$path" -o "$evidence/$dest"
  test "$(git hash-object "$evidence/$dest")" = "$blob"
  test "$(git hash-object "$sdk/$localfile")" = "$blob"
  echo "$isimrev $path $blob" >> "$evidence/original-source-pins.txt"
done <<'HEADERS'
isim/sdk-src/Frameworks/UserNotifications/UserNotifications.h System/Library/Frameworks/UserNotifications.framework/Headers/UserNotifications.h UserNotifications.original.h f11b1609bf5292eec5d1098acf4ca18ec1edf524
isim/sdk-src/Frameworks/CoreVideo/CVPixelBuffer.h System/Library/Frameworks/CoreVideo.framework/Headers/CVPixelBuffer.h CVPixelBuffer.original.h a54877f1bfa387fb0deb7db9af4e73b2fa1b6fa7
isim/sdk-src/usr/include/_isim_cdefs.h usr/include/_isim_cdefs.h _isim_cdefs.original.h 31a9b7c9c9d8d94364502c2eeec08961a5e1cc0c
HEADERS
curl -fsSL --retry 2 --max-time 90 "https://raw.githubusercontent.com/kolabs-dev/isim/$isimrev/LICENSE" -o "$evidence/isim-LICENSE"
test "$(git hash-object "$evidence/isim-LICENSE")" = d645695673349e3947e8e5ae42332d0ac3164cd7
test ! -e "$sdk/System/Library/Frameworks/UserNotifications.framework/Headers/UNUserNotificationCenter.h"
cp "$evidence/UNUserNotificationCenter.h" "$sdk/System/Library/Frameworks/UserNotifications.framework/Headers/UNUserNotificationCenter.h"
if ! test -e "$sdk/usr/include/sys/cdefs.h"; then cp "$evidence/cdefs.h" "$sdk/usr/include/sys/cdefs.h"; fi
# Preserve exact historical compiler argv. Include the byte-identical tested prelude from the existing UIKit umbrella instead.
uikit="$sdk/System/Library/Frameworks/UIKit.framework/Headers"
cp "$uikit/UIKit.h" "$evidence/UIKit.before.h"
cp "$evidence/prelude.h" "$uikit/LabFlutterPublicUmbrellaPrelude.h"
printf '\n#import "LabFlutterPublicUmbrellaPrelude.h"\n' >> "$uikit/UIKit.h"
cp "$uikit/UIKit.h" "$evidence/UIKit.after.h"
# Retain the real public-compatible headers used for ABI review, not an Apple SDK.
find "$sdk" -name 'CoreFoundation.h' -o -name 'CFBase.h' -o -name 'CFData.h' -o -name 'CFString.h' -o -name 'CFNumber.h' -o -name 'CFDictionary.h' -o -name 'CFArray.h' -o -name 'CFPropertyList.h' -o -name 'NSDateFormatter.h' -o -name 'NSLocale.h' -o -name 'NSData.h' -o -name 'NSProcessInfo.h' | sort > "$out/compat-header-paths.txt"
mkdir -p "$out/compat-header-evidence"
while read -r p; do
  dest="$out/compat-header-evidence/${p#"$sdk/"}"
  mkdir -p "$(dirname "$dest")"; cp "$p" "$dest"
done < "$out/compat-header-paths.txt"
echo "PHASE exact pinned Flutter Clang driver"
clang_rev=07d67299a15ce03b053736e2d31a668ee0576987
clang_dir="$src/flutter/buildtools/linux-x64/clang"
mkdir -p "$clang_dir"
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:$clang_rev" -o "$work/clang.zip"
echo "6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$clang_dir"
"$clang_dir/bin/clang" --version | tee "$out/clang-version.txt"
# The exact public underlying delegate signatures and option ABI were previously tested in plugin lane.
# Re-check these against the relocated profile using pinned engine Clang.
cat > "$evidence/usernotifications-abi.mm" <<'CPP'
#import <UIKit/UIKit.h>
#import <UserNotifications/UNUserNotificationCenter.h>
#include <type_traits>
static_assert(sizeof(UNNotificationPresentationOptions)==8);
static_assert(UNNotificationPresentationOptionBadge==1 && UNNotificationPresentationOptionSound==2 &&
              UNNotificationPresentationOptionAlert==4 && UNNotificationPresentationOptionList==8 &&
              UNNotificationPresentationOptionBanner==16);
static void check(id<UNUserNotificationCenterDelegate> delegate, UNUserNotificationCenter* center,
                  UNNotification* notification, UNNotificationResponse* response) {
  [delegate userNotificationCenter:center willPresentNotification:notification
          withCompletionHandler:^(UNNotificationPresentationOptions options) {}];
  [delegate userNotificationCenter:center didReceiveNotificationResponse:response withCompletionHandler:^{}];
  [delegate userNotificationCenter:center openSettingsForNotification:notification];
}
CPP
"$clang_dir/bin/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -fobjc-arc -std=c++20 -nostdinc++ -I"$src/flutter/third_party/libcxx/include" -I"$src/flutter/third_party/libcxxabi/include" -I"$src/flutter/build/secondary/flutter/third_party/libcxx/config" -Werror -fsyntax-only "$evidence/usernotifications-abi.mm" > "$evidence/abi-check.log" 2>&1 || { cat "$evidence/abi-check.log"; exit 1; }
echo "PUBLIC_USERNOTIFICATIONS_OPTION_SELECTOR_ABI_VERIFIED"
python3 -u "$root/engine-darwin-common-public/compile.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$work" 
