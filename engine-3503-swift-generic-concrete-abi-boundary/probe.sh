#!/usr/bin/env bash
set -euo pipefail
src="$GITHUB_WORKSPACE/engine-3503-swift-generic-concrete-abi-boundary"
out="$GITHUB_WORKSPACE/lab-output/swift-generic-concrete-abi"
w="$RUNNER_TEMP/swift-generic-concrete-abi"
mkdir -p "$out" "$w"/{provider,reference,defrozen,cache-reference,cache-defrozen}
cd "$w"
exec > >(tee "$out/probe.log") 2>&1
swiftc --version | tee "$out/swift-version.txt"
common=(-language-mode 5 -Osize -parse-as-library)
swiftc "${common[@]}" -module-name LabForwarding -enable-library-evolution -emit-library -emit-module -emit-module-path provider/LabForwarding.swiftmodule -emit-module-interface-path provider/LabForwarding.swiftinterface "$src/Provider.swift" -o provider/libLabForwarding.so
swiftc "${common[@]}" -module-name LabForwarding -enable-library-evolution -emit-ir "$src/Provider.swift" -o provider.ll
cp provider/LabForwarding.swiftinterface reference/
python3 - <<'PY'
from pathlib import Path
p=Path("reference/LabForwarding.swiftinterface");s=p.read_text()
old="@frozen public struct FrozenSample"
assert s.count(old)==1
t=s.replace(old,"public struct FrozenSample")
assert t.replace("public struct FrozenSample",old)==s
Path("defrozen/LabForwarding.swiftinterface").write_text(t)
PY
cp reference/LabForwarding.swiftinterface "$out/complete-own.swiftinterface"
cp defrozen/LabForwarding.swiftinterface "$out/defrozen-own.swiftinterface"
for variant in reference defrozen; do
 swiftc "${common[@]}" -module-name LabClient -I "$variant" -module-cache-path "cache-$variant" -emit-ir "$src/Client.swift" -o "$variant.ll"
 swiftc "${common[@]}" -module-name LabClient -I "$variant" -module-cache-path "cache-$variant" -emit-object "$src/Client.swift" -o "$variant.o"
 nm -u "$variant.o" | LC_ALL=C sort > "$out/$variant-undefined.txt"
 swiftc "$variant.o" -L provider -lLabForwarding -Xlinker -rpath -Xlinker "$w/provider" -o "$variant-client"
 test -s "$variant-client"
done
# Only run the genuine exact ABI caller. The mismatched client is never executed.
./reference-client | tee "$out/reference-execution.log"
grep -Fxq 'GENUINE_FROZEN_DIRECT=84 RESILIENT_INDIRECT=84 GENERIC_FORWARD_FROZEN_AND_RESILIENT=42' "$out/reference-execution.log"
test -s defrozen-client
python3 "$src/facts.py" "$w" "$out"
