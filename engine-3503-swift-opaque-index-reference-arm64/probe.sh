#!/usr/bin/env bash
set -euo pipefail
src="$GITHUB_WORKSPACE/engine-3503-swift-public-opaque-client-arm64"
out="$GITHUB_WORKSPACE/lab-output/swift-opaque-index-reference-arm64"
w="$RUNNER_TEMP/swift-opaque-index-reference-arm64"
mkdir -p "$out" "$w";cd "$w"
test "$(uname -m)" = aarch64
swiftc --version > "$out/swift-version.txt"
# This is a standalone own-source compiler evidence job, not the ABI-only driver.
swiftc -language-mode 5 -Osize -parse-as-library -module-name LabOpaquePublic -enable-library-evolution -emit-module -emit-module-path LabOpaquePublic.swiftmodule "$src/Provider.swift"
for opt in Onone Osize; do
 swiftc -language-mode 5 "-$opt" -parse-as-library -module-name LabClient -I "$w" -emit-ir "$src/Client.swift" -o "$out/reference-$opt.ll"
 swiftc -language-mode 5 "-$opt" -parse-as-library -module-name LabClient -I "$w" -emit-object "$src/Client.swift" -o "$w/reference-$opt.o"
 nm -u "$w/reference-$opt.o" > "$out/reference-$opt-undefined.txt"
 grep -n -E 'swift_getOpaqueTypeConformance|QOMQ|swift_getTypeByMangledNameInContext' "$out/reference-$opt.ll" > "$out/reference-$opt-opaque-lines.txt"
done
sha256sum "$out"/*.ll > "$out/reference-ir.sha256"
