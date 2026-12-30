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
case "$(uname -m)" in x86_64) host=x64 ;; aarch64) host=arm64 ;; *) exit 2 ;; esac
sdk="$work/isim-0.36.0-linux-x86_64/sdk"
clang="$src/flutter/buildtools/linux-$host/clang/bin"
python3 "$root/scripts/adapt-dart-consumer-locales.py" "$sdk" "$out/public-wide-locale.patch"
"$clang/clang++" -target arm64-apple-ios15.0 -isysroot "$sdk" -nostdinc++ -Werror -std=c++20 -c "$root/scripts/verify-dart-consumer-locales.cpp" -o "$out/locale-abi.o"
"$clang/llvm-objdump" --macho --private-headers "$out/locale-abi.o" | tee "$out/locale-abi-macho.txt"
grep -E 'platform[[:space:]]+ios' "$out/locale-abi-macho.txt"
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
# Resolve the genuine extra consumer dependencies (e.g. llvm_libc for libc++).
for i in $(seq 1 20); do
  dry_rc=0
  ninja -C out/ios_release -n lab_dart_aot_consumer > "$out/consumer-ninja-dry-$i.log" 2>&1 || dry_rc=$?
  tail -5 "$out/consumer-ninja-dry-$i.log"
  if [ "$dry_rc" = 0 ]; then break; fi
  if ! python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/consumer-ninja-dry-$i.log" "$work/source/DEPS"; then break; fi
done
ninja -C out/ios_release -t commands lab_dart_aot_consumer > "$out/ninja-commands.txt"
python3 "$root/scripts/gn-port-fetch-deps.py" "$src" "$out/ninja-commands.txt" "$work/source/DEPS" --scan-include-dirs | tee "$out/consumer-header-only-deps.txt"
python3 "$root/scripts/verify-dart-consumer-link-target.py" "$src/out/ios_release" "$clang/clang++" "$out/ninja-commands.txt" "$out/link-driver.txt"
rc=0
export NINJA_STATUS='[%f/%t %es] '
timeout --kill-after=15s 20m ninja -d keeprsp -k 1 -C out/ios_release lab_dart_aot_consumer 2>&1 | tee "$out/actual-link.log" || rc=$?
if [ -f out/ios_release/lab_dart_aot_consumer.rsp ]; then
  cp out/ios_release/lab_dart_aot_consumer.rsp "$out/"
fi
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
