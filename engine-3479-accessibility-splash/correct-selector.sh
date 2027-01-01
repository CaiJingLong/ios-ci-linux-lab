#!/usr/bin/env bash
set -euo pipefail
port="$GITHUB_WORKSPACE/engine-3479-accessibility-splash"
work="$RUNNER_TEMP/ax-selector";out="$GITHUB_WORKSPACE/lab-output/ax-selector";mkdir -p "$work" "$out"
cd "$work";exec > >(tee "$out/probe.log") 2>&1
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18414685818/zip" > prior.zip
echo 'd52619d04b974b5c9c716214226881e4b041cbad5ae327066f487b576c4b8b5f  prior.zip' | sha256sum -c
unset GH_TOKEN GITHUB_TOKEN
unzip -p prior.zip LabOriginalAX-Swift.h > "$out/LabOriginalAX-Swift.h"
echo '865e647eea0d69a89491e89da3f3c8b0b784fc54aa734bcc0132346a24815ddc  '"$out/LabOriginalAX-Swift.h" | sha256sum -c
unzip -p prior.zip old-port-manifest.json > "$out/prior-port-manifest.json"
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
"$clang" "${device[@]}" -c "$port/FlutterAccessibilityFeatures.m" -o "$out/FlutterAccessibilityFeatures.o"
"$clang" "${device[@]}" -I "$out" -DAX_HEADER='"LabOriginalAX-Swift.h"' -c "$port/verify_ax_header.m" -o "$out/ax-generated-header-abi.o"
"$clang" "${device[@]}" -I "$port" -DAX_HEADER='"FlutterAccessibilityFeatures.h"' -c "$port/verify_ax_header.m" -o "$out/ax-port-header-abi.o"
cmp "$out/ax-generated-header-abi.o" "$out/ax-port-header-abi.o"
echo OLD_AX_GENERATED_AND_CORRECTED_PORT_ABI_BYTE_IDENTICAL
"$work/clang/bin/llvm-nm" -m "$out/FlutterAccessibilityFeatures.o" > "$out/FlutterAccessibilityFeatures.weak-symbols.txt"
cp "$port"/FlutterAccessibilityFeatures.{h,m} "$port/PublicAccessibilityImports.h" "$port/verify_ax_header.m" "$out/"
python3 "$port/selector-proof.py" "$out"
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
