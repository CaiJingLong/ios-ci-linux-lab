#!/usr/bin/env bash
set -euo pipefail
s="$GITHUB_WORKSPACE/engine-3503-translation-wrapper-provider-facts"; out="$GITHUB_WORKSPACE/lab-output/translation-wrapper-provider-facts"; w="$RUNNER_TEMP/translation-provider"; mkdir -p "$out" "$w"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18451814297/zip" > "$w/input.zip"
echo "ab9946e02d4d36dbe93ecd171e72ad9609cb56b9dc6850baa6f234030e11b511  $w/input.zip" | shasum -a 256 -c
unzip -q "$w/input.zip" expression.o allocator.o bridge.o adapter.o controller.o objects.sha256 -d "$w"
(cd "$w"; shasum -a 256 -c objects.sha256) > "$out/input-verification.txt"
unset GH_TOKEN GITHUB_TOKEN
sdk="$(xcrun --sdk iphoneos --show-sdk-path)"; swift="$(xcrun --sdk iphoneos --find swiftc)"
xcodebuild -version > "$out/toolchain.txt"; xcrun --sdk iphoneos --show-sdk-version >> "$out/toolchain.txt"
"$swift" -sdk "$sdk" -target arm64-apple-ios15.0 -emit-library "$w/"{expression.o,allocator.o,bridge.o,adapter.o,controller.o} -lswiftCore -framework SwiftUI -framework UIKit -framework Foundation -lobjc -Xlinker -weak_framework -Xlinker _Translation_SwiftUI -Xlinker -undefined -Xlinker error -Xlinker -install_name -Xlinker @rpath/LinuxTranslationController.dylib -o "$w/validated.dylib"
xcrun nm -m -u "$w/validated.dylib" > "$w/nm"
xcrun otool -l "$w/validated.dylib" > "$w/load"
python3 "$s/facts.py" "$w" "$out"
