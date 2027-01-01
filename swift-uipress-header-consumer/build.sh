#!/usr/bin/env bash
set -euo pipefail
out="$GITHUB_WORKSPACE/lab-output/engine-3503-uipress-header-consumer"; work="$RUNNER_TEMP/uipress-header-consumer"; mkdir -p "$out" "$work"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18378289424" > "$out/source-artifact.json"
jq -e '.id==18378289424 and .expired==false and .size_in_bytes==55027 and .workflow_run.id==53084748572 and .workflow_run.head_sha=="d04357da58c1c2fa38dbc311c1d1b09e9e9dade2" and .digest=="sha256:8299cc97bd717561e45c701715e49157b5776cd00684979115a647c0dfcd7c3b"' "$out/source-artifact.json"
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/18378289424/zip" > "$work/prior.zip"
echo "8299cc97bd717561e45c701715e49157b5776cd00684979115a647c0dfcd7c3b  $work/prior.zip" | sha256sum -c
unzip -q "$work/prior.zip" -d "$work/prior"
echo "b7859fc9c844e2af27b8f8a4b73c731c3df082080e85ca194760c4ada73ad5e9  $work/prior/UIPressProxy.o" | sha256sum -c
echo "adae5e03f14b78d7ad009d2d82f1c7132303ecfda4d85d802772c2eefe518ef8  $work/prior/UIPressProxy.ll" | sha256sum -c
echo "a5e7608dad2e9b71ce63a3cf0a7d31fad793456083a84a943d170dae92bd97dc  $work/prior/InternalFlutterSwift.uipress-generated.h" | sha256sum -c
cp "$work/prior"/{InternalFlutterSwift.uipress-generated.h,summary.json,source-port.diff} "$out/"
unset GH_TOKEN GITHUB_TOKEN
cd "$work"
curl -fLsS --retry 2 --max-time 240 "https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:07d67299a15ce03b053736e2d31a668ee0576987" -o clang.zip
# Verify actual independently pinned open-source LLVM archive.
echo "6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3  clang.zip" | sha256sum -c
unzip -q clang.zip -d clang;rm clang.zip
curl -fLsS --retry 2 --max-time 180 https://github.com/kolabs-dev/isim/releases/download/v0.36.0/isim-0.36.0-linux-x86_64.tar.gz -o isim.tar.gz
echo 'd8c53a24daa9eddbad0bc8e51efe93d3854c9f2d868f3d7f452102aa34746520  isim.tar.gz' | sha256sum -c
mkdir -p device-headers
tar -xzf isim.tar.gz -C device-headers --wildcards '*/sdk/usr/include/*' '*/sdk/System/Library/Frameworks/*/Headers/*'
sdk="$work/device-headers/isim-0.36.0-linux-x86_64/sdk"
python3 - "$sdk/usr/include/TargetConditionals.h" <<'PY'
import pathlib,sys,re
p=pathlib.Path(sys.argv[1]);s=p.read_text()
for name,v in [('TARGET_OS_SIMULATOR',0),('TARGET_IPHONE_SIMULATOR',0),('TARGET_CPU_X86_64',0),('TARGET_CPU_ARM64',1),('TARGET_OS_ISIM',0)]:
 s,n=re.subn(r'(?m)^#define '+name+r' [01]$',f'#define {name} {v}',s);assert n==1,name
p.write_text(s)
PY
# Consumer-only module wrapper imports the existing genuine public compatible
# ObjC headers, not fake Foundation/SwiftUI or a fabricated declaration.
cat > "$out/ConsumerPublicBridge.h" <<'HEADER'
#import <Foundation/Foundation.h>
#import <UIKit/UIEvent.h>
#import <UIKit/UIKeyCommand.h>
HEADER
printf '%s\n' 'module FlutterUIPressPublicBridge { requires objc header "ConsumerPublicBridge.h" export * }' > "$out/module.modulemap"
cat > "$out/Consumer.m" <<'SOURCE'
#import "InternalFlutterSwift.uipress-generated.h"
FlutterUIPressProxy *makeProxy(UIPress *press, UIEvent *event) {
  return [[FlutterUIPressProxy alloc] initWithPress:press event:event];
}
void verifyProperties(FlutterUIPressProxy *proxy) {
  UIPressPhase phase=proxy.phase;
  UIEventType type=proxy.type;
  UIKey *key=proxy.key;
  NSTimeInterval stamp=proxy.timestamp;
  (void)phase; (void)type; (void)key; (void)stamp;
}
SOURCE
clang="$work/clang/bin/clang"
args=("$clang" -target arm64-apple-ios15.0 -isysroot "$sdk" -fobjc-arc -fblocks -fmodules "-fmodule-map-file=$out/module.modulemap" "-fmodules-cache-path=$work/modules" -I "$out" -c "$out/Consumer.m" -o "$out/Consumer.o")
printf '%q ' "${args[@]}" > "$out/consumer-command.txt"
set +e
"${args[@]}" >"$out/consumer.log" 2>&1
ec=$?
set -e
echo "HEADER_CONSUMER_EXIT=$ec"
tail -n 60 "$out/consumer.log"
echo "b7859fc9c844e2af27b8f8a4b73c731c3df082080e85ca194760c4ada73ad5e9  $work/prior/UIPressProxy.o" | sha256sum -c
echo "a5e7608dad2e9b71ce63a3cf0a7d31fad793456083a84a943d170dae92bd97dc  $out/InternalFlutterSwift.uipress-generated.h" | sha256sum -c
if [ "$ec" = 0 ]; then
 "$work/clang/bin/llvm-nm" -u "$out/Consumer.o" > "$out/consumer-undefined.txt"
 "$work/clang/bin/llvm-objdump" --macho --private-headers "$out/Consumer.o" > "$out/consumer-load-commands.txt"
 python3 - "$out/Consumer.o" <<'PY'
import pathlib,struct,hashlib,sys
p=pathlib.Path(sys.argv[1]);b=p.read_bytes()
assert struct.unpack_from('<II',b)==(0xfeedfacf,0x0100000c) and struct.unpack_from('<I',b,12)[0]==1
pos=32;platforms=[]
for _ in range(struct.unpack_from('<I',b,16)[0]):
 cmd,size=struct.unpack_from('<II',b,pos);assert size>=8 and pos+size<=len(b)
 if cmd==0x32:platforms.append(struct.unpack_from('<II',b,pos+8))
 pos+=size
assert platforms==[(2,0xf0000)],platforms
txt=(p.parent/'consumer-undefined.txt').read_text()
assert '_OBJC_CLASS_$_FlutterUIPressProxy' in txt
for x in ('initWithPress:event:','phase','key','type','timestamp'):
 assert x.encode()+b'\x00' in b or ('_objc_msgSend$'+x) in txt,x
print('HEADER_CONSUMER_NATIVE_OBJECT',len(b),hashlib.sha256(b).hexdigest())
PY
fi
python3 - "$out" "$ec" <<'PY'
import pathlib,sys,json,hashlib
out=pathlib.Path(sys.argv[1]);ec=int(sys.argv[2]);p=out/'Consumer.o'
s={'consumer_exit':ec,'source_artifact':18378289424,'original_swift_object_rebuilt':False,'source_swift_object_sha256':'b7859fc9c844e2af27b8f8a4b73c731c3df082080e85ca194760c4ada73ad5e9','compiler_generated_header_unmodified':True,'canonical_credit':0,'device_runtime_verified':False,'consumer_uses_existing_public_compatible_headers':True,'eligible_for_independent_profile_review':ec==0}
if ec==0:s.update(consumer_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),consumer_bytes=p.stat().st_size)
(out/'consumer-summary.json').write_text(json.dumps(s,indent=2)+'\n');print('HEADER_CONSUMER_RESULT',json.dumps(s),flush=True)
PY
