#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
curl -fLsS --retry 2 --max-time 180 'https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz' -o "$tmp/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $tmp/isim.tar.gz" | sha256sum --check
tar -xzf "$tmp/isim.tar.gz" -C "$tmp"
isim="$(find "$tmp" -type f -path '*/bin/isim' -print -quit)"
test -n "$isim" && test -x "$isim"
curl -fLsS --retry 2 --max-time 180 'https://storage.googleapis.com/flutter_infra_release/flutter/9cd60c2018612c4602571f959abc20236181c996/ios/artifacts.zip' -o "$tmp/flutter-ios.zip"
echo "c2fcc82982407f07b8f47b101c4db0b3140e4804bb8e11820801abcd6e14d285  $tmp/flutter-ios.zip" | sha256sum --check
unzip -q "$tmp/flutter-ios.zip" 'Flutter.xcframework/ios-arm64_x86_64-simulator/Flutter.framework/*' -d "$tmp/flutter"
frameworks="$tmp/flutter/Flutter.xcframework/ios-arm64_x86_64-simulator"
test -s "$frameworks/Flutter.framework/Headers/Flutter.h"
# Compile real Flutter 3.50.4 plugin interface and UIKit source against isim's SDK.
"$isim" cc -Wall -Werror -fblocks -F "$frameworks" -c "$root/flutter-plugin/LabPlugin.m" -o "$tmp/LabPlugin.o"
file "$tmp/LabPlugin.o"
echo "FLUTTER_PLUGIN_OBJECT_COMPILED"
# A separate linker step is stronger than header validation and uses the actual Flutter simulator framework.
"$isim" cc -dynamiclib "$tmp/LabPlugin.o" -F "$frameworks" -framework Flutter -framework UIKit -framework Foundation \
  -install_name @rpath/LabPlugin.dylib -o "$tmp/LabPlugin.dylib"
file "$tmp/LabPlugin.dylib"
"$isim" info "$tmp/LabPlugin.dylib"
echo "FLUTTER_PLUGIN_SIMULATOR_LINKED"
