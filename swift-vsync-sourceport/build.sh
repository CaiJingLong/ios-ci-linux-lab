#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/swift-vsync-sourceport"
out="$root/lab-output/engine-3479-vsync-display-objc-port"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
cd "$work"
rev=89c39edfdfae2949f6806e4a315c0c08522238b7
old=ef0cd000916d64fa0c5d09cc809fa7ad244a5767
while read -r pin path sha; do
  dest="upstream/$pin/$path"
  mkdir -p "$(dirname "$dest")"
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$pin/engine/src/$path" -o "$dest"
  test "$(git hash-object "$dest")" = "$sha"
  printf '%s %s %s\n' "$pin" "$sha" "$path" >> "$out/upstream-git-blob-sha.txt"
done <<'LIST'
89c39edfdfae2949f6806e4a315c0c08522238b7 flutter/shell/platform/darwin/ios/framework/Source/VSyncClient.swift 281be1ca1e85af2beafea8f7cff7d1b732b7ce42
89c39edfdfae2949f6806e4a315c0c08522238b7 flutter/shell/platform/darwin/ios/framework/Source/DisplayLinkManager.swift 426e22ab1871bf4035209a4953a922c220523ccf
89c39edfdfae2949f6806e4a315c0c08522238b7 flutter/shell/platform/darwin/ios/framework/Source/vsync_waiter_ios.mm c0922a15b6d346147e257f8bd193ef9e64fa9a1e
89c39edfdfae2949f6806e4a315c0c08522238b7 flutter/shell/platform/darwin/ios/framework/Source/FlutterFMLTaskRunner.h f4937ff575c7bf182b96e917fb68a7762cc8d181
89c39edfdfae2949f6806e4a315c0c08522238b7 flutter/shell/platform/darwin/common/framework/Source/FlutterTracing.h bd72ee5ce7068ec61cd3d685ccf0c805a84777de
89c39edfdfae2949f6806e4a315c0c08522238b7 flutter/LICENSE c6823b81eb845db89cee59cbbc7ee0b0b63d86ec
95122026668d749d712dbdb069255e7385e5029f flutter/shell/platform/darwin/ios/framework/Source/VSyncClient.swift ae1aec59ae18d01d2b016662c55d5794813597d7
ef0cd000916d64fa0c5d09cc809fa7ad244a5767 flutter/shell/platform/darwin/ios/framework/Source/vsync_waiter_ios.mm e73ed315a7ffd4282cdfb412d0d831e5c871c3c2
LIST
u="upstream/$rev/flutter/shell/platform/darwin"
oldfile="upstream/$old/flutter/shell/platform/darwin/ios/framework/Source/vsync_waiter_ios.mm"
grep -n -E 'CADisplayLink|preferredFrameRateRange|vsync|setMaxRefreshRate' "$oldfile" > "$out/old-objc-precedent.txt"
grep -n -E 'FlutterVSyncClient|client_|VsyncCallback|vsyncCallback' "$u/ios/framework/Source/vsync_waiter_ios.mm" > "$out/current-native-call-sites.txt"

python3 - "$u/ios/framework/Source/VSyncClient.swift" "upstream/95122026668d749d712dbdb069255e7385e5029f/flutter/shell/platform/darwin/ios/framework/Source/VSyncClient.swift" "$u/ios/framework/Source/DisplayLinkManager.swift" "$out" <<'PY'
import pathlib,sys,re,difflib
a,b,c,o=map(pathlib.Path,sys.argv[1:]);x=a.read_text();y=b.read_text()
# Actual old/new source method bodies match after removing source-level public/internal tokens.
norm=lambda s:re.sub(r'(?m)(^ *|(?<=\s))(?:public |internal )(?=(?:class|func|var|init|private\(set\)))',r'\1',s)
assert norm(x)==norm(y),''.join(difflib.unified_diff(norm(x).splitlines(True),norm(y).splitlines(True)))
(o/'VSyncClient.old-current-source.diff').write_text(''.join(difflib.unified_diff(x.splitlines(True),y.splitlines(True))))
d=c.read_text()
for value in ('public static var maxRefreshRateEnabledOnIPhone: Bool','public static var displayRefreshRate: Double','as? Bool ?? false','CADisableMinimumFrameDurationOnPhone','displayLink.isPaused = true','preferredFPS != 0','return Double(UIScreen.main.maximumFramesPerSecond)','private static func onDisplayLink'):assert value in d,value
assert 'static let shared' not in d
(o/'old-source-equivalence.txt').write_text('Old VSync Swift body exactly equal after visibility-only normalization; old DisplayLink static source anchors checked; no modern singleton. Objective-C alternative profile, not Swift generated header or canonical slot.\n')
PY
cp "$u/ios/framework/Source/FlutterFMLTaskRunner.h" "$u/common/framework/Source/FlutterTracing.h" "$out/"
cmp "$root/swift-vsync-sourceport/UPSTREAM-LICENSE" "upstream/$rev/flutter/LICENSE"
cp "upstream/$rev/flutter/LICENSE" "$out/UPSTREAM-LICENSE"
port="$root/swift-vsync-sourceport"
cc -std=c11 -Wall -Wextra -Werror -O2 "$port/test_policy.c" -lm -o "$work/TestPolicy"
"$work/TestPolicy" | tee "$out/policy-tests.log"
grep -Fxq 'VSync timing policy: 22 assertions passed' "$out/policy-tests.log"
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
clang="$work/clang/bin/clang"
"$clang" --version
device=(-target arm64-apple-ios15.0 -isysroot "$sdk" -fobjc-arc -fblocks -Wall -Werror -I "$out" -I "$port")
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
"$clang" "${device[@]}" -c "$port/FlutterVSyncClient.m" -o "$out/FlutterVSyncClient.o"
verify_object "$out/FlutterVSyncClient.o"
grep -Fq '_OBJC_CLASS_$_FlutterVSyncClient' "$out/FlutterVSyncClient.o.symbols.txt"
grep -Eq 'U +_OBJC_CLASS_\$_CADisplayLink' "$out/FlutterVSyncClient.o.symbols.txt"
grep -Eq 'U +_OBJC_CLASS_\$_FlutterTracing' "$out/FlutterVSyncClient.o.symbols.txt"
grep -Eq 'U +_CACurrentMediaTime' "$out/FlutterVSyncClient.o.symbols.txt"
"$clang" "${device[@]}" -DVSYNC_HEADER='"FlutterVSyncClient.h"' -c "$port/verify_surface.m" -o "$out/port-native-call-surface.o"
verify_object "$out/port-native-call-surface.o"
"$clang" "${device[@]}" -c "$port/FlutterDisplayLinkManager.m" -o "$out/FlutterDisplayLinkManager.o"
verify_object "$out/FlutterDisplayLinkManager.o"
grep -Fq '_OBJC_CLASS_$_FlutterDisplayLinkManager' "$out/FlutterDisplayLinkManager.o.symbols.txt"
grep -Eq 'U +_OBJC_CLASS_\$_CADisplayLink' "$out/FlutterDisplayLinkManager.o.symbols.txt"
grep -Eq 'U +_OBJC_CLASS_\$_UIScreen' "$out/FlutterDisplayLinkManager.o.symbols.txt"
! grep -Eq 'U +_CAFrameRateRangeMake' "$out/FlutterVSyncClient.o.symbols.txt"
! grep -Eq 'U +_OBJC_CLASS_\$_NSConstantIntegerNumber' "$out/FlutterDisplayLinkManager.o.symbols.txt"
cp "$port/FlutterVSyncClient.h" "$port/FlutterDisplayLinkManager.h" "$out/"
cat > "$out/DisplayConsumer.m" <<'EOF'
#import "FlutterDisplayLinkManager.h"
double probe(void) { return FlutterDisplayLinkManager.maxRefreshRateEnabledOnIPhone ? FlutterDisplayLinkManager.displayRefreshRate : 60.0; }
EOF
"$clang" "${device[@]}" -c "$out/DisplayConsumer.m" -o "$out/DisplayConsumer.o"
verify_object "$out/DisplayConsumer.o"
echo 'PORT_DEVICE_OBJECT_AND_NATIVE_CALL_SURFACE_PASS'
if [ "$host" = linux-amd64 ]; then
  mkdir -p "$work/compatibility-runtime"
  tar -xzf "$work/isim.tar.gz" -C "$work/compatibility-runtime"
  isim="$work/compatibility-runtime/isim-0.36.0-linux-x86_64/bin/isim"
  export PATH="$work/clang/bin:$PATH" ISIM_DATA="$work/device" ISIM_HEADLESS=1 ISIM_STANDALONE=1 SDL_AUDIO_DRIVER=dummy
  "$isim" version
  "$isim" cc -I "$out" -fobjc-arc -fblocks -Wall -Werror "$port/FlutterVSyncClient.m" "$port/test_compatibility.m" -framework Foundation -framework UIKit -framework QuartzCore -o "$work/TestVSync"
  timeout 60s "$isim" run "$work/TestVSync" --headless 2>&1 | tee "$out/compatibility-tests.log"
  grep -Eq '^VSYNC_COMPATIBILITY_TEST_PASS [0-9]+ assertions; [0-9]+ actual display ticks$' "$out/compatibility-tests.log"
  "$isim" cc -I "$out" -fobjc-arc -fblocks -Wall -Werror -DFLUTTER_OLD_DISPLAYLINK_TEST "$port/FlutterDisplayLinkManager.m" "$port/test_display_static.m" -framework Foundation -framework UIKit -framework QuartzCore -o "$work/TestOldDisplay"
  timeout 60s "$isim" run "$work/TestOldDisplay" --headless 2>&1 | tee "$out/display-static-tests.log"
  grep -Fxq 'OLD_DISPLAY_LINK_STATIC_PROFILE_PASS 14 assertions' "$out/display-static-tests.log"
fi
(
  cd "$out"
  find . -maxdepth 1 -type f ! -name probe.log ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
  cat SHA256SUMS
)
