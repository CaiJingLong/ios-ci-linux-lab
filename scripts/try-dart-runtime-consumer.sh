#!/usr/bin/env bash
# Use the very same genuine GN source-build directory and actual dependencies.
# This is a real link attempt, not a permissive undefined-symbol workaround.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/engine-gn-port"
src="$work/source/engine/src"
out="$root/lab-output/dart-consumer-link"
mkdir -p "$out"
exec > >(tee "$out/consumer.log") 2>&1
test -f "$src/out/ios_release/build.ninja"
grep -qx DART_AOT_UPSTREAM_TARGET_BUILD_VERIFIED_NO_RUNTIME_TEST "$root/lab-output/engine-gn-port/status.txt"
d="$src/flutter/third_party/dart/runtime"
cp "$root/pure-dart-probe/runtime_consumer.cc" "$d/lab_dart_aot_consumer.cc"
cat >> "$d/BUILD.gn" <<'GN'

# Lab-only native entry point using the exact real Dart source target.
executable("lab_dart_aot_consumer") {
  sources = [ "lab_dart_aot_consumer.cc" ]
  deps = [ ":libdart_aotruntime" ]
}
GN
cd "$src"
"$work/gn" gen out/ios_release --script-executable="$(command -v python3)" --check 2>&1 | tee "$out/gn.log"
"$work/gn" desc out/ios_release //flutter/third_party/dart/runtime:lab_dart_aot_consumer deps --all --script-executable="$(command -v python3)" | tee "$out/actual-link-dependencies.txt"
ninja -C out/ios_release -t query lab_dart_aot_consumer | tee "$out/ninja-query.txt"
ninja -C out/ios_release -t commands lab_dart_aot_consumer > "$out/ninja-commands.txt"
rc=0
timeout 20m ninja -k 1 -C out/ios_release lab_dart_aot_consumer > "$out/actual-link.log" 2>&1 || rc=$?
cat "$out/actual-link.log"
echo "DART_CONSUMER_LINK_EXIT=$rc"
find out/ios_release/obj -type f -name '*lab_dart_aot_consumer*.o' -exec cp '{}' "$out/" ';'
if [ "$rc" != 0 ]; then
  echo DART_CONSUMER_LINK_BLOCKED > "$out/status.txt"
  exit "$rc"
fi
binary=out/ios_release/lab_dart_aot_consumer
test -s "$binary"
file "$binary"
python3 - "$binary" <<'PY'
import struct,sys
b=open(sys.argv[1],'rb').read()
assert struct.unpack_from('<II',b) == (0xfeedfacf,0x0100000c)
assert struct.unpack_from('<I',b,12)[0]==2
offset=32; platforms=set()
for _ in range(struct.unpack_from('<I',b,16)[0]):
    cmd,size=struct.unpack_from('<II',b,offset)
    assert size>=8
    if cmd==0x32: platforms.add(struct.unpack_from('<I',b,offset+8)[0])
    offset+=size
assert platforms=={2},platforms
PY
cp "$binary" "$out/"
sha256sum "$out/lab_dart_aot_consumer"
echo DART_CONSUMER_SOURCE_LINKED_IOS_ARM64_NO_DEVICE_EXECUTION > "$out/status.txt"
