#!/usr/bin/env python3
"""Independent byte readback of preserved genuine native TraceScope port outputs.
No compiler, source modification, or substitute output."""
import pathlib,sys,struct,hashlib,json,re
out=pathlib.Path(sys.argv[1])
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
swift=macho(out/'TraceScope.o');objc=macho(out/'TracePort.o')
assert {'_FlutterTraceBeginSectionObject','_FlutterTraceEndSectionObject'}<=set(objc['native_external_definitions'])
assert '_OBJC_CLASS_$_FlutterTracing' in objc['native_undefined'] and any(s.startswith('_objc_msgSend') for s in objc['native_undefined'])
assert {'_FlutterTraceBeginSectionObject','_FlutterTraceEndSectionObject','_OBJC_CLASS_$_NSObject'}<=set(swift['native_undefined'])
assert any('bridgeToObjectiveCImpl' in s for s in swift['native_undefined'])
assert any('withTrace' in s for s in swift['native_external_definitions']+swift['native_local_symbols']) and any('beginScope' in s for s in swift['native_external_definitions']+swift['native_local_symbols'])
assert any('FlutterTraceScope' in s for s in swift['native_external_definitions']+swift['native_local_symbols'])
method_names=[s for sec in swift['sections'] if sec['name']=='__objc_methname' for s in sec['strings']]
class_names=[s for sec in swift['sections'] if sec['name']=='__objc_classname' for s in sec['strings']]
native_class=any(x=='_OBJC_CLASS_$_FlutterTraceScope' for x in swift['native_external_definitions']+swift['native_local_symbols'])
selector_end='end' in method_names
h=out/'InternalFlutterSwiftCommon.generated-port.h';header={'exists':h.is_file()}
if h.is_file():
 text=h.read_text(errors='replace')
 header.update(sha256=sha(h),bytes=h.stat().st_size,actual_class_declaration=bool(re.search(r'@interface\s+FlutterTraceScope\b',text)),contains_selector_end=bool(re.search(r'-\s*\(void\)\s*end\b',text)))
 print('ACTUAL_COMPILER_HEADER_BEGIN',text[:700],flush=True)
original=(out/'source/Tracing+TraceScope.swift').read_text();port=(out/'port/Tracing+TraceScope.swift').read_text()
assert port[port.index('// MARK: - Swift Ergonomics'):]==original[original.index('// MARK: - Swift Ergonomics'):]
summary={'native_object_port_verified':True,'source_compile_reused':True,'native_swift':swift,'native_objc_wrapper':objc,'native_objc_class_exact_symbol':native_class,'native_objc_end_selector':selector_end,'native_objc_classnames':class_names,'native_objc_methodnames':method_names,'actual_header':header,'generic_source_suffix_byte_identical':True,'source_module_sha256':'ab8426fcadce430ca5424c15d396211b905f6411d7c4dd2ab0ac8c45e801401f','canonical_credit':0,'device_runtime_verified':False,'provider_availability_verified':False,'scope':'genuine separate native source-port; not original canonical, full Foundation or complete framework'}
(out/'trace-native-readback.json').write_text(json.dumps(summary,indent=2)+'\n')
print('TRACE_NATIVE_READBACK',json.dumps({'native_sha256':swift['sha256'],'native_bytes':swift['bytes'],'native_external_definitions':swift['native_external_definitions'],'native_undefined':swift['native_undefined'],'selected_local_symbols':[s for s in swift['native_local_symbols'] if 'TraceScope' in s or 'withTrace' in s or 'beginScope' in s],'wrapper_sha256':objc['sha256'],'wrapper_undefined':objc['native_undefined'],'native_objc_class_exact_symbol':native_class,'native_objc_end_selector':selector_end,'native_objc_classnames':class_names,'native_objc_methodnames':method_names,'actual_header':header}),flush=True)
