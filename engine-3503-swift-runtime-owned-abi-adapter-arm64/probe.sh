#!/usr/bin/env bash
set -euo pipefail
src="$GITHUB_WORKSPACE/engine-3503-swift-runtime-owned-abi-adapter-arm64"
out="$GITHUB_WORKSPACE/lab-output/runtime-owned-abi-adapter-arm64"
w="$RUNNER_TEMP/runtime-owned-abi-adapter-arm64"
mkdir -p "$out" "$w"/{provider,reference,resilient,cache-reference,cache-resilient}
cd "$w"
exec > >(tee "$out/probe.log") 2>&1
swiftc --version | tee "$out/swift-version.txt"
test "$(uname -m)" = aarch64
clang --version | tee "$out/clang-version.txt"
common=(-language-mode 5 -Osize -parse-as-library)
swiftc "${common[@]}" -module-name LabOpaqueAdapter -enable-library-evolution -emit-library -emit-module -emit-module-path provider/LabOpaqueAdapter.swiftmodule -emit-module-interface-path provider/LabOpaqueAdapter.swiftinterface "$src/Provider.swift" -o provider/libLabOpaqueAdapter.so
swiftc "${common[@]}" -module-name LabOpaqueAdapter -enable-library-evolution -emit-ir "$src/Provider.swift" -o provider.ll
cp provider/LabOpaqueAdapter.swiftinterface reference/
python3 - <<'PY'
from pathlib import Path
p=Path("reference/LabOpaqueAdapter.swiftinterface");s=p.read_text()
old="@frozen public struct FrozenValue"
assert s.count(old)==1
Path("resilient/LabOpaqueAdapter.swiftinterface").write_text(s.replace(old,"public struct FrozenValue"))
PY
for variant in reference resilient; do
 swiftc "${common[@]}" -module-name LabClient -I "$variant" -module-cache-path "cache-$variant" -emit-ir "$src/Client.swift" -o "$variant.ll"
 swiftc "${common[@]}" -module-name LabClient -I "$variant" -module-cache-path "cache-$variant" -emit-object "$src/Client.swift" -o "$variant.o"
 nm -u "$variant.o" | LC_ALL=C sort > "$out/$variant-undefined.txt"
 swiftc "$variant.o" -L provider -lLabOpaqueAdapter -Xlinker -rpath -Xlinker "$w/provider" -o "$variant-client"
done
./reference-client | tee "$out/reference-runtime.log"
grep -Fxq 'LAYOUT=17/24/8 VALUE=140 CALLBACK=1 CREATED=1 DESTROYED=1' "$out/reference-runtime.log"
# Deliberately mismatched unadapted control compiled/linked, never executed.
python3 "$src/generate.py" "$w" "$out"
clang -c -x ir adapter.ll -o adapter.o
wrap_flags=()
while IFS= read -r s; do wrap_flags+=(-Xlinker "--wrap=$s"); done < wraps.txt
swiftc resilient.o adapter.o -L provider -lLabOpaqueAdapter -Xlinker -rpath -Xlinker "$w/provider" "${wrap_flags[@]}" -o adapted-client
./adapted-client | tee "$out/adapted-runtime.log"
grep -Fxq 'LAYOUT=17/24/8 VALUE=140 CALLBACK=1 CREATED=1 DESTROYED=1' "$out/adapted-runtime.log"
sha256sum provider/libLabOpaqueAdapter.so reference.o resilient.o adapter.o reference-client resilient-client adapted-client > "$out/inputs.sha256"
nm -u adapted-client > "$out/adapted-undefined.txt"
echo 'GENUINE_ARM64_PROVIDER_CALLBACK_OPAQUE_OWNERSHIP_AND_VALUE_MATCH; NEGATIVE_UNADAPTED_NEVER_EXECUTED'
