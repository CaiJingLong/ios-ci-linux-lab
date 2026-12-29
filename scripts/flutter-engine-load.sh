#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/compat-setup.sh"
"$isim" cc -Wall -Werror "$root/flutter-app/EngineLoader.m" -framework Foundation -o "$tmp/EngineLoader"
file "$tmp/EngineLoader"
"$isim" info "$frameworks/Flutter.framework/Flutter"
# isim loads only thin Mach-O. Extract the existing official x86_64 slice; do not alter its code or headers.
llvm-lipo "$frameworks/Flutter.framework/Flutter" -thin x86_64 -output "$tmp/Flutter-thin"
file "$tmp/Flutter-thin"
"$isim" info "$tmp/Flutter-thin"
timeout 120s "$isim" run "$tmp/EngineLoader" --headless "$tmp/Flutter-thin" 2>&1 | tee "$tmp/load.log"
grep -Fxq REAL_FLUTTER_ENGINE_LOADED "$tmp/load.log"
