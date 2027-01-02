#!/usr/bin/env bash
set -euo pipefail
src="$GITHUB_WORKSPACE/engine-3503-swift-public-abi-driver-arm64"
out="$GITHUB_WORKSPACE/lab-output/swift-public-abi-driver-arm64"
w="$RUNNER_TEMP/swift-public-abi-driver-arm64"
mkdir -p "$out" "$w";cd "$w"
exec > >(tee "$out/probe.log") 2>&1
test "$(uname -m)" = aarch64
swiftc --version | tee "$out/swift-version.txt"
clang --version | tee "$out/clang-version.txt"
ld.lld --version | tee "$out/linker-version.txt"
# Own provider compiles with library evolution, no interface/module is emitted or supplied to driver.
swiftc -language-mode 5 -Osize -parse-as-library -module-name LabOpaquePublic -enable-library-evolution -emit-library "$src/Provider.swift" -o libLabOpaquePublic.so
swiftc -language-mode 5 -Osize -parse-as-library -module-name LabOpaquePublic -enable-library-evolution -emit-ir "$src/Provider.swift" -o provider.ll
swiftc -language-mode 5 -Onone -parse-as-library -module-name LabOpaquePublic -enable-library-evolution -emit-sil "$src/Provider.swift" -o provider.sil
test "$(find . -name '*.swiftinterface' -o -name '*.swiftmodule' | wc -l)" = 0
# Separate genuine ordinary compiler reference: only its call-index facts are consumed.
# It never supplies a module/interface to or links into the C/LLVM ABI-only client.
reference_dir="$RUNNER_TEMP/swift-public-abi-driver-reference"
mkdir -p "$reference_dir"
swiftc -language-mode 5 -Osize -parse-as-library -module-name LabOpaquePublic -enable-library-evolution -emit-module -emit-module-path "$reference_dir/LabOpaquePublic.swiftmodule" "$src/Provider.swift"
swiftc -language-mode 5 -Onone -parse-as-library -module-name LabClient -I "$reference_dir" -emit-ir "$GITHUB_WORKSPACE/engine-3503-swift-public-opaque-client-arm64/Client.swift" -o "$w/reference.ll"
nm -D --defined-only libLabOpaquePublic.so > "$out/actual-provider-exports.txt"
python3 "$src/generate.py" "$w" "$out"
clang -c -x ir driver.ll -o driver.o
clang -O2 -c "$src/driver.c" -o helper.o
nm -u driver.o | LC_ALL=C sort > "$out/driver-undefined.txt"
readelf -rW driver.o > "$out/driver-elf-relocations.txt"
readelf -SW driver.o > "$out/driver-elf-sections.txt"
# Explicit writable local slots must keep ordinary relative relocations; no unsupported GOTPCREL32.
if grep -q "R_AARCH64_GOTPCREL32" "$out/driver-elf-relocations.txt"; then echo "UNEXPECTED_GOTPCREL32_AFTER_EXPLICIT_SLOTS"; exit 1; fi
grep -q "R_AARCH64_PREL32" "$out/driver-elf-relocations.txt"
# Negative: no genuine provider must fail strict link; do not execute.
if swiftc -use-ld=lld driver.o helper.o -o negative > "$out/negative-link.log" 2>&1; then echo 'NEGATIVE_LINK_UNEXPECTED_SUCCESS'; exit 1; fi
touch "$out/negative-link-rejected"
swiftc -use-ld=lld driver.o helper.o -L . -lLabOpaquePublic -Xlinker -rpath -Xlinker "$w" -o driver
./driver | tee "$out/runtime.log"
grep -Fxq 'ACTUAL_SEED_WITNESS_EQUAL=1 NESTED_LAYER_WITNESS_NONNULL=1 CANONICAL_HOST_METADATA_EQUAL=1' "$out/runtime.log"
grep -Fxq 'ABI_ONLY_VALUE=85 CALLBACK=1 CREATED=1 DESTROYED=1' "$out/runtime.log"
sha256sum libLabOpaquePublic.so driver.o helper.o driver > "$out/inputs.sha256"
echo 'PUBLIC_ABI_ONLY_GENUINE_OPAQUE_METADATA_WITNESS_AND_ARC_FLOW_VERIFIED'
