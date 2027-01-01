#!/usr/bin/env python3
import pathlib,json,sys,hashlib,struct,subprocess,re
out,work,port=map(pathlib.Path,sys.argv[1:])
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
targets=json.loads((out/'old-swift-device-graph.json').read_text())
rows={}
for n in ('AccessibilityFeatures','SplashScreenManager'):
 old=work/'upstream/flutter/shell/platform/darwin/ios/framework/Source'/(n+'.swift')
 current=out/('current-'+n+'.swift')
 assert re.sub(r'\bpublic ', '',old.read_text())==current.read_text(),n
 target=f'obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/{n}.o'
 row=next(r for r in targets if r['target']==target)
 assert any(p.endswith(n+'.swift') for p in row['original_inputs']['explicit'])
 p=out/('Flutter'+n+'.o')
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
 assert {f'_OBJC_CLASS_$_Flutter{n}',f'_OBJC_METACLASS_$_Flutter{n}'}<=set(defs)
 if n=='AccessibilityFeatures':
  expected=set(re.findall(r'extern (?:BOOL|NSNotificationName const) (\w+)',(port/'PublicAccessibilityImports.h').read_text()))
  assert len(expected)==22
  assert {'_'+x for x in expected}<=set(undefined)
  assert {'_'+x for x in expected if x.startswith('AX')}<=set(weak)
 else:
  assert {'_OBJC_CLASS_$_UIStoryboard','_OBJC_CLASS_$_UINib','_OBJC_CLASS_$_UIView','_OBJC_CLASS_$_NSBundle'}<=set(undefined)
 rows[n]={'target':target,'native_path':p.name,'native_sha256':sha(p),'native_bytes':len(b),'definitions':sorted(defs),'undefined':sorted(undefined),'weak':sorted(weak),'source_sha256':sha(old),'current_source_sha256':sha(current),'exact_body_unchanged_except_public_modifier':True,'port_header_sha256':sha(port/('Flutter'+n+'.h')),'port_implementation_sha256':sha(port/('Flutter'+n+'.m'))}
(out/'old-port-manifest.json').write_text(json.dumps({'profile':'genuine Objective-C source-equivalent port; not original Swift canonical','canonical_credit':0,'physical_device_verified':False,'apple_sdk_used':False,'objects':rows},indent=2)+'\n')
print('OLD_AX_SPLASH_NATIVE_PROVIDERS_2',flush=True)
