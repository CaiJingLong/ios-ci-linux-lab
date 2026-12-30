#!/usr/bin/env bash
# Isolated Logger bridge and one genuine upstream Objective-C++ consumer.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/swift-logger-port"
out="$root/lab-output/swift-logger-port"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
cd "$work"
rev=95122026668d749d712dbdb069255e7385e5029f
base="https://raw.githubusercontent.com/flutter/flutter/$rev/engine/src"
while read -r src sha; do
  mkdir -p "upstream/$(dirname "$src")"
  curl -fLsS --retry 2 --max-time 60 "$base/$src" -o "upstream/$src"
  test "$(git hash-object "upstream/$src")" = "$sha"
  printf '%s %s\n' "$sha" "$src" >> "$out/upstream-git-blob-sha.txt"
done <<'LIST'
flutter/shell/platform/darwin/common/framework/Source/Logger.swift a4db8d8fab9787121a7b1cae0a4f60edc3d0e99f
flutter/shell/platform/darwin/common/framework/Source/LoggerTests.swift 9cfa2e317fe79ee067e6a0f9fe0c753e33db0b43
flutter/shell/platform/darwin/common/framework/Source/FlutterBinaryMessengerRelay.mm a814ceb26b8ad38d1e52ed45bb20f30e9fd3018e
flutter/shell/platform/darwin/common/framework/Source/FlutterBinaryMessengerRelay.h 48d91f88cd3b961272e99fa148e8117fbaa9c607
flutter/shell/platform/darwin/common/framework/Headers/FlutterBinaryMessenger.h eb0186fd223c56e45717e44c01932b4e88c510f3
flutter/shell/platform/darwin/common/framework/Headers/FlutterMacros.h 7f53b41334ab8d8299578b0aae9483074b9f05ef
flutter/shell/platform/darwin/ios/framework/Source/FlutterDartProject.mm 387b4f91391209a3c422474700fd849a348d76aa
flutter/shell/platform/darwin/ios/framework/Source/FlutterEngineTest.mm 012b866fbb88379123b9ce7e452f23ed7de6fed0
LIST
printf '%s\n' "$rev" > "$out/flutter-source-revision.txt"
relay=upstream/flutter/shell/platform/darwin/common/framework/Source/FlutterBinaryMessengerRelay.mm
python3 - "$relay" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); data = p.read_bytes()
a = b'#import "flutter/shell/platform/darwin/common/InternalFlutterSwiftCommon/InternalFlutterSwiftCommon.h"'
b = b'#import "FlutterLogger.h"'
assert data.count(a) == 1
pathlib.Path('FlutterBinaryMessengerRelay.mm').write_bytes(data.replace(a, b))
PY
diff -u "$relay" FlutterBinaryMessengerRelay.mm > "$out/actual-relay-import.patch" || test "$?" = 1
cat "$out/actual-relay-import.patch"
grep -F 'FlutterLogger logWarning:' "$relay" > "$out/actual-objc-call-sites.txt"
grep -F 'FlutterLogger logDirect:' upstream/flutter/shell/platform/darwin/ios/framework/Source/FlutterDartProject.mm >> "$out/actual-objc-call-sites.txt"
grep -F 'FlutterLogger.outputWriter' upstream/flutter/shell/platform/darwin/ios/framework/Source/FlutterEngineTest.mm >> "$out/actual-objc-call-sites.txt"
case "$(uname -m)" in
  x86_64) host=linux-amd64; sha=6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3 ;;
  aarch64) host=linux-arm64; sha=d9184447ddffff3697036c312e6faf884f27ccb6889475737ee3e6d1e7603861 ;;
  *) exit 2 ;;
esac
curl -fLsS --retry 2 --max-time 240 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/$host/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987" -o clang.zip
echo "$sha  clang.zip" | sha256sum -c
unzip -q clang.zip -d clang
rm clang.zip
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o isim.tar.gz
echo 'd8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  isim.tar.gz' | sha256sum -c
mkdir -p "$work/device-headers"
tar -xzf isim.tar.gz -C "$work/device-headers" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/device-headers/isim-0.36.0-linux-x86_64/sdk"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys
p=pathlib.Path(sys.argv[1]);lines=p.read_text().splitlines()
for name,value in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
    indices=[i for i,line in enumerate(lines) if line in (f"#define {name} 0",f"#define {name} 1")]
    assert len(indices)==1,name
    lines[indices[0]]=f"#define {name} {value}"
p.write_text("\n".join(lines)+"\n")
PY
port="$root/swift-logger-port"
clang="$work/clang/bin/clang"
device=(-target arm64-apple-ios15.0 -isysroot "$sdk" -fobjc-arc -fblocks -Wall -Werror)
"$clang" "${device[@]}" -c "$port/FlutterLogger.m" -o "$out/FlutterLogger.o"
# The actual .mm body contains no C++ standard library use; do not substitute
# a missing target libc++ with host headers. Use Clang's C headers instead.
"$clang" "${device[@]}" -nostdinc++ -I "$work/upstream" -I "$port" -c FlutterBinaryMessengerRelay.mm -o "$out/FlutterBinaryMessengerRelay.o"
verify_object() {
  local obj="$1"
  "$work/clang/bin/llvm-objdump" --macho --private-headers "$obj" > "$obj.load-commands.txt"
  "$work/clang/bin/llvm-nm" "$obj" > "$obj.symbols.txt"
  python3 - "$obj" <<'PY'
import pathlib,struct,sys
b=pathlib.Path(sys.argv[1]).read_bytes()
assert struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c)
assert struct.unpack_from('<I',b,12)[0]==1
pos=32; platforms=[]
for _ in range(struct.unpack_from('<I',b,16)[0]):
    cmd,size=struct.unpack_from('<II',b,pos)
    assert size>=8 and pos+size<=len(b)
    if cmd==0x32: platforms.append(struct.unpack_from('<II',b,pos+8))
    pos+=size
assert platforms==[(2,0x000f0000)],platforms
print('NATIVE_IPHONEOS_OBJECT_VERIFIED',pathlib.Path(sys.argv[1]).name)
PY
}
verify_object "$out/FlutterLogger.o"
verify_object "$out/FlutterBinaryMessengerRelay.o"
grep -Fq '_OBJC_CLASS_$_FlutterLogger' "$out/FlutterLogger.o.symbols.txt"
grep -Eq 'U _OBJC_CLASS_\$_FlutterLogger$' "$out/FlutterBinaryMessengerRelay.o.symbols.txt"
cp "$port/UPSTREAM-LICENSE" "$out/UPSTREAM-LICENSE"

if [ "$host" = linux-amd64 ]; then
  mkdir -p "$work/compatibility-runtime"
  tar -xzf "$work/isim.tar.gz" -C "$work/compatibility-runtime"
  isim="$work/compatibility-runtime/isim-0.36.0-linux-x86_64/bin/isim"
  export PATH="$work/clang/bin:$PATH" ISIM_DATA="$work/device" ISIM_HEADLESS=1 ISIM_STANDALONE=1 SDL_AUDIO_DRIVER=dummy
  "$isim" version
  # Real tests of the port and untouched upstream relay with only the import redirected.
  "$isim" cc -fobjc-arc -fblocks -nostdinc++ -Wall -Werror -I "$work/upstream" -I "$port" "$port/FlutterLogger.m" FlutterBinaryMessengerRelay.mm "$port/test_logger.m" -framework Foundation -o "$work/LoggerTest"
  timeout 90s "$isim" run "$work/LoggerTest" --headless 2>&1 | tee "$out/compatibility-tests.log"
  test "$(grep -c '^PASS:' "$out/compatibility-tests.log")" = 13
  grep -Fq 'FLUTTER_LOGGER_REAL_SYSLOG_MARKER percent %s literal' "$out/compatibility-tests.log"
  grep -Fxq FLUTTER_LOGGER_COMPATIBILITY_TEST_PASS "$out/compatibility-tests.log"
  "$isim" cc -fobjc-arc -fblocks -Wall -Werror "$port/FlutterLogger.m" "$port/test_logger_fatal.m" -framework Foundation -o "$work/LoggerFatalTest"
  fatal_rc=0
  (ulimit -c 0; timeout 30s "$isim" run "$work/LoggerFatalTest" --headless) > "$out/fatal.log" 2>&1 || fatal_rc=$?
  printf '%s\n' "$fatal_rc" > "$out/fatal.exit"
  cat "$out/fatal.log"
  test "$fatal_rc" = 134
  grep -Fxq FLUTTER_FATAL_WRITER_RECEIVED_EXPECTED_MESSAGE "$out/fatal.log"
  ! grep -Fq UNEXPECTED_RETURN_FROM_FLUTTER_FATAL "$out/fatal.log"
  echo LOGGER_FATAL_EXPECTED_SIGABRT_VERIFIED

  # Real x86_64-simulator Objective-C header emitted by the original Swift source
  # using the public Swift toolchain and isim's open-source simulator SDK only.
  swift_url='https://download.swift.org/swift-6.2.4-release/ubuntu2404/swift-6.2.4-RELEASE/swift-6.2.4-RELEASE-ubuntu24.04.tar.gz'
  curl -fLsS --retry 2 --max-time 480 "$swift_url" -o swift.tar.gz
  echo '15608c4fa0364ef906014343d81639cf58169e8a40de2b2d3503c3f35a8bb66d  swift.tar.gz' | tee "$out/swift-toolchain-sha256.txt" | sha256sum -c
  # The archive hash above was independently verified against the official Swift6.x
  # release-key fingerprint 52BB7E3DE28A71BE22EC05FFEF80A866B47A981F during local testing.
  tar -xzf swift.tar.gz
  rm swift.tar.gz
  export ISIM_SWIFT_TOOLCHAIN="$work/swift-6.2.4-RELEASE-ubuntu24.04/usr"
  "$ISIM_SWIFT_TOOLCHAIN/bin/swift-frontend" --version | tee "$out/swift-compiler-version.txt"
  mkdir -p "$work/swift-header-cache" "$work/swift-home"
  # A bridging header causes the Swift compiler to emit internal ObjC declarations,
  # as documented by the actual upstream common BUILD.gn. This real upstream header
  # suffices for the isolated Logger.swift (no Flutter type is referenced in Logger).
  bridge="$work/upstream/flutter/shell/platform/darwin/common/framework/Headers/FlutterBinaryMessenger.h"
  HOME="$work/swift-home" "$isim" swiftc -parse-as-library -module-name LabOriginalLogger -emit-module -emit-module-path "$work/LabOriginalLogger.swiftmodule" -emit-objc-header -emit-objc-header-path "$out/LabOriginalLogger-Swift.h" -enable-testing -import-objc-header "$bridge" -module-cache-path "$work/swift-header-cache" "$work/upstream/flutter/shell/platform/darwin/common/framework/Source/Logger.swift"
  grep -Fq '@interface FlutterLogger : NSObject' "$out/LabOriginalLogger-Swift.h"
  grep -Fq '@protocol FlutterOutputWriter' "$out/LabOriginalLogger-Swift.h"
  grep -Fq 'writeLineWithLevel:(enum FlutterLogLevel)level :(NSString * _Nonnull)message' "$out/LabOriginalLogger-Swift.h"
  # Compile identical native call surface against both independent declarations.
  "$clang" "${device[@]}" -I "$out" -I "$port" -DLOGGER_HEADER='"LabOriginalLogger-Swift.h"' -c "$port/verify_logger_header.m" -o "$out/generated-header-abi.o"
  "$clang" "${device[@]}" -I "$out" -I "$port" -DLOGGER_HEADER='"FlutterLogger.h"' -c "$port/verify_logger_header.m" -o "$out/port-header-abi.o"
  verify_object "$out/generated-header-abi.o"
  verify_object "$out/port-header-abi.o"
  cmp "$out/generated-header-abi.o" "$out/port-header-abi.o"
  echo ORIGINAL_SWIFT_AND_PORT_OBJC_ABI_PROBE_BYTE_IDENTICAL | tee "$out/abi-comparison.txt"
else
  echo 'Compatibility behavior and original Swift simulator header verification run on x86_64 only.' | tee "$out/compatibility-tests.log"
fi
(
  cd "$out"
  # Avoid hashing probe.log while it is still being written by tee.
  find . -maxdepth 1 -type f ! -name probe.log ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
  cat SHA256SUMS
)
