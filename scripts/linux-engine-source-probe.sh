#!/usr/bin/env bash
# Independent experiment: build Flutter Engine from its exact upstream source.
# No Apple SDK, no macOS VM/runner, no downloaded iOS Flutter.framework.
set -euo pipefail
mode="${1:?gn, shaders or native}"
root="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:?}/engine-source-$mode"
out="$root/lab-output/engine-source-$mode"
mkdir -p "$work" "$out"
exec > >(tee "$out/probe.log") 2>&1
revision=95122026668d749d712dbdb069255e7385e5029f
gn_revision=81b24e01531ecf0eff12ec9359a555ec3944ec4e
case "$(uname -m)" in
  x86_64) host=x64; cipd=linux-amd64
    gn_sha=cd330cb4f4e0d8e5c82ca3a583798ea5337fd01308952dbe227c9dd8bc51d854
    host_sha=bd60f5b3f8d6d3e63594e3a2f1346ac45b43ea58005e9d5b1f53bd117f466f16
    impeller_sha=6e4c6cccd112489dd25c3e2f3f6768ace08b5dc74389aea7d613aa96d50765b7 ;;
  aarch64) host=arm64; cipd=linux-arm64
    gn_sha=778da809d9fdf636ffe3d2572cfa3590782a12a175f3374e303aec77cb339a32
    host_sha=fc3a859ebc6e3edc5c861544af7fe1306e77fe939aeced0e619a0604fae7db4a
    impeller_sha=16a1a3260df61b71224eb64a06c74123dace237e5f12221babdcece16ead57f0 ;;
  *) exit 2 ;;
esac
printf 'Host: '; uname -a
df -h "$work"
src="$work/source"
mkdir -p "$src"
git -C "$src" init -q
git -C "$src" remote add origin https://github.com/flutter/flutter.git
git -C "$src" -c protocol.version=2 fetch --depth 1 --filter=blob:none origin "$revision"
git -C "$src" sparse-checkout init --cone
git -C "$src" sparse-checkout set engine/src/build engine/src/flutter/fml engine/src/flutter/impeller \
  engine/src/flutter/shell/platform/darwin engine/src/flutter/tools engine/scripts bin/internal
if [ "$mode" = native ]; then
  git -C "$src" sparse-checkout set engine/src/build engine/src/flutter engine/scripts bin/internal
fi
git -C "$src" checkout --detach FETCH_HEAD
test "$(git -C "$src" rev-parse HEAD)" = "$revision"
printf '%s\n' "$revision" > "$out/source-revision.txt"
src="$src/engine/src"
echo SOURCE_CHECKOUT_VERIFIED
# Run independent upstream operations and preserve their actual exit codes.
probe() {
  local name="$1"; shift
  local rc=0
  "$@" > "$out/$name.log" 2>&1 || rc=$?
  cat "$out/$name.log"
  printf '%s\n' "$rc" > "$out/$name.exit"
  printf 'PROBE %s exit=%s\n' "$name" "$rc"
}
case "$mode" in
gn)
  # Actual upstream SDK discovery (direct function call isolates it from
  # unrelated DEPS download/version failures); no fabricated SDK directories.
  probe sdk-discovery python3 - "$src/flutter/tools/gn" <<'PY'
import importlib.machinery, importlib.util, sys
loader=importlib.machinery.SourceFileLoader('flutter_gn',sys.argv[1])
spec=importlib.util.spec_from_loader(loader.name,loader)
module=importlib.util.module_from_spec(spec)
loader.exec_module(module)
print(module.setup_apple_sdks())
PY
  probe sdk-tool python3 "$src/build/mac/darwin_sdk.py" --print-paths
  curl -fLsS --retry 2 --max-time 120 \
    "https://chrome-infra-packages.appspot.com/dl/gn/gn/$cipd/+/git_revision:$gn_revision" \
    -o "$work/gn.zip"
  echo "$gn_sha  $work/gn.zip" | sha256sum -c
  unzip -p "$work/gn.zip" gn > "$work/gn"
  chmod 755 "$work/gn"
  "$work/gn" --version | tee "$out/gn-version.txt"
  grep -F 81b24e01531e "$out/gn-version.txt"
  cd "$src"
  # Use the exact GN binary and actual upstream .gn/BUILDCONFIG.gn; do not
  # override host_os, modify assertions, or pretend Linux is macOS. The
  # stock wrapper also needs a full gclient sync. Direct GN tests the actual
  # iOS toolchain before downloading multi-GB unrelated dependencies.
  probe gn-generation "$work/gn" gen out/ios_release --check \
    --args='target_os="ios" target_cpu="arm64" dart_target_arch="arm64" is_debug=false flutter_runtime_mode="release" use_ios_simulator=false ios_use_simulator=false buildtools_path="//flutter/buildtools" enable_unittests=false is_clang=true use_rbe=false'
  if [ "$(cat "$out/gn-generation.exit")" != 0 ]; then
    echo "FULL ENGINE BLOCKED BEFORE NINJA: actual upstream GN graph failed."
    exit 1
  fi
  # Do not claim success based on GN alone: require the actual target library.
  probe ninja-engine timeout 20m ninja -C out/ios_release flutter_framework
  test "$(cat "$out/ninja-engine.exit")" = 0
  test -s out/ios_release/Flutter.framework/Flutter
  file out/ios_release/Flutter.framework/Flutter
  python3 - out/ios_release/Flutter.framework/Flutter <<'PY'
import struct,sys
b=open(sys.argv[1],'rb').read(); assert struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c)
assert struct.unpack_from('<I',b,12)[0]==6; off=32; platforms=set()
for _ in range(struct.unpack_from('<I',b,16)[0]):
 c,n=struct.unpack_from('<II',b,off); assert n>=8
 if c==0x32: platforms.add(struct.unpack_from('<I',b,off+8)[0])
 off+=n
assert platforms=={2},platforms
PY
  tar -czf "$out/Flutter.framework.tar.gz" -C out/ios_release Flutter.framework
  echo FULL_FLUTTER_ENGINE_IOS_DEVICE_FRAMEWORK_BUILT_FROM_SOURCE
  ;;
shaders)
  # This is a matching official Linux *host compiler*, not a prebuilt iOS
  # engine. Compile the actual GLSL shader sources from the checkout.
  curl -fLsS --retry 2 --max-time 120 "https://storage.googleapis.com/flutter_infra_release/flutter/$revision/linux-$host/artifacts.zip" -o "$work/host.zip"
  echo "$host_sha  $work/host.zip" | sha256sum -c
  unzip -p "$work/host.zip" impellerc > "$work/impellerc"
  echo "$impeller_sha  $work/impellerc" | sha256sum -c
  chmod 755 "$work/impellerc"
  file "$work/impellerc"
  python3 - "$src/flutter/impeller" "$work/impellerc" "$out" <<'PY'
import pathlib, re, subprocess, concurrent.futures, sys, json, struct, hashlib
s,tool,out=map(pathlib.Path,sys.argv[1:])
text=(s/'entity/BUILD.gn').read_text()
blocks=re.findall(r'impeller_shaders\("([^"]+)"\) \{(.*?)\n\}',text,re.S)
jobs=[]
for name,block in blocks:
    flags=['--use-half-textures'] if 'use_half_textures = true' in block else []
    if 'require_framebuffer_fetch = true' in block: flags+=['--require-framebuffer-fetch']
    for shader in re.findall(r'"(shaders/[^"]+\.(?:frag|vert|comp))"',block):
        jobs.append((name,shader,flags))
assert len(jobs)==64, len(jobs)
def run(job):
    name,shader,flags=job
    original=s/'entity'/shader
    base=out/'compiled'/name/shader
    base.parent.mkdir(parents=True,exist_ok=True)
    args=[str(tool),'--metal-ios','--define=IMPELLER_TARGET_METAL','--define=IMPELLER_TARGET_METAL_IOS',
          f'--input={original}',f'--sl={base}.metal',f'--spirv={base}.spv',f'--reflection-json={base}.json',
          f'--include={s}/compiler/shader_lib',f'--include={s}/entity/shaders',
          f'--include={original.parent}','--verbose',*flags]
    p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    if p.returncode: return {'shader':shader,'result':'FAIL','diagnostic':p.stdout}
    msl=pathlib.Path(f'{base}.metal').read_bytes()
    spirv=pathlib.Path(f'{base}.spv').read_bytes()
    reflect=pathlib.Path(f'{base}.json').read_bytes()
    assert b'metal_stdlib' in msl and spirv[:4]==struct.pack('<I',0x07230203),shader
    json.loads(reflect)
    return {'shader':shader,'result':'PASS','msl_sha256':hashlib.sha256(msl).hexdigest(),
            'spirv_sha256':hashlib.sha256(spirv).hexdigest()}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    results=list(pool.map(run,jobs))
(out/'shader-results.json').write_text(json.dumps(results,indent=2)+'\n')
for r in results: print(r['result'],r['shader'],r.get('diagnostic',''))
passed=sum(r['result']=='PASS' for r in results)
print('IOS_METAL_SHADER_SOURCE_GENERATION:',passed,'/',len(results))
assert passed==len(results)
PY
  # Distinguish MSL source generation from Apple's final metallib compilation.
  cd "$src"
  first="$out/compiled/entity_shaders/shaders/solid_fill.vert.metal"
  probe metallib python3 flutter/impeller/tools/metal_library.py \
    --output "$out/entity-probe.metallib" --depfile "$out/entity-probe.d" \
    --metal-version=1.2 --platform=ios --source "$first"
  if [ "$(cat "$out/metallib.exit")" = 0 ]; then
    test -s "$out/entity-probe.metallib"
    echo REAL_METALLIB_CREATED
  else
    echo METALLIB_BLOCKED_NOT_COUNTED_AS_COMPLETE_ENGINE
  fi
  ;;
native)
  # Match the minimum Clang release required by the compatibility libc++.
  sudo apt-get install -y --no-install-recommends clang-20 llvm-20 lld-20
  export PATH="/usr/lib/llvm-20/bin:$PATH"
  clang --version
  ld64.lld --version
  # A separate source-level compatibility probe on real engine translation
  # units using an openly available compatibility header set. Only extract
  # headers from isim; do NOT use its x86 simulator dylibs or executable.
  curl -fLsS --retry 2 --max-time 180 \
    'https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz' \
    -o "$work/isim.tar.gz"
  echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $work/isim.tar.gz" | sha256sum -c
  tar -xzf "$work/isim.tar.gz" -C "$work" --wildcards \
    '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
  sdk="$work/isim-0.36.0-linux-x86_64/sdk"
  test -d "$sdk/System/Library/Frameworks/Foundation.framework/Headers"
  # Compatibility headers only. No system dylib use. Preserve exact errors.
  if [ ! -f "$sdk/usr/include/sys/cdefs.h" ] && [ -f "$sdk/usr/include/_isim_cdefs.h" ]; then
    mkdir -p "$sdk/usr/include/sys"
    printf '#include <_isim_cdefs.h>\n' > "$sdk/usr/include/sys/cdefs.h"
  fi
  un="$sdk/System/Library/Frameworks/UserNotifications.framework/Headers"
  if [ ! -e "$un/UNUserNotificationCenter.h" ] && grep -q "interface UNUserNotificationCenter" "$un/UserNotifications.h"; then
    printf '#import <UserNotifications/UserNotifications.h>\n' > "$un/UNUserNotificationCenter.h"
  fi
  flags=(-target arm64-apple-ios15.0 -std=c++20 -fblocks -fno-exceptions -fno-stack-protector \
    -isysroot "$sdk" -F"$sdk/System/Library/Frameworks" -I "$src" -I "$src/flutter" 
    -I "$src/flutter/shell/platform/darwin/common/framework/Headers" 
    -I "$src/flutter/shell/platform/darwin/ios/framework/Headers" -Werror)
  files=(
    flutter/shell/platform/darwin/common/framework/Source/FlutterHourFormat.mm
    flutter/shell/platform/darwin/common/framework/Source/FlutterChannels.mm
    flutter/shell/platform/darwin/common/framework/Source/FlutterCodecs.mm
    flutter/shell/platform/darwin/common/framework/Source/FlutterStandardCodec.mm
    flutter/shell/platform/darwin/common/framework/Source/FlutterStandardCodecHelper.cc
    flutter/shell/platform/darwin/common/framework/Source/FlutterNSBundleUtils.mm
    flutter/fml/hex_codec.cc
    flutter/impeller/geometry/color.cc
    flutter/impeller/geometry/matrix.cc
    flutter/shell/platform/darwin/ios/framework/Source/FlutterDartProject.mm
    flutter/shell/platform/darwin/ios/framework/Source/FlutterAppDelegate.mm
    flutter/shell/platform/darwin/ios/framework/Source/FlutterEngine.mm
  )
  for file in "${files[@]}"; do
    name="$(basename "$file")"; name="${name%.*}"
    objcflags=(); [[ "$file" == *.mm ]] && objcflags=(-fobjc-arc)
    probe "compat-$name" clang "${flags[@]}" "${objcflags[@]}" -c "$src/$file" -o "$out/compat-$name.o"
    if [ "$(cat "$out/compat-$name.exit")" = 0 ]; then file "$out/compat-$name.o"; fi
  done

  python3 - "$out" <<'PY'
import pathlib,sys,struct
out=pathlib.Path(sys.argv[1]); objs=list(out.glob('compat-*.o'))
for obj in objs:
 b=obj.read_bytes();assert struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c),obj
 assert struct.unpack_from('<I',b,12)[0]==1;off=32;platforms=set()
 for _ in range(struct.unpack_from('<I',b,16)[0]):
  c,n=struct.unpack_from('<II',b,off);assert n>=8
  if c==0x32:platforms.add(struct.unpack_from('<I',b,off+8)[0])
  off+=n
 assert platforms=={2},(obj,platforms)
 print('COMPAT_SOURCE_IPHONEOS_ARM64',obj.name)
print('COMPAT_SOURCE_OBJECT_COUNT',len(objs))
PY
  if compgen -G "$out/compat-*.o" >/dev/null; then
    llvm-ar rcs "$out/libFlutterEngineSourceComponents.a" "$out"/compat-*.o
    llvm-ar t "$out/libFlutterEngineSourceComponents.a"
    sha256sum "$out"/compat-*.o "$out/libFlutterEngineSourceComponents.a"
  fi

  # Independently compile one unchanged real engine source with our own narrow
  # ABI declarations for documented Foundation methods. No implementations,
  # and no substitutions for Flutter code. This tests how far the previous
  # device-runner approach generalizes. This dylib is only a single class.
  abi="$work/abi"; mkdir -p "$abi/Foundation"
  cat > "$abi/Foundation/Foundation.h" <<'OBJC'
#ifndef LAB_PUBLIC_FOUNDATION_ABI_H
#define LAB_PUBLIC_FOUNDATION_ABI_H
typedef bool BOOL;
typedef unsigned long NSUInteger;
typedef long NSInteger;
typedef struct _NSRange { NSUInteger location; NSUInteger length; } NSRange;
#define NSNotFound ((NSInteger)0x7fffffffffffffffL)
__attribute__((objc_root_class)) @interface NSObject
@end
@interface NSString : NSObject
- (NSRange)rangeOfString:(NSString*)string;
@end
@interface NSLocale : NSObject
+ (NSLocale*)currentLocale;
@end
@interface NSDateFormatter : NSObject
+ (NSString*)dateFormatFromTemplate:(NSString*)templateString
                            options:(NSUInteger)opts locale:(NSLocale*)locale;
@end
#endif
OBJC
  original="$src/flutter/shell/platform/darwin/common/framework/Source/FlutterHourFormat.mm"
  clang -target arm64-apple-ios15.0 -fobjc-arc -fblocks -fno-exceptions -fno-stack-protector \
    -I"$abi" -I"$src" -Werror -c "$original" -o "$out/FlutterHourFormat.o"
  file "$out/FlutterHourFormat.o"
  llvm-nm -u "$out/FlutterHourFormat.o" | tee "$out/native-imports.txt"
  llvm-ar rcs "$out/libFlutterHourFormatProbe.a" "$out/FlutterHourFormat.o"
  python3 - "$out/FlutterHourFormat.o" <<'PY'
import struct,sys
b=open(sys.argv[1],'rb').read();assert struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c)
assert struct.unpack_from('<I',b,12)[0]==1;off=32; platforms=set()
for _ in range(struct.unpack_from('<I',b,16)[0]):
 c,n=struct.unpack_from('<II',b,off);assert n>=8
 if c==0x32:platforms.add(struct.unpack_from('<I',b,off+8)[0])
 off+=n
assert platforms=={2},platforms
print('UNMODIFIED FLUTTER ENGINE SOURCE -> ARM64 IPHONEOS OBJECT')
PY
  llvm-nm "$out/FlutterHourFormat.o" | grep 'FlutterHourFormat'
  echo "PARTIAL NATIVE SOURCE OBJECT AND STATIC ARCHIVE VERIFIED; not Flutter.framework"

  # Link only this exact source component using ordinary TAPI *import* metadata.
  # The dylib resolves real iOS libraries on a real device, not fake bodies.
  sys="$work/imports"; mkdir -p "$sys/usr/lib" "$sys/System/Library/Frameworks/Foundation.framework" "$sys/System/Library/Frameworks/CoreFoundation.framework"
  cat > "$sys/usr/lib/libSystem.tbd" <<'TBD'
--- !tapi-tbd
tbd-version: 4
targets: [ arm64-ios ]
install-name: /usr/lib/libSystem.B.dylib
exports:
  - targets: [ arm64-ios ]
    symbols: [ dyld_stub_binder, __Unwind_Resume ]
...
TBD
  cat > "$sys/usr/lib/libc++abi.tbd" <<'TBD'
--- !tapi-tbd
tbd-version: 4
targets: [ arm64-ios ]
install-name: /usr/lib/libc++abi.dylib
exports:
  - targets: [ arm64-ios ]
    symbols: [ ___gxx_personality_v0 ]
...
TBD
  cat > "$sys/usr/lib/libobjc.tbd" <<'TBD'
--- !tapi-tbd
tbd-version: 4
targets: [ arm64-ios ]
install-name: /usr/lib/libobjc.A.dylib
exports:
  - targets: [ arm64-ios ]
    symbols: [ _objc_msgSend, _objc_retainAutoreleasedReturnValue, _objc_release, _objc_storeStrong, _objc_retain, _objc_autoreleaseReturnValue, __objc_empty_cache, ___objc_personality_v0, _objc_retainAutoreleaseReturnValue ]
    objc-classes: [ NSObject ]
...
TBD
  cat > "$sys/System/Library/Frameworks/Foundation.framework/Foundation.tbd" <<'TBD'
--- !tapi-tbd
tbd-version: 4
targets: [ arm64-ios ]
install-name: /System/Library/Frameworks/Foundation.framework/Foundation
exports:
  - targets: [ arm64-ios ]
    objc-classes: [ NSDateFormatter, NSLocale, NSString ]
...
TBD
  cat > "$sys/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation.tbd" <<'TBD'
--- !tapi-tbd
tbd-version: 4
targets: [ arm64-ios ]
install-name: /System/Library/Frameworks/CoreFoundation.framework/CoreFoundation
exports:
  - targets: [ arm64-ios ]
    symbols: [ ___CFConstantStringClassReference ]
...
TBD
  probe native-link ld64.lld -dylib -arch arm64 -platform_version ios 15.0 15.0 \
    -syslibroot "$sys" -F"$sys/System/Library/Frameworks" -L"$sys/usr/lib" \
    -framework Foundation -framework CoreFoundation -lobjc -lc++abi -lSystem \
    -install_name @rpath/libFlutterHourFormatProbe.dylib \
    "$out/FlutterHourFormat.o" -o "$out/libFlutterHourFormatProbe.dylib"
  if [ "$(cat "$out/native-link.exit")" = 0 ]; then
    file "$out/libFlutterHourFormatProbe.dylib"
    llvm-objdump --macho --private-headers "$out/libFlutterHourFormatProbe.dylib" > "$out/component-load-commands.txt"
    llvm-objdump --macho --dylibs-used "$out/libFlutterHourFormatProbe.dylib" | tee "$out/component-dylibs.txt"
    llvm-objdump --macho --exports-trie "$out/libFlutterHourFormatProbe.dylib" | tee "$out/component-exports.txt"
    grep -F 'FlutterHourFormat' "$out/component-exports.txt"
    echo PARTIAL_ENGINE_SOURCE_COMPONENT_DYLIB_LINKED_NOT_FULL_ENGINE
  fi
  ;;
*) exit 2 ;;
esac
