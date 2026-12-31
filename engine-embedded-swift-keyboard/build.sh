#!/usr/bin/env bash
set -euo pipefail
out="$PWD/lab-output/embedded-swift-keyboard"; mkdir -p "$out/source" "$out/probes"
rev=95122026668d749d712dbdb069255e7385e5029f
tmp="$RUNNER_TEMP/embedded-swift-keyboard"; mkdir -p "$tmp/sdk" "$tmp/gnupg"; chmod 700 "$tmp/gnupg"
printf '%s\n' "$rev" > "$out/engine-revision.txt"
uname -a | tee "$out/host.txt"
# Only public Swift.org Linux compiler; no Apple platform SDK is downloaded.
version=6.4.3
tarname="swift-$version-RELEASE-ubuntu24.04.tar.gz"
url="https://download.swift.org/swift-$version-release/ubuntu2404/swift-$version-RELEASE/$tarname"
cd "$tmp"
curl -fSL --retry 2 --max-time 240 "$url" -o "$tarname"
curl -fSL --retry 2 --max-time 60 "$url.sig" -o "$tarname.sig"
# The documented swift.org key URL returned HTML on the runner. Use the
# project's documented Ubuntu keyserver, pinning its 40-digit fingerprint.
curl -fSL --retry 2 --max-time 60 'https://keyserver.ubuntu.com/pks/lookup?op=get&search=0x52BB7E3DE28A71BE22EC05FFEF80A866B47A981F' -o release.asc
gpg --batch --homedir "$tmp/gnupg" --import release.asc
gpg --homedir "$tmp/gnupg" --with-colons --fingerprint 52BB7E3DE28A71BE22EC05FFEF80A866B47A981F | grep -F '52BB7E3DE28A71BE22EC05FFEF80A866B47A981F'
gpg --batch --homedir "$tmp/gnupg" --status-fd 1 --verify "$tarname.sig" "$tarname" > "$out/toolchain-signature.txt" 2>&1
grep -q '52BB7E3DE28A71BE22EC05FFEF80A866B47A981F' "$out/toolchain-signature.txt"
grep -q 'VALIDSIG' "$out/toolchain-signature.txt"
sha256sum "$tarname" > "$out/toolchain-sha256.txt"
tar -xzf "$tarname" -C "$tmp/sdk" --strip-components=1
swiftc="$tmp/sdk/usr/bin/swiftc"
"$swiftc" --version | tee "$out/swift-version.txt"
find "$tmp/sdk/usr/lib/swift" -type f \( -name '*.swiftmodule' -o -name '*.swiftinterface' -o -name 'libswift_Concurrency.a' \) -printf '%P\n' | sort > "$out/toolchain-modules.txt"
grep -E '/(arm64-apple|aarch64-none-none|aarch64-unknown-none)' "$out/toolchain-modules.txt" || true

root="$GITHUB_WORKSPACE/engine-embedded-swift-keyboard"
cd "$out"
srcpath=engine/src/flutter/shell/platform/darwin/ios/framework/Source
curl -fsSL --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$rev/$srcpath/KeyboardInsetManager.swift" -o source/KeyboardInsetManager.swift
curl -fsSL --retry 2 --max-time 60 "https://raw.githubusercontent.com/flutter/flutter/$rev/$srcpath/FlutterViewControllerTest.mm" -o source/FlutterViewControllerTest.mm
test "$(git hash-object source/KeyboardInsetManager.swift)" = f21fd8df6b9b5ff8a6780a88e448f98f562f4f4c
test "$(git hash-object source/FlutterViewControllerTest.mm)" = 61d2d5ae655483512ae803b5d6c3d5921e144597
printf 'f21fd8df6b9b5ff8a6780a88e448f98f562f4f4c KeyboardInsetManager.swift\n61d2d5ae655483512ae803b5d6c3d5921e144597 FlutterViewControllerTest.mm\n' > source-manifest.verified
cp "$root/"{KeyboardPolicy.swift,main.swift,PolicyConsumer.c} probes/
sha256sum probes/* > probe-sha256.txt

"$swiftc" -O probes/KeyboardPolicy.swift probes/main.swift -o "$tmp/host-tests" > host-swift-compile.log 2>&1 || { cat host-swift-compile.log; exit 1; }
"$tmp/host-tests" | tee host-swift-results.log
"$swiftc" -O -parse-as-library -module-name KeyboardPolicy -emit-object probes/KeyboardPolicy.swift -o "$tmp/HostPolicy.o"
clang -DHOST_TEST -O2 -c probes/PolicyConsumer.c -o "$tmp/HostConsumer.o"
"$swiftc" "$tmp/HostPolicy.o" "$tmp/HostConsumer.o" -lm -o "$tmp/host-c-tests" > host-c-compile.log 2>&1 || { cat host-c-compile.log; exit 1; }
"$tmp/host-c-tests" | tee host-c-results.log
# Genuine iPhoneOS18 minimum, same public embedded Swift compiler as prior run.
"$swiftc" -v -target arm64-apple-ios18.0 -O -parse-as-library -enable-experimental-feature Embedded -wmo -module-name KeyboardPolicy -emit-object probes/KeyboardPolicy.swift -o KeyboardPolicy.o > device-swift-compile.log 2>&1 || { cat device-swift-compile.log; exit 1; }
clang -target arm64-apple-ios18.0 -ffreestanding -fno-builtin -fno-stack-protector -O2 -c probes/PolicyConsumer.c -o PolicyConsumer.o
file KeyboardPolicy.o PolicyConsumer.o
linker="$(command -v ld64.lld || true)"
if [[ -z "$linker" ]]; then
  for p in /usr/lib/llvm-*/bin/ld64.lld /usr/local/swift/usr/bin/ld64.lld; do
    if [[ -x "$p" ]]; then linker="$p"; break; fi
  done
fi
test -n "$linker"
"$linker" --version | tee ld64-version.txt
set +e
"$linker" -arch arm64 -dylib -platform_version ios 18.0 18.0 -install_name @rpath/libFlutterKeyboardPolicy.dylib \
 -dead_strip -exported_symbol _flutter_native_keyboard_policy_probe -undefined error PolicyConsumer.o KeyboardPolicy.o \
 -o libFlutterKeyboardPolicy.dylib > strict-link.log 2>&1
rc=$?
set -e
echo "$rc" > strict-link.exit
cat strict-link.log
if [[ "$rc" != 0 ]]; then rm -f libFlutterKeyboardPolicy.dylib; fi
python3 - <<'PY'
import json,struct,hashlib
from pathlib import Path
def inspect(p):
 b=p.read_bytes()
 _,cpu,subtype,ft,n,sz,flags,_=struct.unpack_from('<8I',b)
 assert cpu==0x100000c and b[:4]==b'\xcf\xfa\xed\xfe'
 out=dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),cpu=hex(cpu),filetype=ft,versions=[],undefined=[],definitions=[],sections=[],load_libraries=[],fixups=[])
 off=32;tables=[]
 for _ in range(n):
  cmd,z=struct.unpack_from('<II',b,off);assert z>=8 and off+z<=32+sz
  if cmd==0x32:out['versions'].append(list(struct.unpack_from('<III',b,off+8)))
  if cmd==2:tables.append(struct.unpack_from('<IIII',b,off+8))
  if cmd==0x19:
   name,vmaddr,vmsize,fileoff,filesize,maxprot,initprot,nsects,sflags=struct.unpack_from('<16sQQQQiiII',b,off+8)
   for i in range(nsects):
    sec,seg,addr,size,offset,align,reloff,nreloc,flags,*res=struct.unpack_from('<16s16sQQIIIIIIII',b,off+72+80*i)
    out['sections'].append(dict(name=sec.decode().rstrip('\0'),segment=seg.decode().rstrip('\0'),addr=addr,size=size,offset=offset,nreloc=nreloc))
  if cmd in (0xc,0x80000018,0x8000001f,0x20,0x80000023):
   strx=struct.unpack_from('<I',b,off+8)[0];out['load_libraries'].append(b[off+strx:b.index(b'\0',off+strx,off+z)].decode())
  if cmd in (0x22,0x80000022):
   numbers=struct.unpack_from('<10I',b,off+8)
   out['fixups'].append({'cmd':hex(cmd),'rebase_bind_weak_lazy_sizes':list(numbers[1:8:2])})
  if cmd==0x80000034:out['fixups'].append({'cmd':hex(cmd),'size':struct.unpack_from('<I',b,off+12)[0]})
  off+=z
 assert off==32+sz and len(tables)==1
 so,ns,st,ss=tables[0]
 for i in range(ns):
  strx,ntype,nsect,ndesc,nval=struct.unpack_from('<IBBHQ',b,so+i*16)
  if ntype&0xe0 or not ntype&1:continue
  name=b[st+strx:b.index(b'\0',st+strx,st+ss)].decode(errors='replace')
  if ntype&0xe==0:out['undefined'].append(name)
  elif ntype&0xe in (2,0xe):out['definitions'].append({'name':name,'value':nval})
 assert any(v[0]==2 and v[1]==0x120000 for v in out['versions']),out
 return out
swift=inspect(Path('KeyboardPolicy.o'));consumer=inspect(Path('PolicyConsumer.o'))
assert swift['filetype']==1 and consumer['filetype']==1
expected={'_flutter_keyboard_policy_should_ignore','_flutter_keyboard_policy_multitasking_adjustment','_flutter_keyboard_policy_attach_mode','_flutter_keyboard_policy_inset','_flutter_keyboard_policy_animation_transition'}
assert {x['name'] for x in swift['definitions']}>=expected
assert set(consumer['undefined'])==expected,consumer['undefined']
log=Path('host-swift-results.log').read_text().splitlines()
count=sum(l.startswith('PASS ') for l in log)
assert count>=45 and log[-1]==f'KEYBOARD_POLICY_HOST_CASES {count}'
assert Path('host-c-results.log').read_text().strip()=='HOST_C_ABI_POLICY 3 complete results + 2 null guards passed'
summary={'original_engine_targets':0,'host_policy_assertions':count,
 'host_c_results':3,'host_c_null_guards':2,'source_sha_verified':True,
 'swift':swift,'c_consumer':consumer,'link_exit':int(Path('strict-link.exit').read_text()),
 'iOS_runtime_verified':False,
 'note':'Derived policy prototype, not original GN output, not UIKit or ObjC facade. Host fixtures use open-source Linux Foundation CGRect only. iPhoneOS18 ABI profile; original Engine target iOS15 unchanged.'}
if summary['link_exit']==0:
 linked=inspect(Path('libFlutterKeyboardPolicy.dylib'))
 assert linked['filetype']==6 and not linked['undefined'] and not linked['load_libraries']
 assert any(x['name']=='_flutter_native_keyboard_policy_probe' for x in linked['definitions'])
 summary['linked']=linked
Path('summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print('KEYBOARD_POLICY_DEVICE_PROBE',json.dumps({'host_policy_assertions':count,'host_c_results':3,
 'host_c_null_guards':2,'swift':{k:swift[k] for k in ('bytes','sha256','versions','undefined')},
 'c_consumer':{k:consumer[k] for k in ('bytes','sha256','versions','undefined')},
 'link_exit':summary['link_exit'],'linked':summary.get('linked'),'original_engine_targets':0,'iOS_runtime_verified':False}))
PY
