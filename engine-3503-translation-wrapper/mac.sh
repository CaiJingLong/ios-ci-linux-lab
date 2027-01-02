#!/usr/bin/env bash
set -euo pipefail
in="$GITHUB_WORKSPACE/lab-input/translation-wrapper"; out="$GITHUB_WORKSPACE/lab-output/translation-wrapper-mac"; w="$RUNNER_TEMP/translation-wrapper"; mkdir -p "$out" "$w"
cp "$in/"{expression.o,allocator.o,bridge.o,adapter.o,controller.o,objects.sha256} "$w/"
(cd "$w"; shasum -a 256 -c objects.sha256) | tee "$out/input-verification.txt"
sdk="$(xcrun --sdk iphoneos --show-sdk-path)"
swift="$(xcrun --sdk iphoneos --find swiftc)"
xcodebuild -version > "$out/toolchain.txt"; xcrun --sdk iphoneos --show-sdk-version >> "$out/toolchain.txt"
flags=(-sdk "$sdk" -target arm64-apple-ios15.0 -emit-library -lswiftCore -framework SwiftUI -framework UIKit -framework Foundation -lobjc -Xlinker -weak_framework -Xlinker _Translation_SwiftUI -Xlinker -undefined -Xlinker error -Xlinker -install_name -Xlinker @rpath/LinuxTranslationController.dylib)
if ! "$swift" "${flags[@]}" "$w/"{expression.o,allocator.o,bridge.o,adapter.o,controller.o} -o "$w/validated.dylib" > "$w/link.log" 2>&1; then
  sed -E 's@/(Applications|Users)/[^ ]+@<runner-path>@g' "$w/link.log" > "$out/link-failure.txt"; exit 1
fi
# Negative: no ABI adapter means the genuine Swift calls must remain unresolved.
if "$swift" "${flags[@]}" "$w/"{expression.o,allocator.o,bridge.o,controller.o} -o "$w/negative.dylib" > "$w/negative.log" 2>&1; then echo "Missing adapter control unexpectedly linked"; exit 1; fi
grep -q 'lab_translation_prepare_binding_source' "$w/negative.log"
grep -q 'lab_translation_make_host_source' "$w/negative.log"
echo 'MISSING_REAL_ADAPTER_LINK_REJECTED' > "$out/negative-link.txt"
xcrun nm -m -u "$w/validated.dylib" > "$out/linked-undefined.txt"
xcrun nm -m "$w/validated.dylib" | grep -E 'FlutterTranslateViewController|lab_translation_host_from_utf16' > "$out/class-symbols.txt"
grep -q '_OBJC_CLASS_\$_FlutterTranslateViewController' "$out/class-symbols.txt"
xcrun otool -l "$w/validated.dylib" | awk '/LC_LOAD_WEAK_DYLIB/{show=1;count=0} show{print;count++;if(count==5)show=0}' > "$out/weak-loads.txt"
grep -q _Translation_SwiftUI "$out/weak-loads.txt"
shasum -a 256 "$w/validated.dylib" | awk '{print $1}' > "$out/linked-digest.txt"
echo 'ACTUAL_LINUX_OBJC_WRAPPER_AND_GENUINE_SWIFT_SOURCE_BRIDGE_STRICT_LINKED_NO_MAC_OBJECTS' > "$out/result.txt"
