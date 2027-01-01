#!/usr/bin/env python3
"""Native old ConnectionCollection with genuine ObjC root and Swift dictionary semantics."""
import pathlib,sys,subprocess,hashlib,json,struct,difflib,re
prior,tool,resource,clangresource,shims,compat,out=map(pathlib.Path,sys.argv[1:]);swift=tool/'usr/bin/swiftc';clang=tool/'usr/bin/clang';target='arm64-apple-ios15.0'
module=prior/'core-target/Swift.swiftmodule';pins=out/'public-objc4';port=out/'port';assert port.is_dir()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(module)=='ab8426fcadce430ca5424c15d396211b905f6411d7c4dd2ab0ac8c45e801401f'
summary={'profile':'separate-3479-genuine-connection-swift-standard-dynamiccast-source-port','engine':'89c39edfdfae2949f6806e4a315c0c08522238b7','exact_upstream_source_blob':'6950f8024c2201da98ef5ec009c92a948a43fed8','canonical_credit':0,'target':target,'source_module_sha256':sha(module),'source_module_rebuilt':False,'objc4_pin':'fb265098298302243cd7eeaa1f63f0ba7786dd9a','apple_sdk_used':False,'fake_foundation_module':False,'device_runtime_verified':False,'swiftui_translation_solved':False}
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

previous=json.loads((out/'previous-connection-summary.json').read_text())
original=(out/'source/ConnectionCollection.swift').read_text()
old=(port/'ConnectionCollection.swift').read_text()
assert old.count('@_spi(Foundation) import Swift')==1 and old.count('String(_cocoaString: channel)')==1
adapted=old.replace('@_spi(Foundation) import Swift','import Swift').replace('return acquireConnection(forChannel: String(_cocoaString: channel))','guard let channelString = channel as? String else { preconditionFailure("NSString could not bridge to Swift.String") }\n    return acquireConnection(forChannel: channelString)')
assert adapted.replace('import Swift','@_spi(Foundation) import Swift',1).replace('guard let channelString = channel as? String else { preconditionFailure("NSString could not bridge to Swift.String") }\n    return acquireConnection(forChannel: channelString)','return acquireConnection(forChannel: String(_cocoaString: channel))')==old
for needle in ("counter += 1","connections[channel] = counter","let entry = connections.first(where: { $0.value == connectionID })","connections[entry.key] = nil","return abs(errorCode)"):
 assert original.count(needle)==adapted.count(needle)==1
assert '_cocoaString' not in adapted and '@_spi' not in adapted
sp=port/'ConnectionCollection.swift';sp.write_text(adapted)
(out/'dynamiccast-only.diff').write_text(''.join(difflib.unified_diff(old.splitlines(True),adapted.splitlines(True),fromfile='old-spi-source-port',tofile='standard-cast-source-port')))
# Host validates the exact original old semantics + newly used standard Foundation bridge.
host=re.sub(r"@objc(?:\([^)]*\))?\s*","",original)
hostsrc=out/'ConnectionCollection.host.swift';hostsrc.write_text(host)
testsrc=out/'main.swift';testsrc.write_text(r'''
import Foundation
var passes=0
func check(_ result: @autoclosure () -> Bool, _ label: String) { guard result() else { print("FAIL",label); exit(1) }; passes+=1; print("PASS",label) }
func asSwift(_ object: AnyObject) -> String? { guard object is NSString else { return nil }; return object as? String }
let values=["","e\u{0301}","\u{00e9}","\u{1f600}","a\u{0000}b","\u{1100}\u{1161}","x\u{0301}\u{0323}"]
for v in values {
 let c=asSwift(NSString(string:v))
 check(c != nil && Array(c!.utf8)==Array(v.utf8),"exact spelling/UTF8 "+v.debugDescription)
 let back = c! as AnyObject
 check(back is NSString,"return NSString "+v.debugDescription)
}
check(asSwift(NSNumber(value:42)) == nil,"reject wrong object")
let c=ConnectionCollection()
let nfd="e\u{0301}", nfc="\u{00e9}"
let first=c.acquireConnection(forChannel:asSwift(NSString(string:nfd))!)
let second=c.acquireConnection(forChannel:asSwift(NSString(string:nfc))!)
check(first==1 && second==2,"canonical key merged")
check(c.cleanupConnection(withID:first)=="","old id invalid")
let result=c.cleanupConnection(withID:second) as AnyObject
check(result is NSString,"return real NSString")
check(Array((asSwift(result)!).utf8)==Array(nfd.utf8),"retained first spelling")
print("STANDARD_DYNAMICCAST_HOST_CASES",passes)
''')
hostbin=out/'host-bridge-probe'
assert run('host-standard-dynamiccast-build',[swift,'-O',hostsrc,testsrc,'-o',hostbin])==0
assert run('host-standard-dynamiccast-test',[hostbin])==0
assert 'STANDARD_DYNAMICCAST_HOST_CASES 19' in (out/'host-standard-dynamiccast-test.log').read_text()
hostbin.unlink()
summary['host_standard_dynamiccast_cases']=19
cobj=out/'ConnectionRuntime.o';guard=macho(cobj)
assert guard['sha256']=='23b6f79dbffe5cd23420e4b083b1bd4a8853d11936fb2899128be2e368cbfa84'
summary['guard_reused_same_version_exact_object']=guard
ccargs=['-Xcc','-nostdinc','-Xcc','-isystem','-Xcc',str(clangresource/'include'),'-Xcc','-I'+str(pins),'-Xcc','-isystem','-Xcc',str(compat),'-Xcc','-fmodule-map-file='+str(shims/'module.modulemap'),'-Xcc','-fmodule-map-file='+str(port/'module.modulemap')]
flags=[swift,'-target',target,'-resource-dir',resource,'-I',module.parent,'-I',shims,'-I',port,*ccargs,'-parse-as-library','-O','-module-name','InternalFlutterSwift','-Xfrontend','-enable-objc-interop','-Xfrontend','-disable-objc-attr-requires-foundation-module','-Xfrontend','-disable-implicit-concurrency-module-import','-Xfrontend','-disable-implicit-string-processing-module-import']
obj=out/'ConnectionCollection.dynamiccast.o';hdr=out/'InternalFlutterSwift.connection-dynamiccast-generated.h'
ec=run('actual-native-standard-dynamiccast',[*flags,'-emit-object','-emit-objc-header','-emit-objc-header-path',hdr,sp,'-o',obj],120)
summary['actual_native_exit']=ec
if ec==0:
 result=macho(obj);names=set(result['native_undefined'])
 assert {'_OBJC_CLASS_$_FlutterConnectionCollection','_OBJC_METACLASS_$_FlutterConnectionCollection'}<=set(result['native_external_definitions'])
 assert '_OBJC_CLASS_$_NSObject' in names and '_FlutterConnectionIsNSStringObject' in names
 assert '_swift_dynamicCast' in names and not any('_cocoaString' in n for n in names),sorted(names)
 oldnames=set(previous['actual_native_swift']['native_undefined'])
 observed=set(re.findall(r'\(undefined\) external (\S+)',(out/'old-official-observed-imports.txt').read_text()))
 assert '_swift_dynamicCast' in observed
 for name in ('FlutterConnectionCollection','acquireConnectionForChannel:','cleanupConnectionWithID:','makeErrorConnectionWithErrorCode:'):
  assert name in hdr.read_text(),name
 summary['actual_native_swift']=result
 summary['removed_undefined']=sorted(oldnames-names)
 summary['new_undefined']=sorted(names-oldnames)
 summary['new_undefined_in_exact_public_old_release']=sorted((names-oldnames)&observed)
 summary['new_undefined_not_observed']=sorted((names-oldnames)-observed)
 summary['generated_header_sha256']=sha(hdr)
 summary['standard_cast_provider_observed']=True
 summary['scope']='Authentic old Swift dictionary bodies and standard DynamicCast source port; public old release observations only, no Apple SDK, no final strict link or device runtime result.'
(out/'connection-dynamiccast-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print('OLDER_CONNECTION_STANDARD_DYNAMICCAST',json.dumps(summary),flush=True)
assert ec==0
