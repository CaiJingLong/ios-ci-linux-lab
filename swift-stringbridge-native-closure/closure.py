#!/usr/bin/env python3
"""Diagnostic only: actual original SwiftCore StringBridge.swift one primary native
translation unit, never link it or override the Apple runtime. This measures real
implementation dependencies, not a new provider or local fabricated method."""
import pathlib,sys,json,hashlib,subprocess,shlex,struct,re
prior,src,tool,tmp,out=map(pathlib.Path,sys.argv[1:]);swift=tool/'usr/bin/swiftc'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(prior/'core-target/Swift.swiftmodule')=='ab8426fcadce430ca5424c15d396211b905f6411d7c4dd2ab0ac8c45e801401f'
old=json.loads((prior/'swift-core-source-module.argv.json').read_text());manifest=json.loads((prior/'core-target/source-manifest.json').read_text())
assert len(manifest)==260
core=src/'stdlib/public/core';gyb=tmp/'gyb';gyb.mkdir()
for row in manifest:
 name=row['source'];expected=row['sha256']
 if name.startswith('generated/'):
  p=gyb/pathlib.Path(name).name;template=core/(p.name+'.gyb');assert template.is_file()
  q=subprocess.run([sys.executable,str(src/'utils/gyb'),'-DCMAKE_SIZEOF_VOID_P=8','-o',str(p),str(template)],cwd=core,capture_output=True,timeout=40)
  assert q.returncode==0,q.stderr.decode(errors='replace')
 else:p=src/name
 assert sha(p)==expected,(str(p),sha(p),expected)
primary=core/'StringBridge.swift';assert subprocess.check_output(['git','hash-object',str(primary)],text=True).strip()=='b68a9620ece0f8d18d259a51765b3da85a2608d8'
pos=old.index('-emit-module');assert old[pos+1]=='-emit-module-path'
flags=[x for x in old[1:pos] if x!='-whole-module-optimization']
inputs=old[pos+3:]
assert len(inputs)==260 and str(primary) in inputs
# Generate actual driver primary-file commands for source profile; do not run all.
driverOut=tmp/'native-diagnostic';driverOut.mkdir()
mapping={name:{'object':str(driverOut/(str(i)+'.o'))} for i,name in enumerate(inputs)}
mapping_path=tmp/'one-source-output-map.json';mapping_path.write_text(json.dumps(mapping))
cmd=[str(swift),*flags,'-O','-Xllvm','-sil-inline-generics','-Xllvm','-sil-partial-specialization','-disable-batch-mode','-j1','-c','-output-file-map',str(mapping_path),'-driver-print-jobs',*inputs]
q=subprocess.run(cmd,capture_output=True,text=True,timeout=75)
(out/'driver-print-jobs.stderr').write_text(q.stderr)
if q.returncode:
 print('DRIVER_PLAN_BLOCKER',q.returncode,q.stderr[-5000:],flush=True)
 (out/'summary.json').write_text(json.dumps({'native_attempted':False,'driver_exit':q.returncode,'diagnostic_only':True,'scope':'actual source TU closure, not provider'},indent=2)+'\n');sys.exit(0)
selected=[]
for line in q.stdout.splitlines():
 try:v=shlex.split(line)
 except ValueError:continue
 if '-primary-file' in v and v[v.index('-primary-file')+1]==str(primary):selected.append(v)
assert len(selected)==1,(len(selected),q.stdout[:1000],q.stderr[:1000])
argv=selected[0];assert argv.count('-primary-file')==1 and '-c' in argv and '-target' in argv and 'arm64-apple-ios15.0' in argv[argv.index('-target')+1]
(out/'actual-selected-primary-argv.json').write_text(json.dumps(argv,indent=2)+'\n')
obj=pathlib.Path(argv[argv.index('-o')+1])
q=subprocess.run(argv,capture_output=True,timeout=240)
(out/'native-primary-compile.log').write_bytes(q.stdout+q.stderr)
print('PRIMARY_NATIVE_EXIT',q.returncode,flush=True);print((q.stdout+q.stderr).decode(errors='replace')[-9000:],flush=True)
summary={'actual_original_StringBridge_source_blob':'b68a9620ece0f8d18d259a51765b3da85a2608d8','source_count_for_typecheck':len(inputs),'executed_primary_tu_count':1,'native_primary_exit':q.returncode,'target':'arm64-apple-ios15.0','diagnostic_only':True,'native_core_module_rebuilt':False,'no_Apple_runtime_override':True,'canonical_credit':0,'device_runtime_verified':False}
if q.returncode==0:
 p=out/'StringBridge.original-primary.o';p.write_bytes(obj.read_bytes());b=p.read_bytes()
 assert b[:4]==b'\xcf\xfa\xed\xfe'
 _,cpu,subtype,ft,n,sz,flags,_=struct.unpack_from('<8I',b);assert cpu==0x0100000c and ft==1
 off=32;tables=[];versions=[];sections=[]
 for _ in range(n):
  c,z=struct.unpack_from('<II',b,off);assert z>=8 and off+z<=32+sz
  if c==0x32:versions.append(list(struct.unpack_from('<III',b,off+8)))
  if c==2:tables.append(struct.unpack_from('<IIII',b,off+8))
  if c==0x19:
   count=struct.unpack_from('<I',b,off+64)[0]
   for i in range(count):
    sec,seg,addr,size,fo,align,reloc,nreloc,fl,r1,r2,r3=struct.unpack_from('<16s16sQQIIIIIIII',b,off+72+i*80)
    sections.append({'name':sec.rstrip(b'\0').decode(),'segment':seg.rstrip(b'\0').decode(),'addr':addr,'size':size,'offset':fo,'reloc':reloc,'nreloc':nreloc})
  off+=z
 assert off==32+sz and len(tables)==1 and any(v[0]==2 and v[1]==0xf0000 for v in versions)
 symoff,nsyms,stroff,strsize=tables[0];symbols=[]
 for i in range(nsyms):
  strx,ntype,nsect,ndesc,nval=struct.unpack_from('<IBBHQ',b,symoff+i*16)
  name=b[stroff+strx:b.index(b'\0',stroff+strx,stroff+strsize)].decode(errors='replace')
  symbols.append({'name':name,'type':ntype,'sect':nsect,'value':nval,'desc':ndesc})
 undef=sorted({s['name'] for s in symbols if not s['type']&0xe0 and s['type']&1 and s['type']&0xe==0})
 defs=sorted({s['name'] for s in symbols if not s['type']&0xe0 and s['type']&1 and s['type']&0xe in (2,0xe)})
 bridge=next(s for s in symbols if s['name']=='_$sSS23_bridgeToObjectiveCImplyXlyF' and s['sect']>0)
 assert bridge['name'] in defs
 section=sections[bridge['sect']-1];start=bridge['value']-section['addr']
 # Conservatively use the next named Swift/C function symbol in this same
 # section; this is not a complete transitive local-call closure.
 ends=[s['value']-section['addr'] for s in symbols if s['sect']==bridge['sect'] and s['value']>bridge['value'] and s['name'].startswith(('_$s','_swift_','__swift_'))]
 end=min(ends or [section['size']]);refs=[]
 for k in range(section['nreloc']):
  addr,word=struct.unpack_from('<II',b,section['reloc']+8*k)
  if addr&0x80000000:continue
  if start<=addr<end and word&(1<<27):
   symnum=word&0xffffff;assert symnum<len(symbols)
   refs.append({'offset_in_function':addr-start,'type':word>>28,'symbol':symbols[symnum]['name']})
 summary.update({'actual_native_object':{'sha256':sha(p),'bytes':len(b),'platform':2,'minimum':'15.0.0'},'native_undefined':undef,'native_external_definitions':defs,'bridge_native_symbol':bridge,'bridge_conservative_named_range':{'start':start,'end':end,'section':section['name']},'bridge_direct_external_relocations':refs})
 (out/'symbols.json').write_text(json.dumps({'symbols':symbols,'sections':sections},indent=2)+'\n')
 print('ACTUAL_BRIDGE_DIRECT_RELOCATIONS',json.dumps(refs),flush=True)
 print('WHOLE_TU_UNDEFINED',json.dumps(undef),flush=True)
 print('WHOLE_TU_EXPORTED_DEFS',len(defs),json.dumps([x for x in defs if 'String' in x][:25]),flush=True)
(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print('STRINGBRIDGE_ACTUAL_PRIMARY_CLOSURE',json.dumps({k:v for k,v in summary.items() if k not in ('native_undefined','native_external_definitions')}),flush=True)
