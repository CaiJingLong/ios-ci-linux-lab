#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
archive="$tmp/isim.tar.gz"
curl --fail --location --silent --show-error --retry 2 --max-time 180 \
  'https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz' -o "$archive"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $archive" | sha256sum --check
tar -xzf "$archive" -C "$tmp"
isim="$(find "$tmp" -type f -path '*/bin/isim' -print -quit)"
test -n "$isim" && test -x "$isim"
"$isim" version
export ISIM_DATA="$tmp/device" ISIM_HEADLESS=1 ISIM_STANDALONE=1 SDL_AUDIO_DRIVER=dummy
"$isim" cc -Wall -Werror "$root/src/native_smoke.m" \
  -framework Foundation -framework CoreGraphics -o "$tmp/NativeSmoke"
file "$tmp/NativeSmoke"
"$isim" info "$tmp/NativeSmoke"
timeout 90s "$isim" run "$tmp/NativeSmoke" --headless 2>&1 | tee "$tmp/native.log"
grep -Fxq "ISIM_NATIVE_SMOKE_PASS (5 checks)" "$tmp/native.log"
