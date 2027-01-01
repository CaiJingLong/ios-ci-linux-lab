#!/usr/bin/env python3
"""Native old ConnectionCollection with genuine ObjC root and Swift dictionary semantics."""
import pathlib,sys,subprocess,hashlib,json,struct,difflib,re
prior,tool,resource,clangresource,shims,compat,out=map(pathlib.Path,sys.argv[1:]);swift=tool/'usr/bin/swiftc';clang=tool/'usr/bin/clang';target='arm64-apple-ios15.0'
module=prior/'core-target/Swift.swiftmodule';pins=out/'public-objc4';port=out/'port';port.mkdir()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(module)=='ab8426fcadce430ca5424c15d396211b905f6411d7c4dd2ab0ac8c45e801401f'
summary={'profile':'separate-3479-genuine-connection-swift-source-port','engine':'89c39edfdfae2949f6806e4a315c0c08522238b7','exact_upstream_source_blob':'6950f8024c2201da98ef5ec009c92a948a43fed8','canonical_credit':0,'target':target,'source_module_sha256':sha(module),'source_module_rebuilt':False,'objc4_pin':'fb265098298302243cd7eeaa1f63f0ba7786dd9a','apple_sdk_used':False,'fake_foundation_module':False,'device_runtime_verified':False,'swiftui_translation_solved':False}
def run(name,args,timeout=120):
 args=list(map(str,args));(out/(name+'.argv.json')).write_text(json.dumps(args,indent=2)+'\n')
 try:q=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout);data=q.stdout;ec=q.returncode
 except subprocess.TimeoutExpired as e:data=(e.stdout or b'')+b'\nTIMEOUT\n';ec=124
 (out/(name+'.log')).write_bytes(data);print('EXIT',name,ec,flush=True)
 print('\n'.join(data.decode(errors='replace').splitlines()[-75:]),flush=True);return ec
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
 symoff,nsyms,stroff,strsize=tables[0];defs=[];undef=[];local=[]
 for i in range(nsyms):
  strx,ntype,nsect,ndesc,nval=struct.unpack_from('<IBBHQ',b,symoff+i*16)
  if ntype&0xe0:continue
  name=b[stroff+strx:b.index(b'\0',stroff+strx,stroff+strsize)].decode(errors='replace')
  if not ntype&1:local.append(name)
  elif ntype&0xe==0:undef.append(name)
  elif ntype&0xe in (2,0xe):defs.append(name)
 return {'path':p.name,'sha256':sha(p),'bytes':len(b),'platform':2,'minimum':'15.0.0','native_external_definitions':defs,'native_undefined':undef,'selected_local_symbols':[l for l in local if 'ConnectionCollection' in l or 'FlutterConnection' in l]}
original=(out/'source/ConnectionCollection.swift').read_text()
assert original.count('import Foundation')==1
# Host test checks the actual older Swift bodies and String canonical equivalence.
# ObjC selectors are stripped solely to permit Linux-host Swift compilation.
host=re.sub(r"@objc(?:\([^)]*\))?\s*","",original)
hostsrc=out/'ConnectionCollection.host.swift';hostsrc.write_text(host)
testsrc=out/'main.swift';testsrc.write_text(r'''
import Foundation
var passes=0
func check(_ result: @autoclosure () -> Bool, _ label: String) {
  guard result() else { print("FAIL",label); exit(1) }
  passes += 1; print("PASS",label)
}
let collection=ConnectionCollection()
check(collection.cleanupConnection(withID: 0)=="","zero")
check(collection.cleanupConnection(withID: -1)=="","negative")
check(collection.cleanupConnection(withID: 100)=="","unknown")
let a=collection.acquireConnection(forChannel:"alpha")
let b=collection.acquireConnection(forChannel:"beta")
let a2=collection.acquireConnection(forChannel:"alpha")
check(a==1 && b==2 && a2==3,"monotonic, duplicate")
check(collection.cleanupConnection(withID:a)=="","old ID invalid")
check(collection.cleanupConnection(withID:b)=="beta","other channel")
check(collection.cleanupConnection(withID:b)=="","idempotence")
check(collection.cleanupConnection(withID:a2)=="alpha","new ID")
check(collection.acquireConnection(forChannel:"alpha")==4,"never reused")
let n=collection.acquireConnection(forChannel:"")
check(n==5 && collection.cleanupConnection(withID:n)=="","empty")
check(ConnectionCollection().acquireConnection(forChannel:"alpha")==1,"independent")
check(ConnectionCollection.makeErrorConnection(errorCode:-7)==7,"negative error")
check(ConnectionCollection.makeErrorConnection(errorCode:7)==7,"positive error")
check(ConnectionCollection.makeErrorConnection(errorCode:0)==0,"zero error")
check(ConnectionCollection.makeErrorConnection(errorCode:Int64.max)==Int64.max,"maximum error")
let composed="\u{00e9}", decomposed="e\u{0301}"
let u=collection.acquireConnection(forChannel:composed)
let v=collection.acquireConnection(forChannel:decomposed)
check(u==6 && v==7,"canonical Unicode monotonic")
check(collection.cleanupConnection(withID:u)=="","canonically equivalent key supersedes")
check(collection.cleanupConnection(withID:v)==composed,"Unicode cleanup")
let supplementary="\u{1f600}"
let s=collection.acquireConnection(forChannel:supplementary)
check(collection.cleanupConnection(withID:s)==supplementary,"supplementary scalar")
print("ORIGINAL_3479_HOST_SWIFT_CONNECTION_CHECKS",passes)
''')
hostbin=out/'host-connection-probe'
assert run('original-swift-host-build',[swift,'-O',hostsrc,testsrc,'-o',hostbin])==0
assert run('original-swift-host-test',[hostbin])==0
assert 'ORIGINAL_3479_HOST_SWIFT_CONNECTION_CHECKS 19' in (out/'original-swift-host-test.log').read_text()
summary["host_original_body_checks"]=19
hostbin.unlink()
# The compiler imports the actual open-source objc4 NSObject header. This
# module is only an explicitly labeled narrow native API adapter.
(port/'ConnectionRuntimePublic.h').write_text(r'''
#import <objc/NSObject.h>
int FlutterConnectionIsNSStringObject(void * _Nonnull object);
''')
(port/'module.modulemap').write_text('module ConnectionRuntime { requires objc header "ConnectionRuntimePublic.h" export * }\n')
runtime=(out/'source/objc4-runtime.h').read_text()
decl=re.search(r'OBJC_EXPORT\s+Class\s+_Nullable\s+objc_getClass\(const char \*\s*_Nonnull name\)\s*OBJC_AVAILABLE\([^;]+\);',runtime,re.S)
assert decl
(port/'ConnectionRuntime.m').write_text('#import "ConnectionRuntimePublic.h"\n'+decl.group(0)+'''
int FlutterConnectionIsNSStringObject(void *object) {
    Class cls = objc_getClass("NSString");
    return cls && [(id)object isKindOfClass:cls];
}
''')
cobj=out/'ConnectionRuntime.o'
assert run('native-real-objc-class-guard',[clang,'-target',target,'-fobjc-runtime=ios-15.0.0','-fno-objc-arc','-nostdinc','-isystem',clangresource/'include','-I',pins,'-isystem',compat,'-I',port,'-O2','-c',port/'ConnectionRuntime.m','-o',cobj])==0
m=macho(cobj)
assert '_FlutterConnectionIsNSStringObject' in m['native_external_definitions'] and '_objc_getClass' in m['native_undefined']
summary['real_native_ordinal_check_wrapper']=m
ccargs=['-Xcc','-nostdinc','-Xcc','-isystem','-Xcc',str(clangresource/'include'),'-Xcc','-I'+str(pins),'-Xcc','-isystem','-Xcc',str(compat),'-Xcc','-fmodule-map-file='+str(shims/'module.modulemap'),'-Xcc','-fmodule-map-file='+str(port/'module.modulemap')]
flags=[swift,'-target',target,'-resource-dir',resource,'-I',module.parent,'-I',shims,'-I',port,*ccargs,'-parse-as-library','-O','-module-name','InternalFlutterSwift','-Xfrontend','-enable-objc-interop','-Xfrontend','-disable-objc-attr-requires-foundation-module','-Xfrontend','-disable-implicit-concurrency-module-import','-Xfrontend','-disable-implicit-string-processing-module-import']
direct=original.replace('import Foundation','import ConnectionRuntime')
sp=port/'ConnectionCollection.swift';sp.write_text(direct)
obj=out/'ConnectionCollection.o';hdr=out/'InternalFlutterSwift.connection-generated.h'
def compile(name):
 return run(name,[*flags,'-emit-object','-emit-objc-header','-emit-objc-header-path',hdr,sp,'-o',obj],120)
ec=compile('direct-original-methods-public-root-import')
summary['direct_import_adaptation_exit']=ec
profile="import-only-adaptation"
if ec:
 # Preserve all Swift method bodies and dictionary/String behavior. Only
 # the two ObjC entry-point boundary signatures need explicit conversion.
 assert 'public init(_cocoaString: AnyObject)' in (out/'source/StringBridge-swift6.4.3.swift').read_text()
 adapted=original.replace('import Foundation','@_spi(Foundation) import Swift\nimport ConnectionRuntime')
 for signature in ('@objc public func acquireConnection(forChannel','@objc public func cleanupConnection(withID'):
  assert adapted.count(signature)==1
  adapted=adapted.replace(signature,signature.replace('@objc ',''))
 assert adapted.rstrip().endswith('}')
 adapted=adapted.rstrip()[:-1]+r'''
  // Preserve the selectors and pointer ABI by adapting only the ObjC bridge.
  // Keep the real Swift String and dictionary implementation unchanged.
  @objc(acquireConnectionForChannel:)
  public func acquireConnectionObject(_ channel: AnyObject) -> ConnectionID {
    precondition(FlutterConnectionIsNSStringObject(Unmanaged.passUnretained(channel).toOpaque()) != 0)
    return acquireConnection(forChannel: String(_cocoaString: channel))
  }

  @objc(cleanupConnectionWithID:)
  public func cleanupConnectionObject(_ connectionID: ConnectionID) -> AnyObject {
    let value = cleanupConnection(withID: connectionID) as AnyObject
    precondition(FlutterConnectionIsNSStringObject(Unmanaged.passUnretained(value).toOpaque()) != 0)
    return value
  }
}
'''
 for needle in ("counter += 1","connections[channel] = counter","let entry = connections.first(where: { $0.value == connectionID })","connections[entry.key] = nil","return abs(errorCode)"):
  assert original.count(needle)==adapted.count(needle)==1
 sp.write_text(adapted)
 if obj.exists():obj.unlink()
 if hdr.exists():hdr.unlink()
 ec=compile('source-backed-explicit-string-bridge')
 summary['source_backed_explicit_bridge_exit']=ec
 profile="explicit-ObjC-id-boundary-with-real-NSString-guard"
summary['bridge_profile']=profile
summary['actual_native_exit']=ec
(out/'source-port.diff').write_text(''.join(difflib.unified_diff(original.splitlines(True),sp.read_text().splitlines(True),fromfile='old-exact',tofile='native-source-port')))
if ec==0:
 result=macho(obj)
 assert {'_OBJC_CLASS_$_FlutterConnectionCollection','_OBJC_METACLASS_$_FlutterConnectionCollection'}<=set(result['native_external_definitions'])
 assert '_OBJC_CLASS_$_NSObject' in result['native_undefined']
 header=hdr.read_text()
 for name in ('FlutterConnectionCollection','acquireConnectionForChannel:','cleanupConnectionWithID:','makeErrorConnectionWithErrorCode:'):
  assert name in header,name
 if profile.startswith("explicit"):
  assert '_FlutterConnectionIsNSStringObject' in result['native_undefined']
 summary['actual_native_swift']=result
 summary['generated_header_sha256']=sha(hdr)
 summary['objc_id_source_signature_not_verified_as_original_nsstring']=profile.startswith("explicit")
summary['scope']='Old exact Swift implementation bodies/host controls plus genuine iOS native separate source-port candidate. No original GN output credit, system import resolution, final bridge consumer or device result.'
(out/'connection-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print('OLD_CONNECTION_NATIVE_RESULT',json.dumps(summary),flush=True)
assert ec==0
