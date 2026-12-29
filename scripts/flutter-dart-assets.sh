#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
source "$root/scripts/flutter-dart-common.sh"
install_flutter "$tmp"
compile_dart_assets "$tmp/assets" "$tmp/app"
