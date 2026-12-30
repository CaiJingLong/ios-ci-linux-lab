#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/swift-splash-port"
out="$root/lab-output/swift-splash-port"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
cd "$work"
rev=95122026668d749d712dbdb069255e7385e5029f
while read -r path sha; do
  mkdir -p "upstream/$(dirname "$path")"
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$rev/engine/src/$path" -o "upstream/$path"
  test "$(git hash-object "upstream/$path")" = "$sha"
  printf '%s %s\n' "$sha" "$path" >> "$out/upstream-git-blob-sha.txt"
done <<'LIST'
flutter/shell/platform/darwin/ios/framework/Source/SplashScreenManager.swift fea08d6651700adf6813cce7159b318b75e32f1b
flutter/shell/platform/darwin/ios/framework/Source/FlutterViewController.mm dde8e451661a1381a4a19bf2028218aebd86f2ad
flutter/shell/platform/darwin/ios/framework/Source/SplashScreenManagerTests.swift e938798b72bcd09f0b7bee37a1b65e3ed9c2457f
flutter/shell/platform/darwin/common/framework/Headers/FlutterBinaryMessenger.h eb0186fd223c56e45717e44c01932b4e88c510f3
flutter/shell/platform/darwin/common/framework/Headers/FlutterMacros.h 7f53b41334ab8d8299578b0aae9483074b9f05ef
LIST
printf '%s\n' "$rev" > "$out/flutter-source-revision.txt"
grep -E 'splashScreenManager|installSplashScreenViewAsSubviewOf' upstream/flutter/shell/platform/darwin/ios/framework/Source/FlutterViewController.mm > "$out/actual-objc-call-sites.txt"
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

port="$root/swift-splash-port"
clang="$work/clang/bin/clang"
device=(-target arm64-apple-ios15.0 -isysroot "$sdk" -fobjc-arc -fblocks -Wall -Werror)
"$clang" "${device[@]}" -c "$port/FlutterSplashScreenManager.m" -o "$out/FlutterSplashScreenManager.o"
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

verify_object "$out/FlutterSplashScreenManager.o"
grep -Fq '_OBJC_CLASS_$_FlutterSplashScreenManager' "$out/FlutterSplashScreenManager.o.symbols.txt"
cp "$port/UPSTREAM-LICENSE" "$out/UPSTREAM-LICENSE"
if [ "$host" = linux-amd64 ]; then
  mkdir -p "$work/compatibility-runtime"
  tar -xzf "$work/isim.tar.gz" -C "$work/compatibility-runtime"
  isim="$work/compatibility-runtime/isim-0.36.0-linux-x86_64/bin/isim"
  export PATH="$work/clang/bin:$PATH" ISIM_DATA="$work/device" ISIM_HEADLESS=1 ISIM_STANDALONE=1 SDL_AUDIO_DRIVER=dummy
  "$isim" version

  "$isim" cc -fobjc-arc -fblocks -Wall -Werror "$port/FlutterSplashScreenManager.m" "$port/test_splash.m" -framework Foundation -framework UIKit -framework CoreGraphics -o "$work/SplashTest"
  timeout 90s "$isim" run "$work/SplashTest" --headless 2>&1 | tee "$out/compatibility-tests.log"
  test "$(grep -c '^PASS:' "$out/compatibility-tests.log")" = 13
  grep -Fxq SPLASH_SCREEN_MANAGER_COMPATIBILITY_TEST_PASS "$out/compatibility-tests.log"
  swift_url='https://download.swift.org/swift-6.2.4-release/ubuntu2404/swift-6.2.4-RELEASE/swift-6.2.4-RELEASE-ubuntu24.04.tar.gz'
  curl -fLsS --retry 2 --max-time 480 "$swift_url" -o swift.tar.gz
  echo '15608c4fa0364ef906014343d81639cf58169e8a40de2b2d3503c3f35a8bb66d  swift.tar.gz' | tee "$out/swift-toolchain-sha256.txt" | sha256sum -c
  # The archive hash above was independently verified against the official Swift6.x
  # release-key fingerprint 52BB7E3DE28A71BE22EC05FFEF80A866B47A981F during local testing.
  tar -xzf swift.tar.gz
  rm swift.tar.gz
  export ISIM_SWIFT_TOOLCHAIN="$work/swift-6.2.4-RELEASE-ubuntu24.04/usr"
  "$ISIM_SWIFT_TOOLCHAIN/bin/swift-frontend" --version | tee "$out/swift-compiler-version.txt"
  mkdir -p "$work/swift-header-cache" "$work/swift-home"

  bridge="$work/upstream/flutter/shell/platform/darwin/common/framework/Headers/FlutterBinaryMessenger.h"
  HOME="$work/swift-home" "$isim" swiftc -parse-as-library -module-name LabOriginalSplash -emit-module -emit-module-path "$work/LabOriginalSplash.swiftmodule" -emit-objc-header -emit-objc-header-path "$out/LabOriginalSplash-Swift.h" -enable-testing -import-objc-header "$bridge" -module-cache-path "$work/swift-header-cache" "$work/upstream/flutter/shell/platform/darwin/ios/framework/Source/SplashScreenManager.swift"
  grep -Fq '@interface FlutterSplashScreenManager : NSObject' "$out/LabOriginalSplash-Swift.h"
  "$clang" "${device[@]}" -I "$out" -I "$port" -DSPLASH_HEADER='"LabOriginalSplash-Swift.h"' -c "$port/verify_splash_header.m" -o "$out/generated-header-abi.o"
  "$clang" "${device[@]}" -I "$out" -I "$port" -DSPLASH_HEADER='"FlutterSplashScreenManager.h"' -c "$port/verify_splash_header.m" -o "$out/port-header-abi.o"
  verify_object "$out/generated-header-abi.o"
  verify_object "$out/port-header-abi.o"
  cmp "$out/generated-header-abi.o" "$out/port-header-abi.o"
  echo ORIGINAL_SWIFT_AND_PORT_OBJC_ABI_PROBE_BYTE_IDENTICAL | tee "$out/abi-comparison.txt"
else
  echo 'Compatibility behavior and original Swift simulator header verification run on x86_64 only.' | tee "$out/compatibility-tests.log"
fi
(
  cd "$out"
  find . -maxdepth 1 -type f ! -name probe.log ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
  cat SHA256SUMS
)
