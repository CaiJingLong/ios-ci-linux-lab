#!/usr/bin/env bash
set -euo pipefail
case "${1:-}" in
  simulator) target="arm64-apple-ios15.0-simulator"; expected_platform=7 ;;
  device) target="arm64-apple-ios15.0"; expected_platform=2 ;;
  *) echo "Specify simulator or device" >&2; exit 2 ;;
esac
variant="$1"
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
out="$root/lab-output/arm64-$variant"
mkdir -p "$out"
exec > >(tee "$out/probe.log") 2>&1
printf 'Host: '; uname -m
test "$(uname -m)" = x86_64
clang --version

# First demonstrate target code generation and linkage without Foundation,
# UIKit, Flutter, or any device SDK. This is a control, NOT an app.
printf 'int main(void) { return 0; }\n' > "$out/Bare.c"
clang -target "$target" -fuse-ld=lld -nostdlib -Wl,-e,_main "$out/Bare.c" -o "$out/Bare"
file "$out/Bare"
llvm-objdump --macho --private-headers "$out/Bare"
echo ARM64_FREESTANDING_LINK_PASS

# The existing experimental SDK is open-source, built for x86_64 simulator.
# Do not generate artificial stubs or fake ARM implementations.
source "$root/scripts/compat-setup.sh"
adapt_headers
if [ "$variant" = device ]; then
  curl -fLsS --retry 2 --max-time 180 'https://storage.googleapis.com/flutter_infra_release/flutter/9cd60c2018612c4602571f959abc20236181c996/ios-release/artifacts.zip' -o "$tmp/flutter-ios-release.zip"
  echo "69d2c232122b01ddd8ea1eadd9234b29c71341413c4ee8865275838df053a6dc  $tmp/flutter-ios-release.zip" | sha256sum --check
  unzip -q "$tmp/flutter-ios-release.zip" 'Flutter.xcframework/ios-arm64/Flutter.framework/*' -d "$tmp/device-flutter"
  unzip -q "$tmp/flutter-ios-release.zip" gen_snapshot_arm64 -d "$tmp/official-aot"
  file "$tmp/official-aot/gen_snapshot_arm64"
  llvm-lipo -info "$tmp/official-aot/gen_snapshot_arm64" || true
  frameworks="$tmp/device-flutter/Flutter.xcframework/ios-arm64"
fi

# Inspect/verify the real official engine slice. Preserve the unchanged
# arm64 slice, rather than retagging simulator code as device code.
real_engine="$frameworks/Flutter.framework/Flutter"
test -s "$real_engine"
file "$real_engine"
llvm-lipo -info "$real_engine"
if [ "$variant" = simulator ]; then
  llvm-lipo "$real_engine" -thin arm64 -output "$tmp/engine-arm64"
else
  cp "$real_engine" "$tmp/engine-arm64"
fi
file "$tmp/engine-arm64"
llvm-objdump --macho --private-headers "$tmp/engine-arm64" > "$out/official-engine-headers.txt"
python3 - "$tmp/engine-arm64" "$expected_platform" <<'PY'
import struct, sys
data = open(sys.argv[1], 'rb').read()
assert struct.unpack_from('<I', data, 0)[0] == 0xfeedfacf
assert struct.unpack_from('<I', data, 4)[0] == 0x0100000c, 'Not arm64'
assert struct.unpack_from('<I', data, 12)[0] == 6, 'Not MH_DYLIB'
ncmds = struct.unpack_from('<I', data, 16)[0]
off = 32
platforms = set()
for i in range(ncmds):
    cmd, size = struct.unpack_from('<II', data, off)
    if cmd == 0x32:
        platforms.add(struct.unpack_from('<I', data, off + 8)[0])
    assert size >= 8
    off += size
assert platforms == {int(sys.argv[2])}, platforms
print('Official engine ARM64 platform:', platforms)
PY
echo OFFICIAL_ARM64_FLUTTER_ENGINE_SLICE_VERIFIED

# Headers are real Flutter plus isim's existing compatibility declarations.
# The system SDK implementation is NOT an Apple device SDK.
common=(-target "$target" -isysroot "$sdk" -F "$sdk/System/Library/Frameworks" -F "$frameworks" -fblocks -fobjc-arc -Wall -Werror -include "$root/flutter-app/compat-headers.h")
clang "${common[@]}" -c "$root/flutter-plugin/LabPlugin.m" -o "$out/LabPlugin.o"
clang "${common[@]}" -DLAB_WITH_PLUGIN -c "$root/flutter-app/Runner.m" -o "$out/Runner.o"
for obj in "$out/LabPlugin.o" "$out/Runner.o"; do
  file "$obj"
  llvm-objdump --macho --private-headers "$obj"
  python3 - "$obj" "$expected_platform" <<'PY'
import struct, sys
data=open(sys.argv[1], 'rb').read()
assert struct.unpack_from('<III', data, 0)[:2] == (0xfeedfacf, 0x0100000c)
assert struct.unpack_from('<I', data, 12)[0] == 1
off=32; platforms=set()
for i in range(struct.unpack_from('<I', data, 16)[0]):
    cmd,size=struct.unpack_from('<II', data, off)
    if cmd == 0x32:
        platforms.add(struct.unpack_from('<I', data, off+8)[0])
    assert size>=8
    off += size
assert platforms == {int(sys.argv[2])}, platforms
PY
done
echo ARM64_NATIVE_FLUTTER_OBJECTS_COMPILED

# Real linkage. A successful object compile does not establish runnable
# app linkage; the available SDK dylibs are x86_64. Do not suppress any
# undefined-symbol or target/platform errors. Keep failed job red.
for framework in Foundation UIKit; do
  find "$sdk/System/Library/Frameworks/$framework.framework" -maxdepth 2 -type f -name "$framework" -exec file {} \;
done
clang -target "$target" -isysroot "$sdk" -fuse-ld=lld \
  "$out/Runner.o" "$out/LabPlugin.o" -F "$frameworks" -F "$sdk/System/Library/Frameworks" \
  -framework Flutter -framework UIKit -framework Foundation \
  -Wl,-rpath,@executable_path/Frameworks -o "$out/Runner"
test -s "$out/Runner"
file "$out/Runner"
llvm-objdump --macho --private-headers "$out/Runner"
echo ARM64_NATIVE_FLUTTER_RUNNER_LINKED
