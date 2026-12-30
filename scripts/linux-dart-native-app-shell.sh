#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/dart-native-app-shell"
out="$root/lab-output/dart-native-app-shell"
mkdir -p "$work" "$out"
exec > >(tee "$out/build.log") 2>&1
case "$(uname -m)" in
 x86_64) host=linux-amd64; sha=6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3 ;;
 aarch64) host=linux-arm64; sha=d9184447ddffff3697036c312e6faf884f27ccb6889475737ee3e6d1e7603861 ;;
 *) exit 2 ;;
esac
cd "$work"
curl -fLsS --retry 2 --max-time 240 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/$host/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987" -o clang.zip
echo "$sha  clang.zip" | sha256sum -c
unzip -q clang.zip -d clang
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o isim.tar.gz
echo 'd8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  isim.tar.gz' | sha256sum -c
tar -xzf isim.tar.gz --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/isim-0.36.0-linux-x86_64/sdk"
mkdir -p "$work/dart/include"
curl -fLsS --max-time 60 https://raw.githubusercontent.com/dart-lang/sdk/a1c36d80a694895d4174b7229251261d7d524d2d/runtime/include/dart_api.h -o "$work/dart/include/dart_api.h"
sha256sum "$work/dart/include/dart_api.h" | tee "$out/dart-header-sha256.txt"
cc="$work/clang/bin/clang++"
"$cc" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -std=c++20 -fno-exceptions -fno-rtti -Werror -I"$work/dart" -Dmain=lab_dart_consumer_main -c "$root/pure-dart-probe/runtime_consumer.cc" -o "$out/runtime_consumer.o"
"$cc" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -std=c++20 -fobjc-arc -fblocks -Werror -c "$root/dart-native-app-probe/Runner.mm" -o "$out/Runner.o"
for obj in "$out/runtime_consumer.o" "$out/Runner.o"; do
  "$work/clang/bin/llvm-objdump" --macho --private-headers "$obj" | tee "$obj.load-commands.txt"
  grep -E 'platform[[:space:]]+ios' "$obj.load-commands.txt"
done
"$work/clang/bin/llvm-nm" "$out/runtime_consumer.o" | grep 'lab_dart_consumer_main' | tee "$out/consumer-symbol.txt"
"$work/clang/bin/llvm-nm" -u "$out/Runner.o" | grep 'lab_dart_consumer_main' | tee "$out/runner-symbol.txt"
cp "$root/dart-native-app-probe/"*.sh "$out/"
(cd "$out" && sha256sum Runner.o runtime_consumer.o > SHA256SUMS)
echo NATIVE_DART_APP_SHELL_OBJECTS_VERIFIED_NO_LINK_NO_DEVICE_EXECUTION
