#!/usr/bin/env bash
set -euo pipefail
s="$GITHUB_WORKSPACE/engine-3503-translation-source-bridge"
out="$GITHUB_WORKSPACE/lab-output/translation-source-bridge"; tmp="$RUNNER_TEMP/swift-source-probe"
mkdir -p "$out" "$tmp"
exec > >(tee "$out/linux.log") 2>&1
test "$(uname -m)" = x86_64
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18332821458/zip" > "$tmp/prior.zip"
echo "b1f407f1ddf307411cebe73e7483ca5afb124162d6cb4760e122b67ffc6127d6  $tmp/prior.zip" | sha256sum -c
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18450319716/zip" > "$tmp/core.zip"
echo "6d4db2dd82fd9b9d12ceddbc479fcabee9201b42f7673d13296877cc269d855e  $tmp/core.zip" | sha256sum -c
unzip -q "$tmp/core.zip" expression.o allocator.o -d "$out"
echo "dda376c5efd0e007919112f46548136cc09ce3673aef88eb3002c913d20d38ed  $out/expression.o" | sha256sum -c
echo "f0709f982ae3e8ec7109676d76e906d0bd31e68221cc8c7e797f95c480616637  $out/allocator.o" | sha256sum -c
unset GH_TOKEN GITHUB_TOKEN
prior="$GITHUB_WORKSPACE/lab-output/swift-public-stdlib-ios-source"; mkdir -p "$prior"
unzip -q "$tmp/prior.zip" -d "$prior"
echo "ab8426fcadce430ca5424c15d396211b905f6411d7c4dd2ab0ac8c45e801401f  $prior/core-target/Swift.swiftmodule" | sha256sum -c
pin=51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2
git clone --depth 1 --branch swift-6.4.3-RELEASE --filter=blob:none --sparse https://github.com/swiftlang/swift.git "$tmp/source"
test "$(git -C "$tmp/source" rev-parse HEAD)" = "$pin"
git -C "$tmp/source" sparse-checkout set stdlib/public/SwiftShims/swift/shims
version=6.4.3; tarname="swift-$version-RELEASE-ubuntu24.04.tar.gz"; url="https://download.swift.org/swift-$version-release/ubuntu2404/swift-$version-RELEASE/$tarname"; tool="$tmp/toolchain"; mkdir -p "$tool"
# Exact archive previously verified against Swift.org release signature.
curl -fSL --retry 2 --max-time 300 "$url" -o "$tmp/$tarname"
echo "9456e95bcbf73849dde44c90e94c6e4f747f72b35f70891eb7ea8562a2aea202  $tmp/$tarname" | sha256sum -c
tar -xzf "$tmp/$tarname" -C "$tool" --strip-components=1; rm "$tmp/$tarname"
clang="$tool/usr/bin/clang"; swift="$tool/usr/bin/swiftc"; clangresource="$("$clang" -print-resource-dir)"; resource="$tmp/target-resource"; shims="$tmp/source/stdlib/public/SwiftShims/swift/shims"
mkdir -p "$resource"; ln -s "$clangresource" "$resource/clang"; ln -s "$shims" "$resource/shims"
"$swift" --version
# First execute self-owned native positive/negative ownership and Unicode control.
"$swift" -O -parse-as-library "$s/Bridge.swift" "$s/NativeControl.swift" -o "$tmp/native-control"
"$tmp/native-control" | tee "$out/native-control.log"
flags=(-target arm64-apple-ios15.0 -resource-dir "$resource" -I "$prior/core-target" -I "$shims" -Xcc "-fmodule-map-file=$shims/module.modulemap" -Xcc -nostdinc -Xcc -isystem -Xcc "$clangresource/include" -parse-as-library -Xfrontend -enable-objc-interop -module-name LabTranslationSourceBridge -O -Xfrontend -disable-implicit-concurrency-module-import -Xfrontend -disable-implicit-string-processing-module-import)
"$swift" "${flags[@]}" -emit-ir "$s/Bridge.swift" -o "$out/bridge.ll"
python3 "$s/verify_ir.py" "$out/bridge.ll" "$out/bridge-abi-facts.json"
"$swift" "${flags[@]}" -emit-object "$s/Bridge.swift" -o "$out/bridge.o"
"$clang" -target arm64-apple-ios15.0 -c -x ir "$s/adapter.ll" -o "$out/adapter.o"
"$tool/usr/bin/llvm-nm" -m "$out/bridge.o" > "$out/bridge-symbols.txt" || llvm-nm -m "$out/bridge.o" > "$out/bridge-symbols.txt"
(cd "$out"; sha256sum expression.o allocator.o bridge.o adapter.o > objects.sha256)
