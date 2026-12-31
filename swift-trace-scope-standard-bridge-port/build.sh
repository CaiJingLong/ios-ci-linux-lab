#!/usr/bin/env bash
set -euo pipefail
out="$GITHUB_WORKSPACE/lab-output/swift-trace-scope-objc-runtime-port"; tmp="$RUNNER_TEMP/swift-source-probe"; mkdir -p "$out" "$tmp" "$tmp/gnupg"; chmod 700 "$tmp/gnupg"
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
cp "$prior"/{summary.json,toolchain-sha256.txt,Tracing+TraceScope.swift} "$out/"
echo "Reuse exact actual public target Swift module; no recompile."
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18333022149" > "$out/trace-native-readback-artifact.json"
jq -e '.id==18333022149 and .expired==false and .workflow_run.id==52972868880 and .digest=="sha256:72479cf1c3fcf922aaff424c8bade8fb9c16478f6ff7962c860637133c685e80"' "$out/trace-native-readback-artifact.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18333022149/zip" > "$tmp/trace-native-readback.zip"
echo "72479cf1c3fcf922aaff424c8bade8fb9c16478f6ff7962c860637133c685e80  $tmp/trace-native-readback.zip" | sha256sum -c
mkdir -p "$tmp/trace-native-readback"
unzip -q "$tmp/trace-native-readback.zip" -d "$tmp/trace-native-readback"
echo "5bc2e5bc7fcf96f512a9e9a88ed676ff6122e2c74d8820cb9941bed289a9c1d5  $tmp/trace-native-readback/TraceScope.o" | sha256sum -c
echo "15623c71b886b445e8f36b7f4dd99d9569fad5f3ff23f8d96bba90d6b131f974  $tmp/trace-native-readback/TracePort.o" | sha256sum -c
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18290682046" > "$tmp/import-meta-artifact.json"
jq -e '.id==18290682046 and .expired==false and .digest=="sha256:eb84fb0878c4e34cdcae263d30619b37f1b5e0fa9a384a4bcc8af3078396ae21"' "$tmp/import-meta-artifact.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18290682046/zip" > "$tmp/import-meta.zip"
echo "eb84fb0878c4e34cdcae263d30619b37f1b5e0fa9a384a4bcc8af3078396ae21  $tmp/import-meta.zip" | sha256sum -c
mkdir -p "$tmp/import-meta"; unzip -q "$tmp/import-meta.zip" -d "$tmp/import-meta"
unset GH_TOKEN GITHUB_TOKEN
pin=51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2
git clone --depth 1 --branch swift-6.4.3-RELEASE https://github.com/swiftlang/swift.git "$tmp/source"
test "$(git -C "$tmp/source" rev-parse HEAD)" = "$pin"
version=6.4.3; tarname="swift-$version-RELEASE-ubuntu24.04.tar.gz"; url="https://download.swift.org/swift-$version-release/ubuntu2404/swift-$version-RELEASE/$tarname"; tool="$tmp/toolchain"; mkdir -p "$tool"; cd "$tmp"
curl -fSL --retry 2 --max-time 300 "$url" -o "$tarname"
wanted="$(cut -d' ' -f1 "$prior/toolchain-sha256.txt")"
test "${#wanted}" = 64
echo "$wanted  $tarname" | sha256sum -c
# The prior exact archive digest was independently checked against the pinned Swift.org release signature.
tar -xzf "$tarname" -C "$tool" --strip-components=1; rm "$tarname"
clang="$tool/usr/bin/clang"; clangresource="$("$clang" -print-resource-dir)"; resource="$tmp/target-resource"; shims="$tmp/source/stdlib/public/SwiftShims/swift/shims"
mkdir -p "$resource"; ln -s "$clangresource" "$resource/clang"; ln -s "$shims" "$resource/shims"
# Public compatible C headers (not an Apple SDK). Use only usr/include,
# exact public Apple OSS objc4 root class API overrides any matching headers.
compat="$tmp/compat";mkdir -p "$compat" "$out/public-objc4/objc" "$out/source"
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$tmp/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $tmp/isim.tar.gz" | sha256sum -c
tar -xzf "$tmp/isim.tar.gz" -C "$compat" --wildcards '*/sdk/usr/include/*'
sdk="$compat/isim-0.36.0-linux-x86_64/sdk"
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.original.h"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys,re
p=pathlib.Path(sys.argv[1]);s=p.read_text()
for name,v in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
 s,n=re.subn(r'(?m)^#define '+name+r' [01]$',f'#define {name} {v}',s);assert n==1,name
p.write_text(s)
PY
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.device.h"
avail="$tmp/availability-oss";git init -q "$avail";git -C "$avail" remote add origin https://github.com/apple-oss-distributions/AvailabilityVersions.git
timeout 90 git -C "$avail" fetch --depth 1 origin 149b1777f3e8c2133042d8e188f72e3adf6a7110
git -C "$avail" checkout --detach FETCH_HEAD
test "$(git -C "$avail" rev-parse HEAD)" = 149b1777f3e8c2133042d8e188f72e3adf6a7110
python3 "$avail/availability" --preprocess "$avail/availability" "$tmp/availability-generated"
for name in AvailabilityVersions.h AvailabilityMacros.h; do
 python3 "$tmp/availability-generated" --preprocess "$avail/templates/$name" "$out/$name"
 test -s "$out/$name"
 if ! test -e "$sdk/usr/include/$name"; then cp "$out/$name" "$sdk/usr/include/$name"; fi
done
objc=fb265098298302243cd7eeaa1f63f0ba7786dd9a
while read -r file blob; do
 curl -fLsS --retry 2 --max-time 45 "https://raw.githubusercontent.com/apple-oss-distributions/objc4/$objc/runtime/$file" -o "$out/public-objc4/objc/$file"
 test "$(git hash-object "$out/public-objc4/objc/$file")" = "$blob"
done <<'PINS'
NSObject.h e987410a3105df21eb8c2164102f731d45958a9c
objc.h bed8b9d8bc4c23326e613ec64f3d572e03695052
NSObjCRuntime.h 12976ab7314d23bdf2536dfa585e854c44f09931
objc-api.h 8cfd1e1230f9b3a09d76f47ba8e3445a008179f6
PINS
curl -fLsS --retry 2 --max-time 45 "https://raw.githubusercontent.com/apple-oss-distributions/objc4/$objc/APPLE_LICENSE" -o "$out/public-objc4/APPLE_LICENSE"
test "$(git hash-object "$out/public-objc4/APPLE_LICENSE")" = fe81a60cae982c042a69f97623b427666c455093
engine=95122026668d749d712dbdb069255e7385e5029f
while read -r file blob; do
 curl -fLsS --retry 2 --max-time 45 "https://raw.githubusercontent.com/flutter/flutter/$engine/engine/src/flutter/shell/platform/darwin/common/framework/Source/$file" -o "$out/source/$file"
 test "$(git hash-object "$out/source/$file")" = "$blob"
done <<'PINS'
FlutterTracing.h bd72ee5ce7068ec61cd3d685ccf0c805a84777de
FlutterTracing.mm a5ef553bc03b178bafef2cf4d75d955192ff3bfb
PINS
cp "$prior/Tracing+TraceScope.swift" "$out/source/Tracing+TraceScope.swift"
test "$(git hash-object "$out/source/Tracing+TraceScope.swift")" = de4e7ac5f94d7192df1d7d7d89f236e16458f928
# Same actual stdlib bridge signature observed in Swift 5.5-era public source.
curl -fLsS --retry 2 --max-time 45 "https://raw.githubusercontent.com/swiftlang/swift/d2054e1c741f549caffbe1f286a9b11066b5c696/stdlib/public/core/StringBridge.swift" -o "$out/source/StringBridge-swift5.5.swift"
test "$(git hash-object "$out/source/StringBridge-swift5.5.swift")" = 455aa30817c1ab658db387cab7ed39756587c0b1
cp "$tmp/source/stdlib/public/core/StringBridge.swift" "$out/source/StringBridge-swift6.4.3.swift"
test "$(git hash-object "$out/source/StringBridge-swift6.4.3.swift")" = b68a9620ece0f8d18d259a51765b3da85a2608d8
cp -r "$tmp/trace-native-readback/port" "$out/port"
cp "$tmp/trace-native-readback/"{TraceScope.o,TracePort.o,trace-native-readback.json,ordinary-swift-tracescope-port.argv.json,source-port.diff} "$out/"
newout="$GITHUB_WORKSPACE/lab-output/swift-trace-scope-standard-bridge-port"
mkdir -p "$newout"
cp "$tmp/import-meta-artifact.json" "$newout/"
cp "$tmp/source/stdlib/public/core/BridgeObjectiveC.swift" "$newout/"
test "$(git hash-object "$newout/BridgeObjectiveC.swift")" = bca583ee7b06f8523f5a64badf2e8b6f2083e43b
curl -fLsS --retry 2 --max-time 45 "https://raw.githubusercontent.com/apple-oss-distributions/objc4/$objc/runtime/runtime.h" -o "$newout/objc4-runtime.h"
test "$(git hash-object "$newout/objc4-runtime.h")" = d179e5395a71909384d30cb058a6ac0ba0558d1c
python3 "$GITHUB_WORKSPACE/swift-trace-scope-standard-bridge-port/standard-bridge.py" "$out" "$newout" "$tmp/import-meta" "$clang" "$clangresource" "$sdk/usr/include"
