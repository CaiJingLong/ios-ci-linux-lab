#!/usr/bin/env bash
# A pure Dart VM AOT fixture for the separate source-built runtime test.
set -euo pipefail
unset GH_TOKEN GITHUB_TOKEN
root="$(cd "$(dirname "$0")/.." && pwd)"
engine=95122026668d749d712dbdb069255e7385e5029f
case "$(uname -m)" in
  x86_64) host=x64; exe_sha=74d300a4c872ab6959624f0b5b458373f43f23af6dab1f3a852828c62aa09ef3 ;;
  aarch64) host=arm64; exe_sha=aaec613c8a01b71f95f54656ce65a816549fb25dd4442ca7bc5f8636ecfaa1b8 ;;
  *) exit 2 ;;
esac
tmp="${RUNNER_TEMP:?}/pure-dart-ios-aot"
out="$root/lab-output/pure-dart-ios-aot-$host"
compiler="$RUNNER_TEMP/arm64-aot-probe/gen_snapshot"
mkdir -p "$tmp" "$out"
exec > >(tee "$out/build.log") 2>&1
echo "$exe_sha  $compiler" | sha256sum -c
cp "$RUNNER_TEMP/arm64-aot-probe/manifest.json" "$out/compiler-manifest.json"
# Official exact Flutter engine host Dart SDK URL, from Flutter's own
# bin/internal/update_dart_sdk.sh. No proprietary Apple SDK.
sdk_url="https://storage.googleapis.com/flutter_infra_release/flutter/$engine/dart-sdk-linux-$host.zip"
curl -fLsS --retry 2 --max-time 300 "$sdk_url" -o "$tmp/dart-sdk.zip"
sha256sum "$tmp/dart-sdk.zip" | tee "$out/sdk-sha256.txt"
unzip -q "$tmp/dart-sdk.zip" -d "$tmp"
sdk="$tmp/dart-sdk"
"$sdk/bin/dart" --version 2>&1 | tee "$out/dart-version.txt"
grep -F '3.14.3' "$out/dart-version.txt"
"$compiler" --version | tee "$out/compiler-version.txt"
# Host source execution is only a reference for the expected result.
"$sdk/bin/dart" "$root/pure-dart-probe/main.dart"
echo PURE_DART_HOST_REFERENCE_PASS
kernel="$sdk/bin/snapshots/gen_kernel_aot.dart.snapshot"
platform="$sdk/lib/_internal/vm_platform_strong_product.dill"
test -s "$kernel" && test -s "$platform"
file "$kernel" "$sdk/bin/dartaotruntime"
# Exact standalone Dart AOT kernel frontend options used by
# dart-lang/sdk at a1c36d80 (pkg/dart2native/lib/dart2native.dart).
"$sdk/bin/dartaotruntime" "$kernel" --platform="$platform" \
  -Ddart.vm.product=true -Ddart.vm.asan=false -Ddart.vm.msan=false -Ddart.vm.tsan=false \
  --target-os=ios --aot --no-embed-sources --invocation-modes=compile \
  --verbosity=error --output="$out/probe.dill" "$root/pure-dart-probe/main.dart"
test -s "$out/probe.dill"
cd "$out"
"$compiler" --deterministic --snapshot_kind=app-aot-macho-dylib \
  --macho=PureDartSnapshot --macho-object=probe.o --macho-min-os-version=15.0 \
  --macho-install-name=@rpath/PureDartSnapshot.framework/PureDartSnapshot probe.dill
test -s PureDartSnapshot && test -s probe.o
python3 - <<'PY'
import struct
for name, kind in [('PureDartSnapshot', 6), ('probe.o', 1)]:
    b = open(name, 'rb').read()
    assert struct.unpack_from('<II', b) == (0xfeedfacf, 0x0100000c), name
    assert struct.unpack_from('<I', b, 12)[0] == kind, name
    off = 32
    platforms = set()
    for _ in range(struct.unpack_from('<I', b, 16)[0]):
        cmd, size = struct.unpack_from('<II', b, off)
        assert size >= 8
        if cmd == 0x32:
            platforms.add(struct.unpack_from('<I', b, off + 8)[0])
        off += size
    if kind == 6:
        assert platforms == {2}, platforms
    print(name, 'genuine ARM64 Mach-O, platforms', platforms)
PY
objdump="$(command -v llvm-objdump || command -v llvm-objdump-18 || true)"
if [ -z "$objdump" ]; then
  sudo apt-get update -qq
  sudo apt-get install -y --no-install-recommends llvm
  objdump="$(command -v llvm-objdump)"
fi
"$objdump" --macho --exports-trie PureDartSnapshot | tee exports.txt
for symbol in _kDartSnapshotText _kDartSnapshotData; do
  grep -E "(^|[[:space:]])$symbol([[:space:]]|$)" exports.txt
done
sha256sum PureDartSnapshot probe.o probe.dill
echo PURE_DART_IOS_AOT_PAYLOAD_VERIFIED_NOT_EXECUTED
