#!/usr/bin/env bash
set -euo pipefail
out="$GITHUB_WORKSPACE/lab-output/engine-3479-swift-logger-source-port"; tmp="$RUNNER_TEMP/swift-source-probe"; mkdir -p "$out" "$tmp" "$tmp/gnupg"; chmod 700 "$tmp/gnupg"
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


# Reuse only the same-version genuine NSString object guard's metadata/header profile
# and exact public target module, not the previous Swift object.
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18379815768/zip" > "$tmp/connection-prior.zip"
echo "dfff7679f752e5e0a88b5a5eb1d9d4b3d035f23a0c103f13b7004b6f136e54ba  $tmp/connection-prior.zip" | sha256sum -c
unzip -q "$tmp/connection-prior.zip" 'public-objc4/*' 'TargetConditionals.original.h' 'TargetConditionals.device.h' 'AvailabilityMacros.h' 'AvailabilityVersions.h' -d "$out"
unzip -p "$tmp/connection-prior.zip" ConnectionRuntime.o > "$tmp/guard.o"
echo "23b6f79dbffe5cd23420e4b083b1bd4a8853d11936fb2899128be2e368cbfa84  $tmp/guard.o" | sha256sum -c
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18379498573/zip" > "$tmp/old-import-contract.zip"
echo "35b045b2c3e067a040d4086fde20bf9cb1441958696a22707e2d79a9423bd2e2  $tmp/old-import-contract.zip" | sha256sum -c
unzip -p "$tmp/old-import-contract.zip" llvm-nm-undefined.txt > "$out/old-official-observed-imports.txt"
mkdir -p "$out/source"
curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/89c39edfdfae2949f6806e4a315c0c08522238b7/engine/src/flutter/shell/platform/darwin/common/framework/Source/Logger.swift" -o "$out/source/Logger.swift"
test "$(git hash-object "$out/source/Logger.swift")" = 089b2068a3bcf185d6d55b3b218e01c3e9ccf49b
while read -r repo rev path blob dest; do
 curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/$repo/$rev/$path" -o "$out/source/$dest"
 test "$(git hash-object "$out/source/$dest")" = "$blob"
done <<'PUBLIC'
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/sys/syslog.h 258f3e1f93450526a2319867938cce7dad9fa866 syslog-public.h
apple-oss-distributions/xnu f6217f891ac0bb64f3d375211650a4c1ff8ca1ea bsd/arm/_types.h 51cc23c7cf756e56652cdcf3c0149e22329f10dd arm-types-public.h
apple-oss-distributions/xnu e7776783b89a353188416a9a346c6cdb4928faad bsd/arm/_types.h 44575038a90992ab4960f58baf8d497dd3ae3263 arm-types-old-public.h
apple-oss-distributions/Libc dbde50970329ace8793fca2b63d708d280c33d88 include/stdio.h 1ab03d13fc61c1724613cb9e6f48b82d6ae49179 stdio-public.h
apple-oss-distributions/Libc dbde50970329ace8793fca2b63d708d280c33d88 include/stdlib.h 5dd874715f579fb767cc07796be70e52c608ba9b stdlib-public.h
PUBLIC
cp "$GITHUB_WORKSPACE/engine-3479-swift-logger-source-port/stock-logger-selectors.json" "$out/stock-logger-selectors.json"
ulimit -c 0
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
python3 "$GITHUB_WORKSPACE/engine-3479-swift-logger-source-port/logger-port.py" "$prior" "$tool" "$resource" "$clangresource" "$shims" "$sdk/usr/include" "$out" "$tmp/guard.o"
