#!/usr/bin/env bash
set -euo pipefail
src="$GITHUB_WORKSPACE/engine-3503-translation-flattened-public-reference"
out="$GITHUB_WORKSPACE/lab-output/translation-flattened-public-reference"
w="$RUNNER_TEMP/translation-flattened-public-reference"
mkdir -p "$out" "$w"; cd "$w"
trap 'ec=$?; if [[ $ec != 0 ]]; then python3 "$src/facts.py" failure "$w" "$out" "$ec" || true; fi; exit $ec' EXIT
sdk="$(xcrun --sdk iphoneos --show-sdk-path)"
swift="$(xcrun --sdk iphoneos --find swiftc)"
xcodebuild -version > toolchain.txt
xcrun --sdk iphoneos --show-sdk-version >> toolchain.txt
"$swift" --version >> toolchain.txt
uname -m >> toolchain.txt
# Only fact JSON uploaded. All compiler objects, Swift module/SDK and dylib remain runner-local.
for style in ORIGINAL FLATTENED ERASED; do
 for opt in Onone Osize; do
  p="$style-$opt"
  "$swift" -sdk "$sdk" -target arm64-apple-ios15.0 -swift-version 5 -parse-as-library -module-name PublicTreeReference -D "$style" "-$opt" -emit-object "$src/Probe.swift" -o "$p.o" > "$p-compile.log" 2>&1
  xcrun nm -u "$p.o" > "$p-u.txt"
  xcrun nm -U -j "$p.o" > "$p-defined.txt"
  xcrun swift-demangle --compact < "$p-defined.txt" > "$p-demangled.txt"
  "$swift" -sdk "$sdk" -target arm64-apple-ios15.0 -emit-library "$p.o" -Xlinker -undefined -Xlinker error -Xlinker -install_name -Xlinker "@rpath/probe-$p.dylib" -o "$p.dylib" > "$p-link.log" 2>&1
  xcrun nm -m -u "$p.dylib" > "$p-linked-u.txt"
  touch "$p-ok"
 done
done
python3 "$src/facts.py" success "$w" "$out" 0
