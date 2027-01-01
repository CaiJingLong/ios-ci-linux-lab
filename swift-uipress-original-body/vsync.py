#!/usr/bin/env python3
"""Actual old Swift bodies through minimal public source-backed ObjC imports.
Only documented constructor, run-loop, and plist Boolean bridge substitutions.
No canonical target credit, no SDK or fabricated provider."""
import pathlib,sys,subprocess,hashlib,json,struct,re,difflib
prior,tool,resource,clangresource,shims,sdk,pins,out=map(pathlib.Path,sys.argv[1:])
swift=tool/'usr/bin/swiftc';clang=tool/'usr/bin/clang';target='arm64-apple-ios15.0'
port=out/'port';port.mkdir();module=prior/'core-target/Swift.swiftmodule'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(module)=='ab8426fcadce430ca5424c15d396211b905f6411d7c4dd2ab0ac8c45e801401f'
s={'engine':'89c39edfdfae2949f6806e4a315c0c08522238b7','profile':'actual old Swift source bodies with real public Objective-C bridge calls','canonical_credit':0,'apple_sdk_used':False,'device_runtime_verified':False,'actor_isolation_equivalence_verified':False,'source_module_sha256':sha(module)}
def run(name,args,timeout=180):
 args=list(map(str,args));(out/(name+'.argv.json')).write_text(json.dumps(args,indent=2))
 try:q=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout);ec=q.returncode;data=q.stdout
 except subprocess.TimeoutExpired as e:ec=124;data=e.stdout or b''
 (out/(name+'.log')).write_bytes(data);print('EXIT',name,ec,flush=True);print('\n'.join(data.decode(errors='replace').splitlines()[-50:]),flush=True);return ec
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

# Pin both old upstream native bridges; their Swift aliases and selectors are unchanged.
task=(out/'source/FlutterFMLTaskRunner.h').read_text();trace=(out/'source/FlutterTracing.h').read_text()
assert 'NS_SWIFT_NAME(TaskRunner)' in task and '- (void)postTask:(void (^)(void))task;' in task and '- (BOOL)runsTasksOnCurrentThread;' in task
assert 'NS_SWIFT_NAME(Tracing)' in trace and '+ (void)tracePlatformVsyncWithStartTime:' in trace
# Public compatible SDK headers are public third-party declarations, not Apple's SDK.
# Require actual public declarations and real source wrappers below; no synthetic definitions of system classes.
frameworks=sdk/'System/Library/Frameworks'
headers='\n'.join(p.read_text(errors='ignore') for p in frameworks.glob('*/Headers/*.h') if p.parent.parent.name in ('UIKit.framework','Foundation.framework','QuartzCore.framework','CoreFoundation.framework'))
for needle in ('preferredFrameRateRange','preferredFramesPerSecond','targetTimestamp','maximumFramesPerSecond','NSRunLoopCommonModes','objectForInfoDictionaryKey'):
 assert needle in headers,needle
h=r'''#import <objc/NSObject.h>
#include <stdint.h>
#define NS_SWIFT_NAME(_name) __attribute__((swift_name(#_name)))
#define NS_ASSUME_NONNULL_BEGIN _Pragma("clang assume_nonnull begin")
#define NS_ASSUME_NONNULL_END _Pragma("clang assume_nonnull end")
typedef double CFTimeInterval;
typedef double NSTimeInterval;
typedef struct CAFrameRateRange { float minimum; float maximum; float preferred; } CAFrameRateRange;
NS_ASSUME_NONNULL_BEGIN
@interface CADisplayLink : NSObject
@property(nonatomic,getter=isPaused) BOOL paused;
@property(nonatomic) NSInteger preferredFramesPerSecond;
@property(nonatomic) CAFrameRateRange preferredFrameRateRange __attribute__((availability(ios,introduced=15.0)));
@property(nonatomic,readonly) CFTimeInterval timestamp;
@property(nonatomic,readonly) CFTimeInterval targetTimestamp;
- (void)invalidate;
@end
@interface UIScreen : NSObject
@property(class,nonatomic,readonly) UIScreen *mainScreen NS_SWIFT_NAME(main);
@property(nonatomic,readonly) NSInteger maximumFramesPerSecond;
@end
NS_SWIFT_NAME(TaskRunner)
@interface FlutterFMLTaskRunner : NSObject
- (void)postTask:(void (^)(void))task;
- (BOOL)runsTasksOnCurrentThread;
@end
NS_SWIFT_NAME(Tracing)
@interface FlutterTracing : NSObject
+ (void)tracePlatformVsyncWithStartTime:(NSTimeInterval)startTime targetTime:(NSTimeInterval)targetTime;
@end
CADisplayLink *FlutterOldMakeDisplayLink(id target, SEL selector);
void FlutterOldAddDisplayLinkToCurrentCommonMode(CADisplayLink *link);
BOOL FlutterOldMaxRefreshRateEnabledOnPhone(void);
CFTimeInterval CACurrentMediaTime(void);
double round(double x);
NS_ASSUME_NONNULL_END
'''
# NSInteger matches arm64 public NSObjCRuntime signed long; avoid a fake Foundation module.
h=h.replace('typedef double CFTimeInterval;', 'typedef long NSInteger;\ntypedef double CFTimeInterval;')
(port/'PublicBridge.h').write_text(h);(port/'module.modulemap').write_text('module FlutterOldVSyncBridge { requires objc header "PublicBridge.h" export * }\n')
wrapper=r'''#import <Foundation/Foundation.h>
#import <QuartzCore/QuartzCore.h>
#import <UIKit/UIKit.h>
CADisplayLink *FlutterOldMakeDisplayLink(id target, SEL selector) {
  return [CADisplayLink displayLinkWithTarget:target selector:selector];
}
void FlutterOldAddDisplayLinkToCurrentCommonMode(CADisplayLink *link) {
  [link addToRunLoop:NSRunLoop.currentRunLoop forMode:NSRunLoopCommonModes];
}
BOOL FlutterOldMaxRefreshRateEnabledOnPhone(void) {
  id value=[NSBundle.mainBundle objectForInfoDictionaryKey:@"CADisableMinimumFrameDurationOnPhone"];
  // Source-backed Swift conditional NSNumber-to-Bool bridge: only numeric one
  // is true; zero, non-number and non-Boolean numeric values are false.
  return [value isKindOfClass:NSNumber.class] && [(NSNumber*)value isEqualToNumber:@1];
}
'''
(port/'NativeBridge.m').write_text(wrapper)
wrapper_obj=out/'VSyncRuntime.o'
s['native_bridge_exit']=run('native-bridge',[clang,'-target',target,'-isysroot',sdk,'-fobjc-arc','-fblocks','-c',port/'NativeBridge.m','-o',wrapper_obj])
if s['native_bridge_exit']==0:
 s['native_bridge']=macho(wrapper_obj)
 assert {'_FlutterOldMakeDisplayLink','_FlutterOldAddDisplayLinkToCurrentCommonMode','_FlutterOldMaxRefreshRateEnabledOnPhone'}<=set(s['native_bridge']['definitions'])
 assert {'_OBJC_CLASS_$_CADisplayLink','_OBJC_CLASS_$_NSRunLoop','_OBJC_CLASS_$_NSBundle','_OBJC_CLASS_$_NSNumber','_NSRunLoopCommonModes'}<=set(s['native_bridge']['undefined'])
ccargs=['-Xcc','-nostdinc','-Xcc','-isystem','-Xcc',str(clangresource/'include'),'-Xcc','-I'+str(pins),'-Xcc','-isystem','-Xcc',str(sdk/'usr/include'),'-Xcc','-fmodule-map-file='+str(shims/'module.modulemap'),'-Xcc','-fmodule-map-file='+str(port/'module.modulemap')]
flags=[swift,'-target',target,'-resource-dir',resource,'-I',module.parent,'-I',shims,'-I',port,*ccargs,'-parse-as-library','-swift-version','5','-Osize','-module-name','InternalFlutterSwift','-Xfrontend','-enable-objc-interop','-Xfrontend','-disable-objc-attr-requires-foundation-module','-Xfrontend','-disable-implicit-concurrency-module-import','-Xfrontend','-disable-implicit-string-processing-module-import']
for name in ('VSyncClient','DisplayLinkManager'):
 orig=(out/'source'/f'{name}.swift').read_text();src=orig
 if name=='VSyncClient':
  subs=[('import Foundation\nimport QuartzCore\nimport UIKit','import FlutterOldVSyncBridge'),('let link = CADisplayLink(target: relay, selector: #selector(VSyncClientRelay.onDisplayLink(_:)))','let link = FlutterOldMakeDisplayLink(relay, #selector(VSyncClientRelay.onDisplayLink(_:)))'),('self.displayLink?.add(to: .current, forMode: .common)','if let link = self.displayLink { FlutterOldAddDisplayLinkToCurrentCommonMode(link) }')]
 else:
  subs=[('import UIKit','import FlutterOldVSyncBridge'),('return Bundle.main.object(forInfoDictionaryKey: disableMinimumFrameDurationOnPhoneKey)\n      as? Bool ?? false','return FlutterOldMaxRefreshRateEnabledOnPhone()'),('let displayLink = CADisplayLink(target: self, selector: #selector(onDisplayLink(_:)))','let displayLink = FlutterOldMakeDisplayLink(self, #selector(onDisplayLink(_:)))')]
 for a,b in subs:assert src.count(a)==1,(name,a);src=src.replace(a,b)
 f=port/f'{name}.swift';f.write_text(src)
 (out/f'{name}.diff').write_text(''.join(difflib.unified_diff(orig.splitlines(True),src.splitlines(True),fromfile='old/'+name+'.swift',tofile='port/'+name+'.swift')))
 row={'original_target_slot':f'obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/{name}.o','source_sha256':sha(out/'source'/f'{name}.swift'),'port_sha256':sha(f),'explicit_adapter_substitutions':len(subs),'canonical_credit':0}
 s[name]=row
 obj=out/f'{name}.o';gen=out/f'InternalFlutterSwift.{name}-generated.h';ir=out/f'{name}.ll'
 row['native_exit']=run(f'{name}-native',[*flags,'-emit-object','-emit-objc-header','-emit-objc-header-path',gen,f,'-o',obj])
 if row['native_exit']==0:
  row['native']=macho(obj);assert '_OBJC_CLASS_$_Flutter'+name in row['native']['definitions'];row['generated_header_sha256']=sha(gen)
  row['ir_exit']=run(f'{name}-ir',[*flags,'-emit-ir',f,'-o',ir])
  if row['ir_exit']==0:row['ir_sha256']=sha(ir)
  # Independently compile generated interface with real public Objective-C headers.
  cp=out/f'{name}-consumer';cp.mkdir()
  (cp/'Bridge.h').write_text('#import <Foundation/Foundation.h>\n#import <UIKit/UIKit.h>\n#import <QuartzCore/QuartzCore.h>\n#import "FlutterFMLTaskRunner.h"\n#import "FlutterTracing.h"\n')
  (cp/'module.modulemap').write_text('module FlutterOldVSyncBridge {requires objc header "Bridge.h" export *}\n')
  m=cp/'Consumer.m'
  if name=='VSyncClient':
   body='FlutterVSyncClient *probe(FlutterFMLTaskRunner *r) { FlutterVSyncClient *c=[[FlutterVSyncClient alloc] initWithTaskRunner:r isVariableRefreshRateEnabled:YES maxRefreshRate:120 callback:^(CFTimeInterval a,CFTimeInterval b){(void)a;(void)b;}];[c await];[c setMaxRefreshRate:60];[c pause];[c invalidate];return c;}'
  else:body='double probe(void) { return FlutterDisplayLinkManager.maxRefreshRateEnabledOnIPhone ? FlutterDisplayLinkManager.displayRefreshRate : 60; }'
  m.write_text('#import "'+gen.name+'"\n'+body+'\n')
  dest=cp/'Consumer.o'
  row['consumer_exit']=run(f'{name}-consumer',[clang,'-target',target,'-isysroot',sdk,'-fobjc-arc','-fblocks','-fmodules','-I',out,'-I',out/'source','-I',cp,'-fmodule-map-file='+str(cp/'module.modulemap'),'-c',m,'-o',dest])
  if row['consumer_exit']==0:row['consumer_native']=macho(dest)
(out/'summary.json').write_text(json.dumps(s,indent=2));print('OLD_VSYNC_DISPLAY_ACTUAL_RESULT',json.dumps(s),flush=True)
