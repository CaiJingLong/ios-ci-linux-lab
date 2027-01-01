#!/usr/bin/env python3
import pathlib,json,sys,hashlib,struct,re
out,work=map(pathlib.Path,sys.argv[1:])
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def inspect(p):
 b=p.read_bytes()
 magic,cpu,_,ft,ncmd,sz,_,_=struct.unpack_from('<8I',b);assert (magic,cpu,ft)==(0xfeedfacf,0x0100000c,1)
 pos=32;syms=[];platform=[]
 for _ in range(ncmd):
  c,z=struct.unpack_from('<II',b,pos);assert z>=8 and pos+z<=32+sz
  if c==0x32:platform.append(struct.unpack_from('<II',b,pos+8))
  if c==2:syms.append(struct.unpack_from('<IIII',b,pos+8))
  pos+=z
 assert platform==[(2,0xf0000)] and len(syms)==1
 so,ns,ss,sl=syms[0];defs=[];undefined=[];weak=[]
 for i in range(ns):
  si,t,sec,desc,val=struct.unpack_from('<IBBHQ',b,so+16*i)
  if t&0xe0 or not t&1:continue
  name=b[ss+si:b.index(b'\0',ss+si,ss+sl)].decode()
  if t&0xe==0:
   undefined.append(name)
   if desc&0x40:weak.append(name)
  elif t&0xe in (2,0xe):defs.append(name)
 return dict(native_path=p.name,native_sha256=sha(p),native_bytes=len(b),platform=2,minimum='15.0.0',definitions=sorted(defs),undefined=sorted(undefined),weak=sorted(weak))
prev=work/'prior-current.o'; prior=inspect(prev)
assert b'onOffSwitchLabelsStatusDidChangeNotification\0' in prev.read_bytes() and b'onOffSwitchLabelsDidChangeNotification\0' not in prev.read_bytes()
obj=out/'FlutterAccessibilityFeatures.o';row=inspect(obj)
for k in ('definitions','undefined','weak'):assert row[k]==prior[k],k
assert b'onOffSwitchLabelsDidChangeNotification\0' in obj.read_bytes()
assert b'onOffSwitchLabelsStatusDidChangeNotification\0' not in obj.read_bytes()
a,b=(inspect(out/n) for n in ('ax-generated-header-abi.o','ax-port-header-abi.o'))
assert a['native_sha256']==b['native_sha256']
row.update(target='obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/AccessibilityFeatures.o',source_sha256=sha(out/'AccessibilityFeatures.swift'),previous_native=prior,profile='exact current 3.50.3 ObjC source-port selector correction only',header_sha256=sha(out/'LabCurrentAX-Swift.h'),corrected_header_sha256=sha(out/'FlutterAccessibilityFeatures.h'),corrected_implementation_sha256=sha(out/'FlutterAccessibilityFeatures.m'),generated_and_corrected_abi_probe=a,previous_artifact=18323427609,canonical_credit=0,physical_device_verified=False,apple_sdk_used=False)
(out/'ax-corrected-manifest.json').write_text(json.dumps(row,indent=2)+'\n')
print('CURRENT_AX_SELECTOR_CORRECTED_NATIVE_REAL_IMPORTS_AND_GENERATED_HEADER_MATCH')
