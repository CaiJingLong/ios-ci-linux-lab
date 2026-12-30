#!/usr/bin/env bash
set -euo pipefail
out="$PWD/lab-output/libpng-retained-audit"
mkdir -p "$out"
source="$RUNNER_TEMP/libpng-source"
mkdir -p "$source"
git -C "$source" init -q
git -C "$source" -c protocol.version=2 fetch --depth 1 https://flutter.googlesource.com/third_party/libpng ced6b6c0c1e24716423a417b399d3c7d4623890d
git -C "$source" checkout --detach FETCH_HEAD
test "$(git -C "$source" rev-parse HEAD)" = ced6b6c0c1e24716423a417b399d3c7d4623890d
case "$(uname -m)" in
  x86_64) cipd=linux-amd64; expected=6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3;;
  aarch64) cipd=linux-arm64; expected=d9184447ddffff3697036c312e6faf884f27ccb6889475737ee3e6d1e7603861;;
  *) exit 2;;
esac
clang_rev=07d67299a15ce03b053736e2d31a668ee0576987
curl -fLsS --retry 2 --max-time 600 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/$cipd/+/git_revision:$clang_rev" -o "$RUNNER_TEMP/clang.zip"
echo "$expected  $RUNNER_TEMP/clang.zip" | sha256sum -c
mkdir -p "$RUNNER_TEMP/clang"
unzip -q "$RUNNER_TEMP/clang.zip" -d "$RUNNER_TEMP/clang"
python3 engine-small-native/libpng-audit/audit.py "$RUNNER_TEMP/libpng" "$source" "$RUNNER_TEMP/clang/bin" "$out"
