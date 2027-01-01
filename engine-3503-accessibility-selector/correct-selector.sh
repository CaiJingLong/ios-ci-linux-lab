#!/usr/bin/env bash
set -euo pipefail
port="$GITHUB_WORKSPACE/engine-3503-accessibility-selector"
work="$RUNNER_TEMP/ax-selector-current";out="$GITHUB_WORKSPACE/lab-output/ax-selector-current";mkdir -p "$work" "$out"
cd "$work";exec > >(tee "$out/probe.log") 2>&1
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18323427609/zip" > prior.zip
echo 'f9054d8ace523301c0dcdab95b3746e85fe968ddc53acb6ea1d9e7496a71cae6  prior.zip' | sha256sum -c
unset GH_TOKEN GITHUB_TOKEN
unzip -p prior.zip AccessibilityFeatures.swift > "$out/AccessibilityFeatures.swift"
test "$(git hash-object "$out/AccessibilityFeatures.swift")" = de21e82711472d4a568c82cdbfef141b84786774
echo 'a0c1238ea265ba22c4eb110c375e0e59cb49eba81ab0c7950e903d2cf3604c0f  '"$out/AccessibilityFeatures.swift" | sha256sum -c
unzip -p prior.zip FlutterAccessibilityFeatures.o > "$work/prior-current.o"
echo '0fcda5a8434f1ca93f215bd4416c4ae62ab1d24da91f9d7f6854ff18eb8365a4  '"$work/prior-current.o" | sha256sum -c
unzip -p prior.zip FlutterAccessibilityFeatures.h > before.h
unzip -p prior.zip FlutterAccessibilityFeatures.m > before.m
python3 - "$port" "$out" <<'PY'
import pathlib,sys,difflib
port,out=map(pathlib.Path,sys.argv[1:]);changes=[]
for ext in ('h','m'):
 before=pathlib.Path('before.'+ext).read_text()
 after=(port/('FlutterAccessibilityFeatures.'+ext)).read_text()
 assert before.replace('onOffSwitchLabelsStatusDidChangeNotification','onOffSwitchLabelsDidChangeNotification')==after
 changes.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='prior.'+ext,tofile='corrected.'+ext))
(out/'selector-only.patch').write_text(''.join(changes))
PY
curl -fLsS --retry 2 --max-time 240 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987" -o clang.zip
echo '6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3  clang.zip' | sha256sum -c
unzip -q clang.zip -d clang
rm clang.zip
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o isim.tar.gz
echo 'd8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  isim.tar.gz' | sha256sum -c
mkdir -p "$work/device-headers"
tar -xzf isim.tar.gz -C "$work/device-headers" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/device-headers/isim-0.36.0-linux-x86_64/sdk"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys,re
p=pathlib.Path(sys.argv[1]);s=p.read_text()
for name,v in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
 s,n=re.subn(r'(?m)^#define '+name+r' [01]$',f'#define {name} {v}',s);assert n==1,name
p.write_text(s)
PY
clang="$work/clang/bin/clang"
device=(-target arm64-apple-ios15.0 -isysroot "$sdk" -fobjc-arc -fblocks -Wall -Werror -Werror=unguarded-availability-new)
"$clang" "${device[@]}" -c "$port/FlutterAccessibilityFeatures.m" -o "$out/FlutterAccessibilityFeatures.o"
mkdir -p "$work/compatibility-runtime"
tar -xzf isim.tar.gz -C "$work/compatibility-runtime"
isim="$work/compatibility-runtime/isim-0.36.0-linux-x86_64/bin/isim"
export PATH="$work/clang/bin:$PATH" ISIM_DATA="$work/device" ISIM_HEADLESS=1 ISIM_STANDALONE=1 SDL_AUDIO_DRIVER=dummy
for i in 17 18; do
 "$isim" cc -DFLUTTER_AX_HOST_TEST=$i -fobjc-arc -fblocks -Wall -Werror -I "$port" "$port/FlutterAccessibilityFeatures.m" "$port/test_compatibility.m" -framework Foundation -o "$work/TestAX$i"
 timeout 60s "$isim" run "$work/TestAX$i" --headless 2>&1 | tee "$out/policy-$i.log"
 grep -Eq "^ACCESSIBILITY_TEST_PASS version $i all 2048 combinations, (9|11) notifications$" "$out/policy-$i.log"
done
# Native candidate produced; generate actual current Swift original header in independent public compatibility environment.
swift_url='https://download.swift.org/swift-6.2.4-release/ubuntu2404/swift-6.2.4-RELEASE/swift-6.2.4-RELEASE-ubuntu24.04.tar.gz'
curl -fLsS --retry 2 --max-time 480 "$swift_url" -o swift.tar.gz
echo '15608c4fa0364ef906014343d81639cf58169e8a40de2b2d3503c3f35a8bb66d  swift.tar.gz' | sha256sum -c
tar -xzf swift.tar.gz;rm swift.tar.gz
export ISIM_SWIFT_TOOLCHAIN="$work/swift-6.2.4-RELEASE-ubuntu24.04/usr"
"$ISIM_SWIFT_TOOLCHAIN/bin/swift-frontend" --version | tee "$out/swift-compiler-version.txt"
mkdir -p "$work/swift-header-cache" "$work/swift-home" "$work/bridge"
while read -r name pin; do
 curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/95122026668d749d712dbdb069255e7385e5029f/engine/src/flutter/shell/platform/darwin/common/framework/Headers/$name" -o "$work/bridge/$name"
 test "$(git hash-object "$work/bridge/$name")" = "$pin"
done <<'BRIDGE'
FlutterBinaryMessenger.h eb0186fd223c56e45717e44c01932b4e88c510f3
FlutterMacros.h 7f53b41334ab8d8299578b0aae9483074b9f05ef
BRIDGE
HOME="$work/swift-home" "$isim" swiftc -parse-as-library -module-name LabCurrentAX -emit-module -emit-module-path "$work/LabCurrentAX.swiftmodule" -emit-objc-header -emit-objc-header-path "$out/LabCurrentAX-Swift.h" -enable-testing -import-objc-header "$work/bridge/FlutterBinaryMessenger.h" -module-cache-path "$work/swift-header-cache" "$out/AccessibilityFeatures.swift"
grep -Fq '@interface FlutterAccessibilityFeatures : NSObject' "$out/LabCurrentAX-Swift.h"
"$clang" "${device[@]}" -I "$out" -DAX_HEADER='"LabCurrentAX-Swift.h"' -c "$port/verify_ax_header.m" -o "$out/ax-generated-header-abi.o"
"$clang" "${device[@]}" -I "$port" -DAX_HEADER='"FlutterAccessibilityFeatures.h"' -c "$port/verify_ax_header.m" -o "$out/ax-port-header-abi.o"
cmp "$out/ax-generated-header-abi.o" "$out/ax-port-header-abi.o"
echo CURRENT_AX_GENERATED_AND_CORRECTED_PORT_ABI_BYTE_IDENTICAL
"$work/clang/bin/llvm-nm" -m "$out/FlutterAccessibilityFeatures.o" > "$out/FlutterAccessibilityFeatures.weak-symbols.txt"
cp "$port"/FlutterAccessibilityFeatures.{h,m} "$port/PublicAccessibilityImports.h" "$port/verify_ax_header.m" "$out/"
python3 "$port/selector-proof.py" "$out" "$work"
(cd "$out"; find . -maxdepth 1 -type f ! -name probe.log ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
