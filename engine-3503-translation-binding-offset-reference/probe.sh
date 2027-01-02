#!/usr/bin/env bash
set -euo pipefail
src="$GITHUB_WORKSPACE/engine-3503-translation-binding-offset-reference"
out="$GITHUB_WORKSPACE/lab-output/translation-binding-offset-reference"
w="$RUNNER_TEMP/translation-binding-offset-reference"
mkdir -p "$out" "$w";cd "$w"
trap 'ec=$?; if [[ $ec != 0 ]]; then python3 "$src/facts.py" failure "$w" "$out" "$ec" || true; fi; exit $ec' EXIT
sdk="$(xcrun --sdk iphoneos --show-sdk-path)"
swift="$(xcrun --sdk iphoneos --find swiftc)"
xcodebuild -version > toolchain.txt
xcrun --sdk iphoneos --show-sdk-version >> toolchain.txt
"$swift" --version >> toolchain.txt
uname -m >> toolchain.txt
for p in Osize Onone; do
 common=(-sdk "$sdk" -target arm64-apple-ios15.0 -swift-version 5 -parse-as-library -module-name PublicBindingOffsets "-$p")
 "$swift" "${common[@]}" -emit-ir "$src/Probe.swift" -o "$p.ll" > "$p-ir.log" 2>&1
 "$swift" "${common[@]}" -emit-object "$src/Probe.swift" -o "$p.o" > "$p-object.log" 2>&1
 "$swift" -sdk "$sdk" -target arm64-apple-ios15.0 -emit-library "$p.o" -Xlinker -undefined -Xlinker error -Xlinker -install_name -Xlinker "@rpath/public-binding-$p.dylib" -o "$p.dylib" > "$p-link.log" 2>&1
done
python3 "$src/facts.py" success "$w" "$out" 0
