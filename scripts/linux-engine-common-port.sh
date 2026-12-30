#!/usr/bin/env bash
# Cross-compile the actual Darwin common framework's ObjC/C++ translation units
# using a Linux-host Clang and an explicitly adapted, incomplete open header set.
# This is a porting probe, NOT a full SDK or full Flutter.framework.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/engine-common-port"
out="$root/lab-output/engine-common-port"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
revision=95122026668d749d712dbdb069255e7385e5029f
gn_revision=81b24e01531ecf0eff12ec9359a555ec3944ec4e
case "$(uname -m)" in
  x86_64) cipd=linux-amd64; gn_sha=cd330cb4f4e0d8e5c82ca3a583798ea5337fd01308952dbe227c9dd8bc51d854 ;;
  aarch64) cipd=linux-arm64; gn_sha=778da809d9fdf636ffe3d2572cfa3590782a12a175f3374e303aec77cb339a32 ;;
  *) exit 2 ;;
esac
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends clang-20 llvm-20 lld-20 ninja-build
export PATH="/usr/lib/llvm-20/bin:$PATH"
clang --version
git init -q "$work/checkout"
git -C "$work/checkout" remote add origin https://github.com/flutter/flutter.git
git -C "$work/checkout" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin "$revision"
git -C "$work/checkout" sparse-checkout init --cone
git -C "$work/checkout" sparse-checkout set engine/src/flutter
git -C "$work/checkout" checkout --detach FETCH_HEAD
test "$(git -C "$work/checkout" rev-parse HEAD)" = "$revision"
printf '%s\n' "$revision" > "$out/source-revision.txt"
src="$work/checkout/engine/src"
# Public source/headers only. Never link the x86 simulator libraries.
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$work/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $work/isim.tar.gz" | sha256sum -c
tar -xzf "$work/isim.tar.gz" -C "$work" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/isim-0.36.0-linux-x86_64/sdk"
mkdir -p "$sdk/usr/include/sys"
if [ ! -f "$sdk/usr/include/sys/cdefs.h" ]; then printf '#include <_isim_cdefs.h>\n' > "$sdk/usr/include/sys/cdefs.h"; fi
un="$sdk/System/Library/Frameworks/UserNotifications.framework/Headers"
if [ ! -e "$un/UNUserNotificationCenter.h" ]; then printf '#import <UserNotifications/UserNotifications.h>\n' > "$un/UNUserNotificationCenter.h"; fi
# The upstream compatibility SDK deliberately hardcodes x86 simulator macros.
# Correct them explicitly to match Clang's ACTUAL arm64 iPhoneOS target;
# preserve the original and the patch to make this change auditable.
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.isim-original.h"
cat > "$sdk/usr/include/TargetConditionals.h" <<'HDR'
#pragma once
/* Lab arm64 iPhoneOS device target, not isim/x86 simulator. */
#if !defined(__APPLE__) || !defined(__aarch64__) || !defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__)
#error This header is only for actual arm64 iPhoneOS Clang targets.
#endif
#define TARGET_OS_MAC 1
#define TARGET_OS_IPHONE 1
#define TARGET_OS_IOS 1
#define TARGET_OS_OSX 0
#define TARGET_OS_TV 0
#define TARGET_OS_WATCH 0
#define TARGET_OS_VISION 0
#define TARGET_OS_MACCATALYST 0
#define TARGET_OS_SIMULATOR 0
#define TARGET_IPHONE_SIMULATOR 0
#define TARGET_CPU_X86_64 0
#define TARGET_CPU_ARM64 1
#define TARGET_RT_64_BIT 1
#define TARGET_OS_ISIM 0
HDR
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.device.h"
# Narrow declaration overlay. No runtime function definitions or dummy symbols.
# The declared CoreFoundation APIs and Objective-C selectors are public Apple APIs.
# Actual system implementations must be resolved on an iPhone.
overlay="$work/ios-public-api-overlay.h"
cat > "$overlay" <<'HDR'
#pragma once
#include <TargetConditionals.h>
#include <CoreFoundation/CoreFoundation.h>
typedef unsigned long long UInt64;
typedef signed long long SInt64;
typedef double Float64;
typedef const struct __CFNull *CFNullRef;
CF_ASSUME_NONNULL_BEGIN
CF_EXPORT const CFNullRef kCFNull;
CF_EXPORT CFDataRef CFDataCreateWithBytesNoCopy(CFAllocatorRef allocator, const UInt8 *bytes, CFIndex length, CFAllocatorRef bytesDeallocator) CF_RETURNS_RETAINED;
CF_EXPORT CFStringRef CFStringCreateFromExternalRepresentation(CFAllocatorRef alloc, CFDataRef data, CFStringEncoding encoding) CF_RETURNS_RETAINED;
CF_EXPORT CFIndex CFStringGetBytes(CFStringRef theString, CFRange range, CFStringEncoding encoding, UInt8 lossByte, Boolean isExternalRepresentation, UInt8 *buffer, CFIndex maxBufLen, CFIndex *usedBufLen);
typedef void (*CFDictionaryApplierFunction)(const void *key, const void *value, void *context);
CF_EXPORT void CFDictionaryApplyFunction(CFDictionaryRef theDict, CFDictionaryApplierFunction applier, void * _Nullable context);
CF_ASSUME_NONNULL_END
#ifdef __OBJC__
#import <Foundation/Foundation.h>
@interface NSURL (LabDevicePublicDeclarations)
@property (readonly, copy, nullable) NSURL *URLByDeletingLastPathComponent;
@end
@interface NSBundle (LabDevicePublicDeclarations)
+ (nullable NSBundle *)bundleWithURL:(NSURL * _Nonnull)url;
@property (readonly, copy, nullable) NSURL *privateFrameworksURL;
@end
#else
#ifndef nil
#define nil nullptr
#endif
#endif
HDR
cp "$overlay" "$out/public-declaration-overlay.h"
flags=(-target arm64-apple-ios15.0 -std=c++20 -DNDEBUG -DFLUTTER_FRAMEWORK=1 -fblocks -fno-exceptions -fno-stack-protector -isysroot "$sdk" -F"$sdk/System/Library/Frameworks" -I "$src" -I "$src/flutter" -I "$src/flutter/shell/platform/darwin/common/framework/Headers" -I "$src/flutter/shell/platform/darwin/ios/framework/Headers" -include "$overlay" -Werror)
echo '#include <TargetConditionals.h>' | clang -E -dM -x c -target arm64-apple-ios15.0 -isysroot "$sdk" - | grep -E 'TARGET_(OS|CPU|IPHONE)_' | sort | tee "$out/device-macros.txt"
grep -Fx '#define TARGET_OS_SIMULATOR 0' "$out/device-macros.txt"
grep -Fx '#define TARGET_CPU_ARM64 1' "$out/device-macros.txt"
common=flutter/shell/platform/darwin/common/framework/Source
files=("$common/FlutterBinaryMessengerRelay.mm" "$common/FlutterHourFormat.mm" "$common/FlutterChannels.mm" "$common/FlutterCodecs.mm" "$common/FlutterStandardCodec.mm" "$common/FlutterStandardCodecHelper.cc" "$common/FlutterNSBundleUtils.mm" flutter/fml/hex_codec.cc flutter/impeller/geometry/color.cc flutter/impeller/geometry/matrix.cc)
mkdir -p "$out/objects"
for rel in "${files[@]}"; do
  name="$(basename "$rel")"; name="${name%.*}"
  objc=(); [[ "$rel" == *.mm ]] && objc=(-fobjc-arc)
  rc=0
  clang "${flags[@]}" "${objc[@]}" -c "$src/$rel" -o "$out/objects/$name.o" > "$out/$name.log" 2>&1 || rc=$?
  cat "$out/$name.log"
  printf '%s\n' "$rc" > "$out/$name.exit"
  echo "PORT $name exit=$rc"
done
# Validate actual object binaries, then produce exact source list and static archive.
python3 - "$out" "$src" "${files[@]}" <<'PY'
import pathlib, sys, struct, json, hashlib
out,src=map(pathlib.Path,sys.argv[1:3]); results=[]
for path in sys.argv[3:]:
    name=pathlib.Path(path).stem
    rc=int((out/f'{name}.exit').read_text())
    record={'source':path,'exit':rc,'source_sha256':hashlib.sha256((src/path).read_bytes()).hexdigest()}
    if rc==0:
        b=(out/'objects'/f'{name}.o').read_bytes()
        assert struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c),name
        assert struct.unpack_from('<I',b,12)[0]==1
        off=32; platform=set()
        for _ in range(struct.unpack_from('<I',b,16)[0]):
            c,n=struct.unpack_from('<II',b,off); assert n>=8
            if c==0x32: platform.add(struct.unpack_from('<I',b,off+8)[0])
            off+=n
        assert platform=={2},(name,platform)
        record.update(object_sha256=hashlib.sha256(b).hexdigest(),platform='iPhoneOS arm64')
    results.append(record)
(out/'results.json').write_text(json.dumps(results,indent=2)+'\n')
print('DEVICE_MACROS_SOURCE_OBJECTS',sum(r['exit']==0 for r in results),'/',len(results))
PY
llvm-ar rcs "$out/libEngineDarwinCommonPort.a" "$out"/objects/*.o
llvm-ar t "$out/libEngineDarwinCommonPort.a" | tee "$out/archive-members.txt"
llvm-nm -g "$out/libEngineDarwinCommonPort.a" > "$out/archive-symbols.txt"
sha256sum "$out"/objects/*.o "$out/libEngineDarwinCommonPort.a" > "$out/SHA256SUMS"
# The original framework_common native sources all have to compile.
for f in FlutterHourFormat FlutterChannels FlutterCodecs FlutterStandardCodec FlutterStandardCodecHelper FlutterNSBundleUtils; do
  test "$(cat "$out/$f.exit")" = 0
done
echo SIX_NON_SWIFT_DARWIN_COMMON_OBJC_CPP_SOURCES_COMPILED_NOT_FULL_ENGINE
# FlutterBinaryMessengerRelay requires an actual Swift-compiler generated header.
# Explore Swift cross compilation separately, without synthesizing this header.
if command -v swiftc >/dev/null; then
  swiftc --version | tee "$out/swift-version.txt"
  swift_rc=0
  swiftc -target arm64-apple-ios15.0 -sdk "$sdk" -parse-as-library -emit-object \
    "$src/$common/Logger.swift" -o "$out/Logger.o" > "$out/swift-logger.log" 2>&1 || swift_rc=$?
  cat "$out/swift-logger.log"
  echo "$swift_rc" > "$out/swift-logger.exit"
  if [ "$swift_rc" = 0 ]; then file "$out/Logger.o"; fi
else
  echo "No Swift compiler installed on this runner" | tee "$out/swift-logger.log"
  echo 127 > "$out/swift-logger.exit"
fi
echo "Remaining upstream Swift-generated bridging header and full dependency graph are not verified."

