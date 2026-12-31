#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"; out="$root/lab-output/swift-public-stdlib-ios-source"
tmp="$RUNNER_TEMP/swift-source-probe"; mkdir -p "$out" "$tmp" "$tmp/gnupg"; chmod 700 "$tmp/gnupg"
exec > >(tee "$out/probe.log") 2>&1
version=6.4.3
pin=51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2
# Exactly tagged public upstream source, verified by Git object identity.
git clone --depth 1 --branch swift-6.4.3-RELEASE https://github.com/swiftlang/swift.git "$tmp/source"
src="$tmp/source"; test "$(git -C "$src" rev-parse HEAD)" = "$pin"
git -C "$src" rev-parse HEAD HEAD^{tree} | tee "$out/swift-source-pin.txt"
git -C "$src" diff --exit-code HEAD
cp "$src/LICENSE.txt" "$out/swift-source-LICENSE.txt"
# Public Linux Swift.org toolchain, same release as source. Pin documented release signature fingerprint.
tool="$tmp/toolchain"; mkdir -p "$tool"
tarname="swift-$version-RELEASE-ubuntu24.04.tar.gz"
url="https://download.swift.org/swift-$version-release/ubuntu2404/swift-$version-RELEASE/$tarname"
cd "$tmp"
curl -fSL --retry 2 --max-time 300 "$url" -o "$tarname"
curl -fSL --retry 2 --max-time 60 "$url.sig" -o "$tarname.sig"
curl -fSL --retry 2 --max-time 60 'https://keyserver.ubuntu.com/pks/lookup?op=get&search=0x52BB7E3DE28A71BE22EC05FFEF80A866B47A981F' -o release.asc
gpg --batch --homedir "$tmp/gnupg" --import release.asc
gpg --homedir "$tmp/gnupg" --with-colons --fingerprint 52BB7E3DE28A71BE22EC05FFEF80A866B47A981F | grep -F '52BB7E3DE28A71BE22EC05FFEF80A866B47A981F'
gpg --batch --homedir "$tmp/gnupg" --status-fd 1 --verify "$tarname.sig" "$tarname" > "$out/toolchain-signature.txt" 2>&1
grep -q '52BB7E3DE28A71BE22EC05FFEF80A866B47A981F' "$out/toolchain-signature.txt"
grep -q 'VALIDSIG' "$out/toolchain-signature.txt"
sha256sum "$tarname" | tee "$out/toolchain-sha256.txt"
tar -xzf "$tarname" -C "$tool" --strip-components=1
rm "$tarname"
swiftc="$tool/usr/bin/swiftc"; frontend="$tool/usr/bin/swift-frontend"; clang="$tool/usr/bin/clang"
"$swiftc" --version | tee "$out/compiler-version.txt"; "$clang" --version | tee "$out/clang-version.txt"
"$swiftc" -target arm64-apple-ios15.0 -print-target-info > "$out/stock-target-info.json"
# Unmodified upstream standalone CMake iPhoneOS route. No xcrun proxy, no SDK download.
cmake --version | tee "$out/cmake-version.txt"
set +e
timeout 40s cmake -S "$src/Runtimes/Core" -B "$tmp/upstream-configure" -G Ninja \
  -DCMAKE_OSX_DEPLOYMENT_TARGET=15.0 -DCMAKE_OSX_SYSROOT=iphoneos -DCMAKE_Swift_COMPILER="$swiftc" \
  --toolchain "$src/Runtimes/Core/cmake/caches/Vendors/Apple/Darwin.toolchain.cmake" \
  -C "$src/Runtimes/Core/cmake/caches/Vendors/Apple/arm64-iPhoneOS.cmake" > "$out/upstream-configure.log" 2>&1
ec=$?
set -e
printf '%s\n' "$ec" > "$out/upstream-configure.exit"
head -45 "$out/upstream-configure.log"
# Exact public compiler resources + exact source shims only. No host Linux swiftmodule,
# no Linux system include directories, no Apple SDK or replacement framework.
resource="$tmp/target-resource"
mkdir -p "$resource" "$out/shims" "$out/core-target"
clangresource="$("$clang" -print-resource-dir)"
test -d "$clangresource/include"
ln -s "$clangresource" "$resource/clang"
shims="$src/stdlib/public/SwiftShims/swift/shims"
ln -s "$shims" "$resource/shims"
test "$(git hash-object "$shims/module.modulemap")" = 08c7fb259c3694b62a22355cc3db15f28e8680a7
(cd "$shims"; sha256sum *.h module.modulemap) > "$out/shims/source-sha256.txt"
cp "$shims/module.modulemap" "$out/shims/"
# Actual original TraceScope source; no Foundation or SwiftUI substitute.
trace="$out/Tracing+TraceScope.swift"
curl -fLsS --retry 2 --max-time 40 "https://raw.githubusercontent.com/flutter/flutter/95122026668d749d712dbdb069255e7385e5029f/engine/src/flutter/shell/platform/darwin/common/framework/Source/Tracing%2BTraceScope.swift" -o "$trace"
test "$(git hash-object "$trace")" = de4e7ac5f94d7192df1d7d7d89f236e16458f928
set +e
timeout 30s "$swiftc" -target arm64-apple-ios15.0 -typecheck "$trace" > "$out/trace-stock.log" 2>&1
echo "$?" > "$out/trace-stock.exit"
set -e
head -15 "$out/trace-stock.log"
python3 "$root/swift-public-stdlib-ios-source/probe.py" "$src" "$tool" "$resource" "$clangresource" "$tmp" "$out"
