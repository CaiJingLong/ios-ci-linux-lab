#!/usr/bin/env bash
set -euo pipefail
src="$GITHUB_WORKSPACE/engine-3503-swift-declaration-only-abi-boundary"
out="$GITHUB_WORKSPACE/lab-output/swift-declaration-only-abi"
w="$RUNNER_TEMP/swift-declaration-boundary"
mkdir -p "$out" "$w"/{provider,textual,incomplete,cache-compiled,cache-textual,cache-incomplete}
cd "$w"
exec > >(tee "$out/probe.log") 2>&1
swiftc --version | tee "$out/swift-version.txt"
test "$(uname -m)" = x86_64
swiftc -language-mode 5 -parse-as-library -module-name LabABI -enable-library-evolution -emit-library -emit-module -emit-module-path provider/LabABI.swiftmodule -emit-module-interface-path provider/LabABI.swiftinterface "$src/Provider.swift" -o provider/libLabABI.so
# No Apple SDK, no Apple provider module, no Apple source, and no fake library.
cp provider/LabABI.swiftinterface textual/LabABI.swiftinterface
test -f textual/LabABI.swiftinterface
test "$(find textual -maxdepth 1 -type f | wc -l)" = 1
cp textual/LabABI.swiftinterface "$out/complete-own-generated.swiftinterface"
python3 - <<'PY'
import pathlib,re,difflib
p=pathlib.Path("textual/LabABI.swiftinterface");s=p.read_text()
assert "@frozen public struct Frozen" in s
# Deliberately incomplete *declaration-only* interface, not a second implementation.
pat=r"(?m)^[ \t]*(?:@usableFromInline[ \t]*\n[ \t]*)?(?:@usableFromInline[ \t]+)?internal var hidden: Swift(?:::|\.)Int[ \t]*\n"
t,n=re.subn(pat,"",s);assert n==1,s
pathlib.Path("incomplete/LabABI.swiftinterface").write_text(t)
PY
cp incomplete/LabABI.swiftinterface "$out/incomplete-own-declaration.swiftinterface"
# Compile original generic consumer against both real compiled and own genuine textual interface only.
for profile in compiled textual; do
  path=provider; if [[ "$profile" = textual ]]; then path=textual; fi
  swiftc -language-mode 5 -Osize -module-name Client -I "$path" -module-cache-path "cache-$profile" -emit-object "$src/Client.swift" -o "generic-$profile.o"
  swiftc "generic-$profile.o" -L provider -lLabABI -Xlinker -rpath -Xlinker "$w/provider" -o "generic-$profile"
  "./generic-$profile" | tee "$out/generic-$profile.log"
  grep -Fxq 'GENUINE_GENERIC_OPAQUE_WITNESS=42' "$out/generic-$profile.log"
  nm -u "generic-$profile.o" | LC_ALL=C sort > "$out/generic-$profile-undefined.txt"
done
diff -u "$out/generic-compiled-undefined.txt" "$out/generic-textual-undefined.txt" > "$out/generic-undefined-diff.txt"
# Compare a genuine public @frozen layout with an intentionally missing internal stored field.
for profile in textual incomplete; do
  swiftc -language-mode 5 -Osize -module-name Layout -I "$profile" -module-cache-path "cache-$profile" -emit-object "$src/Layout.swift" -o "layout-$profile.o"
  swiftc "layout-$profile.o" -L provider -lLabABI -Xlinker -rpath -Xlinker "$w/provider" -o "layout-$profile"
  "./layout-$profile" | tee "$out/layout-$profile.log"
  nm -u "layout-$profile.o" | LC_ALL=C sort > "$out/layout-$profile-undefined.txt"
done
grep -Fxq 'FROZEN_LAYOUT caller=16 provider=16' "$out/layout-textual.log"
grep -Fxq 'FROZEN_LAYOUT caller=8 provider=16' "$out/layout-incomplete.log"
grep -Fxq 'FROZEN_LAYOUT_MISMATCH' "$out/layout-incomplete.log"
diff -u "$out/layout-textual-undefined.txt" "$out/layout-incomplete-undefined.txt" > "$out/layout-undefined-diff.txt"
sha256sum provider/libLabABI.so generic-{compiled,textual}.o layout-{textual,incomplete}.o | tee "$out/binary-digests.txt"
printf '%s\n' 'OWN_TEXTUAL_INTERFACE_GENERIC_WITNESS_PASS' 'INCOMPLETE_FROZEN_INTERFACE_LINKS_BUT_RUNTIME_LAYOUT_DIFFERS_WITH_IDENTICAL_UNDEFINED_NAMES' > "$out/result.txt"
