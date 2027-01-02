#!/usr/bin/env python3
import pathlib,struct,hashlib,json,re,sys
root,mode=map(str,sys.argv[1:]);root=pathlib.Path(root)
def parse(path):
 b=path.read_bytes();h=struct.unpack_from('<IiiIIIII',b)
 assert h[0]==0xfeedfacf and h[1]==0x100000c,h
 pos=32;sections=[];loads=[];versions=[];sym=None
 for _ in range(h[4]):
  c,z=struct.unpack_from('<II',b,pos); assert z>=8 and pos+z<=32+h[5]
  if c==2:sym=struct.unpack_from('<IIII',b,pos+8)
  if c==0x32:versions.append(struct.unpack_from('<III',b,pos+8))
  if c in (0xc,0x80000018,0x8000001f,0x20,0x80000023,0xd):
   o=struct.unpack_from('<I',b,pos+8)[0]; loads.append({'command':hex(c),'name':b[pos+o:pos+z].split(b'\0',1)[0].decode(),'weak':c==0x80000018})
  if c==0x19:
   for j in range(struct.unpack_from('<I',b,pos+64)[0]):
    q=pos+72+80*j; sn=b[q:q+16].rstrip(b'\0').decode();seg=b[q+16:q+32].rstrip(b'\0').decode()
    a,size,fo,align,ro,nr=struct.unpack_from('<QQIIII',b,q+32)
    sections.append({'segment':seg,'section':sn,'size':size,'reloc_offset':ro,'reloc_count':nr})
  pos+=z
 assert sym
 so,ns,st,ss=sym; names=[];undefined={};defined=[]
 for i in range(ns):
  ni,t,s,d,v=struct.unpack_from('<IBBHQ',b,so+16*i);name=b[st+ni:b.index(b'\0',st+ni)].decode() if ni else ''
  names.append(name)
  if t&0xe0:continue
  if (t&0xf)==1 and v==0:undefined[name]={'weak_ref':bool(d&0x40)}
  elif t&1 and s:defined.append(name)
 relocs=[]
 for sec in sections:
  for i in range(sec['reloc_count']):
   addr,x=struct.unpack_from('<iI',b,sec['reloc_offset']+i*8)
   if x&(1<<27):
    idx=x&0xffffff; relocs.append({'section':sec['section'],'offset':addr,'type':x>>28,'external_symbol':names[idx]})
 return {'name':path.name,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'file_type':h[3],'versions':versions,'loads':loads,'undefined':undefined,'defined':defined,'external_relocations':relocs,'sections':sections}
src=pathlib.Path(__file__).parent
sem=json.loads((src/'public-semantics-facts.json').read_text())
f=sem['calls']['frame']['actual_call_arg_facts'][0]
assert [f[i]['numeric_or_null_literal'] for i in range(1,13)]==['0','1','0','1','9218868437227405312','0','0','1','0','1','9218868437227405312','0']
assert sem['calls']['allowsHitTesting']['actual_call_arg_facts'][0][1]['numeric_or_null_literal']=='false'
assert sem['actual_default_edge_numeric_constants']==[0]
assert sem['enum_case_exported_i32_tag_declaration'] and sem['enum_case_tag_i32_load'] and sem['actual_inject_tag_call_count']==1
assert sem['calls']['hostingAllocatingInit']['actual_SIL_ownership_facts'][0]['arg_ownership'][0]==['in']
overlay=sem['calls']['translationPresentation']['public_symbol'];weak={'_'+overlay,'_'+overlay+'QOMQ'}
frame=sem['calls']['frame']['public_symbol'];hit=sem['calls']['allowsHitTesting']['public_symbol']
public_required={'_'+v['public_symbol'] for v in sem['calls'].values()}|{'_'+frame+'QOMQ','_'+hit+'QOMQ','_'+overlay+'QOMQ','_'+sem['actual_enum_case_symbol'],'_$s7SwiftUI5ColorVN','_$s7SwiftUI4ViewMp','_$s7SwiftUI7BindingVMn','_$s7SwiftUI19UIHostingControllerCMn','_$sSbN'}
runtime={'_swift_getOpaqueTypeMetadata','_swift_getGenericMetadata','_swift_conformsToProtocol'}
if mode=='linux':
 files=[parse(root/'expression.o'),parse(root/'allocator.o')]
 exp=files[0];u=set(exp['undefined']);assert public_required|runtime<=u,sorted((public_required|runtime)-u)
 assert {s for s,v in exp['undefined'].items() if v['weak_ref']}==weak
 assert not any('$s7SwiftUI' in s or '_Translation_' in s for y in files for s in y['defined'])
 assert all(y['file_type']==1 and len(y['versions'])==1 and y['versions'][0][:2]==(2,0xf0000) for y in files)
 relocsyms={x['external_symbol'] for x in exp['external_relocations']}
 assert public_required|runtime<=relocsyms,sorted((public_required|runtime)-relocsyms)
 assert {'_lab_translation_make_host','_lab_translation_prepare_binding','_lab_translation_destroy_binding'}<=set(exp['defined'])
 result={'scope':'Linux-produced iPhoneOS ARM64 real public provider diagnostic object; NOT runtime, NOT full Flutter class; source-supplied genuine ABI values required','files':files,'public_required_imports':sorted(public_required),'public_imports_verified':True,'runtime_imports_verified':True,'exact_weak_imports':sorted(weak),'public_provider_implementation_defined':False,'actual_public_expression_source_sequence':['Color.clear','Alignment.center','frame','allowsHitTesting(false)','Anchor.Source.rect or bounds','PopoverAttachmentAnchor actual enum tag+VWT','translationPresentation','UIHostingController allocating root init'],'physical_runtime_verified':False}
 (root/'linux-object-facts.json').write_text(json.dumps(result,indent=2)+'\n')
elif mode=='mac':
 original=json.loads((root/'linux-object-facts.json').read_text())
 for y in original['files']:
  assert hashlib.sha256((root/y['name']).read_bytes()).hexdigest()==y['sha256']
 d=parse(root/'validated.dylib')
 assert d['file_type']==6 and d['versions'][0][:2]==(2,0xf0000)
 assert public_required|runtime<=set(d['undefined'])
 assert {s for s in weak if d['undefined'][s]['weak_ref']}==weak
 assert any(x['name'].endswith('/_Translation_SwiftUI') and x['weak'] for x in d['loads'])
 assert any(x['name'].endswith('/SwiftUI') and not x['weak'] for x in d['loads'])
 assert not any('$s7SwiftUI' in s for s in d['defined'])
 linked=(root/'linked-undefined.txt').read_text().splitlines()
 facts=[x for x in linked if any(s in x for s in public_required|runtime)]
 assert all(any(s in x for x in facts) for s in public_required)
 result={'scope':'Official Apple-local strict link of two exact Linux objects; Mac did not compile them. Dylib/SDK not uploaded; no runtime/device verification.','linux_input_hashes':{y['name']:y['sha256'] for y in original['files']},'actual_strict_link':True,'linked':d,'actual_provider_symbol_observations':facts}
 (root/'mac-link-facts.json').write_text(json.dumps(result,indent=2)+'\n')
else:raise AssertionError(mode)
