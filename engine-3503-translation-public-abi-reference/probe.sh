#!/usr/bin/env bash
set -euo pipefail
src="$GITHUB_WORKSPACE/engine-3503-translation-public-abi-reference"
out="$GITHUB_WORKSPACE/lab-output/translation-public-abi-reference"
w="$RUNNER_TEMP/translation-public-reference"
mkdir -p "$out" "$w"
cd "$w"
trap 'ec=$?; if [[ $ec != 0 ]]; then python3 "$src/facts.py" failure "$w" "$out" "$ec" || true; fi; exit $ec' EXIT
sdk="$(xcrun --sdk iphoneos --show-sdk-path)"
swift="$(xcrun --sdk iphoneos --find swiftc)"
common=(-sdk "$sdk" -target arm64-apple-ios15.0 -swift-version 5 -parse-as-library -module-name PublicTranslationABIReference)
xcodebuild -version > toolchain.txt
xcrun --sdk iphoneos --show-sdk-version >> toolchain.txt
"$swift" --version >> toolchain.txt
uname -m >> toolchain.txt
# Actual user-authored consumer compiled against real local iPhoneOS SDK. All raw artifacts
# remain runner-local. We deliberately never upload SDK, headers, interfaces, raw IR or objects.
for profile in Osize Onone; do
 "$swift" "${common[@]}" "-$profile" -emit-ir "$src/Probe.swift" -o "$profile.ll" > "$profile-ir.log" 2>&1
 "$swift" "${common[@]}" "-$profile" -emit-object "$src/Probe.swift" -o "$profile.o" > "$profile-object.log" 2>&1
 xcrun nm -u "$profile.o" > "$profile-native-undefined.txt"
 xcrun nm -m "$profile.o" > "$profile-native-nm.txt"
 "$swift" -sdk "$sdk" -target arm64-apple-ios15.0 -emit-library "$profile.o" -Xlinker -undefined -Xlinker error -Xlinker -install_name -Xlinker "@rpath/probe-$profile.dylib" -o "$profile.dylib" > "$profile-link.log" 2>&1
 test -s "$profile.dylib"
 xcrun otool -L "$profile.dylib" > "$profile-loads.txt"
 xcrun nm -m -u "$profile.dylib" > "$profile-linked-imports.txt"
 touch "$profile-link-ok"
done
python3 "$src/facts.py" success "$w" "$out" "$src/prior-30-symbols.txt"
