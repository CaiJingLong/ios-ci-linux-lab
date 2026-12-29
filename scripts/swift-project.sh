#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
archive="$tmp/isim.tar.gz"
curl -fLsS --retry 2 --max-time 180 'https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz' -o "$archive"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $archive" | sha256sum --check
tar -xzf "$archive" -C "$tmp"
isim="$(find "$tmp" -type f -path '*/bin/isim' -print -quit)"
test -n "$isim" && test -x "$isim"
export ISIM_DATA="$tmp/device" SDL_AUDIO_DRIVER=dummy
"$isim" version
"$isim" toolchain install
"$isim" toolchain status
cd "$tmp"
"$isim" new LabApp --org com.example --tests
cd LabApp
cp "$root/swift/ContentView.swift" LabApp/ContentView.swift
cp "$root/swift/NativeImageProbe.swift" LabApp/NativeImageProbe.swift
cp "$root/swift/NativeCompatibilityTests.swift" LabAppTests/LabAppTests.swift
cp "$root/swift/LabAppUITests.swift" LabAppUITests/LabAppUITests.swift
rm LabAppUITests/LabAppUITestsLaunchTests.swift
"$isim" build -project LabApp.xcodeproj -scheme LabApp
"$isim" info build/LabApp.app
"$isim" test -project LabApp.xcodeproj -scheme LabApp 2>&1 | tee "$tmp/test.log"
grep -q "TEST SUCCEEDED" "$tmp/test.log"
grep -q "testImageDimensionsAndPNGRoundTrip" "$tmp/test.log"
grep -q "testLaunchAndText" "$tmp/test.log"
