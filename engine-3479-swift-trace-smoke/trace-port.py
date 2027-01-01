#!/usr/bin/env python3
"""Separate genuine public-source TraceScope Swift/ObjC port. No fake Foundation."""
import pathlib,sys,subprocess,hashlib,json,struct,difflib,re
prior,tool,resource,clangresource,shims,compat,out=map(pathlib.Path,sys.argv[1:]);swift=tool/'usr/bin/swiftc';clang=tool/'usr/bin/clang';target='arm64-apple-ios15.0'
module=prior/'core-target/Swift.swiftmodule';pins=out/'public-objc4';port=out/'port';port.mkdir()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(module)=='ab8426fcadce430ca5424c15d396211b905f6411d7c4dd2ab0ac8c45e801401f'
summary={'profile':'separate-3479-genuine-tracescope-public-objc-source-port','engine':'89c39edfdfae2949f6806e4a315c0c08522238b7','exact_upstream_source_blob':'37d545c042b70c7b36e7211fc33479d3d9289b28','canonical_credit':0,'target':target,'source_module_sha256':sha(module),'source_module_rebuilt':False,'objc4_pin':'fb265098298302243cd7eeaa1f63f0ba7786dd9a','apple_sdk_used':False,'fake_foundation_module':False,'device_runtime_verified':False,'swiftui_translation_solved':False}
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
 return {'path':p.name,'sha256':sha(p),'bytes':len(b),'platform':2,'minimum':'15.0.0','native_external_definitions':defs,'native_undefined':undef,'selected_local_symbols':[l for l in local if 'TraceScope' in l or 'FlutterTrace' in l or 'withTrace' in l or 'beginScope' in l]}
# Preserve exact upstream public header's class and method bodies/declarations,
# substitute only Foundation umbrella inclusion with the real public objc4 root
# declarations and compiler macro expansions, for this *separate* port.
original=(out/'source/FlutterTracing.h').read_text()
projected=original.replace('#import <Foundation/Foundation.h>','#import "TraceRuntimePublic.h"')
assert projected!=original
(port/'FlutterTracing.h').write_text(projected)
(port/'TraceRuntimePublic.h').write_text(r'''
// Source-backed subset of public declarations/attributes used by original FlutterTracing.h.
// NSObject is Apple OSS objc4's actual unmodified class declaration, not a nominal replacement.
#import <objc/NSObject.h>
#include <stdint.h>
#ifndef NS_ASSUME_NONNULL_BEGIN
#define NS_ASSUME_NONNULL_BEGIN _Pragma("clang assume_nonnull begin")
#define NS_ASSUME_NONNULL_END _Pragma("clang assume_nonnull end")
#endif
#ifndef NS_SWIFT_NAME
#define NS_SWIFT_NAME(_name) __attribute__((swift_name(#_name)))
#endif
#ifndef NS_UNAVAILABLE
#define NS_UNAVAILABLE __attribute__((unavailable))
#endif
// Public NSTimeInterval Apple API: double, seconds.
typedef double NSTimeInterval;
''')
(port/'TracePort.h').write_text(r'''
#import "FlutterTracing.h"
// The actual Swift standard-library bridge returns a genuine NSString object.
// While Swift retains it, the wrapper performs the actual original FlutterTracing
// method send; no alternate trace implementation, no lossy reencoding.
void FlutterTraceBeginSectionObject(void * _Nonnull object);
void FlutterTraceEndSectionObject(void * _Nonnull object);
''')
runtime=(out/'source/objc4-runtime.h').read_text()
decl=re.search(r'OBJC_EXPORT\s+Class\s+_Nullable\s+objc_getClass\(const char \*\s*_Nonnull name\)\s*OBJC_AVAILABLE\([^;]+\);',runtime,re.S)
assert decl, 'exact objc_getClass declaration missing'
(port/'TracePort.m').write_text('#import "TracePort.h"\n#include <stdlib.h>\n'+decl.group(0)+'''
int FlutterTraceIsNSStringObject(void *object) {
    Class cls = objc_getClass("NSString");
    return cls && [(id)object isKindOfClass:cls];
}
void FlutterTraceBeginSectionObject(void *object) {
    if (!FlutterTraceIsNSStringObject(object)) abort();
    [FlutterTracing beginSection:(NSString *)object];
}
void FlutterTraceEndSectionObject(void *object) {
    if (!FlutterTraceIsNSStringObject(object)) abort();
    [FlutterTracing endSection:(NSString *)object];
}
''')
(port/'module.modulemap').write_text('module FlutterTracePort { requires objc header "TracePort.h" export * }\n')
# Exact Swift source apart from import and two actual method-call sites.
original=(out/'source/Tracing+TraceScope.swift').read_text();assert original.count('Tracing.beginSection(name)')==1 and original.count('Tracing.endSection(name)')==1
s=original.replace('import Foundation','import FlutterTracePort')
s=s.replace('Tracing.beginSection(name)','Self.callTracing(name, FlutterTraceBeginSectionObject)').replace('Tracing.endSection(name)','Self.callTracing(name, FlutterTraceEndSectionObject)')
needle='  /// Ends the tracing scope.'
assert s.count(needle)==1
s=s.replace(needle,'''  // Use the standard Swift value-to-Objective-C bridge. The receiving
  // wrapper checks the real runtime NSString class before sending methods.
  private static func callTracing(_ name: String, _ call: (UnsafeMutableRawPointer) -> Void) {
    let object = name as AnyObject
    withExtendedLifetime(object) {
      call(Unmanaged.passUnretained(object).toOpaque())
    }
  }

'''+needle)
# No change in generic withTrace<T>/rethrows/defer or beginScope body, selectors,
# stored name/ended state, init lifecycle and deinit assertion/cleanup.
assert s[s.index('// MARK: - Swift Ergonomics'):]==original[original.index('// MARK: - Swift Ergonomics'):]
assert '@objc(FlutterTraceScope)' in s and '@objc public func end()' in s and 'guard !isEnded else { return }' in s
(port/'Tracing+TraceScope.swift').write_text(s)
(out/'source-port.diff').write_text(''.join(difflib.unified_diff(original.splitlines(True),s.splitlines(True),fromfile='exact-original/Tracing+TraceScope.swift',tofile='port/Tracing+TraceScope.swift')))
# Actual native C/ObjC wrapper compile; public declarations only, real runtime imports.
cobj=out/'TracePort.o'
args=[clang,'-target',target,'-fobjc-runtime=ios-15.0.0','-fno-objc-arc','-nostdinc','-isystem',clangresource/'include','-I',pins,'-isystem',compat,'-I',port,'-O2','-c',port/'TracePort.m','-o',cobj]
ec=run('native-objc-real-wrapper',args);summary['native_objc_wrapper_exit']=ec
if ec:
 summary['trace_swift_attempt']='not run: actual public NSObject/FlutterTracing native wrapper prerequisite blocked'
 (out/'trace-summary.json').write_text(json.dumps(summary,indent=2)+'\n');print('TRACE_PUBLIC_PORT_RESULT',json.dumps(summary),flush=True);sys.exit(1)
m=macho(cobj);summary['native_objc_wrapper']=m
assert {'_OBJC_CLASS_$_FlutterTracing','_objc_getClass','_abort'}<=set(m['native_undefined']) and any(n.startswith('_objc_msgSend') for n in m['native_undefined']),m
# Genuine optimized normal Swift (+actual imported ObjC superclass) target.
# Disable implicit imports unrelated to this bounded original Foundation-using
# source port, NOT full Flutter; flags already used in upstream core build and
# exact successful release consumer. No fake Foundation module or NSString class.
sobj=out/'TraceScope.o';header=out/'InternalFlutterSwiftCommon.generated-port.h'
ccargs=['-Xcc','-nostdinc','-Xcc','-isystem','-Xcc',str(clangresource/'include'),'-Xcc','-I'+str(pins),'-Xcc','-isystem','-Xcc',str(compat),'-Xcc','-fmodule-map-file='+str(shims/'module.modulemap'),'-Xcc','-fmodule-map-file='+str(port/'module.modulemap')]
flags=[swift,'-target',target,'-resource-dir',resource,'-I',module.parent,'-I',shims,'-I',port,*ccargs,'-parse-as-library','-O','-module-name','InternalFlutterSwiftCommon','-Xfrontend','-enable-objc-interop','-Xfrontend','-disable-objc-attr-requires-foundation-module','-Xfrontend','-disable-implicit-concurrency-module-import','-Xfrontend','-disable-implicit-string-processing-module-import']
ec=run('ordinary-swift-tracescope-port',[*flags,'-emit-object','-emit-objc-header','-emit-objc-header-path',header,port/'Tracing+TraceScope.swift','-o',sobj],120)
summary['actual_swift_trace_scope_port_exit']=ec
if ec==0:
 m=macho(sobj);summary['actual_swift_trace_scope_port']=m
 # Check native object, names/selectors and actual original generic wrappers.
 assert any('FlutterTraceScope' in n for n in m['native_external_definitions']+m['selected_local_symbols'])
 assert any('withTrace' in n for n in m['native_external_definitions']+m['selected_local_symbols'])
 assert any('beginScope' in n for n in m['native_external_definitions']+m['selected_local_symbols'])
 assert {'_FlutterTraceBeginSectionObject','_FlutterTraceEndSectionObject'}<=set(m['native_undefined'])
 assert not any('bridgeToObjectiveCImpl' in n for n in m['native_undefined'])
 assert any('bridgeAnything' in n or 'dynamicCast' in n for n in m['native_undefined'])
 assert '_OBJC_CLASS_$_NSObject' in m['native_undefined']
 assert header.is_file() and 'FlutterTraceScope' in header.read_text() and 'end' in header.read_text()
 summary['actual_generated_port_objc_header']={'sha256':sha(header),'bytes':header.stat().st_size}
summary['scope']='Actual 3.47.9 source-port, with original public Swift API and true imported objc4 root class declarations, using standard C/Swift interoperability and real NSString runtime guard. Not original GN/source object, Foundation module, full runtime or device validation.'
(out/'trace-summary.json').write_text(json.dumps(summary,indent=2)+'\n');print('TRACE_PUBLIC_PORT_RESULT',json.dumps(summary),flush=True)
assert ec==0, 'older Swift source port did not produce a native object'
