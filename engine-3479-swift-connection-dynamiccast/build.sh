#!/usr/bin/env bash
set -euo pipefail
out="$GITHUB_WORKSPACE/lab-output/engine-3479-swift-connection-dynamiccast"; tmp="$RUNNER_TEMP/swift-source-probe"; mkdir -p "$out" "$tmp" "$tmp/gnupg"; chmod 700 "$tmp/gnupg"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18332821458" > "$out/prior-artifact.json"
jq -e '.id==18332821458 and .expired==false and .workflow_run.id==52970997053 and .digest=="sha256:b1f407f1ddf307411cebe73e7483ca5afb124162d6cb4760e122b67ffc6127d6"' "$out/prior-artifact.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18332821458/zip" > "$tmp/prior.zip"
echo "b1f407f1ddf307411cebe73e7483ca5afb124162d6cb4760e122b67ffc6127d6  $tmp/prior.zip" | sha256sum -c
# Keep original artifact path for compiler serialized references; source module and
# PCM are restored EXACTLY, never rebuilt in this continuation.
prior="$GITHUB_WORKSPACE/lab-output/swift-public-stdlib-ios-source"; mkdir -p "$prior"
unzip -q "$tmp/prior.zip" -d "$prior"
echo "ab8426fcadce430ca5424c15d396211b905f6411d7c4dd2ab0ac8c45e801401f  $prior/core-target/Swift.swiftmodule" | sha256sum -c
echo "97bbcce247942297ce77df6a80e308b5e09a7fe0bbe5d8df3d487de685a9769a  $prior/shims/SwiftShims.pcm" | sha256sum -c
cp "$prior"/{summary.json,toolchain-sha256.txt} "$out/"
echo "Reuse exact actual public target Swift module; no recompile."

gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18379815768/zip" > "$tmp/connection-prior.zip"
echo "dfff7679f752e5e0a88b5a5eb1d9d4b3d035f23a0c103f13b7004b6f136e54ba  $tmp/connection-prior.zip" | sha256sum -c
unzip -q "$tmp/connection-prior.zip" 'port/*' 'public-objc4/*' 'source/ConnectionCollection.swift' 'ConnectionRuntime.o' 'connection-summary.json' 'TargetConditionals.original.h' 'TargetConditionals.device.h' 'AvailabilityMacros.h' 'AvailabilityVersions.h' -d "$out"
mv "$out/connection-summary.json" "$out/previous-connection-summary.json"
echo "25b255782bc8ab9d84b19bb8728051f7f24cdf55d95f49abdbf5c7179b419977  $out/port/ConnectionCollection.swift" | sha256sum -c
echo "23b6f79dbffe5cd23420e4b083b1bd4a8853d11936fb2899128be2e368cbfa84  $out/ConnectionRuntime.o" | sha256sum -c
test "$(git hash-object "$out/source/ConnectionCollection.swift")" = 6950f8024c2201da98ef5ec009c92a948a43fed8
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18379498573/zip" > "$tmp/old-import-contract.zip"
echo "35b045b2c3e067a040d4086fde20bf9cb1441958696a22707e2d79a9423bd2e2  $tmp/old-import-contract.zip" | sha256sum -c
unzip -p "$tmp/old-import-contract.zip" llvm-nm-undefined.txt > "$out/old-official-observed-imports.txt"
# The source-purpose guard stays byte-identical; no old Flutter engine binary output reused.
unset GH_TOKEN GITHUB_TOKEN
pin=51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2
git clone --depth 1 --filter=blob:none --sparse --branch swift-6.4.3-RELEASE https://github.com/swiftlang/swift.git "$tmp/source"
test "$(git -C "$tmp/source" rev-parse HEAD)" = "$pin"
git -C "$tmp/source" sparse-checkout set stdlib/public/SwiftShims/swift/shims

version=6.4.3; tarname="swift-$version-RELEASE-ubuntu24.04.tar.gz"; url="https://download.swift.org/swift-$version-release/ubuntu2404/swift-$version-RELEASE/$tarname"; tool="$tmp/toolchain"; mkdir -p "$tool"; cd "$tmp"
curl -fSL --retry 2 --max-time 300 "$url" -o "$tarname"
wanted="$(cut -d' ' -f1 "$prior/toolchain-sha256.txt")"
test "${#wanted}" = 64
echo "$wanted  $tarname" | sha256sum -c
# The prior exact archive digest was independently checked against the pinned Swift.org release signature.
tar -xzf "$tarname" -C "$tool" --strip-components=1; rm "$tarname"
clang="$tool/usr/bin/clang"; clangresource="$("$clang" -print-resource-dir)"; resource="$tmp/target-resource"; shims="$tmp/source/stdlib/public/SwiftShims/swift/shims"
mkdir -p "$resource"; ln -s "$clangresource" "$resource/clang"; ln -s "$shims" "$resource/shims"

compat="$tmp/compat";mkdir -p "$compat"
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$tmp/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $tmp/isim.tar.gz" | sha256sum -c
tar -xzf "$tmp/isim.tar.gz" -C "$compat" --wildcards '*/sdk/usr/include/*'
sdk="$compat/isim-0.36.0-linux-x86_64/sdk"
cmp "$out/TargetConditionals.original.h" "$sdk/usr/include/TargetConditionals.h"
cp "$out/TargetConditionals.device.h" "$sdk/usr/include/TargetConditionals.h"
for n in AvailabilityMacros.h AvailabilityVersions.h; do
 if ! test -e "$sdk/usr/include/$n"; then cp "$out/$n" "$sdk/usr/include/$n"; fi
done
python3 "$GITHUB_WORKSPACE/engine-3479-swift-connection-dynamiccast/dynamiccast.py" "$prior" "$tool" "$resource" "$clangresource" "$shims" "$sdk/usr/include" "$out"
