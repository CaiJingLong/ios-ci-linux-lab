#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/compat-setup.sh"
"$isim" cc -Wall -Werror "$root/flutter-app/EngineLoader.m" -framework Foundation -o "$tmp/EngineLoader"
file "$tmp/EngineLoader"
"$isim" info "$frameworks/Flutter.framework/Flutter"
timeout 120s "$isim" run "$tmp/EngineLoader" --headless "$frameworks/Flutter.framework/Flutter" 2>&1 | tee "$tmp/load.log"
grep -Fxq REAL_FLUTTER_ENGINE_LOADED "$tmp/load.log"
