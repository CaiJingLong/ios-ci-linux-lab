#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-logger-two-consumers"
out="$root/lab-output/engine-logger-two-consumers"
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
# Fetch only the two original consumers and exact required checked-in headers.
src="$work/source/engine/src"
mkdir -p "$src/out/ios_release/gen"
while read -r p blob; do
  mkdir -p "$src/$(dirname "$p")"
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$rev/engine/src/$p" -o "$src/$p"
  test "$(git hash-object "$src/$p")" = "$blob"
  printf '%s %s\n' "$blob" "$p" >> "$out/upstream-blob-pins.txt"
done <<'PINS'
flutter/shell/platform/darwin/ios/framework/Source/FlutterTextureRegistryRelay.mm 2fc57c97124073409e5fb95d9d3ad9cec13a4511
flutter/shell/platform/darwin/ios/framework/Source/FlutterTextureRegistryRelay.h 2152ac55a370e4fd698b7a09cd219e56ec14291b
flutter/shell/platform/darwin/ios/framework/Source/UIViewController+FlutterScreenAndSceneIfLoaded.mm 14e9199fa06735e8d92da6d04cf804b631852637
flutter/shell/platform/darwin/ios/framework/Source/UIViewController+FlutterScreenAndSceneIfLoaded.h d8ef23dcde98e446817e324e78266d1afffebe62
flutter/shell/platform/darwin/common/framework/Headers/FlutterTexture.h 9b6e21ebd8b4a47fb5748a9d1c4838384de19ec7
flutter/shell/platform/darwin/common/framework/Headers/FlutterMacros.h 7f53b41334ab8d8299578b0aae9483074b9f05ef
PINS
test "$(git hash-object "$root/swift-logger-port/FlutterLogger.h")" = bbc4171cf036bf47cf42d370cd1579de389047aa
test "$(git hash-object "$root/swift-logger-port/FlutterLogger.m")" = 3085989e359af60bef0f70544adae18a51e4f617
cp "$root/swift-logger-port/FlutterLogger.h" "$src/flutter/shell/platform/darwin/ios/framework/Source/"
cp "$root/swift-logger-port/FlutterLogger.h" "$out/"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18220471653" > "$out/logger-original-metadata.json"
jq -e '.id==18220471653 and .expired==false and .workflow_run.id==52701001464 and .workflow_run.head_sha=="050aad7ec824d651765811b060d136661cd24a49" and .digest=="sha256:1fc07e2aa8ca01ece0d56328d9e512eb0c26e16920ee6e3b1d96b6108bc3f3e6"' "$out/logger-original-metadata.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18220471653/zip" > "$work/logger.zip"
echo "1fc07e2aa8ca01ece0d56328d9e512eb0c26e16920ee6e3b1d96b6108bc3f3e6  $work/logger.zip" | sha256sum -c
mkdir -p "$work/logger-prior"
unzip -q "$work/logger.zip" -d "$work/logger-prior"
echo "ceb4301180ebe7a7dac5942b4cc98f511487b1bad4293ecc8ff16c4770cfdf6c  $work/logger-prior/FlutterLogger.o" | sha256sum -c
echo "169b1e4264f8d461d1e2a5decaae0ae4009c6a40b85201661049afc7445ba645  $work/logger-prior/FlutterBinaryMessengerRelay.o" | sha256sum -c
cmp "$work/logger-prior/generated-header-abi.o" "$work/logger-prior/port-header-abi.o"
test "$(grep -c '^PASS:' "$work/logger-prior/compatibility-tests.log")" = 13
test "$(cat "$work/logger-prior/fatal.exit")" = 134
cp "$work/logger-prior/"{abi-comparison.txt,compatibility-tests.log,fatal.exit,FlutterLogger.o.symbols.txt} "$out/"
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
# The actual first run measured an absent transitive CVPixelBufferRef in
# CoreMedia's compatibility umbrella; reuse the pinned existing CoreVideo
# header, not a local type declaration or implementation.
cm="$sdk/System/Library/Frameworks/CoreMedia.framework/Headers/CoreMedia.h"
cv="$sdk/System/Library/Frameworks/CoreVideo.framework/Headers/CoreVideo.h"
test -s "$cm" && test -s "$cv"
grep -R -n 'CVPixelBufferRef' "$sdk/System/Library/Frameworks/CoreVideo.framework/Headers" > "$out/corevideo-existing-public-type-evidence.txt"
cp "$cm" "$out/CoreMedia.original.h"
cp "$cv" "$out/CoreVideo.original.h"
printf '\n#import <CoreVideo/CoreVideo.h>\n' >> "$cm"
cp "$cm" "$out/CoreMedia.compat-profile.h"
diff -u "$out/CoreMedia.original.h" "$out/CoreMedia.compat-profile.h" > "$out/coremedia-existing-corevideo-import.patch" || test "$?" = 1
# Preserve the already successful UIViewController category evidence; never rebuild it.
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18322893893/zip" > "$work/previous-two.zip"
echo "75a68ab2cd998b270104425376963da13a1b969fd9ef2040a69ed189ff20aa92  $work/previous-two.zip" | sha256sum -c
unzip -p "$work/previous-two.zip" manifest.json > "$out/previous-two-manifest.json"
python3 - "$out/previous-two-manifest.json" <<'PY'
import json,sys
m=json.load(open(sys.argv[1]));assert m["native_verified"]==1
r=next(r for r in m["objects"] if "UIViewController+" in r["target"])
assert r["status"]=="verified-logger-consumer-port-profile-native" and r["native_sha256"]=="c1b7c6710330411fd6decf544372466a655ff22442bb0bc1c42482187038da56"
PY
echo "PHASE exact pinned Flutter Clang driver"
clang_rev=07d67299a15ce03b053736e2d31a668ee0576987
clang_dir="$src/flutter/buildtools/linux-x64/clang"
mkdir -p "$clang_dir"
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:$clang_rev" -o "$work/clang.zip"
echo "6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$clang_dir"
"$clang_dir/bin/clang" --version | tee "$out/clang-version.txt"
python3 -u "$root/engine-logger-two-consumers/compile.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$work" 
