#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-release-vm-publisher-exact"
out="$root/lab-output/engine-release-vm-publisher-exact"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
rev=95122026668d749d712dbdb069255e7385e5029f
test "$(uname -m)" = x86_64
echo "PHASE verify actual historical GN Release command inventory"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18293510875" > "$out/input-metadata.json"
jq -e '.id==18293510875 and .expired==false and .workflow_run.id==52876076194 and .digest=="sha256:739c15b5bf5c12c8428685854015b9c40f8865ff07f67fa30471bf702ecc024e"' "$out/input-metadata.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18293510875/zip" > "$work/inventory.zip"
echo "739c15b5bf5c12c8428685854015b9c40f8865ff07f67fa30471bf702ecc024e  $work/inventory.zip" | sha256sum -c
unzip -p "$work/inventory.zip" manifest.json > "$out/darwin-common-exact-missing.json"
src="$work/source/engine/src"
base=flutter/shell/platform/darwin/ios/framework/Source
mkdir -p "$src/$base" "$src/out/ios_release/gen"
while read -r path blob; do
  mkdir -p "$(dirname "$src/$path")"
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$rev/engine/src/$path" -o "$src/$path"
  test "$(git hash-object "$src/$path")" = "$blob"
  printf '%s %s %s\n' "$rev" "$blob" "$path" >> "$out/source-pins.txt"
done <<'PINS'
flutter/shell/platform/darwin/ios/framework/Source/FlutterDartVMServicePublisher.mm 78d5059843131a3156a61b31fdacdaab102c0578
flutter/shell/platform/darwin/ios/framework/Source/FlutterDartVMServicePublisher.h 7870ef80791874a990e50779f69f38d7dc9e2cc5
flutter/LICENSE c6823b81eb845db89cee59cbbc7ee0b0b63d86ec
PINS
cp "$src/$base/FlutterDartVMServicePublisher.mm" "$src/$base/FlutterDartVMServicePublisher.h" "$src/flutter/LICENSE" "$out/"
echo "PHASE pinned public compatibility headers and exact historical compiler"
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
clang_dir="$src/flutter/buildtools/linux-x64/clang"
mkdir -p "$clang_dir"
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987" -o "$work/clang.zip"
echo "6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$clang_dir"
"$clang_dir/bin/clang" --version | tee "$out/clang-version.txt"
python3 -u "$root/engine-release-vm-publisher-exact/compile.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$work"
echo "PHASE actual original release behavior on public compatibility Foundation"
mkdir -p "$work/compatibility-runtime"
tar -xzf "$work/isim.tar.gz" -C "$work/compatibility-runtime"
isim="$work/compatibility-runtime/isim-0.36.0-linux-x86_64/bin/isim"
export PATH="$clang_dir/bin:$PATH" ISIM_DATA="$work/device" ISIM_HEADLESS=1 ISIM_STANDALONE=1 SDL_AUDIO_DRIVER=dummy
"$isim" cc -x objective-c -DFLUTTER_RELEASE=1 -fobjc-arc -fblocks -Wall -Werror -Wno-unused-parameter -I "$src/$base" "$src/$base/FlutterDartVMServicePublisher.mm" "$root/engine-release-vm-publisher-exact/test_release.m" -framework Foundation -o "$work/TestReleasePublisher"
timeout 60s "$isim" run "$work/TestReleasePublisher" --headless 2>&1 | tee "$out/release-host-test.log"
grep -Fxq 'RELEASE_PUBLISHER_ACTUAL_NO_SERVICE_PASS 4 assertions' "$out/release-host-test.log"
