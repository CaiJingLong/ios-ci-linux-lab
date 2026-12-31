#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-darwin-common-objc-public-retry"
out="$root/lab-output/engine-darwin-common-objc-public-retry"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
rev=95122026668d749d712dbdb069255e7385e5029f
test "$(uname -m)" = x86_64
echo "PHASE verify original historical GN command inventory"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18291413196" > "$out/input-metadata.json"
jq -e '.id==18291413196 and .expired==false and .workflow_run.id==52872562258 and .digest=="sha256:4f8268c701d91e3528c2217423eb1af86a8a8b3663c757625fd4253d9c4d9afe"' "$out/input-metadata.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18291413196/zip" > "$work/inventory.zip"
echo "4f8268c701d91e3528c2217423eb1af86a8a8b3663c757625fd4253d9c4d9afe  $work/inventory.zip" | sha256sum -c
unzip -p "$work/inventory.zip" manifest.json > "$out/darwin-common-exact-missing.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18292078965/zip" > "$work/current-index.zip"
echo "4390ab9eacde1d34e74555bc875142a7fe3f33d634d71afe83ce5e0e93c21ec2  $work/current-index.zip" | sha256sum -c
unzip -p "$work/current-index.zip" link-required-map.json > "$work/current-link-required-map.json"
python3 - "$work/current-link-required-map.json" "$out/darwin-common-exact-missing.json" <<'PY'
import json,pathlib,sys
current={r['target']:r for r in json.load(open(sys.argv[1]))}
prior=json.load(open(sys.argv[2]))
previously_missing={r['target'] for r in prior}
remaining={t for t in previously_missing if not current[t]['candidates']}
expected={'framework_common.FlutterBinaryMessengerRelay.o','framework_common.FlutterChannels.o','framework_common.FlutterCodecs.o','framework_common.FlutterNSBundleUtils.o','framework_common.FlutterStandardCodec.o','flutter_engine_bindings.FlutterTracing.o'}
assert {pathlib.Path(t).name for t in remaining}==expected
assert len(previously_missing-remaining)==5
PY
echo "PHASE fetch exact Engine source headers and TUs, no GN rebuild"
checkout="$work/source"
git init -q "$checkout"
git -C "$checkout" remote add origin https://github.com/flutter/flutter.git
timeout 4m git -C "$checkout" -c protocol.version=2 fetch --filter=blob:none --depth 1 origin "$rev"
git -C "$checkout" sparse-checkout init --cone
git -C "$checkout" sparse-checkout set engine/src/flutter/fml engine/src/flutter/shell/platform/darwin/common engine/src/flutter/build/secondary/flutter/third_party/libcxx/config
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
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18292187753/zip" > "$work/objc-baseline.zip"
echo "1dff99476700f5c0f69d544228db346f5260ba9c166f7cec8e1a1aed224558a3  $work/objc-baseline.zip" | sha256sum -c
unzip -p "$work/objc-baseline.zip" manifest.json > "$out/objc-baseline-manifest.json"
python3 - "$out/objc-baseline-manifest.json" <<'PY'
import json,sys
m=json.load(open(sys.argv[1]));assert m['requested']==5 and m['native_verified']==3
assert {x['target'].split('/')[-1] for x in m['objects'] if x['status']!='verified-native'}=={'framework_common.FlutterNSBundleUtils.o','framework_common.FlutterStandardCodec.o'}
PY
mkdir -p "$out/public-foundation-declarations"
while read -r header blob; do
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/gnustep/libs-base/09bf5dc2c0b648f27c52a601f30033e06feb2b99/Headers/Foundation/$header" -o "$out/public-foundation-declarations/$header"
  test "$(git hash-object "$out/public-foundation-declarations/$header")" = "$blob"
  printf '%s %s %s\n' '09bf5dc2c0b648f27c52a601f30033e06feb2b99' "$header" "$blob" >> "$out/public-foundation-declarations/pins.txt"
done <<'HEADERS'
NSBundle.h 61b8f47fa66e700f43a2527c76bda5e2e66aa719
NSURL.h ef166a7d21d679ed0a9f37c464c66ed81a9e476e
HEADERS
python3 "$root/engine-darwin-common-public/patch-objc-public.py" "$sdk" "$out" "$work/objc-baseline.zip"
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
python3 -u "$root/engine-darwin-common-public/compile.py" "$src/out/ios_release" "$clang_dir/bin" "$out" "$work" 
