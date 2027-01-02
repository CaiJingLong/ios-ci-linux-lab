#!/usr/bin/env bash
set -euo pipefail
in="$GITHUB_WORKSPACE/lab-input/translation-source-bridge"; out="$GITHUB_WORKSPACE/lab-output/translation-source-bridge-mac"
w="$RUNNER_TEMP/translation-source-bridge"; mkdir -p "$out" "$w"
cp "$in/"{expression.o,allocator.o,bridge.o,adapter.o,objects.sha256} "$w/"
(cd "$w"; shasum -a 256 -c objects.sha256) | tee "$out/input-verification.txt"
sdk="$(xcrun --sdk iphoneos --show-sdk-path)"
swift="$(xcrun --sdk iphoneos --find swiftc)"
xcodebuild -version > "$out/toolchain.txt"
xcrun --sdk iphoneos --show-sdk-version >> "$out/toolchain.txt"
if ! "$swift" -sdk "$sdk" -target arm64-apple-ios15.0 -emit-library "$w/"{expression.o,allocator.o,bridge.o,adapter.o} -lswiftCore -framework SwiftUI -Xlinker -weak_framework -Xlinker _Translation_SwiftUI -Xlinker -undefined -Xlinker error -Xlinker -install_name -Xlinker @rpath/LinuxTranslationSourceBridge.dylib -o "$w/validated.dylib" > "$w/link.log" 2>&1; then
  sed -E 's@/(Applications|Users)/[^ ]+@<runner-path>@g' "$w/link.log" > "$out/link-failure.txt"; exit 1
fi
xcrun nm -m -u "$w/validated.dylib" > "$out/linked-undefined.txt"
xcrun nm -g "$w/validated.dylib" | grep lab_translation_host_from_utf16 > "$out/export.txt"
xcrun otool -l "$w/validated.dylib" | awk '/LC_LOAD_WEAK_DYLIB/{show=1;count=0} show{print;count++;if(count==5)show=0}' > "$out/weak-loads.txt"
grep -q _Translation_SwiftUI "$out/weak-loads.txt"
shasum -a 256 "$w/validated.dylib" | awk '{print $1}' > "$out/linked-digest.txt"
echo "ACTUAL_LINUX_SOURCE_BRIDGE_OBJECTS_STRICT_LINKED_OFFICIAL_SDK" > "$out/result.txt"
