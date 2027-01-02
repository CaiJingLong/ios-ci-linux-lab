#!/usr/bin/env bash
set -euo pipefail
s="$GITHUB_WORKSPACE/engine-3503-translation-linux-public-abi-core"
out="$GITHUB_WORKSPACE/lab-output/translation-linux-public-abi-core"
mkdir -p "$out"
exec > >(tee "$out/linux.log") 2>&1
test "$(uname -m)" = aarch64
clang --version
# Genuine Linux cross compile, no SDK, no system headers.
clang -target arm64-apple-ios15.0 -c -x ir "$s/expression.ll" -o "$out/expression.o"
clang -target arm64-apple-ios15.0 -ffreestanding -nostdinc -fno-stack-protector -fno-builtin -c "$s/allocator.c" -O2 -o "$out/allocator.o"
python3 "$s/verify_macho.py" "$out" linux
sha256sum "$out/expression.o" "$out/allocator.o"
echo 'ACTUAL_LINUX_ARM64_IPHONEOS_OBJECTS_WITH_REAL_PUBLIC_WEAK_ABI_IMPORTS'
