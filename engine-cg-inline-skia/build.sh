#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-parallel-skia-noncore-batch"
out="$root/lab-output/cg-inline-skia"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
rev=95122026668d749d712dbdb069255e7385e5029f
pin=0e5d8d1be81b22f5529a41cf4810dd89b63527ba
previous=dff1f6b4f92a7c1938a573e7020830265d35c375
echo "PHASE exact source producer selected native payload"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18244525636" > "$out/producer-metadata.json"
jq -e '.id==18244525636 and .expired==false and .workflow_run.id==52757652684 and .digest=="sha256:fc95689c147514a13b469543c38b2bed812d72a63266db6097b8192fd64e5c6d"' "$out/producer-metadata.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18244525636/zip" > "$work/producer.zip"
echo "fc95689c147514a13b469543c38b2bed812d72a63266db6097b8192fd64e5c6d  $work/producer.zip" | sha256sum -c
mkdir -p "$work/old"
for f in native-object-manifest.json native/fontmgr_mac_ct.SkScalerContext_mac_ct.o original/fontmgr_mac_ct.SkScalerContext_mac_ct.o TargetConditionals.original.h TargetConditionals.device.h public-headers.patch skia-public-headers.patch skia-cf-nullptr.patch libcxx.__config_site; do
 mkdir -p "$work/old/$(dirname "$f")"
 unzip -p "$work/producer.zip" "$f" > "$work/old/$f"
 test -s "$work/old/$f"
done
echo '677767a1e717df743fa5f3c00a279bcfc132e478fedd931dbcd2ec01c3d39835  '"$work/old/native/fontmgr_mac_ct.SkScalerContext_mac_ct.o" | sha256sum -c
unset GH_TOKEN GITHUB_TOKEN
echo "PHASE exact pinned original source and Clang"
checkout="$work/source";git init -q "$checkout";git -C "$checkout" remote add origin https://github.com/flutter/flutter.git
timeout 4m git -C "$checkout" -c protocol.version=2 fetch --filter=blob:none --depth 1 origin "$rev"
git -C "$checkout" sparse-checkout init --cone;git -C "$checkout" sparse-checkout set engine/src/flutter
timeout 3m git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
src="$checkout/engine/src";mkdir -p "$src/out/ios_release/gen"
fetch_dep(){
 local path="$1" sha="$2" remote="$3" p="$src/flutter/third_party/$1";shift 3
 mkdir -p "$p";git -C "$p" init -q;git -C "$p" remote add origin "$remote"
 if [ "$#" -gt 0 ];then
  timeout 4m git -C "$p" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin "$sha"
  git -C "$p" sparse-checkout init --cone;git -C "$p" sparse-checkout set "$@"
 else timeout 4m git -C "$p" -c protocol.version=2 fetch --depth 1 origin "$sha";fi
 timeout 3m git -C "$p" checkout --detach FETCH_HEAD
 test "$(git -C "$p" rev-parse HEAD)" = "$sha"
 printf '%s %s\n' "$path" "$sha" > "$work/pin-${path//\//-}.txt"
}
fetch_dep libcxx bd557f6f764d1e40b62528a13b124ce740624f8f https://llvm.googlesource.com/llvm-project/libcxx & p1=$!
fetch_dep libcxxabi a4dda1589d37a7e4b4f7a81ebad01b1083f2e726 https://llvm.googlesource.com/llvm-project/libcxxabi & p2=$!
fetch_dep llvm_libc 5af39a19a1ad51ce93972cdab206dcd3ff9b6afa https://llvm.googlesource.com/llvm-project/libc & p3=$!
fetch_dep skia "$pin" https://skia.googlesource.com/skia.git include src modules third_party & p4=$!
wait "$p1";wait "$p2";wait "$p3";wait "$p4"
cat "$work"/pin-*.txt > "$out/source-revisions.txt"
test "$(git hash-object "$work/old/skia-cf-nullptr.patch")" = 97ce3be6e9c11172538b9aaf2dae0f50daced444
git -C "$src/flutter/third_party/skia" apply --check "$work/old/skia-cf-nullptr.patch"
git -C "$src/flutter/third_party/skia" apply "$work/old/skia-cf-nullptr.patch"
git -C "$src/flutter/third_party/skia" diff --name-only > "$out/skia-prior-profile-source-header-changes.txt"
test "$(git hash-object "$src/flutter/third_party/skia/src/ports/SkScalerContext_mac_ct.cpp")" = a54c45b00e1137a5f53be1db36e7e93a212300e1
cmp "$src/flutter/build/secondary/flutter/third_party/libcxx/config/__config_site" "$work/old/libcxx.__config_site"
clang="$src/flutter/buildtools/linux-x64/clang";mkdir -p "$clang"
curl -fLsS --retry 2 --max-time 600 'https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987' -o "$work/clang.zip"
echo "6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3  $work/clang.zip" | sha256sum -c
unzip -q "$work/clang.zip" -d "$clang"
"$clang/bin/clang" --version
echo "PHASE prior verified public compatibility headers (no SDK or GN regeneration)"
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$work/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $work/isim.tar.gz" | sha256sum -c
tar -xzf "$work/isim.tar.gz" -C "$work" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/isim-0.36.0-linux-x86_64/sdk"
cmp "$sdk/usr/include/TargetConditionals.h" "$work/old/TargetConditionals.original.h"
cp "$work/old/TargetConditionals.device.h" "$sdk/usr/include/TargetConditionals.h"
helper="$work/pinned-helper";mkdir -p "$helper"
while read -r pin name blob;do
 curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/CaiJingLong/ios-ci-linux-lab/$pin/scripts/$name" -o "$helper/$name"
 test "$(git hash-object "$helper/$name")" = "$blob"
done <<'PINS'
8d9332dd849456ececc4b8ab550db859e9383554 adapt-engine-device-headers.py a6fc52d069dfdaa24a88057636627f08b488744a
dff1f6b4f92a7c1938a573e7020830265d35c375 adapt-skia-device-headers.py ee6feded8ece9a42bed7c8f9bb4ad4127474927f
PINS
python3 "$helper/adapt-engine-device-headers.py" "$sdk" "$out/public-headers.patch"
cmp "$out/public-headers.patch" "$work/old/public-headers.patch"
python3 "$helper/adapt-skia-device-headers.py" "$sdk" "$out/skia-public-headers.patch"
cmp "$out/skia-public-headers.patch" "$work/old/skia-public-headers.patch"
PYTHONPATH="$root/engine-cg-inline-overlay" python3 "$root/engine-cg-inline-skia/skia.py" "$work" "$src/out/ios_release" "$clang/bin" "$sdk" "$out"
