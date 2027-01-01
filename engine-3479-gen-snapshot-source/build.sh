#!/usr/bin/env bash
set -euo pipefail
root="$GITHUB_WORKSPACE"; repo="$root/engine-3479-gen-snapshot-source"
w="$RUNNER_TEMP/old3479-gen-snapshot"
out="$root/lab-output/old-3479-gen-snapshot-delivery"
bad="$root/lab-output/old-3479-gen-snapshot-failure"
mkdir -p "$w" "$out" "$bad"
exec > >(tee "$bad/probe.log") 2>&1
test "$(uname -m)" = x86_64
unset GH_TOKEN GITHUB_TOKEN GIT_ASKPASS SSH_ASKPASS
export CI=true DART_SUPPRESS_ANALYTICS=true
echo "PHASE exact official old Linux host Dart toolkit"
curl -fLsS --retry 2 --max-time 600 'https://storage.googleapis.com/dart-archive/channels/stable/release/3.13.7/sdk/dartsdk-linux-x64-release.zip' -o "$w/dart.zip"
echo 'eb99aed266efbcb615c6ae21c12f52cfe935b9f208bccc5fea7f64c21e867229  '"$w/dart.zip" | sha256sum -c
unzip -q "$w/dart.zip" -d "$w"
rm "$w/dart.zip"
dart="$w/dart-sdk/bin/dart"
"$dart" --version 2>&1 | tee "$out/host-dart-version.txt"
grep -Fq '3.13.7' "$out/host-dart-version.txt"
test "$(cat "$w/dart-sdk/revision")" = 416e33b0ffaef062a60ec966bb8c82ed2b83f128
cp "$w/dart-sdk/revision" "$out/host-dart-revision.txt"
echo "PHASE pinned public open-source xcross orchestration only (not its released compiler)"
x="$w/xcross";git init -q "$x";git -C "$x" remote add origin https://github.com/arxdeus/xcross_gen_snapshot.git
git -C "$x" -c protocol.version=2 fetch --depth 1 origin 71b6a479369a4a43dbf81d537450c16376bd570b
git -C "$x" checkout --detach FETCH_HEAD
test "$(git -C "$x" rev-parse HEAD)" = 71b6a479369a4a43dbf81d537450c16376bd570b
while read -r blob path; do
  test "$(git hash-object "$x/$path")" = "$blob"
done < "$repo/audited-xcross-pins.txt"
cp "$repo/audited-xcross-pins.txt" "$out/"
git -C "$x" rev-parse HEAD > "$out/xcross-source-commit.txt"
cd "$x"
# Exact dependency lock; no token exposed to third-party source or build.
"$dart" pub get --enforce-lockfile
test "$(git hash-object pubspec.lock)" = 704c47e754e865a2b9fc13b1a795b262f7ad7a3f
cp pubspec.lock "$out/xcross-pubspec.lock"
echo "PHASE verify exact known old Dart pin and build genuine iOS target compiler"
# Standard Linux runner, independent old compiler. Ninja -j3 bounds peak RAM.
df -h "$RUNNER_TEMP"; free -h; nproc
"$dart" run xcross_gen_snapshot:build \
 --engine 89c39edfdfae2949f6806e4a315c0c08522238b7 \
 --dart 416e33b0ffaef062a60ec966bb8c82ed2b83f128 \
 --mode release --out "$out/compiler" --work "$w/build" --jobs 3 --fresh-git-deps
sdk="$w/build/sdk"
test "$(git -C "$sdk" rev-parse HEAD)" = 416e33b0ffaef062a60ec966bb8c82ed2b83f128
test "$(git hash-object "$sdk/DEPS")" = 2f3b907b3be0c34f5088e7290375c1363b3d8ec1
# Inspect actual changed source files, including newly added licensed Apple sort port.
git -C "$sdk" diff --name-only | sort > "$out/actual-dart-tracked-source-changes.txt"
printf '%s\n' runtime/BUILD.gn runtime/platform/growable_array.h runtime/runtime_args.gni runtime/vm/compiler/frontend/flow_graph_builder.cc runtime/vm/compiler/frontend/kernel_binary_flowgraph.cc runtime/vm/compiler/frontend/kernel_to_il.cc | sort > "$bad/expected-changes.txt"
cmp "$out/actual-dart-tracked-source-changes.txt" "$bad/expected-changes.txt"
git -C "$sdk" diff -- runtime > "$out/actual-old-dart-source-port.diff"
test -s "$sdk/runtime/platform/xcross_apple_sort.h"
cp "$sdk/runtime/platform/xcross_apple_sort.h" "$out/"
cp "$x/patches/dart_sdk.patch" "$out/upstream-xcross-dart-sdk.patch"
cp "$sdk/out/xgs_release/args.gn" "$out/actual-old-gen-snapshot-args.gn"
cp "$sdk/DEPS" "$out/pinned-dart-DEPS.txt"
find "$sdk/buildtools" -path '*/.versions/*.cipd_version' -type f -print | sort > "$bad/cipd-stamps-files.txt"
python3 "$repo/verify.py" "$sdk" "$out"
# Actual native compiler only. No source-built or stock engine binary packaged.
test -x "$out/compiler/gen_snapshot"
"$out/compiler/gen_snapshot" --version > "$out/gen-snapshot-version.txt" 2>&1
cat "$out/gen-snapshot-version.txt"
grep -Fq '3.13.7' "$out/gen-snapshot-version.txt"
set +e
"$out/compiler/gen_snapshot" --help > "$out/gen-snapshot-help.txt" 2>&1
set -e
grep -q 'app-aot-macho-dylib' "$out/gen-snapshot-help.txt"
python3 "$repo/complete.py" "$out"
echo OLD_PINNED_IOS_ARM64_GEN_SNAPSHOT_SOURCE_BUILT_COMPLETE
