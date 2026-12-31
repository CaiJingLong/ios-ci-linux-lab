#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/swift-keyboard-inset-sourceport"
out="$root/lab-output/swift-keyboard-inset-sourceport"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
cd "$work"
rev=95122026668d749d712dbdb069255e7385e5029f
old=ef0cd000916d64fa0c5d09cc809fa7ad244a5767
# Materialize current exact source headers and actual pre-Swift ancestor.
checkout="$work/source"
git init -q "$checkout"
git -C "$checkout" remote add origin https://github.com/flutter/flutter.git
timeout 4m git -C "$checkout" -c protocol.version=2 fetch --filter=blob:none --depth 1 origin "$rev"
git -C "$checkout" sparse-checkout init --cone
git -C "$checkout" sparse-checkout set engine/src/flutter/shell/platform/darwin/ios/framework/Headers engine/src/flutter/shell/platform/darwin/common/framework/Headers engine/src/flutter/shell/platform/darwin/ios/framework/Source engine/src/flutter/third_party/spring_animation
timeout 3m git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
src="$checkout/engine/src"
ios="$src/flutter/shell/platform/darwin/ios/framework"
common="$src/flutter/shell/platform/darwin/common/framework"
test "$(git hash-object "$ios/Source/KeyboardInsetManager.swift")" = f21fd8df6b9b5ff8a6780a88e448f98f562f4f4c
test "$(git hash-object "$ios/Headers/FlutterEngine.h")" = 16f0849f05182ef3547ea9fb71e6dc4720097d98
test "$(git hash-object "$ios/Source/FlutterFMLTaskRunner.h")" = f4937ff575c7bf182b96e917fb68a7762cc8d181
test "$(git hash-object "$src/flutter/third_party/spring_animation/spring_animation.h")" = 9d200af90e8a192ec179687b90c92aad8cffa733
test "$(git hash-object "$src/flutter/third_party/spring_animation/spring_animation.mm")" = 60016293a9f5de484adf47cfe18bec795e1d647c
old=1e75d7fed80efac05952189277d0da615e1395dc
mkdir -p "$out/historical"
for pair in 'FlutterKeyboardInsetManager.h 11d9af0b44758fca7039bbfa8a9d9bc109db1c1c' 'FlutterKeyboardInsetManager.mm ad10e93ee6ba354c64428cc44fd7a5218b066dd9'; do
 read -r n sha <<< "$pair"
 curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$old/engine/src/flutter/shell/platform/darwin/ios/framework/Source/$n" -o "$out/historical/$n"
 test "$(git hash-object "$out/historical/$n")" = "$sha"
done
port="$root/swift-keyboard-inset-sourceport"
cp "$ios/Source/KeyboardInsetManager.swift" "$src/flutter/LICENSE" "$out/"
cp "$port/FlutterKeyboardInsetManager.h" "$port/FlutterKeyboardInsetManager.mm" "$out/"
mkdir -p "$work/verified-port-headers"
cp "$root/swift-vsync-sourceport/FlutterVSyncClient.h" "$work/verified-port-headers/"
test "$(git hash-object "$work/verified-port-headers/FlutterVSyncClient.h")" = 554f49133e7bbe86cf0c065616871960da415547
curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/CaiJingLong/ios-ci-linux-lab/419b100072a9194ac1e396c62bd7cbb69e849c2a/swift-display-link-port/FlutterDisplayLinkManager.h" -o "$work/verified-port-headers/FlutterDisplayLinkManager.h"
test "$(git hash-object "$work/verified-port-headers/FlutterDisplayLinkManager.h")" = e46f094b3b7c5523b28d73e12652a32d336877ac
cp "$work/verified-port-headers/"* "$out/"
case "$(uname -m)" in
  x86_64) host=linux-amd64; sha=6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3 ;;
  aarch64) host=linux-arm64; sha=d9184447ddffff3697036c312e6faf884f27ccb6889475737ee3e6d1e7603861 ;;
  *) exit 2 ;;
esac
curl -fLsS --retry 2 --max-time 240 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/$host/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987" -o clang.zip
echo "$sha  clang.zip" | sha256sum -c
unzip -q clang.zip -d clang
rm clang.zip
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o isim.tar.gz
echo 'd8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  isim.tar.gz' | sha256sum -c
mkdir -p "$work/device-headers"
tar -xzf isim.tar.gz -C "$work/device-headers" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/device-headers/isim-0.36.0-linux-x86_64/sdk"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys
p=pathlib.Path(sys.argv[1]);lines=p.read_text().splitlines()
for name,value in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
    indices=[i for i,line in enumerate(lines) if line in (f"#define {name} 0",f"#define {name} 1")]
    assert len(indices)==1,name
    lines[indices[0]]=f"#define {name} {value}"
p.write_text("\n".join(lines)+"\n")
PY
# Public declarations proven by prior successful Scene/AppDelegate/ViewController profiles.
notifications="$sdk/System/Library/Frameworks/UserNotifications.framework/Headers"
mkdir -p "$notifications"
cp "$root/engine-scene-lifecycle-exact/UNUserNotificationCenter.h" "$notifications/"
test -s "$sdk/System/Library/Frameworks/CoreVideo.framework/Headers/CoreVideo.h"
uikit="$sdk/System/Library/Frameworks/UIKit.framework/Headers/UIKit.h"
cat >> "$uikit" <<'HEADER'
#import <CoreVideo/CoreVideo.h>
@class UIUserNotificationSettings, UILocalNotification;
#ifndef NS_EXTENSION_UNAVAILABLE_IOS
#define NS_EXTENSION_UNAVAILABLE_IOS(reason) __attribute__((availability(ios_app_extension, unavailable, message=reason)))
#endif
HEADER
clang="$work/clang/bin/clang"
"$clang" --version
device=(-x objective-c -target arm64-apple-ios15.0 -isysroot "$sdk" -fobjc-arc -fblocks -Wall -Werror -Wno-unused-parameter -I "$port" -I "$work/verified-port-headers" -I "$ios/Headers" -I "$ios/Source" -I "$common/Headers" -I "$src")
verify_object() {
  local obj="$1"
  "$work/clang/bin/llvm-objdump" --macho --private-headers "$obj" > "$obj.load-commands.txt"
  "$work/clang/bin/llvm-nm" "$obj" > "$obj.symbols.txt"
  python3 - "$obj" <<'PY'
import pathlib,struct,sys
b=pathlib.Path(sys.argv[1]).read_bytes()
assert struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c)
assert struct.unpack_from('<I',b,12)[0]==1
pos=32; platforms=[]
for _ in range(struct.unpack_from('<I',b,16)[0]):
    cmd,size=struct.unpack_from('<II',b,pos)
    assert size>=8 and pos+size<=len(b)
    if cmd==0x32: platforms.append(struct.unpack_from('<II',b,pos+8))
    pos+=size
assert platforms==[(2,0x000f0000)],platforms
print('NATIVE_IPHONEOS_OBJECT_VERIFIED',pathlib.Path(sys.argv[1]).name)
PY
}
# Exact previous CI verified this native object before its host link option
# failed. Reuse immutable artifact bytes; no production recompilation.
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18324289299" > "$out/native-input-metadata.json"
jq -e '.id==18324289299 and .expired==false and .workflow_run.id==52952890797 and .workflow_run.head_sha=="ec0b7eb9073f4de304634f61d871a95699a59d14" and .digest=="sha256:aebd07c5f6b2ebdd287e8c3fd1ed1480bfa96aaf32dfff5e9e5e1e3887f1f630"' "$out/native-input-metadata.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18324289299/zip" > "$work/native-input.zip"
echo "aebd07c5f6b2ebdd287e8c3fd1ed1480bfa96aaf32dfff5e9e5e1e3887f1f630  $work/native-input.zip" | sha256sum -c
unzip -p "$work/native-input.zip" FlutterKeyboardInsetManager.o > "$out/FlutterKeyboardInsetManager.o"
test -s "$out/FlutterKeyboardInsetManager.o"
sha256sum "$out/FlutterKeyboardInsetManager.o" | tee "$out/native-sha.txt"
verify_object "$out/FlutterKeyboardInsetManager.o"
grep -Eq '[SD] +_OBJC_CLASS_\$_FlutterKeyboardInsetManager' "$out/FlutterKeyboardInsetManager.o.symbols.txt"
grep -Eq 'U +_OBJC_CLASS_\$_FlutterVSyncClient' "$out/FlutterKeyboardInsetManager.o.symbols.txt"
grep -Eq 'U +_OBJC_CLASS_\$_SpringAnimation' "$out/FlutterKeyboardInsetManager.o.symbols.txt"
grep -Eq 'U +_CACurrentMediaTime' "$out/FlutterKeyboardInsetManager.o.symbols.txt"
grep -Eq 'U +_CGRectIntersection' "$out/FlutterKeyboardInsetManager.o.symbols.txt"
echo "KEYBOARD_INSET_ACTUAL_NATIVE_WITH_GENUINE_IMPORTS"
if [ "$host" = linux-amd64 ]; then
  mkdir -p "$work/compatibility-runtime"
  tar -xzf "$work/isim.tar.gz" -C "$work/compatibility-runtime"
  isim="$work/compatibility-runtime/isim-0.36.0-linux-x86_64/bin/isim"
  export PATH="$work/clang/bin:$PATH" ISIM_DATA="$work/device" ISIM_HEADLESS=1 ISIM_STANDALONE=1 SDL_AUDIO_DRIVER=dummy
  "$isim" version
  "$isim" cc -x objective-c -I "$port/test-double" -I "$port" -I "$src" -fobjc-arc -fblocks -Wall -Werror -Wno-unused-parameter -include math.h "$port/FlutterKeyboardInsetManager.mm" "$port/test_compatibility.mm" "$src/flutter/third_party/spring_animation/spring_animation.mm" -framework Foundation -framework UIKit -framework QuartzCore -framework CoreGraphics -o "$work/TestKeyboardInset"
  timeout 60s "$isim" run "$work/TestKeyboardInset" --headless 2>&1 | tee "$out/compatibility-tests.log"
  grep -Fxq 'KEYBOARD_INSET_COMPATIBILITY_PASS 26 assertions' "$out/compatibility-tests.log"
fi
(
  cd "$out"
  find . -maxdepth 1 -type f ! -name probe.log ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
  cat SHA256SUMS
)
