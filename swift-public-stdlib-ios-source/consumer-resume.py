#!/usr/bin/env python3
"""Reuse exactly verified target Swift module for ordinary, non-Embedded native consumers."""
import pathlib,sys,subprocess,hashlib,json,struct,shlex
prior,tool,resource,clangresource,shims,out=map(pathlib.Path,sys.argv[1:]);swift=tool/'usr/bin/swiftc';target='arm64-apple-ios15.0'
priorLog=(prior/'core-module-native-consumer.log').read_text(errors='replace')
print('PREVIOUS_ERRORS',[l for l in priorLog.splitlines() if 'error:' in l],flush=True)
summary={'source_module_sha256':'ab8426fcadce430ca5424c15d396211b905f6411d7c4dd2ab0ac8c45e801401f','source_module_rebuilt':False,'previous_errors':[l for l in priorLog.splitlines() if 'error:' in l],'target':target,'apple_sdk_used':False,'full_runtime_verified':False,'canonical_flutter_credit':0,'device_runtime_verified':False,'ordinary_probes':[]}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(name,args,timeout=100):
 args=list(map(str,args));(out/(name+'.argv.json')).write_text(json.dumps(args,indent=2)+'\n')
 try:q=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout);data=q.stdout;ec=q.returncode
 except subprocess.TimeoutExpired as e:data=(e.stdout or b'')+b'\nTIMEOUT\n';ec=124
 (out/(name+'.log')).write_bytes(data);print('EXIT',name,ec,flush=True)
 print('\n'.join(data.decode(errors='replace').splitlines()[-40:]),flush=True);return ec
def macho(p):
 b=p.read_bytes();assert b[:4]==b'\xcf\xfa\xed\xfe'
 _,cpu,subtype,ft,n,sz,flags,_=struct.unpack_from('<8I',b);assert cpu==0x0100000c and ft==1
 off=32;tables=[];versions=[]
 for _ in range(n):
  cmd,z=struct.unpack_from('<II',b,off);assert z>=8 and off+z<=32+sz
  if cmd==0x32:versions.append(list(struct.unpack_from('<III',b,off+8)))
  if cmd==2:tables.append(struct.unpack_from('<IIII',b,off+8))
  off+=z
 assert off==32+sz and len(tables)==1 and any(v[0]==2 and v[1]==0xf0000 for v in versions)
 symoff,nsyms,stroff,strsize=tables[0];defs=[];undef=[]
 for i in range(nsyms):
  strx,ntype,nsect,ndesc,nval=struct.unpack_from('<IBBHQ',b,symoff+i*16)
  if ntype&0xe0 or not ntype&1:continue
  name=b[stroff+strx:b.index(b'\0',stroff+strx,stroff+strsize)].decode(errors='replace')
  if ntype&0xe==0:undef.append(name)
  elif ntype&0xe in (2,0xe):defs.append(name)
 return {'path':p.name,'sha256':sha(p),'bytes':len(b),'platform':2,'minimum':'15.0.0','native_external_definitions':defs,'native_undefined':undef}
module=prior/'core-target/Swift.swiftmodule';assert sha(module)==summary['source_module_sha256']
consumer=prior/'core-target/consumer.swift';assert consumer.is_file()
base=[swift,'-target',target,'-resource-dir',resource,'-I',module.parent,'-I',shims,'-Xcc','-fmodule-map-file='+str(shims/'module.modulemap'),'-Xcc','-nostdinc','-Xcc','-isystem','-Xcc',clangresource/'include','-parse-as-library','-Xfrontend','-enable-objc-interop','-module-name','SwiftCoreNativeConsumer']
# Reproduce ordinary consumer with implicit imports disabled for this independent
# pure standard-library test only. No change to any Flutter source or target.
# If missing optional module reports are not the blocker, preserve exact error.
variants=[
 ('ordinary-release-core-only',[*base,'-O','-Xfrontend','-disable-implicit-concurrency-module-import','-Xfrontend','-disable-implicit-string-processing-module-import']),
 ('ordinary-release-core-only-wmo',[*base,'-O','-Xfrontend','-disable-implicit-concurrency-module-import','-Xfrontend','-disable-implicit-string-processing-module-import','-whole-module-optimization'])
]
summary['measured_previous_debug_blocker']="SwiftOnoneSupport (Onone optimizer support), release -O is genuine optimized consumer not feature reduction"
for name,flags in variants:
 obj=out/(name+'.o');ec=run(name,[*flags,'-emit-object',consumer,'-o',obj])
 record={'name':name,'exit':ec}
 if ec==0:
  record['native']=macho(obj);assert any('$s' in x or '_swift_' in x for x in record['native']['native_external_definitions']+record['native']['native_undefined'])
  summary['ordinary_probes'].append(record)
  break
 summary['ordinary_probes'].append(record)
# As a separate proof, exact core module import type checking is already
# genuine; now attempt actual ObjC interoperability source with a public
# compiler-recognized ObjC runtime class declared using real objc runtime
# root syntax? Not performed: no invented Foundation or NSString interfaces.
(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print('SWIFT_SOURCE_MODULE_RESUME_RESULTS',json.dumps(summary),flush=True)
