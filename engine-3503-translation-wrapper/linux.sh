#!/usr/bin/env bash
set -euo pipefail
s="$GITHUB_WORKSPACE/engine-3503-translation-wrapper"; out="$GITHUB_WORKSPACE/lab-output/translation-wrapper-linux"
mkdir -p "$out"; exec > >(tee "$out/linux.log") 2>&1
test "$(uname -m)" = aarch64
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18451743290/zip" > "$RUNNER_TEMP/bridge.zip"
echo "84a7571f4489ebd8f31bb07f1dc5dbd95f52cf34c746cb480e73df9ba170e389  $RUNNER_TEMP/bridge.zip" | sha256sum -c
unzip -q "$RUNNER_TEMP/bridge.zip" expression.o allocator.o bridge.o bridge-abi-facts.json native-control.log -d "$out"
echo "dda376c5efd0e007919112f46548136cc09ce3673aef88eb3002c913d20d38ed  $out/expression.o" | sha256sum -c
echo "f0709f982ae3e8ec7109676d76e906d0bd31e68221cc8c7e797f95c480616637  $out/allocator.o" | sha256sum -c
echo "5affd8a1f06b5af0240d41324478f6a115a81a78734be1ba8d0863d7aa0f6ff6  $out/bridge.o" | sha256sum -c
unset GH_TOKEN GITHUB_TOKEN
clang --version
clang -target arm64-apple-ios15.0 -x ir -c "$s/adapter.ll" -o "$out/adapter.o"
clang -target arm64-apple-ios15.0 -x objective-c -fobjc-arc -fblocks -fobjc-runtime=ios-15.0 -fvisibility=hidden -ffreestanding -nostdinc -Wall -Wextra -Werror -Wno-unguarded-availability-new -O2 -c "$s/Controller.m" -o "$out/controller.o"
python3 "$s/verify.py" "$out"
(cd "$out"; sha256sum expression.o allocator.o bridge.o adapter.o controller.o > objects.sha256)
