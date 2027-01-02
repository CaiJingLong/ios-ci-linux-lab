#!/usr/bin/env bash
set -euo pipefail
src="$GITHUB_WORKSPACE/engine-3503-translation-public-semantics-facts"
source="$GITHUB_WORKSPACE/engine-3503-translation-flattened-public-reference/Probe.swift"
out="$GITHUB_WORKSPACE/lab-output/translation-public-semantics-facts"
w="$RUNNER_TEMP/translation-public-semantics-facts"
mkdir -p "$out" "$w";cd "$w"
trap 'ec=$?; if [[ $ec != 0 ]]; then python3 "$src/facts.py" failure "$w" "$out" "$ec" || true; fi; exit $ec' EXIT
sdk="$(xcrun --sdk iphoneos --show-sdk-path)"
swift="$(xcrun --sdk iphoneos --find swiftc)"
xcodebuild -version > toolchain.txt
xcrun --sdk iphoneos --show-sdk-version >> toolchain.txt
"$swift" --version >> toolchain.txt
uname -m >> toolchain.txt
common=(-sdk "$sdk" -target arm64-apple-ios15.0 -swift-version 5 -parse-as-library -module-name PublicTreeReference -D FLATTENED -Onone)
"$swift" "${common[@]}" -emit-sil "$source" -o public.sil > sil.log 2>&1
"$swift" "${common[@]}" -emit-ir "$source" -o public.ll > ir.log 2>&1
"$swift" "${common[@]}" -emit-object "$source" -o public.o > obj.log 2>&1
"$swift" -sdk "$sdk" -target arm64-apple-ios15.0 -emit-library public.o -Xlinker -undefined -Xlinker error -Xlinker -install_name -Xlinker @rpath/public-probe.dylib -o public.dylib > link.log 2>&1
xcrun nm -m -u public.dylib > linked.txt
python3 "$src/facts.py" success "$w" "$out" 0
