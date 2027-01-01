#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-3479-pure-linux"
out="$root/lab-output/engine-3479-impeller-msl"
plan="$RUNNER_TEMP/engine-3479-verified-plan"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
test "$(uname -m)" = x86_64
rev=89c39edfdfae2949f6806e4a315c0c08522238b7
checkout="$work/source"
git init -q "$checkout"
git -C "$checkout" remote add origin https://github.com/flutter/flutter.git
timeout 180 git -C "$checkout" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin "$rev"
git -C "$checkout" sparse-checkout init --cone
git -C "$checkout" sparse-checkout set engine/src/build engine/src/flutter/impeller
timeout 180 git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
cmp "$checkout/DEPS" "$plan/DEPS.original"
src="$checkout/engine/src"
test "$(git hash-object "$src/build/gn_run_binary.py")" = 3d682ebf017a441d086b28ee6a6affeabe8b6cc6
build="$src/out/ios_release"
mkdir -p "$build/clang_x64" "$build/gen"
# Official matching Linux host shader compiler only, never extract a stock engine binary.
curl -fLsS --retry 2 --max-time 120 "https://storage.googleapis.com/flutter_infra_release/flutter/$rev/linux-x64/artifacts.zip" -o "$work/official-host.zip"
echo "2b67cca37fd5b99ed15d2f0b831c7d62478ff77895f40f47ca864b14c6d421f6  $work/official-host.zip" | sha256sum -c
test "$(stat -c%s "$work/official-host.zip")" = 29277014
unzip -p "$work/official-host.zip" impellerc > "$build/clang_x64/impellerc"
echo "625c230bd1ab2adbecb0c7f1ee6ad6829f3affe498d5c4edb24cce88d450d629  $build/clang_x64/impellerc" | sha256sum -c
test "$(stat -c%s "$build/clang_x64/impellerc")" = 8880296
chmod 755 "$build/clang_x64/impellerc"
file "$build/clang_x64/impellerc" | tee "$out/host-compiler-file.txt"
readelf -h "$build/clang_x64/impellerc" | tee "$out/host-compiler-elf.txt"
grep -Fq 'Advanced Micro Devices X86-64' "$out/host-compiler-elf.txt"
# No host engine artifacts retained beyond the verified shader compiler evidence.
rm -f "$work/official-host.zip"
git -C "$checkout" diff --exit-code -- engine/src/flutter/impeller engine/src/build/gn_run_binary.py
python3 "$root/engine-3479-impeller-msl/replay.py" "$checkout" "$build" "$plan" "$out"
git -C "$checkout" diff --exit-code -- engine/src/flutter/impeller engine/src/build/gn_run_binary.py
