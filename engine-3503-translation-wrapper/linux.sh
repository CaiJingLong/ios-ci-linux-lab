#!/usr/bin/env bash
set -euo pipefail
s="$GITHUB_WORKSPACE/engine-3503-translation-wrapper"; out="$GITHUB_WORKSPACE/lab-output/translation-wrapper-linux"
mkdir -p "$out"; exec > >(tee "$out/linux.log") 2>&1
test "$(uname -m)" = aarch64
# Initial actual compiler job completed both new native objects; first gate required wrong weak runtime init symbol.
# Additional same-pin official method list exposed missing compiler-generated nib initializer override.
# Reuse four exact native inputs; compile only corrected nib initializer override.
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18452066774/zip" > "$RUNNER_TEMP/previous.zip"
echo "35e5b341fea89c8e9e940b6a8b07628672bf59907be895f8ddb5ce088e2fe3dd  $RUNNER_TEMP/previous.zip" | sha256sum -c
unzip -q "$RUNNER_TEMP/previous.zip" expression.o allocator.o bridge.o adapter.o bridge-abi-facts.json native-control.log -d "$out"
unzip -p "$RUNNER_TEMP/previous.zip" linux.log > "$out/initial-gate-failure.log"
unset GH_TOKEN GITHUB_TOKEN
echo "dda376c5efd0e007919112f46548136cc09ce3673aef88eb3002c913d20d38ed  $out/expression.o" | sha256sum -c
echo "f0709f982ae3e8ec7109676d76e906d0bd31e68221cc8c7e797f95c480616637  $out/allocator.o" | sha256sum -c
echo "5affd8a1f06b5af0240d41324478f6a115a81a78734be1ba8d0863d7aa0f6ff6  $out/bridge.o" | sha256sum -c
echo "3258cacefd40aff5b2e9cf2f46bcf29167bdf95c1ecec1d249a2dd54d1011d1a  $out/adapter.o" | sha256sum -c
clang --version
clang -target arm64-apple-ios15.0 -x objective-c -fobjc-arc -fblocks -fobjc-runtime=ios-15.0 -fvisibility=hidden -ffreestanding -nostdinc -Wall -Wextra -Werror -Wno-unguarded-availability-new -O2 -c "$s/Controller.m" -o "$out/controller.o"
python3 "$s/verify.py" "$out"
(cd "$out"; sha256sum expression.o allocator.o bridge.o adapter.o controller.o > objects.sha256)
echo "EXACT_FOUR_LINUX_OBJECTS_REUSED_ONLY_CORRECTED_CONTROLLER_RECOMPILED"
