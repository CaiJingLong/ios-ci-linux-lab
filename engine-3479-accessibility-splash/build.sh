#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/swift-splash-port"
out="$root/lab-output/swift-splash-port"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
cd "$work"
rev=89c39edfdfae2949f6806e4a315c0c08522238b7
while read -r path sha; do
  mkdir -p "upstream/$(dirname "$path")"
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$rev/engine/src/$path" -o "upstream/$path"
  test "$(git hash-object "upstream/$path")" = "$sha"
  printf '%s %s\n' "$sha" "$path" >> "$out/upstream-git-blob-sha.txt"
done <<'LIST'
flutter/shell/platform/darwin/ios/framework/Source/SplashScreenManager.swift c8b51762a28759c683d9a89890c63a0d588b4823
flutter/shell/platform/darwin/ios/framework/Source/FlutterViewController.mm 27e30b1f3d615567d56efa624a863db7a1c5e4bc
flutter/shell/platform/darwin/ios/framework/Source/SplashScreenManagerTests.swift 3065c6dd8f6a70d0f2824322aacc165c5008460c
flutter/shell/platform/darwin/common/framework/Headers/FlutterBinaryMessenger.h eb0186fd223c56e45717e44c01932b4e88c510f3
flutter/shell/platform/darwin/common/framework/Headers/FlutterMacros.h 7f53b41334ab8d8299578b0aae9483074b9f05ef
flutter/shell/platform/darwin/ios/framework/Source/AccessibilityFeatures.swift 46b3b70babbf7b719bcf403b66b587efba4dc216
flutter/LICENSE c6823b81eb845db89cee59cbbc7ee0b0b63d86ec
LIST
printf '%s\n' "$rev" > "$out/flutter-source-revision.txt"
echo "PHASE verify old exact graph slots and old/current body equality"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18380045030/zip" > "$work/old-graph.zip"
echo '5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e  '"$work/old-graph.zip" | sha256sum -c
unzip -p "$work/old-graph.zip" swift-device-link-objects.json > "$out/old-swift-device-graph.json"
unset GH_TOKEN GITHUB_TOKEN
for spec in 'AccessibilityFeatures de21e82711472d4a568c82cdbfef141b84786774' 'SplashScreenManager fea08d6651700adf6813cce7159b318b75e32f1b'; do
  read -r name pin <<< "$spec"
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/95122026668d749d712dbdb069255e7385e5029f/engine/src/flutter/shell/platform/darwin/ios/framework/Source/$name.swift" -o "$out/current-$name.swift"
  test "$(git hash-object "$out/current-$name.swift")" = "$pin"
done

grep -E 'splashScreenManager|installSplashScreenViewAsSubviewOf' upstream/flutter/shell/platform/darwin/ios/framework/Source/FlutterViewController.mm > "$out/actual-objc-call-sites.txt"
case "$(uname -m)" in
  x86_64) host=linux-amd64; sha=2cb1c9337ce93fc48c245377e786975873b72684870c576109c2cc0830104b09 ;;
  aarch64) host=linux-arm64; sha=d9184447ddffff3697036c312e6faf884f27ccb6889475737ee3e6d1e7603861 ;;
  *) exit 2 ;;
esac
curl -fLsS --retry 2 --max-time 240 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/$host/+/git_revision:80743bd43fd5b38fedc503308e7a652e23d3ec93" -o clang.zip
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

port="$root/engine-3479-accessibility-splash"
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
cp upstream/flutter/LICENSE "$out/UPSTREAM-LICENSE"
# Exact previous real translation source blobs, not binary objects.
while read -r pin folder name blob; do
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/CaiJingLong/ios-ci-linux-lab/$pin/$folder/$name" -o "$out/$name"
  test "$(git hash-object "$out/$name")" = "$blob"
done <<'PORTS'
b5ba9823b9119b3abd25f4f439d1ccbf6587d545 swift-accessibility-sourceport FlutterAccessibilityFeatures.h 0910f1d96731f76b0f8c2b133d3eb81045975866
PORTS
cp "$port"/FlutterAccessibilityFeatures.{h,m} "$port/PublicAccessibilityImports.h" "$out/"
"$clang" "${device[@]}" -Werror=unguarded-availability-new -c "$port/FlutterAccessibilityFeatures.m" -o "$out/FlutterAccessibilityFeatures.o"
verify_object "$out/FlutterAccessibilityFeatures.o"
"$work/clang/bin/llvm-nm" -m "$out/FlutterAccessibilityFeatures.o" > "$out/FlutterAccessibilityFeatures.weak-symbols.txt"
python3 "$port/proof.py" "$out" "$work" "$port"
if [ "$host" = linux-amd64 ]; then
  mkdir -p "$work/compatibility-runtime"
  tar -xzf "$work/isim.tar.gz" -C "$work/compatibility-runtime"
  isim="$work/compatibility-runtime/isim-0.36.0-linux-x86_64/bin/isim"
  export PATH="$work/clang/bin:$PATH" ISIM_DATA="$work/device" ISIM_HEADLESS=1 ISIM_STANDALONE=1 SDL_AUDIO_DRIVER=dummy
  "$isim" version
  for i in 17 18; do
    "$isim" cc -DFLUTTER_AX_HOST_TEST=$i -fobjc-arc -fblocks -Wall -Werror -I "$port" "$port/FlutterAccessibilityFeatures.m" "$port/test_compatibility.m" -framework Foundation -o "$work/TestAX$i"
    timeout 60s "$isim" run "$work/TestAX$i" --headless 2>&1 | tee "$out/policy-$i.log"
    grep -Eq "^ACCESSIBILITY_TEST_PASS version $i all 2048 combinations, (9|11) notifications$" "$out/policy-$i.log"
  done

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
  # Exact older Swift Accessibility body, compile against the public open-source compatibility overlay.
  # Failure is retained as evidence; no claimed generated header if this fails.
  set +e
  HOME="$work/swift-home" "$isim" swiftc -parse-as-library -module-name LabOriginalAX -emit-module -emit-module-path "$work/LabOriginalAX.swiftmodule" -emit-objc-header -emit-objc-header-path "$out/LabOriginalAX-Swift.h" -enable-testing -import-objc-header "$bridge" -module-cache-path "$work/swift-header-cache" "$work/upstream/flutter/shell/platform/darwin/ios/framework/Source/AccessibilityFeatures.swift" >"$out/ax-swift-header.log" 2>&1
  axec=$?
  set -e
  echo "$axec" > "$out/ax-swift-header.exit"
  cat "$out/ax-swift-header.log"
  if test "$axec" = 0; then
    grep -Fq '@interface FlutterAccessibilityFeatures : NSObject' "$out/LabOriginalAX-Swift.h"
    "$clang" "${device[@]}" -I "$out" -I "$port" -DAX_HEADER='"LabOriginalAX-Swift.h"' -c "$port/verify_ax_header.m" -o "$out/ax-generated-header-abi.o"
    "$clang" "${device[@]}" -I "$out" -I "$port" -DAX_HEADER='"FlutterAccessibilityFeatures.h"' -c "$port/verify_ax_header.m" -o "$out/ax-port-header-abi.o"
    verify_object "$out/ax-generated-header-abi.o"
    verify_object "$out/ax-port-header-abi.o"
    cmp "$out/ax-generated-header-abi.o" "$out/ax-port-header-abi.o"
    echo ORIGINAL_SWIFT_AX_AND_PORT_OBJC_ABI_PROBE_BYTE_IDENTICAL | tee "$out/ax-abi-comparison.txt"
  fi
else
  echo 'Compatibility behavior and original Swift simulator header verification run on x86_64 only.' | tee "$out/compatibility-tests.log"
fi
cp upstream/flutter/shell/platform/darwin/ios/framework/Source/{AccessibilityFeatures,SplashScreenManager,SplashScreenManagerTests}.swift "$out/"
cp "$port"/FlutterSplashScreenManager.{h,m} "$out/"
(
  cd "$out"
  find . -maxdepth 1 -type f ! -name probe.log ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
  cat SHA256SUMS
)
