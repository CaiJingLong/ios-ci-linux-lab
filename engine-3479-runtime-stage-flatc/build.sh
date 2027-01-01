#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"
work="$RUNNER_TEMP/engine-3479-pure-linux"
out="$root/lab-output/engine-3479-runtime-stage-flatc"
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
git -C "$checkout" sparse-checkout set engine/src/build engine/src/flutter/impeller/runtime_stage
timeout 180 git -C "$checkout" checkout --detach FETCH_HEAD
test "$(git -C "$checkout" rev-parse HEAD)" = "$rev"
cmp "$checkout/DEPS" "$plan/DEPS.original"
src="$checkout/engine/src"
test "$(git hash-object "$src/build/gn_run_binary.py")" = 3d682ebf017a441d086b28ee6a6affeabe8b6cc6
fb="$src/flutter/third_party/flatbuffers"
pin=067bfdbde9b10c1beb5d6b02d67ae9db8b96f736
mkdir -p "$fb"
git -C "$fb" init -q
git -C "$fb" remote add origin https://chromium.googlesource.com/external/github.com/google/flatbuffers
timeout 180 git -C "$fb" -c protocol.version=2 fetch --depth 1 origin "$pin"
timeout 180 git -C "$fb" checkout --detach FETCH_HEAD
test "$(git -C "$fb" rev-parse HEAD)" = "$pin"
test "$(git hash-object "$fb/CMakeLists.txt")" = c9bb2fcac5a7f512323b33044569a3aa4a62db4f
git -C "$fb" diff --exit-code
# Host program compiled from actual pinned source using official upstream CMake recipe.
# This is an explicit host CMake profile, not a claim of replaying GN's host compilation.
cmake_cmd=(cmake -S "$fb" -B "$work/flatc-host-cmake" -G Ninja -DCMAKE_BUILD_TYPE=Release -DFLATBUFFERS_BUILD_TESTS=OFF -DFLATBUFFERS_INSTALL=OFF -DFLATBUFFERS_BUILD_FLATLIB=OFF -DFLATBUFFERS_BUILD_FLATC=ON -DFLATBUFFERS_BUILD_BENCHMARKS=OFF -DFLATBUFFERS_BUILD_GRPCTEST=OFF)
printf '%q ' "${cmake_cmd[@]}" > "$out/host-cmake-command.txt";echo >> "$out/host-cmake-command.txt"
cmake --version > "$out/cmake-version.txt"
c++ --version > "$out/cxx-version.txt"
"${cmake_cmd[@]}"
cmake --build "$work/flatc-host-cmake" --target flatc --parallel 4
build="$src/out/ios_release"
mkdir -p "$build/clang_x64" "$build/gen/flutter/impeller/runtime_stage"
cp "$work/flatc-host-cmake/flatc" "$build/clang_x64/flatc"
file "$build/clang_x64/flatc" | tee "$out/host-flatc-file.txt"
readelf -h "$build/clang_x64/flatc" | tee "$out/host-flatc-elf.txt"
grep -Fq 'Advanced Micro Devices X86-64' "$out/host-flatc-elf.txt"
"$build/clang_x64/flatc" --version | tee "$out/host-flatc-version.txt"
python3 "$root/engine-3479-runtime-stage-flatc/replay.py" "$checkout" "$build" "$plan" "$out"
# Compile actual generated headers against the identical pinned FlatBuffers C++ headers on host.
printf '#include "runtime_stage_types_flatbuffers.h"\n#include "runtime_stage_flatbuffers.h"\nint main() { return 0; }\n' > "$work/header-consumer.cc"
c++ -std=c++17 -fsyntax-only -I"$build/gen/flutter/impeller/runtime_stage" -I"$fb/include" "$work/header-consumer.cc"
echo "EXACT_GENERATED_RUNTIME_STAGE_HEADER_CONSUMER_PASS" | tee "$out/header-consumer.txt"
git -C "$checkout" diff --exit-code -- engine/src/build/gn_run_binary.py engine/src/flutter/impeller/runtime_stage
git -C "$fb" diff --exit-code
