#!/usr/bin/env bash
set -euo pipefail
port="$GITHUB_WORKSPACE/engine-3479-accessibility-splash"
work="$RUNNER_TEMP/ax-observed-swift";out="$GITHUB_WORKSPACE/lab-output/ax-observed-swift";mkdir -p "$work" "$out"
cd "$work";exec > >(tee "$out/probe.log") 2>&1
for spec in '18414571785 f37ceead04c47dc7ef093149dde103bd20b013da089276c54b27b2d5e22318e9 prior' '18379498573 35b045b2c3e067a040d4086fde20bf9cb1441958696a22707e2d79a9423bd2e2 old-stock' '18334385136 83f3e630c6200aca8024ba2302561281cfccb714ead8b1e23d4cf5327533fac6 current-abi' '18333686259 c93e22949b976b0ca14bf93c6fde5a461faf02d0be85c8d860793e69525c66b4 apple-docs'; do
 read -r id sha name <<< "$spec"
 gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$id/zip" > "$name.zip"
 echo "$sha  $name.zip" | sha256sum -c
done
unset GH_TOKEN GITHUB_TOKEN
unzip -p prior.zip LabOriginalAX-Swift.h > "$out/LabOriginalAX-Swift.h"
echo '865e647eea0d69a89491e89da3f3c8b0b784fc54aa734bcc0132346a24815ddc  '"$out/LabOriginalAX-Swift.h" | sha256sum -c
unzip -p prior.zip ax-corrected-manifest.json > "$out/prior-port-manifest.json"
for spec in '89c39edfdfae2949f6806e4a315c0c08522238b7 46b3b70babbf7b719bcf403b66b587efba4dc216 old' '95122026668d749d712dbdb069255e7385e5029f de21e82711472d4a568c82cdbfef141b84786774 current'; do
 read -r pin blob name <<< "$spec"
 curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$pin/engine/src/flutter/shell/platform/darwin/ios/framework/Source/AccessibilityFeatures.swift" -o "$out/$name-AccessibilityFeatures.swift"
 test "$(git hash-object "$out/$name-AccessibilityFeatures.swift")" = "$blob"
done
python3 "$port/prepare-observed.py" "$work" "$out" "$port"
port="$work/port"
curl -fLsS --retry 2 --max-time 240 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:80743bd43fd5b38fedc503308e7a652e23d3ec93" -o clang.zip
echo '2cb1c9337ce93fc48c245377e786975873b72684870c576109c2cc0830104b09  clang.zip' | sha256sum -c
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
echo '#import "PublicAccessibilityImports.h"' > "$work/negative.m"
echo 'void bad(void) { (void)FlutterObservedAXAnimatedImagesEnabled(); (void)FlutterObservedAXPrefersNonBlinkingTextInsertionIndicator(); (void)FlutterObservedAXAnimatedImagesEnabledDidChangeNotification(); }' >> "$work/negative.m"
if "$clang" "${device[@]}" -I "$port" -fsyntax-only "$work/negative.m" > "$out/unguarded-negative.log" 2>&1; then echo 'unexpected unguarded success'; exit 1; fi
for name in FlutterObservedAXAnimatedImagesEnabled FlutterObservedAXPrefersNonBlinkingTextInsertionIndicator FlutterObservedAXAnimatedImagesEnabledDidChangeNotification; do grep -F "$name" "$out/unguarded-negative.log"; done
echo '#import "PublicAccessibilityImports.h"' > "$work/positive.m"
echo '_Static_assert(__builtin_types_compatible_p(BOOL,_Bool), "actual iOS ARM64 BOOL is bool");' >> "$work/positive.m"
echo 'void good(void) { if (@available(iOS 18.0,*)) { (void)FlutterObservedAXAnimatedImagesEnabled(); (void)FlutterObservedAXPrefersNonBlinkingTextInsertionIndicator(); (void)FlutterObservedAXAnimatedImagesEnabledDidChangeNotification(); } }' >> "$work/positive.m"
"$clang" "${device[@]}" -I "$port" -fsyntax-only "$work/positive.m" > "$out/guarded-positive.log" 2>&1
"$clang" "${device[@]}" -c "$port/FlutterAccessibilityFeatures.m" -o "$out/FlutterAccessibilityFeatures.o"
"$clang" "${device[@]}" -S -emit-llvm "$port/FlutterAccessibilityFeatures.m" -o "$out/Accessibility.device.ll"
"$work/clang/bin/llvm-objdump" --macho --private-headers "$out/FlutterAccessibilityFeatures.o" > "$out/Accessibility.load-commands.txt"
"$work/clang/bin/llvm-objdump" --macho --disassemble "$out/FlutterAccessibilityFeatures.o" > "$out/Accessibility.disassembly.txt"
"$clang" --version > "$out/clang-version.txt"
"$clang" "${device[@]}" -I "$out" -DAX_HEADER='"LabOriginalAX-Swift.h"' -c "$port/verify_ax_header.m" -o "$out/ax-generated-header-abi.o"
"$clang" "${device[@]}" -I "$port" -DAX_HEADER='"FlutterAccessibilityFeatures.h"' -c "$port/verify_ax_header.m" -o "$out/ax-port-header-abi.o"
cmp "$out/ax-generated-header-abi.o" "$out/ax-port-header-abi.o"
echo OLD_AX_OBSERVED_SWIFT_GETTER_PORT_ABI_BYTE_IDENTICAL
"$work/clang/bin/llvm-nm" -m "$out/FlutterAccessibilityFeatures.o" > "$out/FlutterAccessibilityFeatures.weak-symbols.txt"
cp "$port"/FlutterAccessibilityFeatures.{h,m} "$port/PublicAccessibilityImports.h" "$port/verify_ax_header.m" "$out/"
python3 "$port/observed-proof.py" "$out" "$work"
mkdir -p "$work/compatibility-runtime"
tar -xzf isim.tar.gz -C "$work/compatibility-runtime"
isim="$work/compatibility-runtime/isim-0.36.0-linux-x86_64/bin/isim"
export PATH="$work/clang/bin:$PATH" ISIM_DATA="$work/device" ISIM_HEADLESS=1 ISIM_STANDALONE=1 SDL_AUDIO_DRIVER=dummy
for i in 17 18; do
 "$isim" cc -DFLUTTER_AX_HOST_TEST=$i -fobjc-arc -fblocks -Wall -Werror -I "$port" "$port/FlutterAccessibilityFeatures.m" "$port/test_compatibility.m" -framework Foundation -o "$work/TestAX$i"
 timeout 60s "$isim" run "$work/TestAX$i" --headless 2>&1 | tee "$out/policy-$i.log"
 grep -Eq "^ACCESSIBILITY_TEST_PASS version $i all 2048 combinations, (9|11) notifications$" "$out/policy-$i.log"
done
(cd "$out"; find . -maxdepth 1 -type f ! -name probe.log ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
