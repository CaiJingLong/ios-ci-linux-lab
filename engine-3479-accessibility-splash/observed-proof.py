#!/usr/bin/env python3
import pathlib,json,sys,hashlib,struct,re
out,work=map(pathlib.Path,sys.argv[1:]); prior=json.loads((out/'prior-port-manifest.json').read_text())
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
obj=out/'FlutterAccessibilityFeatures.o';row=inspect(obj)
mapping=json.loads((out/'observed-contract.json').read_text())['mapping']
removed=set(prior['undefined'])-set(row['undefined'])
added=set(row['undefined'])-set(prior['undefined'])
assert removed=={'_'+name for name in mapping},removed
assert set(mapping.values())<=added,added
assert added-set(mapping.values()) <= {'_objc_autoreleaseReturnValue','_objc_retainAutoreleasedReturnValue','_objc_retain'},added
assert set(row['definitions'])==set(prior['definitions'])
assert all('_'+name in prior['weak'] and sym in row['weak'] for name,sym in mapping.items())
assert set(row['weak'])==set(prior['weak'])-{'_'+name for name in mapping}|set(mapping.values())
assert b'onOffSwitchLabelsDidChangeNotification\0' in obj.read_bytes()
assert b'onOffSwitchLabelsStatusDidChangeNotification\0' not in obj.read_bytes()
a,b=(inspect(out/n) for n in ('ax-generated-header-abi.o','ax-port-header-abi.o'))
assert a['native_sha256']==b['native_sha256']
assert a['native_sha256']=='8fd732365495ea6dfb17a907e9d636adc4758763d9091a7fa6a23ae331f75497'
ir=(out/'Accessibility.device.ll').read_text()
for sym in mapping.values():
 lines=[l for l in ir.splitlines() if sym[1:] in l]
 assert any("declare extern_weak swiftcc" in l for l in lines) and any("call swiftcc" in l for l in lines),lines
 if 'Notification' in sym: assert any('declare extern_weak swiftcc' in l and ' ptr ' in l for l in lines),lines
 else: assert any('declare extern_weak swiftcc' in l and ' i1 ' in l for l in lines),lines
assert "objc_autoreleaseReturnValue" in ir or "objc.autoreleaseReturnValue" in ir
assert prior['native_sha256']=='263a214c1a0cc24082d3b2a48245a79beb70955336698ae86e2e9fd2fc170c36'
row.update(target=prior['target'],source_sha256=prior['source_sha256'],original_source_body_exact_after_public_modifier=prior['original_source_body_exact_after_public_modifier'],header_sha256=sha(out/'LabOriginalAX-Swift.h'),corrected_header_sha256=sha(out/'FlutterAccessibilityFeatures.h'),corrected_implementation_sha256=sha(out/'FlutterAccessibilityFeatures.m'),generated_and_corrected_abi_probe=a,previous_artifact=18414571785,canonical_credit=0,physical_device_verified=False,apple_sdk_used=False,actual_old_stock_weak_swiftcc=True,removed=sorted(removed),added=sorted(added),guarded_positive_unguarded_negative=True)
(out/'ax-observed-manifest.json').write_text(json.dumps(row,indent=2)+'\n')
print('OLD_AX_OBSERVED_SWIFT_GETTER_NATIVE_REAL_IMPORTS_AND_GENERATED_HEADER_MATCH',row['native_sha256'],sorted(removed),sorted(added))
