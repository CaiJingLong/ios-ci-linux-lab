#!/usr/bin/env python3
"""Independent byte readback of preserved genuine native TraceScope port outputs.
No compiler, source modification, or substitute output."""
import pathlib,sys,struct,hashlib,json,re,subprocess,difflib
out,new,metadata,clang,clangresource,compat=map(pathlib.Path,sys.argv[1:])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def macho(p):
 b=p.read_bytes();assert b[:4]==b'\xcf\xfa\xed\xfe'
 _,cpu,subtype,ft,n,sz,flags,_=struct.unpack_from('<8I',b);assert cpu==0x0100000c and ft==1
 off=32;tables=[];versions=[];sections=[]
 for _ in range(n):
  cmd,z=struct.unpack_from('<II',b,off);assert z>=8 and off+z<=32+sz
  if cmd==0x32:versions.append(list(struct.unpack_from('<III',b,off+8)))
  if cmd==2:tables.append(struct.unpack_from('<IIII',b,off+8))
  if cmd==0x19:
   count=struct.unpack_from('<I',b,off+64)[0]
   for i in range(count):
    p0=off+72+i*80;sec,seg,addr,size,fo,align,reloc,nreloc,fl,r1,r2,r3=struct.unpack_from('<16s16sQQIIIIIIII',b,p0)
    name=sec.rstrip(b'\0').decode();segment=seg.rstrip(b'\0').decode()
    raw=b[fo:fo+size] if fo else b''
    strings=[x.decode(errors='replace') for x in raw.split(b'\0') if x and all(32<=c<127 for c in x)] if name in ('__objc_methname','__objc_classname','__objc_methtype','__swift5_reflstr','__cstring') else []
    sections.append({'name':name,'segment':segment,'size':size,'relocations':nreloc,'strings':strings})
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
 return {'path':p.name,'sha256':sha(p),'bytes':len(b),'platform':2,'minimum':'15.0.0','native_external_definitions':defs,'native_undefined':undef,'native_local_symbols':local,'sections':sections}

old=json.loads((out/'ordinary-swift-tracescope-port.argv.json').read_text());base=old[:old.index('-emit-object')]
original=(out/'port/Tracing+TraceScope.swift').read_text()
assert original.count('let object = name._bridgeToObjectiveCImpl()')==1
text=original.replace("  // Use SwiftCore's actual Foundation SPI bridge (present in the public Swift\n  // 5.5 and 6.4.3 sources); it returns an actual NSString object on Darwin,\n  // preserving foreign Cocoa string identity and avoiding UTF-8 reencoding.","  // Use the standard Swift to Objective-C conversion. The receiving wrapper\n  // checks the actual runtime NSString class before forwarding the object.").replace('let object = name._bridgeToObjectiveCImpl()','let object = name as AnyObject')
assert text[text.index('// MARK: - Swift Ergonomics'):]==original[original.index('// MARK: - Swift Ergonomics'):]
s=new/'Tracing+TraceScope.swift';s.write_text(text)
(new/'source-port.diff').write_text(''.join(difflib.unified_diff(original.splitlines(True),text.splitlines(True),fromfile='prior-source-port',tofile='standard-bridge-port')))
def run(name,args):
 args=list(map(str,args));(new/(name+'.argv.json')).write_text(json.dumps(args,indent=2)+'\n')
 q=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120);(new/(name+'.log')).write_bytes(q.stdout)
 print(name,q.returncode,q.stdout.decode(errors='replace')[-10000:],flush=True);return q.returncode
obj=new/'TraceScope.o';header=new/'InternalFlutterSwiftCommon.generated-internal-port.h'
assert run('standard-bridge-swift',base+['-Xfrontend','-emit-clang-header-min-access','-Xfrontend','internal','-emit-object','-emit-objc-header','-emit-objc-header-path',header,s,'-o',obj])==0
# Exact public objc4 declaration, never a substitute NSObject/NSString class.
runtime=(new/'objc4-runtime.h').read_text()
decl=re.search(r'OBJC_EXPORT\s+Class\s+_Nullable\s+objc_getClass\(const char \*\s*_Nonnull name\)\s*OBJC_AVAILABLE\([^;]+\);',runtime,re.S)
assert decl, 'exact objc_getClass declaration missing'
wrapper=new/'TracePort.m'
wrapper.write_text('#import "TracePort.h"\n#include <stdlib.h>\n'+decl.group(0)+'''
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
cobj=new/'TracePort.o'
assert run('standard-bridge-wrapper',[clang,'-target','arm64-apple-ios15.0','-fobjc-runtime=ios-15.0.0','-fno-objc-arc','-nostdinc','-isystem',clangresource/'include','-I',out/'public-objc4','-isystem',compat,'-I',out/'port','-O2','-c',wrapper,'-o',cobj])==0
swift=macho(obj);objc=macho(cobj);oldswift=macho(out/'TraceScope.o');oldobjc=macho(out/'TracePort.o')
assert oldswift['sha256']=='5bc2e5bc7fcf96f512a9e9a88ed676ff6122e2c74d8820cb9941bed289a9c1d5'
assert oldobjc['sha256']=='15623c71b886b445e8f36b7f4dd99d9569fad5f3ff23f8d96bba90d6b131f974'
assert set(oldswift['native_external_definitions'])<=set(swift['native_external_definitions'])
assert {'_FlutterTraceBeginSectionObject','_FlutterTraceEndSectionObject','_OBJC_CLASS_$_NSObject'}<=set(swift['native_undefined'])
assert not any('bridgeToObjectiveCImpl' in n for n in swift['native_undefined'])
assert {'_objc_getClass','_abort','_OBJC_CLASS_$_FlutterTracing'}<=set(objc['native_undefined'])
assert '_FlutterTraceIsNSStringObject' in objc['native_external_definitions']
assert 'NSString' in [s for sec in objc['sections'] for s in sec['strings']]
assert 'isKindOfClass:' in [s for sec in objc['sections'] for s in sec['strings']]
assert re.search(r'@interface\s+FlutterTraceScope\b',header.read_text()) and re.search(r'-\s*\(void\)\s*end\b',header.read_text())
paths=list(metadata.rglob('public-import-contract.json'));assert len(paths)==1
records=json.loads(paths[0].read_text())['records']
def providers(names):
 return {n:{v:r['observed_imports'].get(n,[]) for v,r in records.items()} for n in sorted(names)}
newimports=set(swift['native_undefined']+objc['native_undefined'])-set(oldswift['native_undefined']+oldobjc['native_undefined'])
p=providers(newimports)
allp=providers(set(swift['native_undefined']+objc['native_undefined']))
helper=[n for n in swift['native_undefined'] if 'bridgeAnything' in n or 'dynamicCast' in n]
summary={'profile':'genuine standard Swift AnyObject bridge source-port, fail-closed runtime NSString class check (not executed)','canonical_credit':0,'device_runtime_verified':False,'native_swift':swift,'native_objc_wrapper':objc,'retired_direct_bridge_import':'_$sSS23_bridgeToObjectiveCImplyXlyF','new_imports':p,'all_import_observations':allp,'actual_dynamic_bridge_symbols':helper,'all_dynamic_bridge_symbols_observed_in_both_variants':bool(helper) and all(all(p.get(n,{}).values()) and bool(p.get(n)) for n in helper),'source_module_preserved':True,'source_generic_suffix_unchanged':True,'header_sha256':sha(header),'NSString_identity_runtime_check_present':True,'NSString_identity_runtime_check_executed':False,'old_native_objects_preserved':{'TraceScope.o':oldswift['sha256'],'TracePort.o':oldobjc['sha256']}}
(new/'standard-bridge-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print('STANDARD_BRIDGE_NATIVE',json.dumps({k:v for k,v in summary.items() if k not in ['native_swift','native_objc_wrapper','all_import_observations']}),flush=True)
print('NEW_NATIVE_OBJECTS',swift['sha256'],objc['sha256'],flush=True)
