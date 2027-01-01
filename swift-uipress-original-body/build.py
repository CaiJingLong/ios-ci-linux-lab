#!/usr/bin/env python3
"""One actual Swift original-body source port through documented ObjC ABI.

No Apple SDK, no SwiftUI/Foundation pseudo-module, no fake class definitions.
The narrow Clang module is public compatible declarations only. Native imports
must remain real Objective-C system runtime calls; not a canonical GN object.
"""
import pathlib,sys,subprocess,hashlib,json,struct,re,difflib
prior,tool,resource,clangresource,shims,compat,isim,out=map(pathlib.Path,sys.argv[1:])
swift=tool/'usr/bin/swiftc'; clang=tool/'usr/bin/clang'
target='arm64-apple-ios15.0'
module=prior/'core-target/Swift.swiftmodule';pins=out/'public-objc4';port=out/'port';port.mkdir()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(module)=='ab8426fcadce430ca5424c15d396211b905f6411d7c4dd2ab0ac8c45e801401f'
s={'engine':'89c39edfdfae2949f6806e4a315c0c08522238b7','original_target_slot':'obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/UIPressProxy.o','source_blob_sha':'6b0810f9951807dcae8244cf6c82f7c7fc74f135','profile':'original-UIPressProxy-Swift-body with narrow documented public ObjC compatibility import','target':target,'canonical_credit':0,'source_module_rebuilt':False,'source_module_sha256':sha(module),'apple_sdk_used':False,'device_runtime_verified':False}
def write():
 (out/'summary.json').write_text(json.dumps(s,indent=2,sort_keys=True)+'\n')
 print('UIPRESS_ORIGINAL_BODY_RESULT',json.dumps(s),flush=True)
def run(name,args,timeout=120):
 args=list(map(str,args));(out/(name+'.argv.json')).write_text(json.dumps(args,indent=2)+'\n')
 try: q=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout);data=q.stdout;ec=q.returncode
 except subprocess.TimeoutExpired as e:data=(e.stdout or b'')+b'\nTIMEOUT\n';ec=124
 (out/(name+'.log')).write_bytes(data);print('EXIT',name,ec,flush=True);print('\n'.join(data.decode(errors='replace').splitlines()[-60:]),flush=True)
 return ec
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
# Use exact enum definitions and used selector declarations from independently
# self-authored, pinned public-compatible isim sources. Do not import a fake
# UIKit or Foundation Swift module, implementation, or binary. Scope only to
# documented Objective-C identity/property ABI of UIPress/UIEvent/UIKey/NSCoder.
ui=(isim/'UIKit/UIEvent.h').read_text();key=(isim/'UIKit/UIKeyCommand.h').read_text()
coder=(isim/'Foundation/NSCoder.h').read_text();rt=(isim/'Foundation/NSObjCRuntime.h').read_text()
def enum(src,name,swiftName):
 m=re.search(r'typedef NS_ENUM\(NSInteger, '+name+r'\)\s*\{[^}]+\};',src)
 assert m,name
 return m.group(0)[:-1]+' NS_SWIFT_NAME('+swiftName+');'
def prop(src,cls,decl):
 body=re.search(r'@interface '+cls+r'\s*:[^\n]*\n(.*?)@end',src,re.S).group(1)
 assert body.count(decl)==1,(cls,decl)
 return decl
macros=[]
for name in ('NS_SWIFT_NAME','NS_ENUM','NS_SWIFT_UI_ACTOR'):
 m=re.search(r'(?m)^#define '+name+r'(?:\([^\n]*?\))?[^\n]*$',rt)
 assert m,name;macros.append(m.group(0))
interval=re.search(r'(?m)^typedef double NSTimeInterval NS_SWIFT_NAME\(TimeInterval\);$',rt).group(0)
assert '@interface UIKey : NSObject <NSCopying>' in key and '@interface NSCoder : NSObject' in coder
header='''// Narrow public-declaration Clang-import profile; no framework implementation.
#import <objc/NSObject.h>
#include <stdint.h>
#define NS_ASSUME_NONNULL_BEGIN _Pragma("clang assume_nonnull begin")
#define NS_ASSUME_NONNULL_END _Pragma("clang assume_nonnull end")
#define API_AVAILABLE(...) __attribute__((availability(ios,introduced=13.4)))
'''+ '\n'.join(macros)+'\n'+interval+'\n'+'''NS_ASSUME_NONNULL_BEGIN
@class UIPress, UIEvent;
'''+enum(ui,'UIEventType','UIEvent.EventType')+'\n'+enum(key,'UIPressPhase','UIPress.Phase')+'\n'+'''// Class identities match the public documented Objective-C superclass only.
@interface NSCoder : NSObject
@end
NS_SWIFT_UI_ACTOR
__attribute__((availability(ios,introduced=13.4)))
@interface UIKey : NSObject
@end
NS_SWIFT_UI_ACTOR
@interface UIPress : NSObject
'''+prop(key,'UIPress','@property (nonatomic, readonly) UIPressPhase phase;')+'\n'+prop(key,'UIPress','@property (nullable, nonatomic, readonly) UIKey *key;')+'\n'+'''@end
NS_SWIFT_UI_ACTOR
@interface UIEvent : NSObject
'''+prop(ui,'UIEvent','@property (nonatomic, readonly) UIEventType type;')+'\n'+prop(ui,'UIEvent','@property (nonatomic, readonly) NSTimeInterval timestamp;')+'\n'+'''@end
NS_ASSUME_NONNULL_END
'''
# Explicit Swift names are the public Apple API names, not inferred implementation
# symbols; these ObjC enum values are imported as C NSInteger enums.
# isim NS_SWIFT_UI_ACTOR is empty in the pinned public compatibility profile;
# this probe does not establish identical Apple Swift actor-isolation checking.
assert '#define NS_SWIFT_UI_ACTOR\n' in header
header=header.replace('API_AVAILABLE(ios(13.4))','__attribute__((availability(ios,introduced=13.4)))')
header=header.replace('@property (nullable, nonatomic, readonly) UIKey *key;','@property (nullable, nonatomic, readonly) UIKey *key __attribute__((availability(ios,introduced=13.4)));')
(port/'PublicBridge.h').write_text(header)
(port/'module.modulemap').write_text('module FlutterUIPressPublicBridge { requires objc header "PublicBridge.h" export * }\n')
orig=(out/'source/UIPressProxy.swift').read_text();assert orig.count('import UIKit')==1
src=orig.replace('import UIKit','import FlutterUIPressPublicBridge')
assert src.replace('import FlutterUIPressPublicBridge','import UIKit')==orig
(port/'UIPressProxy.swift').write_text(src)
(out/'source-port.diff').write_text(''.join(difflib.unified_diff(orig.splitlines(True),src.splitlines(True),fromfile='original/UIPressProxy.swift',tofile='source-port/UIPressProxy.swift')))
s['body_unchanged']=True;s['compatibility_header_sha256']=sha(port/'PublicBridge.h')
s['actor_isolation_equivalence_verified']=False
ccargs=['-Xcc','-nostdinc','-Xcc','-isystem','-Xcc',str(clangresource/'include'),'-Xcc','-I'+str(pins),'-Xcc','-isystem','-Xcc',str(compat),'-Xcc','-fmodule-map-file='+str(shims/'module.modulemap'),'-Xcc','-fmodule-map-file='+str(port/'module.modulemap')]
flags=[swift,'-target',target,'-resource-dir',resource,'-I',module.parent,'-I',shims,'-I',port,*ccargs,'-parse-as-library','-swift-version','5','-Osize','-module-name','InternalFlutterSwift','-Xfrontend','-enable-objc-interop','-Xfrontend','-disable-objc-attr-requires-foundation-module','-Xfrontend','-disable-implicit-concurrency-module-import','-Xfrontend','-disable-implicit-string-processing-module-import']
obj=out/'UIPressProxy.o';generated=out/'InternalFlutterSwift.uipress-generated.h'
ec=run('original-body-native',[*flags,'-Xfrontend','-emit-clang-header-min-access','-Xfrontend','internal','-emit-object','-emit-objc-header','-emit-objc-header-path',generated,port/'UIPressProxy.swift','-o',obj])
s['actual_original_body_native_exit']=ec
if ec:
 write();sys.exit(0)
m=macho(obj);s['native_object']=m
assert {'_OBJC_CLASS_$_FlutterUIPressProxy','_OBJC_METACLASS_$_FlutterUIPressProxy'}<=set(m['definitions']),m
assert '_OBJC_CLASS_$_NSObject' in m['undefined'],m
assert any(x.startswith('_objc_msgSend') for x in m['undefined']),m
assert not any('FlutterUIPressPublicBridge' in x and x.startswith('_$s') for x in m['undefined']),m
b=obj.read_bytes()
for name in ('phase','key','type','timestamp','initWithPress:event:','initWithCoder:'):
 assert name.encode()+b'\0' in b or ('_objc_msgSend$'+name) in m['undefined'],name
assert generated.is_file()
h=generated.read_text()
assert '@interface FlutterUIPressProxy' in h and all(name in h for name in ('initWithPress:','initWithCoder:','phase','key','type','timestamp'))
s['generated_header_sha256']=sha(generated)
# Real native Swift IR supplies compiler lowering for all public ObjC calls.
ir=out/'UIPressProxy.ll';ec=run('original-body-ir',[*flags,'-emit-ir',port/'UIPressProxy.swift','-o',ir])
s['actual_original_body_ir_exit']=ec
if ec==0:
 t=ir.read_text()
 assert 'arm64-apple-ios15.0.0' in t and 'FlutterUIPressProxy' in t
 s['ir_sha256']=sha(ir)
# Negative source prevents an accidentally permissive dynamic Any declaration.
negative=port/'Negative.swift';negative.write_text(src.replace('return press.phase','return press.thisPropertyMustNotExist'))
assert negative.read_text()!=src
s['negative_typecheck_exit']=run('negative-unknown-property',[*flags,'-typecheck',negative])
assert s['negative_typecheck_exit']!=0
# Compile an actual Objective-C consumer using the generated header and exact
# bridge declarations, ensuring public method types match real existing users.
consumer=port/'Consumer.m';consumer.write_text('#import "PublicBridge.h"\n#import "InternalFlutterSwift.uipress-generated.h"\nvoid useProxy(FlutterUIPressProxy *p) {\n  UIPressPhase ph = p.phase; UIEventType type = p.type;\n  UIKey *key = p.key; NSTimeInterval t = p.timestamp;\n  (void)ph; (void)type; (void)key; (void)t;\n}\n')
cobj=out/'Consumer.o'
s['generated_header_consumer_exit']=run('generated-header-native-consumer',[clang,'-target',target,'-fobjc-runtime=ios-15.0.0','-fno-objc-arc','-fblocks','-fmodules','-nostdinc','-isystem',clangresource/'include','-I',pins,'-isystem',compat,'-I',port,'-I',out,'-fmodule-map-file='+str(port/'module.modulemap'),'-c',consumer,'-o',cobj])
if s['generated_header_consumer_exit']==0:s['consumer_native']=macho(cobj)
s['eligible_for_independent_profile_review']=s['actual_original_body_ir_exit']==0 and s['generated_header_consumer_exit']==0
write()
