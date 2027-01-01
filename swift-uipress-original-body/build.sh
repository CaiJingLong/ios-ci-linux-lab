#!/usr/bin/env bash
set -euo pipefail
out="$GITHUB_WORKSPACE/lab-output/engine-3479-uipress-launch-swift"; tmp="$RUNNER_TEMP/swift-source-probe"; mkdir -p "$out" "$tmp" "$tmp/gnupg"; chmod 700 "$tmp/gnupg"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18332821458" > "$out/prior-artifact.json"
jq -e '.id==18332821458 and .expired==false and .workflow_run.id==52970997053 and .digest=="sha256:b1f407f1ddf307411cebe73e7483ca5afb124162d6cb4760e122b67ffc6127d6"' "$out/prior-artifact.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18332821458/zip" > "$tmp/prior.zip"
echo "b1f407f1ddf307411cebe73e7483ca5afb124162d6cb4760e122b67ffc6127d6  $tmp/prior.zip" | sha256sum -c
# Keep original artifact path for compiler serialized references; source module and
# PCM are restored EXACTLY, never rebuilt in this continuation.
prior="$GITHUB_WORKSPACE/lab-output/swift-public-stdlib-ios-source"; mkdir -p "$prior"
unzip -q "$tmp/prior.zip" -d "$prior"
echo "ab8426fcadce430ca5424c15d396211b905f6411d7c4dd2ab0ac8c45e801401f  $prior/core-target/Swift.swiftmodule" | sha256sum -c
echo "97bbcce247942297ce77df6a80e308b5e09a7fe0bbe5d8df3d487de685a9769a  $prior/shims/SwiftShims.pcm" | sha256sum -c
cp "$prior"/{summary.json,toolchain-sha256.txt} "$out/"
echo "Reuse exact actual public target Swift module; no recompile."
unset GH_TOKEN GITHUB_TOKEN
pin=51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2
git clone --depth 1 --branch swift-6.4.3-RELEASE https://github.com/swiftlang/swift.git "$tmp/source"
test "$(git -C "$tmp/source" rev-parse HEAD)" = "$pin"
version=6.4.3; tarname="swift-$version-RELEASE-ubuntu24.04.tar.gz"; url="https://download.swift.org/swift-$version-release/ubuntu2404/swift-$version-RELEASE/$tarname"; tool="$tmp/toolchain"; mkdir -p "$tool"; cd "$tmp"
curl -fSL --retry 2 --max-time 300 "$url" -o "$tarname"
wanted="$(cut -d' ' -f1 "$prior/toolchain-sha256.txt")"
test "${#wanted}" = 64
echo "$wanted  $tarname" | sha256sum -c
# The prior exact archive digest was independently checked against the pinned Swift.org release signature.
tar -xzf "$tarname" -C "$tool" --strip-components=1; rm "$tarname"
clang="$tool/usr/bin/clang"; clangresource="$("$clang" -print-resource-dir)"; resource="$tmp/target-resource"; shims="$tmp/source/stdlib/public/SwiftShims/swift/shims"
mkdir -p "$resource"; ln -s "$clangresource" "$resource/clang"; ln -s "$shims" "$resource/shims"
# Public compatible C headers (not an Apple SDK). Use only usr/include,
# exact public Apple OSS objc4 root class API overrides any matching headers.
compat="$tmp/compat";mkdir -p "$compat" "$out/public-objc4/objc" "$out/source"
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o "$tmp/isim.tar.gz"
echo "d8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  $tmp/isim.tar.gz" | sha256sum -c
tar -xzf "$tmp/isim.tar.gz" -C "$compat" --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$compat/isim-0.36.0-linux-x86_64/sdk"
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.original.h"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys,re
p=pathlib.Path(sys.argv[1]);s=p.read_text()
for name,v in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
 s,n=re.subn(r'(?m)^#define '+name+r' [01]$',f'#define {name} {v}',s);assert n==1,name
p.write_text(s)
PY
cp "$sdk/usr/include/TargetConditionals.h" "$out/TargetConditionals.device.h"
avail="$tmp/availability-oss";git init -q "$avail";git -C "$avail" remote add origin https://github.com/apple-oss-distributions/AvailabilityVersions.git
timeout 90 git -C "$avail" fetch --depth 1 origin 149b1777f3e8c2133042d8e188f72e3adf6a7110
git -C "$avail" checkout --detach FETCH_HEAD
test "$(git -C "$avail" rev-parse HEAD)" = 149b1777f3e8c2133042d8e188f72e3adf6a7110
python3 "$avail/availability" --preprocess "$avail/availability" "$tmp/availability-generated"
for name in AvailabilityVersions.h AvailabilityMacros.h; do
 python3 "$tmp/availability-generated" --preprocess "$avail/templates/$name" "$out/$name"
 test -s "$out/$name"
 if ! test -e "$sdk/usr/include/$name"; then cp "$out/$name" "$sdk/usr/include/$name"; fi
done
objc=fb265098298302243cd7eeaa1f63f0ba7786dd9a
while read -r file blob; do
 curl -fLsS --retry 2 --max-time 45 "https://raw.githubusercontent.com/apple-oss-distributions/objc4/$objc/runtime/$file" -o "$out/public-objc4/objc/$file"
 test "$(git hash-object "$out/public-objc4/objc/$file")" = "$blob"
done <<'PINS'
NSObject.h e987410a3105df21eb8c2164102f731d45958a9c
objc.h bed8b9d8bc4c23326e613ec64f3d572e03695052
NSObjCRuntime.h 12976ab7314d23bdf2536dfa585e854c44f09931
objc-api.h 8cfd1e1230f9b3a09d76f47ba8e3445a008179f6
PINS
curl -fLsS --retry 2 --max-time 45 "https://raw.githubusercontent.com/apple-oss-distributions/objc4/$objc/APPLE_LICENSE" -o "$out/public-objc4/APPLE_LICENSE"
test "$(git hash-object "$out/public-objc4/APPLE_LICENSE")" = fe81a60cae982c042a69f97623b427666c455093

engine=89c39edfdfae2949f6806e4a315c0c08522238b7
curl -fLsS --retry 2 --max-time 45 "https://raw.githubusercontent.com/flutter/flutter/$engine/engine/src/flutter/shell/platform/darwin/ios/framework/Source/UIPressProxy.swift" -o "$out/source/UIPressProxy.swift"
test "$(git hash-object "$out/source/UIPressProxy.swift")" = 6b0810f9951807dcae8244cf6c82f7c7fc74f135
curl -fLsS --retry 2 --max-time 45 "https://raw.githubusercontent.com/flutter/flutter/$engine/engine/src/flutter/LICENSE" -o "$out/source/UPSTREAM-FLUTTER-LICENSE"
test "$(git hash-object "$out/source/UPSTREAM-FLUTTER-LICENSE")" = c6823b81eb845db89cee59cbbc7ee0b0b63d86ec
mkdir -p "$tmp/isim-public-source/UIKit" "$tmp/isim-public-source/Foundation"
while read -r file blob; do
 curl -fLsS --retry 2 --max-time 45 "https://raw.githubusercontent.com/kolabs-dev/isim/v0.36.0/isim/sdk-src/Frameworks/$file" -o "$tmp/isim-public-source/$file"
 test "$(git hash-object "$tmp/isim-public-source/$file")" = "$blob"
done <<'PINS'
UIKit/UIEvent.h 1c90b22d6fc22ced86a6c857f6fd577c86b1a6ff
UIKit/UIKeyCommand.h 04f9183d37514d0daa79fb23eeab1fa7cfd9ea27
Foundation/NSCoder.h ab42b89167481c7e418a5225cc9b21e6a2936913
Foundation/NSObjCRuntime.h a98c735c51a431d1dbfbb83a50f9c08049a2ae30
PINS
python3 "$GITHUB_WORKSPACE/swift-uipress-original-body/build.py" "$prior" "$tool" "$resource" "$clangresource" "$shims" "$sdk/usr/include" "$tmp/isim-public-source" "$out"

# Consumer-only recheck with the same genuine public compatibility headers
# and unmodified compiler-generated old Swift header, as prior current probe.
if test -s "$out/InternalFlutterSwift.uipress-generated.h"; then
 c="$out/uip-consumer";mkdir -p "$c"
 cat >"$c/ConsumerPublicBridge.h" <<'HEADER'
#import <Foundation/Foundation.h>
#import <UIKit/UIEvent.h>
#import <UIKit/UIKeyCommand.h>
HEADER
 printf '%s\n' 'module FlutterUIPressPublicBridge { requires objc header "ConsumerPublicBridge.h" export * }' > "$c/module.modulemap"
 cat > "$c/Consumer.m" <<'SOURCE'
#import "InternalFlutterSwift.uipress-generated.h"
FlutterUIPressProxy *makeProxy(UIPress *press, UIEvent *event) {
  return [[FlutterUIPressProxy alloc] initWithPress:press event:event];
}
void verifyProperties(FlutterUIPressProxy *proxy) {
  UIPressPhase phase=proxy.phase; UIEventType type=proxy.type;
  UIKey *key=proxy.key; NSTimeInterval stamp=proxy.timestamp;
  (void)phase; (void)type; (void)key; (void)stamp;
}
SOURCE
 set +e
 "$clang" -target arm64-apple-ios15.0 -isysroot "$sdk" -fobjc-arc -fblocks -fmodules "-fmodule-map-file=$c/module.modulemap" "-fmodules-cache-path=$tmp/uip-modern-consumer-modules" -I "$out" -I "$c" -c "$c/Consumer.m" -o "$c/Consumer.o" >"$c/consumer.log" 2>&1
 ec=$?
 set -e
 echo "OLD_UIPRESS_PUBLIC_CONSUMER_EXIT=$ec";tail -n 40 "$c/consumer.log"
 python3 - "$c" "$out" "$ec" <<'PY'
import pathlib,sys,json,hashlib,struct
c,out=map(pathlib.Path,sys.argv[1:3]);ec=int(sys.argv[3]);m={"consumer_exit":ec,"compiler_generated_header_unmodified":True,"canonical_credit":0}
if ec==0:
 b=(c/"Consumer.o").read_bytes()
 assert struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c) and struct.unpack_from('<I',b,12)[0]==1
 off=32;platform=[]
 for _ in range(struct.unpack_from('<I',b,16)[0]):
  cmd,n=struct.unpack_from('<II',b,off);assert n>=8 and off+n<=len(b)
  if cmd==0x32:platform.append(struct.unpack_from('<II',b,off+8))
  off+=n
 assert platform==[(2,0xf0000)]
 assert b"_OBJC_CLASS_$_FlutterUIPressProxy\0" in b
 for s in ("initWithPress:event:","phase","key","type","timestamp"):assert s.encode()+b'\0' in b
 m.update(native_sha256=hashlib.sha256(b).hexdigest(),native_bytes=len(b))
m["generated_header_sha256"]=hashlib.sha256((out/"InternalFlutterSwift.uipress-generated.h").read_bytes()).hexdigest()
(c/"summary.json").write_text(json.dumps(m,indent=2)+"\n")
PY
fi

# Second independent exact old Swift source-port using the same compiler setup.
mkdir -p "$out/launch/source"
for spec in 'ios/framework/Source/LaunchEngine.swift LaunchEngine.swift b6038a16e59cb4afb93e6ac8825735ae1ca7ff8d' 'ios/framework/Headers/FlutterEngine.h FlutterEngine.h bd037196e1097651ea65eed9153646cc16922e4f' 'common/framework/Headers/FlutterDartProject.h FlutterDartProject.h c1fd8db5053b82b9e474daff07b30aa3e144f21b'; do
 read -r path name blob <<< "$spec"
 curl -fLsS --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$engine/engine/src/flutter/shell/platform/darwin/$path" -o "$out/launch/source/$name"
 test "$(git hash-object "$out/launch/source/$name")" = "$blob"
done
python3 "$GITHUB_WORKSPACE/swift-uipress-original-body/launch.py" "$prior" "$tool" "$resource" "$clangresource" "$shims" "$sdk/usr/include" "$out/public-objc4" "$out/launch"
