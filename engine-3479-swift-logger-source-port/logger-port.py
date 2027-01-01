#!/usr/bin/env python3
"""Native old ConnectionCollection with genuine ObjC root and Swift dictionary semantics."""
import pathlib,sys,subprocess,hashlib,json,struct,difflib,re
prior,tool,resource,clangresource,shims,compat,out,guard_obj=map(pathlib.Path,sys.argv[1:]);swift=tool/'usr/bin/swiftc';clang=tool/'usr/bin/clang';target='arm64-apple-ios15.0'
module=prior/'core-target/Swift.swiftmodule';pins=out/'public-objc4';port=out/'port';port.mkdir()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(module)=='ab8426fcadce430ca5424c15d396211b905f6411d7c4dd2ab0ac8c45e801401f'
summary={'profile':'separate-3479-genuine-logger-swift-source-port','engine':'89c39edfdfae2949f6806e4a315c0c08522238b7','exact_upstream_source_blob':'089b2068a3bcf185d6d55b3b218e01c3e9ccf49b','canonical_credit':0,'target':target,'source_module_sha256':sha(module),'source_module_rebuilt':False,'objc4_pin':'fb265098298302243cd7eeaa1f63f0ba7786dd9a','apple_sdk_used':False,'fake_foundation_module':False,'device_runtime_verified':False,'swiftui_translation_solved':False}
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

original=(out/'source/Logger.swift').read_text()
assert original.count('import Darwin\nimport Foundation')==1
syslog=(out/'source/syslog-public.h').read_text();arm=(out/'source/arm-types-public.h').read_text();oldarm=(out/'source/arm-types-old-public.h').read_text();stdio=(out/'source/stdio-public.h').read_text();stdlib=(out/'source/stdlib-public.h').read_text()
assert re.search(r"(?m)^#define LOG_ALERT\s+1\b",syslog)
assert re.search(r"(?m)^void\s+vsyslog\(int, const char \*, __darwin_va_list\) __printflike\(2, 0\) __not_tail_called;$",syslog)
for source in (arm,oldarm):assert re.search(r"typedef __builtin_va_list\s+__darwin_va_list;",source)
assert "extern FILE *__stdoutp;" in stdio and re.search(r"#define\s+stdout\s+__stdoutp",stdio)
assert re.search(r"int\s+fflush\(FILE \*\);",stdio) and re.search(r"int\s+fputs\(const char \* __restrict, FILE \* __restrict\)",stdio)
assert re.search(r"void\s+abort\(void\) __cold __dead2;",stdlib)
observed=set(re.findall(r"\(undefined\) external (\S+)",(out/'old-official-observed-imports.txt').read_text()))
public_imports={'_vsyslog','_fputs','_fflush','___stdoutp','_abort'}
assert public_imports<=observed
summary["public_old_logger_imports_observed"]=sorted(public_imports)
guard=macho(guard_obj);assert guard["sha256"]=="23b6f79dbffe5cd23420e4b083b1bd4a8853d11936fb2899128be2e368cbfa84"
summary["shared_same_version_string_guard_artifact_id"]=18379815768
summary["shared_same_version_string_guard_sha256"]=guard['sha256']
(port/'LoggerRuntimePublic.h').write_text(r"""
#import <objc/NSObject.h>
int FlutterConnectionIsNSStringObject(void * _Nonnull object);
void FlutterLoggerSyslog(const char * _Nonnull value);
void FlutterLoggerStdout(const char * _Nonnull value);
void abort(void) __attribute__((noreturn));
""")
(port/'module.modulemap').write_text('module LoggerRuntime { requires objc header "LoggerRuntimePublic.h" export * }\n')
(port/'LoggerRuntime.m').write_text(r"""
#import "LoggerRuntimePublic.h"
#include <stdio.h>
#include <stdarg.h>
extern FILE *__stdoutp;
extern void vsyslog(int, const char *, va_list) __attribute__((format(printf,2,0)));
enum { FlutterLoggerLogAlert = 1 };
_Static_assert(__builtin_types_compatible_p(__typeof__(&vsyslog),void (*)(int,const char*,va_list)),"public Darwin va_list ABI");
static void flutterLoggerVsyslog(const char* format, ...) {
  va_list args; va_start(args,format);
  vsyslog(FlutterLoggerLogAlert,format,args);
  va_end(args);
}
void FlutterLoggerSyslog(const char* value) { flutterLoggerVsyslog("%s", value); }
void FlutterLoggerStdout(const char* value) {
  fputs(value,__stdoutp); fputs("\n",__stdoutp); fflush(__stdoutp);
}
""")
cobj=out/'LoggerRuntime.o'
assert run('native-actual-logger-c-wrapper',[clang,'-target',target,'-fobjc-runtime=ios-15.0.0','-fno-objc-arc','-nostdinc','-isystem',clangresource/'include','-I',pins,'-isystem',compat,'-I',port,'-O2','-fno-builtin-fputs','-c',port/'LoggerRuntime.m','-o',cobj])==0
cm=macho(cobj);assert {'_FlutterLoggerSyslog','_FlutterLoggerStdout'}<=set(cm['native_external_definitions'])
assert {'_vsyslog','_fputs','_fflush','___stdoutp'}<=set(cm['native_undefined']),cm
summary['native_public_c_wrapper']=cm
# Preserve all original Logger bodies except concrete system C boundaries
# and explicit public Objective-C string bridge entry points.
adapted=original.replace('import Darwin\nimport Foundation','import LoggerRuntime')
methods=('logInfo','logImportant','logWarning','logError','logFatal','logDirect')
for name in methods:
 signature='@objc public static func '+name+'(_ message: String)'
 assert adapted.count(signature)==1
 adapted=adapted.replace(signature,signature.replace('@objc ',''))
end='\n}\n\n@objc(FlutterOutputWriter)'
assert adapted.count(end)==1
wrappers='\n'
for name in methods:
 wrappers+=f'''  @objc({name}:)
  public static func {name}Object(_ message: AnyObject) {{
    {name}(FlutterLoggerBridgeString(message))
  }}

'''
adapted=adapted.replace(end,wrappers+end,1)
oldproto='@objc(FlutterOutputWriter)\npublic protocol OutputWriter {\n  func writeLine(level: LogLevel, _ message: String)\n}'
newproto='''@objc(FlutterOutputWriter)
public protocol OutputWriter {
  func writeLine(level: LogLevel, _ message: AnyObject)
}

public extension OutputWriter {
  func writeLine(level: LogLevel, _ message: String) {
    let object = message as AnyObject
    precondition(FlutterConnectionIsNSStringObject(Unmanaged.passUnretained(object).toOpaque()) != 0)
    writeLine(level: level, object)
  }
}

private func FlutterLoggerBridgeString(_ object: AnyObject) -> String {
  precondition(FlutterConnectionIsNSStringObject(Unmanaged.passUnretained(object).toOpaque()) != 0)
  guard let value = object as? String else { preconditionFailure("NSString could not bridge to Swift.String") }
  return value
}'''
assert adapted.count(oldproto)==1
adapted=adapted.replace(oldproto,newproto,1)
for cls in ('SyslogOutputWriter','StdoutOutputWriter'):
 oldclass='final class '+cls+': OutputWriter {\n'
 newclass=oldclass+'''  func writeLine(level: LogLevel, _ message: AnyObject) {
    writeLine(level: level, FlutterLoggerBridgeString(message))
  }

'''
 assert adapted.count(oldclass)==1
 adapted=adapted.replace(oldclass,newclass,1)
oldsys='message.withCString { vsyslog(LOG_ALERT, "%s", getVaList([$0])) }'
newsys='message.withCString { FlutterLoggerSyslog($0) }'
oldstdout='fputs(message, stdout)\n    fputs("\\n", stdout)\n    fflush(stdout)'
newstdout='message.withCString { FlutterLoggerStdout($0) }'
assert adapted.count(oldsys)==adapted.count(oldstdout)==1
adapted=adapted.replace(oldsys,newsys,1).replace(oldstdout,newstdout,1)
for needle in ('private static var shared = Logger()','self.outputWriter = outputWriter','self.logLevel = logLevel','if level.rawValue >= logLevel.rawValue','outputWriter.writeLine(level: level, message)','shared = Logger(outputWriter: newValue, logLevel: shared.logLevel)','shared = Logger(outputWriter: shared.outputWriter, logLevel: newValue)','shared.log(level: .fatal, message)','    abort()','shared.outputWriter.writeLine(level: .important, message)'):
 assert original.count(needle)==adapted.count(needle)==1,needle
sp=port/'Logger.swift';sp.write_text(adapted)
(out/'logger-source-port.diff').write_text(''.join(difflib.unified_diff(original.splitlines(True),adapted.splitlines(True),fromfile='old-exact',tofile='genuine-logger-source-port')))
# Linux host original and adapted variants: only strip ObjC annotations for
# Linux host, use real Foundation NSString and real libc output wrappers.
hostmodule=out/'logger-host-c';hostmodule.mkdir()
(hostmodule/'LoggerHost.h').write_text('void FlutterLoggerSyslog(const char* value);\nvoid FlutterLoggerStdout(const char* value);\n')
(hostmodule/'module.modulemap').write_text('module LoggerHostC { header "LoggerHost.h" export * }\n')
(hostmodule/'LoggerHost.c').write_text(r"""
#include <stdio.h>
#include <stdarg.h>
#include <syslog.h>
#include "LoggerHost.h"
static void flutterLoggerVsyslog(const char* format, ...) {
 va_list args; va_start(args,format); vsyslog(LOG_ALERT,format,args); va_end(args);
}
void FlutterLoggerSyslog(const char* value) { flutterLoggerVsyslog("%s",value); }
void FlutterLoggerStdout(const char* value) { fputs(value,stdout); fputs("\n",stdout); fflush(stdout); }
""")
hostc=out/'LoggerHost.o'
assert run('host-build-real-c-wrapper',[clang,'-O2','-fno-builtin-fputs','-c',hostmodule/'LoggerHost.c','-o',hostc])==0
def stripobjc(src):return re.sub(r"@objc(?:\([^)]*\))?\s*","",src)
ho=stripobjc(original).replace('import Darwin\nimport Foundation','import Glibc\nimport Foundation\nimport LoggerHostC').replace('#if os(iOS)','#if os(iOS) || os(Linux)')
ha=stripobjc(adapted).replace('import LoggerRuntime','import Glibc\nimport Foundation\nimport LoggerHostC').replace('#if os(iOS)','#if os(iOS) || os(Linux)')
ha+='''

private func FlutterConnectionIsNSStringObject(_ ptr: UnsafeMutableRawPointer) -> Int32 {
  let object = Unmanaged<AnyObject>.fromOpaque(ptr).takeUnretainedValue()
  return object is NSString ? 1 : 0
}
'''
harness=out/'main.swift'
harness.write_text(r'''
import Foundation
import Glibc

struct Entry: Equatable {
 let level: Int
 let bytes: [UInt8]
 init(_ level: LogLevel, _ message: String) { self.level=level.rawValue; self.bytes=Array(message.utf8) }
}
final class RecordingWriter: OutputWriter {
 var entries:[Entry]=[]
 #if ADAPTED
 func writeLine(level: LogLevel, _ message: AnyObject) {
   guard message is NSString, let value=message as? String else { fatalError("writer received wrong object") }
   entries.append(Entry(level,value))
 }
 #else
 func writeLine(level: LogLevel, _ message: String) { entries.append(Entry(level,message)) }
 #endif
}
final class FatalWriter: OutputWriter {
 #if ADAPTED
 func writeLine(level: LogLevel, _ message: AnyObject) {
   guard message is NSString, let value=message as? String else { fatalError("writer received wrong object") }
   FileHandle.standardOutput.write(Data("FATAL_WRITE|\(level.rawValue)|\(value)\n".utf8))
 }
 #else
 func writeLine(level: LogLevel, _ message: String) {
   FileHandle.standardOutput.write(Data("FATAL_WRITE|\(level.rawValue)|\(message)\n".utf8))
 }
 #endif
}
if CommandLine.arguments.contains("--fatal") {
 Logger.outputWriter=FatalWriter(); Logger.logLevel = .fatal
 Logger.logFatal("fatal %s")
 fatalError("fatal returned")
}
if CommandLine.arguments.contains("--stdout") {
 StdoutOutputWriter().writeLine(level:.info,"literal %s\u{0000}tail")
 exit(0)
}
var passes=0
func check(_ ok: @autoclosure () -> Bool, _ label: String) {
 guard ok() else { print("FAIL",label); exit(1) };passes+=1;print("PASS",label)
}
let levels:[LogLevel]=[.info,.warning,.error,.important,.fatal]
check(levels.map{$0.rawValue} == [0,1,2,3,4],"severity ABI")
for threshold in levels {
 for level in levels {
  let w=RecordingWriter()
  let l=Logger(outputWriter:w,logLevel:threshold)
  let message="nfd=e\u{0301}\u{1f600}\u{0000}%s"
  l.log(level:level,message)
  check(w.entries == (level.rawValue>=threshold.rawValue ? [Entry(level,message)] : []),"matrix \(threshold.rawValue) \(level.rawValue)")
 }
}
let w=RecordingWriter()
Logger.outputWriter=w;Logger.logLevel = .warning
Logger.logInfo("skip")
Logger.logWarning("warn")
Logger.logError("error")
Logger.logImportant("important")
Logger.logDirect("force\u{0000}\u{1f600}")
check(w.entries == [Entry(.warning,"warn"),Entry(.error,"error"),Entry(.important,"important"),Entry(.important,"force\u{0000}\u{1f600}")],"static filtering and unconditional direct")
let w2=RecordingWriter();Logger.outputWriter=w2
check(Logger.logLevel == .warning,"writer replacement preserves level")
Logger.logInfo("skip");Logger.logWarning("new")
check(w2.entries == [Entry(.warning,"new")],"new writer receives event")
check(w.entries.count==4,"old writer untouched")
Logger.logLevel = .fatal;Logger.logError("skip");Logger.logDirect("always")
check(w2.entries == [Entry(.warning,"new"),Entry(.important,"always")],"direct bypasses level")
let inst=Logger(outputWriter:w2,logLevel:.fatal);inst.log(level:.fatal,"fatal instance does not abort")
check(w2.entries.last == Entry(.fatal,"fatal instance does not abort"),"instance fatal severity logs without abort")
print("LOGGER_HOST_BEHAVIOR_CHECKS",passes)
''')
def host_build(name,src,adapt=False):
 f=out/(name+'.swift');f.write_text(src);bin=out/name
 args=[swift,'-O','-I',hostmodule]
 if adapt:args+=['-D','ADAPTED']
 return run(name+'-build',[*args,f,harness,hostc,'-o',bin]),bin
ec,bin=host_build('host-original',ho)
if ec:
 # Any Linux importer syntax failure is a host-platform adaptation only,
 # not a claimed success of the exact original importer.
 ho=ho.replace(oldsys,newsys,1).replace(oldstdout,newstdout,1)
 ec,bin=host_build('host-original-c-boundary-adapted',ho)
 summary['original_host_concrete_c_boundary_adapted']=True
else:summary['original_host_concrete_c_boundary_adapted']=False
assert ec==0
ec2,bin2=host_build('host-adapted',ha,True);assert ec2==0
host_results=[]
for name,exe in [('original',bin),('adapted',bin2)]:
 assert run('host-'+name+'-behavior',[exe])==0
 log=(out/('host-'+name+'-behavior.log')).read_text()
 assert 'LOGGER_HOST_BEHAVIOR_CHECKS 32' in log,log
 proc=subprocess.run([str(exe),'--fatal'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
 assert proc.returncode==-6 and b'FATAL_WRITE|4|fatal %s' in proc.stdout,(proc.returncode,proc.stdout)
 (out/('host-'+name+'-fatal.stdout')).write_bytes(proc.stdout)
 outp=subprocess.run([str(exe),'--stdout'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
 assert outp.returncode==0 and outp.stdout==b'literal %s\n',(outp.returncode,outp.stdout)
 (out/('host-'+name+'-stdout.log')).write_bytes(outp.stdout)
 host_results.append({'profile':name,'behavior_checks':32,'fatal_sigabrt':True,'stdout_exact_sha256':hashlib.sha256(outp.stdout).hexdigest()})
 exe.unlink()
assert (out/'host-original-behavior.log').read_bytes()==(out/'host-adapted-behavior.log').read_bytes()
summary['host_semantics_proof']=host_results
hostc.unlink()
# Native exact older public Swift module, actual original Logger code effects.
ccargs=['-Xcc','-nostdinc','-Xcc','-isystem','-Xcc',str(clangresource/'include'),'-Xcc','-I'+str(pins),'-Xcc','-isystem','-Xcc',str(compat),'-Xcc','-fmodule-map-file='+str(shims/'module.modulemap'),'-Xcc','-fmodule-map-file='+str(port/'module.modulemap')]
flags=[swift,'-target',target,'-resource-dir',resource,'-I',module.parent,'-I',shims,'-I',port,*ccargs,'-parse-as-library','-O','-module-name','InternalFlutterSwiftCommon','-Xfrontend','-enable-objc-interop','-Xfrontend','-disable-objc-attr-requires-foundation-module','-Xfrontend','-disable-implicit-concurrency-module-import','-Xfrontend','-disable-implicit-string-processing-module-import']
obj=out/'Logger.o';hdr=out/'InternalFlutterSwiftCommon.logger-generated.h'
ec=run('native-actual-logger-source-port',[*flags,'-emit-object','-emit-objc-header','-emit-objc-header-path',hdr,sp,'-o',obj],120)
summary['actual_native_exit']=ec
if ec==0:
 native=macho(obj);names=set(native['native_undefined']);defs=set(native['native_external_definitions'])
 assert {'_OBJC_CLASS_$_FlutterLogger','_OBJC_METACLASS_$_FlutterLogger'}<=defs
 assert {'_FlutterConnectionIsNSStringObject','_FlutterLoggerSyslog','_FlutterLoggerStdout','_abort','_swift_dynamicCast'}<=names,(names)
 assert not any('_cocoaString' in n for n in names)
 h=hdr.read_text()
 for name in ('FlutterLogger','FlutterLogLevel','FlutterOutputWriter','logInfo:','logImportant:','logWarning:','logError:','logFatal:','logDirect:','writeLineWithLevel:','outputWriter','logLevel'):
  assert name in h,name
 summary['actual_native_swift']=native
 stock=json.loads((out/'stock-logger-selectors.json').read_text())
 data=obj.read_bytes();off=32;selectors=set()
 for _ in range(struct.unpack_from("<I",data,16)[0]):
  cmd,n=struct.unpack_from("<II",data,off)
  if cmd==0x19:
   nsects=struct.unpack_from("<I",data,off+64)[0]
   for i in range(nsects):
    section=off+72+80*i
    name=data[section:section+16].split(b"\0",1)[0]
    if name==b"__objc_methname":
     addr,size,pos=struct.unpack_from("<QQI",data,section+32)
     selectors.update(x.decode(errors="replace") for x in data[pos:pos+size].split(b"\0") if x)
  off+=n
 assert set(stock['actual_logger_selectors'])<=selectors,(stock['actual_logger_selectors'],sorted(selectors))
 summary['actual_native_stock_objc_selectors_verified']=stock['actual_logger_selectors']
 summary['stock_selector_metadata_receipt_sha256']=sha(out/'stock-logger-selectors.json')
 summary['generated_header_sha256']=sha(hdr)
 summary['swift_undefined_observed_in_old_public']=sorted(names&observed)
 summary['swift_undefined_not_observed_in_old_public']=sorted(names-observed)
 summary['modified_source_objc_string_pointer_slots_not_original_typed_nsstring']=True
 summary['scope']='Actual old Logger logic, host original/control equivalence, real Darwin C calls, native ARM64 Swift and ObjC ABI boundaries; no final linkage/device/runtime/GPU claim.'
(out/'logger-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print('OLDER_LOGGER_ACTUAL_SOURCE_PORT',json.dumps(summary),flush=True)
assert ec==0
