#!/usr/bin/env python3
"""Actual old LaunchEngine Swift state-machine source-port through a real ObjC constructor boundary."""
import pathlib,sys,subprocess,hashlib,json,struct,re,difflib,os,tempfile
prior,tool,resource,clangresource,shims,compat,pins,out=map(pathlib.Path,sys.argv[1:])
swift=tool/'usr/bin/swiftc';clang=tool/'usr/bin/clang';target='arm64-apple-ios15.0'
module=prior/'core-target/Swift.swiftmodule';port=out/'port';port.mkdir()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(module)=='ab8426fcadce430ca5424c15d396211b905f6411d7c4dd2ab0ac8c45e801401f'
s={'engine':'89c39edfdfae2949f6806e4a315c0c08522238b7','original_target_slot':'obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/LaunchEngine.o','canonical_credit':0,'profile':'old exact Swift state machine with real source-derived Objective-C constructor boundary','source_module_sha256':sha(module),'apple_sdk_used':False,'device_runtime_verified':False}
def write():
 (out/'launch-summary.json').write_text(json.dumps(s,indent=2)+'\n');print('OLDER_LAUNCH_SOURCE_PORT',json.dumps(s),flush=True)
def run(name,args,timeout=180):
 args=list(map(str,args));(out/(name+'.argv.json')).write_text(json.dumps(args,indent=2)+'\n')
 try:q=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout);data=q.stdout;ec=q.returncode
 except subprocess.TimeoutExpired as e:data=(e.stdout or b'')+b'\nTIMEOUT\n';ec=124
 (out/(name+'.log')).write_bytes(data);print('EXIT',name,ec,flush=True);print('\n'.join(data.decode(errors='replace').splitlines()[-40:]),flush=True);return ec
def macho(p):
 b=p.read_bytes();assert b[:4]==b'\xcf\xfa\xed\xfe'
 _,cpu,subtype,ft,n,sz,flags,_=struct.unpack_from('<8I',b);assert cpu==0x0100000c and ft==1
 pos=32;tables=[];platforms=[]
 for _ in range(n):
  cmd,z=struct.unpack_from('<II',b,pos);assert z>=8 and pos+z<=32+sz
  if cmd==0x32:platforms.append(struct.unpack_from('<II',b,pos+8))
  if cmd==2:tables.append(struct.unpack_from('<IIII',b,pos+8))
  pos+=z
 assert pos==32+sz and len(tables)==1 and platforms==[(2,0xf0000)]
 symoff,nsyms,stroff,strsize=tables[0];defs=[];undef=[]
 for i in range(nsyms):
  x,t,sect,desc,val=struct.unpack_from('<IBBHQ',b,symoff+i*16)
  if t&0xe0 or not t&1:continue
  name=b[stroff+x:b.index(b'\0',stroff+x,stroff+strsize)].decode(errors='replace')
  if t&0xe==0:undef.append(name)
  elif t&0xe in (2,0xe):defs.append(name)
 return {'sha256':sha(p),'bytes':len(b),'platform':2,'minimum':'15.0.0','definitions':sorted(defs),'undefined':sorted(undef)}

engine=(out/'source/FlutterEngine.h').read_text();dart=(out/'source/FlutterDartProject.h').read_text()
decl='''- (instancetype)initWithName:(NSString*)labelPrefix
                     project:(nullable FlutterDartProject*)project
      allowHeadlessExecution:(BOOL)allowHeadlessExecution
          restorationEnabled:(BOOL)restorationEnabled NS_DESIGNATED_INITIALIZER;'''
assert engine.count(decl)==1 and engine.count('- (BOOL)run;')==1
assert '@interface FlutterDartProject : NSObject' in dart and '@interface FlutterEngine : NSObject <FlutterPluginRegistry>' in engine
header='''// Exact public old Flutter selector/type declarations used by this source port.
#import <objc/NSObject.h>
@class NSString;
#pragma clang assume_nonnull begin
@interface FlutterDartProject : NSObject
@end
@interface FlutterEngine : NSObject
'''+decl.replace(' NS_DESIGNATED_INITIALIZER','')+'''
- (BOOL)run;
@end
// A retained object returned by the real Objective-C constructor, not a substitute engine.
extern FlutterEngine *FlutterOldCreateLaunchEngine(void) __attribute__((ns_returns_retained));
#pragma clang assume_nonnull end
'''
(port/'LaunchPublicBridge.h').write_text(header)
(port/'module.modulemap').write_text('module FlutterOldLaunchBridge { requires objc header "LaunchPublicBridge.h" export * }\n')
wrapper='''#import "LaunchPublicBridge.h"
FlutterEngine *FlutterOldCreateLaunchEngine(void) {
  return [[FlutterEngine alloc] initWithName:@"io.flutter"
                                     project:[[FlutterDartProject alloc] init]
                      allowHeadlessExecution:YES
                          restorationEnabled:YES];
}
'''
(port/'LaunchRuntime.m').write_text(wrapper)
orig=(out/'source/LaunchEngine.swift').read_text()
ctor='''      let newEngine = FlutterEngine(
        name: "io.flutter",
        project: FlutterDartProject(),
        allowHeadlessExecution: true,
        restorationEnabled: true
      )'''
newctor='      let newEngine = FlutterOldCreateLaunchEngine()'
assert orig.count('import Foundation')==1 and orig.count(ctor)==1
src=orig.replace('import Foundation','import FlutterOldLaunchBridge').replace(ctor,newctor)
assert src.replace('import FlutterOldLaunchBridge','import Foundation').replace(newctor,ctor)==orig
(port/'LaunchEngine.swift').write_text(src)
(out/'source-port.diff').write_text(''.join(difflib.unified_diff(orig.splitlines(True),src.splitlines(True),fromfile='original/LaunchEngine.swift',tofile='source-port/LaunchEngine.swift')))
s.update(original_source_sha256=sha(out/'source/LaunchEngine.swift'),ported_source_sha256=sha(port/'LaunchEngine.swift'),exact_state_machine_body_outside_constructor_boundary=True,public_declaration_header_sha256=sha(port/'LaunchPublicBridge.h'))
# Independently exercise the exact old Swift state transitions and the explicit
# wrapper substitution against the same labeled host-only controlled engine.
with tempfile.TemporaryDirectory(prefix='old-launch-host-',dir=os.environ['RUNNER_TEMP']) as td:
 work=pathlib.Path(td)
 host_types='''import Foundation
public final class FlutterDartProject {}
public final class FlutterEngine {
 public static var created = 0
 public static var started = 0
 public let name: String
 public let project: FlutterDartProject
 public let headless: Bool
 public let restoration: Bool
 public init(name: String, project: FlutterDartProject, allowHeadlessExecution: Bool, restorationEnabled: Bool) {
   self.name=name; self.project=project; self.headless=allowHeadlessExecution; self.restoration=restorationEnabled
   FlutterEngine.created += 1
 }
 @discardableResult public func run() -> Bool { FlutterEngine.started += 1; return true }
}
public func FlutterOldCreateLaunchEngine() -> FlutterEngine {
 FlutterEngine(name:"io.flutter", project: FlutterDartProject(), allowHeadlessExecution:true, restorationEnabled:true)
}
'''
 (work/'HostTypes.swift').write_text(host_types)
 test='''import Foundation
let empty=LaunchEngine()
assert(empty.takeEngine() == nil)
assert(empty.acquireEngine() == nil)
assert(empty.takeEngine() == nil)
assert(FlutterEngine.created==0 && FlutterEngine.started==0)
let lazy=LaunchEngine()
let a=lazy.acquireEngine()!
assert(a.name=="io.flutter" && a.headless && a.restoration)
assert(lazy.acquireEngine() === a)
assert(FlutterEngine.created==1 && FlutterEngine.started==1)
assert(lazy.takeEngine() === a)
assert(lazy.acquireEngine() == nil && lazy.takeEngine() == nil)
let other=LaunchEngine()
let b=other.acquireEngine()!
assert(a !== b && FlutterEngine.created==2 && FlutterEngine.started==2)
assert(other.takeEngine() === b)
print("OLD_LAUNCH_EXACT_HOST_STATE_11_ASSERTIONS_PASS")
'''
 (work/'main.swift').write_text(test)
 for kind,body in [('original',orig),('port',src.replace('import FlutterOldLaunchBridge','import Foundation'))]:
  host=re.sub(r'(?m)^\s*@objc\(FlutterLaunchEngine\)\n','\n',body).replace('@objc public ','public ')
  assert '@objc' not in host
  (work/'LaunchEngine.swift').write_text(host)
  exe=work/('test-'+kind)
  ec=run('host-'+kind+'-build',[swift,work/'HostTypes.swift',work/'LaunchEngine.swift',work/'main.swift','-o',exe])
  s['host_'+kind+'_compile_exit']=ec
  if ec==0:s['host_'+kind+'_behavior_exit']=run('host-'+kind+'-behavior',[exe])
s['host_behavior_only_test_double']=True
# Actual ARM64 iPhoneOS wrapper: selector imports remain real Flutter and ObjC.
obj=out/'LaunchRuntime.o'
ec=run('native-public-constructor-wrapper',[clang,'-target',target,'-fobjc-runtime=ios-15.0.0','-fobjc-arc','-fblocks','-nostdinc','-isystem',clangresource/'include','-I',pins,'-isystem',compat,'-I',port,'-c',port/'LaunchRuntime.m','-o',obj])
s['native_wrapper_exit']=ec
if ec:write();sys.exit(0)
m=macho(obj);s['native_wrapper']=m
assert '_FlutterOldCreateLaunchEngine' in m['definitions']
assert {'_OBJC_CLASS_$_FlutterEngine','_OBJC_CLASS_$_FlutterDartProject'}<=set(m['undefined'])
assert not any(x in m['definitions'] for x in ('_OBJC_CLASS_$_FlutterEngine','_OBJC_CLASS_$_FlutterDartProject'))
assert b'initWithName:project:allowHeadlessExecution:restorationEnabled:\0' in obj.read_bytes() or '_objc_msgSend$initWithName:project:allowHeadlessExecution:restorationEnabled:' in m['undefined']
ccargs=['-Xcc','-nostdinc','-Xcc','-isystem','-Xcc',str(clangresource/'include'),'-Xcc','-I'+str(pins),'-Xcc','-isystem','-Xcc',str(compat),'-Xcc','-fmodule-map-file='+str(shims/'module.modulemap'),'-Xcc','-fmodule-map-file='+str(port/'module.modulemap')]
flags=[swift,'-target',target,'-resource-dir',resource,'-I',module.parent,'-I',shims,'-I',port,*ccargs,'-parse-as-library','-swift-version','5','-Osize','-module-name','InternalFlutterSwift','-Xfrontend','-enable-objc-interop','-Xfrontend','-disable-objc-attr-requires-foundation-module','-Xfrontend','-disable-implicit-concurrency-module-import','-Xfrontend','-disable-implicit-string-processing-module-import']
native=out/'LaunchEngine.o';generated=out/'InternalFlutterSwift.launch-generated.h'
ec=run('actual-old-launch-swift',[*flags,'-Xfrontend','-emit-clang-header-min-access','-Xfrontend','internal','-emit-object','-emit-objc-header','-emit-objc-header-path',generated,port/'LaunchEngine.swift','-o',native])
s['actual_native_swift_exit']=ec
if ec:write();sys.exit(0)
m=macho(native);s['native_swift']=m
assert {'_OBJC_CLASS_$_FlutterLaunchEngine','_OBJC_METACLASS_$_FlutterLaunchEngine'}<=set(m['definitions'])
assert '_FlutterOldCreateLaunchEngine' in m['undefined']
assert '_OBJC_CLASS_$_NSObject' in m['undefined']
h=generated.read_text()
assert '@interface FlutterLaunchEngine' in h and all(name in h for name in ('acquireEngine','takeEngine'))
s['generated_header_sha256']=sha(generated)
ir=out/'LaunchEngine.ll';s['actual_ir_exit']=run('actual-old-launch-ir',[*flags,'-emit-ir',port/'LaunchEngine.swift','-o',ir])
if s['actual_ir_exit']==0:
 t=ir.read_text();assert 'arm64-apple-ios15.0.0' in t and 'FlutterOldCreateLaunchEngine' in t;s['ir_sha256']=sha(ir)
s['source_port_candidate_only']=True
s['ready_for_independent_objc_consumer']=True
write()
