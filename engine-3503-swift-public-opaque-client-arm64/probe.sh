#!/usr/bin/env bash
set -euo pipefail
src="$GITHUB_WORKSPACE/engine-3503-swift-public-opaque-client-arm64"
out="$GITHUB_WORKSPACE/lab-output/swift-public-opaque-client-arm64"
w="$RUNNER_TEMP/swift-public-opaque-client-arm64"
mkdir -p "$out" "$w"/{provider,public,negative}
cd "$w"
exec > >(tee "$out/probe.log") 2>&1
test "$(uname -m)" = aarch64
swiftc --version | tee "$out/swift-version.txt"
common=(-language-mode 5 -parse-as-library)
swiftc "${common[@]}" -Osize -module-name LabOpaquePublic -enable-library-evolution -emit-library -emit-module -emit-module-path provider/LabOpaquePublic.swiftmodule -emit-module-interface-path provider/LabOpaquePublic.swiftinterface "$src/Provider.swift" -o provider/libLabOpaquePublic.so
cp provider/LabOpaquePublic.swiftinterface public/
# Only the self-owned compiler-generated public declaration file is visible here: no .swiftmodule or .so.
test "$(find public -maxdepth 1 -type f | wc -l)" = 1
test -f public/LabOpaquePublic.swiftinterface
if grep -Eq 'HiddenSeed|HiddenLayer|PayloadToken' public/LabOpaquePublic.swiftinterface; then echo 'UNEXPECTED_HIDDEN_NOMINAL_DECLARATION'; exit 1; fi
cp public/LabOpaquePublic.swiftinterface "$out/public-only.swiftinterface"
for opt in Onone Osize; do
 for mode in reference public; do
  p="$mode-$opt"
  imp=provider; if [[ $mode == public ]]; then imp=public; fi
  mkdir -p "cache-$p"
  swiftc "${common[@]}" "-$opt" -module-name LabClient -I "$imp" -module-cache-path "cache-$p" -emit-ir "$src/Client.swift" -o "$p.ll"
  swiftc "${common[@]}" "-$opt" -module-name LabClient -I "$imp" -module-cache-path "cache-$p" -emit-object "$src/Client.swift" -o "$p.o"
  nm -u "$p.o" | LC_ALL=C sort > "$out/$p-undefined.txt"
  swiftc "$p.o" -L provider -lLabOpaquePublic -Xlinker -rpath -Xlinker "$w/provider" -o "$p-client"
  "./$p-client" | tee "$out/$p-runtime.log"
  grep -Fxq 'VALUE=85 CALLBACK=1 CREATED=1 DESTROYED=1' "$out/$p-runtime.log"
 done
done
# Negative 1: omit the genuine public function declaration; client must fail at compile.
python3 - <<'PY'
from pathlib import Path
s=Path('public/LabOpaquePublic.swiftinterface').read_text()
ls=s.splitlines(keepends=True); chosen=[l for l in ls if 'func decorate' in l]
assert len(chosen)==1,chosen
Path('negative/LabOpaquePublic.swiftinterface').write_text(''.join(l for l in ls if l not in chosen))
PY
if swiftc "${common[@]}" -Onone -module-name NegativeClient -I negative -module-cache-path cache-negative -emit-object "$src/Client.swift" -o negative.o > "$out/negative-compile.log" 2>&1; then echo 'NEGATIVE_COMPILE_UNEXPECTED_SUCCESS'; exit 1; fi
grep -E "cannot find 'decorate'|cannot find.*decorate.*scope" "$out/negative-compile.log"
touch "$out/negative-compile-rejected"
# Negative 2: actual external library missing, strict link must reject, never executed.
if swiftc public-Onone.o -o negative-link > "$out/negative-link.log" 2>&1; then echo 'NEGATIVE_LINK_UNEXPECTED_SUCCESS'; exit 1; fi
grep -E 'undefined reference|unresolved|cannot find -lLabOpaquePublic' "$out/negative-link.log" | head -10 || true
touch "$out/negative-link-rejected"
python3 "$src/facts.py" "$w" "$out"
sha256sum provider/libLabOpaquePublic.so reference-*.o public-*.o reference-*-client public-*-client > "$out/inputs.sha256"
