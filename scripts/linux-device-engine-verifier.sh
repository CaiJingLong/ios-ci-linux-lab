#!/usr/bin/env bash
# Compile and package an unsigned iPhoneOS test app. No proprietary SDK, no signing.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="$RUNNER_TEMP/device-source-engine-verifier"
out="$root/lab-output/device-engine-verifier"
mkdir -p "$work" "$out"
exec > >(tee "$out/build.log") 2>&1
revision=95122026668d749d712dbdb069255e7385e5029f
test "$(uname -m)" = x86_64
src="$work/source"
sourcepath=flutter/shell/platform/darwin/common/framework
mkdir -p "$src/$sourcepath/Source" "$src/$sourcepath/Headers"
for relpath in Source/FlutterHourFormat.mm Headers/FlutterHourFormat.h; do
  curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$revision/engine/src/$sourcepath/$relpath" \
    -o "$src/$sourcepath/$relpath"
done
echo "ec48cb7e3e5a9aae2ff1f9630241bc1887b47bedaa96f612b54477cda98fb896  $src/$sourcepath/Source/FlutterHourFormat.mm" | sha256sum -c
echo "43848b1528212ffe441493f22e0ecf362f49ff1a645557f3ae8d15422407b6b6  $src/$sourcepath/Headers/FlutterHourFormat.h" | sha256sum -c
printf '%s\n' "$revision" > "$out/engine-source-revision.txt"

# The same minimal public ABI declarations used by the earlier successful
# FlutterHourFormat probe. No TargetConditionals or system implementations.
mkdir -p "$work/abi/Foundation"
cat > "$work/abi/Foundation/Foundation.h" <<'OBJC'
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
+ (NSString*)dateFormatFromTemplate:(NSString*)templateString options:(NSUInteger)opts locale:(NSLocale*)locale;
@end
#endif
OBJC
clang -target arm64-apple-ios15.0 -fobjc-arc -fblocks -fno-exceptions -fno-stack-protector \
  -I"$work/abi" -I"$src" -Werror -c "$src/$sourcepath/Source/FlutterHourFormat.mm" -o "$work/FlutterHourFormat.o"
file "$work/FlutterHourFormat.o"
llvm-nm -u "$work/FlutterHourFormat.o" | tee "$out/component-undefined-imports.txt"

# TAPI v4 install names/import metadata only. App's executable/dylib resolve
# actual OS frameworks on iPhone; no fabricated functions and no undefined
# dynamic_lookup. The import declarations themselves are not shipped.
sys="$work/imports"
python3 - "$sys" <<'PY'
import pathlib,sys
root=pathlib.Path(sys.argv[1])
def tbd(path,install,symbols=(),classes=()):
    path=root/path
    path.parent.mkdir(parents=True,exist_ok=True)
    s="--- !tapi-tbd\ntbd-version: 4\ntargets: [ arm64-ios ]\ninstall-name: "+install+"\nexports:\n  - targets: [ arm64-ios ]\n"
    if symbols: s+="    symbols: [ "+", ".join(symbols)+" ]\n"
    if classes: s+="    objc-classes: [ "+", ".join(classes)+" ]\n"
    path.write_text(s+"...\n")
tbd("usr/lib/libSystem.tbd","/usr/lib/libSystem.B.dylib",
    ["dyld_stub_binder", "__Unwind_Resume", "_dlopen", "_dlerror", "_memset", "_memcpy"])
tbd("usr/lib/libc++abi.tbd","/usr/lib/libc++abi.dylib",["___gxx_personality_v0"])
tbd("usr/lib/libobjc.tbd","/usr/lib/libobjc.A.dylib",
    ["_objc_alloc", "_objc_alloc_init", "_objc_msgSend", "_objc_msgSendSuper2", "_objc_autoreleasePoolPush", "_objc_autoreleasePoolPop",
     "_objc_retainAutoreleasedReturnValue", "_objc_release", "_objc_storeStrong", "_objc_retain", "_objc_autoreleaseReturnValue",
     "__objc_empty_cache", "___objc_personality_v0", "_objc_retainAutoreleaseReturnValue"],["NSObject"])
tbd("System/Library/Frameworks/Foundation.framework/Foundation.tbd","/System/Library/Frameworks/Foundation.framework/Foundation",
    ["_NSStringFromClass","_NSClassFromString"],["NSData","NSString","NSMutableString","NSArray","NSError","NSBundle","NSURL","NSDateFormatter","NSLocale"])
tbd("System/Library/Frameworks/CoreFoundation.framework/CoreFoundation.tbd","/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation",
    ["___CFConstantStringClassReference"])
tbd("System/Library/Frameworks/UIKit.framework/UIKit.tbd","/System/Library/Frameworks/UIKit.framework/UIKit",
    ["_UIApplicationMain"],["UIResponder","UIWindow","UIView","UIViewController","UITextView","UIColor","UIFont","UIDevice"])
tbd("System/Library/Frameworks/Metal.framework/Metal.tbd","/System/Library/Frameworks/Metal.framework/Metal",
    ["_MTLCreateSystemDefaultDevice"])
PY

app="$work/Payload/EngineSourceProbe.app"
framework="$app/Frameworks/FlutterHourFormatProbe.framework"
mkdir -p "$framework"
flags=(-arch arm64 -platform_version ios 15.0 15.0 -syslibroot "$sys" -F"$sys/System/Library/Frameworks" -L"$sys/usr/lib")
ld64.lld -dylib "${flags[@]}" -framework Foundation -framework CoreFoundation -lobjc -lc++abi -lSystem \
  -install_name @rpath/FlutterHourFormatProbe.framework/FlutterHourFormatProbe \
  "$work/FlutterHourFormat.o" -o "$framework/FlutterHourFormatProbe"
llvm-objdump --macho --exports-trie "$framework/FlutterHourFormatProbe" | tee "$out/component-exports.txt"
grep -F '_OBJC_CLASS_$_FlutterHourFormat' "$out/component-exports.txt"
llvm-objdump --macho --dylibs-used "$framework/FlutterHourFormatProbe" | tee "$out/component-dylibs.txt"
clang -target arm64-apple-ios15.0 -fno-objc-arc -fno-stack-protector -Wall -Werror \
  -c "$root/device-engine-probe/Runner.m" -o "$work/Runner.o"
llvm-nm -u "$work/Runner.o" | tee "$out/runner-undefined-imports.txt"
ld64.lld "${flags[@]}" -framework UIKit -framework Foundation -framework CoreFoundation -framework Metal \
  -lobjc -lSystem -rpath @executable_path/Frameworks -e _main -o "$app/Runner" "$work/Runner.o"
llvm-objdump --macho --dylibs-used "$app/Runner" | tee "$out/runner-dylibs.txt"
! grep -q '@rpath/FlutterHourFormatProbe' "$out/runner-dylibs.txt" # independent runtime load
grep -F '/System/Library/Frameworks/Metal.framework/Metal' "$out/runner-dylibs.txt"

# Prior workflows reproduce genuine source-generated MSL and Scion candidates.
# Keep the exact pair of one real upstream shader, not any fabricated library.
rel=entity_shaders/shaders/solid_fill.vert
msl="$root/lab-output/engine-source-shaders/compiled/$rel.metal"
candidate="$root/lab-output/engine-scion-metal/experimental/$rel.candidate.metallib"
test -s "$msl" && test -s "$candidate"
cp "$msl" "$app/EngineShader.metal"
cp "$candidate" "$app/EngineCandidate.metallib"
python3 - "$app" "$root/lab-output/engine-scion-metal/results.json" "$out" <<'PY'
import pathlib,sys,hashlib,json,struct
app,results,out=map(pathlib.Path,sys.argv[1:])
p=app/'EngineCandidate.metallib'; b=p.read_bytes()
assert b[:4]==b'MTLB'
expected='entity_shaders/shaders/solid_fill.vert.metal'
item=next(x for x in json.loads(results.read_text()) if x['shader']==expected)
assert item['result']=='structural-container-and-bitcode-ok'
assert hashlib.sha256(b).hexdigest()==item['sha256']
assert b'metal_stdlib' in (app/'EngineShader.metal').read_bytes()
item['source_msl_sha256']=hashlib.sha256((app/'EngineShader.metal').read_bytes()).hexdigest()
(out/'shader-pair-provenance.json').write_text(json.dumps(item,indent=2)+'\n')
print('Exact source-derived shader and Scion MTLB copied; device validity NOT VERIFIED:',item)
PY

python3 - "$app" "$framework" <<'PY'
import pathlib,plistlib,sys,struct
app,fw=map(pathlib.Path,sys.argv[1:])
common=dict(CFBundleName='EngineSourceProbe',CFBundleIdentifier='com.example.ioscilinuxlab.engineprobe',
            CFBundleExecutable='Runner',CFBundlePackageType='APPL',CFBundleVersion='1',
            CFBundleShortVersionString='1.0.0',CFBundleInfoDictionaryVersion='6.0',
            CFBundleSupportedPlatforms=['iPhoneOS'],MinimumOSVersion='15.0')
common.update(CFBundleDisplayName='Engine Probe',LSRequiresIPhoneOS=True,UIDeviceFamily=[1,2],
              UILaunchScreen={},UISupportedInterfaceOrientations=['UIInterfaceOrientationPortrait'],
              UIApplicationSceneManifest={'UIApplicationSupportsMultipleScenes':False,
                  'UISceneConfigurations':{'UIWindowSceneSessionRoleApplication':[{
                      'UISceneConfigurationName':'Source Probe','UISceneClassName':'UIWindowScene',
                      'UISceneDelegateClassName':'LabSceneDelegate'}]}})
(app/'Info.plist').write_bytes(plistlib.dumps(common))
component=dict(CFBundleName='FlutterHourFormatProbe',CFBundleIdentifier='com.example.ioscilinuxlab.hourformat',
               CFBundleExecutable='FlutterHourFormatProbe',CFBundlePackageType='FMWK',
               CFBundleVersion='1',CFBundleShortVersionString='1.0',CFBundleInfoDictionaryVersion='6.0',
               CFBundleSupportedPlatforms=['iPhoneOS'],MinimumOSVersion='15.0')
(fw/'Info.plist').write_bytes(plistlib.dumps(component))
for p,kind in [(app/'Runner',2),(fw/'FlutterHourFormatProbe',6)]:
    b=p.read_bytes(); assert struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c),p
    assert struct.unpack_from('<I',b,12)[0]==kind,p
    off=32;platforms=set()
    for _ in range(struct.unpack_from('<I',b,16)[0]):
        cmd,n=struct.unpack_from('<II',b,off);assert n>=8
        if cmd==0x32:platforms.add(struct.unpack_from('<I',b,off+8)[0])
        off+=n
    assert platforms=={2},(p,platforms)
    p.chmod(0o755)
    print('Verified ARM64 iPhoneOS executable/dylib:',p)
PY
sha256sum "$app/Runner" "$framework/FlutterHourFormatProbe" "$app/EngineShader.metal" "$app/EngineCandidate.metallib" | tee "$out/binary-resource-sha256.txt"
tar -czf "$out/EngineSourceProbe.app.tar.gz" -C "$work/Payload" EngineSourceProbe.app
(cd "$work" && zip -qry "$out/EngineSourceProbe-unsigned.ipa" Payload)
(cd "$out" && sha256sum EngineSourceProbe.app.tar.gz EngineSourceProbe-unsigned.ipa > SHA256SUMS)
cp "$root/scripts/sign-engine-source-probe.sh" "$out/"
cp "$root/device-engine-probe/README.md" "$out/README.md"
echo DEVICE_SOURCE_VERIFICATION_APP_BUILT_UNSIGNED
