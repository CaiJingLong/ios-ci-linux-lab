#!/usr/bin/env bash
# Package an unsigned native iPhoneOS verifier with the exact generated MSL.
# No Apple SDK, precompiled metallib, system substitute or prebuilt Flutter engine.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="$RUNNER_TEMP/device-msl-verifier"
out="$root/lab-output/device-msl-verifier"
app="$work/Payload/MSLRuntimeVerifier.app"
mkdir -p "$work" "$out" "$app"
exec > >(tee "$out/build.log") 2>&1
test "$(uname -m)" = x86_64
# Prior reproducible source workflow must have completed all 64.
python3 - "$root/lab-output/engine-source-shaders" "$app" "$out" <<'PY'
import pathlib,re,json,sys,hashlib,collections,plistlib,shutil
source,app,out=map(pathlib.Path,sys.argv[1:])
base=source/'compiled'
results=json.loads((source/'shader-results.json').read_text())
assert len(results)==64 and all(x['result']=='PASS' for x in results)
files=sorted(base.rglob('*.metal'))
assert len(files)==64,len(files)
assert (source/'source-revision.txt').read_text().strip()=='95122026668d749d712dbdb069255e7385e5029f'
actual=[]; manifest=[]
for p in files:
    rel=p.relative_to(base)
    r=p.with_suffix('.json')
    refl=json.loads(r.read_text())
    entry=refl['entrypoint']
    assert re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',entry),entry
    stage={'.vert':1,'.frag':2,'.comp':3}[p.with_suffix('').suffix]
    data=p.read_bytes()
    text=data.decode('utf-8')
    assert 'metal_stdlib' in text and re.search(r'\b'+re.escape(entry)+r'\s*\(',text),rel
    digest=hashlib.sha256(data).hexdigest()
    actual.append(digest)
    dest=app/'Shaders'/rel
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(data)
    # Save original reflection so the exact expected entry/stage can be
    # inspected independently. No source rewriting.
    dest.with_suffix('.json').write_bytes(r.read_bytes())
    assert dest.read_bytes()==data
    manifest.append(dict(path=str(pathlib.Path('Shaders')/rel),entrypoint=entry,stage=stage,
                         msl_sha256=digest,reflection_sha256=hashlib.sha256(r.read_bytes()).hexdigest()))
# Counter (not set) ensures duplicate shader variants are accounted for.
assert collections.Counter(actual)==collections.Counter(x['msl_sha256'] for x in results)
# The real solid_fill pipeline descriptor uses a single vec2 position in
# attribute location 0 and a free vertex buffer slot 30 (verify not guessed).
v=base/'entity_shaders/shaders/solid_fill.vert.metal'
f=base/'entity_shaders/shaders/solid_fill.frag.metal'
assert v.is_file() and f.is_file()
inputs=json.loads(v.with_suffix('.json').read_text())['stage_inputs']
assert len(inputs)==1,inputs
i=inputs[0]
assert i['name']=='position' and i['location']==0 and i['type']['vec_size']==2 and i['type']['bit_width']==32,inputs
assert 'float2' in v.read_text() and re.search(r'\[\[\s*attribute\s*\(\s*0\s*\)\s*\]\]',v.read_text())
assert not re.search(r'\[\[\s*buffer\s*\(\s*30\s*\)',v.read_text())
(app/'MSLManifest.plist').write_bytes(plistlib.dumps(manifest))
(out/'shader-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
(out/'source-revision.txt').write_text((source/'source-revision.txt').read_text())
print('ALL 64 ORIGINAL GENERATED MSL BYTES + REFLECTION VERIFIED',collections.Counter(m['stage'] for m in manifest))
print('Exact solid_fill vertex input verified:',inputs)
PY
# Source-derived MSL originates from BSD-licensed engine sources. Retain
# the matching engine license notice in the app and delivery.
curl -fLsS --retry 2 --max-time 60 'https://raw.githubusercontent.com/flutter/flutter/95122026668d749d712dbdb069255e7385e5029f/engine/src/flutter/LICENSE' \
  -o "$app/FlutterEngine-LICENSE.txt"
cp "$app/FlutterEngine-LICENSE.txt" "$out/FlutterEngine-LICENSE.txt"

# Same narrow public ABI TAPI technique as the prior device test. No system
# code is included in the app. Actual iOS frameworks provide implementations.
sys="$work/imports"
python3 - "$sys" <<'PY'
import pathlib,sys
root=pathlib.Path(sys.argv[1])
def tbd(path,install,symbols=(),classes=()):
    path=root/path;path.parent.mkdir(parents=True,exist_ok=True)
    s="--- !tapi-tbd\ntbd-version: 4\ntargets: [ arm64-ios ]\ninstall-name: "+install+"\nexports:\n  - targets: [ arm64-ios ]\n"
    if symbols:s+="    symbols: [ "+", ".join(symbols)+" ]\n"
    if classes:s+="    objc-classes: [ "+", ".join(classes)+" ]\n"
    path.write_text(s+"...\n")
tbd("usr/lib/libSystem.tbd","/usr/lib/libSystem.B.dylib",
    ["dyld_stub_binder","_memset","_memcpy","_mach_absolute_time","_mach_timebase_info"])
tbd("usr/lib/libobjc.tbd","/usr/lib/libobjc.A.dylib",
    ["_objc_alloc","_objc_alloc_init","_objc_msgSend","_objc_msgSendSuper2","_objc_autoreleasePoolPush","_objc_autoreleasePoolPop",
     "_objc_retainAutoreleasedReturnValue","_objc_release","_objc_storeStrong","_objc_retain","_objc_autoreleaseReturnValue",
     "__objc_empty_cache","___objc_personality_v0","_objc_retainAutoreleaseReturnValue"],["NSObject"])
tbd("System/Library/Frameworks/Foundation.framework/Foundation.tbd","/System/Library/Frameworks/Foundation.framework/Foundation",
    ["_NSStringFromClass","_NSHomeDirectory"],["NSString","NSMutableString","NSArray","NSDictionary","NSNumber","NSError","NSBundle","NSThread"])
tbd("System/Library/Frameworks/CoreFoundation.framework/CoreFoundation.tbd","/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation",
    ["___CFConstantStringClassReference"])
tbd("System/Library/Frameworks/UIKit.framework/UIKit.tbd","/System/Library/Frameworks/UIKit.framework/UIKit",
    ["_UIApplicationMain"],["UIResponder","UIWindow","UIView","UIViewController","UITextView","UIColor","UIFont","UIDevice"])
tbd("System/Library/Frameworks/Metal.framework/Metal.tbd","/System/Library/Frameworks/Metal.framework/Metal",
    ["_MTLCreateSystemDefaultDevice"],["MTLRenderPipelineDescriptor","MTLVertexDescriptor"])
PY
clang -target arm64-apple-ios15.0 -fno-objc-arc -fno-stack-protector -Wall -Werror \
  -c "$root/device-msl-verifier/Runner.m" -o "$work/Runner.o"
llvm-nm -u "$work/Runner.o" | tee "$out/runner-undefined-imports.txt"
ld64.lld -arch arm64 -platform_version ios 15.0 15.0 -syslibroot "$sys" \
  -F"$sys/System/Library/Frameworks" -L"$sys/usr/lib" \
  -framework UIKit -framework Foundation -framework CoreFoundation -framework Metal \
  -lobjc -lSystem -e _main -o "$app/Runner" "$work/Runner.o"
llvm-objdump --macho --dylibs-used "$app/Runner" | tee "$out/runner-dylibs.txt"
grep -F '/System/Library/Frameworks/Metal.framework/Metal' "$out/runner-dylibs.txt"
! grep -F Flutter.framework "$out/runner-dylibs.txt"
python3 - "$app" <<'PY'
import pathlib,plistlib,sys,struct,json,hashlib
app=pathlib.Path(sys.argv[1])
plist=dict(CFBundleName='MSLRuntimeVerifier',CFBundleIdentifier='com.example.ioscilinuxlab.mslverifier',
           CFBundleExecutable='Runner',CFBundlePackageType='APPL',CFBundleVersion='1',
           CFBundleShortVersionString='1.0.0',CFBundleInfoDictionaryVersion='6.0',
           CFBundleSupportedPlatforms=['iPhoneOS'],MinimumOSVersion='15.0',
           CFBundleDisplayName='MSL Verifier',LSRequiresIPhoneOS=True,UIDeviceFamily=[1,2],
           UILaunchScreen={},UISupportedInterfaceOrientations=['UIInterfaceOrientationPortrait'],
           UIFileSharingEnabled=True,LSSupportsOpeningDocumentsInPlace=True,
           UIApplicationSceneManifest={'UIApplicationSupportsMultipleScenes':False,
                   'UISceneConfigurations':{'UIWindowSceneSessionRoleApplication':[{
                     'UISceneConfigurationName':'MSL Verify','UISceneClassName':'UIWindowScene',
                     'UISceneDelegateClassName':'LabSceneDelegate'}]}})
(app/'Info.plist').write_bytes(plistlib.dumps(plist))
p=app/'Runner';b=p.read_bytes()
assert struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c) and struct.unpack_from('<I',b,12)[0]==2
off=32;platforms=set()
for _ in range(struct.unpack_from('<I',b,16)[0]):
    cmd,n=struct.unpack_from('<II',b,off);assert n>=8
    if cmd==0x32:platforms.add(struct.unpack_from('<I',b,off+8)[0])
    off+=n
assert platforms=={2},platforms
p.chmod(0o755)
manifest=plistlib.loads((app/'MSLManifest.plist').read_bytes())
assert len(manifest)==64 and all(hashlib.sha256((app/m['path']).read_bytes()).hexdigest()==m['msl_sha256'] for m in manifest)
assert len(list(app.rglob('*.metal')))==64 and not list(app.rglob('*.metallib')) and not list(app.rglob('Flutter.framework'))
print('ARM64 iPhoneOS executable + 64 exact MSL resources, no metallib or engine')
PY
sha256sum "$app/Runner" "$app/MSLManifest.plist" | tee "$out/binary-manifest-sha256.txt"
tar -czf "$out/MSLRuntimeVerifier.app.tar.gz" -C "$work/Payload" MSLRuntimeVerifier.app
(cd "$work" && zip -qry "$out/MSLRuntimeVerifier-unsigned.ipa" Payload)
(cd "$out" && sha256sum MSLRuntimeVerifier.app.tar.gz MSLRuntimeVerifier-unsigned.ipa | tee SHA256SUMS)
cp "$root/scripts/sign-msl-runtime-verifier.sh" "$out/"
cp "$root/device-msl-verifier/README.md" "$out/README.md"
echo DEVICE_MSL_RUNTIME_VERIFICATION_APP_BUILT_UNSIGNED
