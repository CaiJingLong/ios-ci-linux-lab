#!/usr/bin/env python3
"""Read old actual dynamic external definitions via the pinned Dart writer contract, rather than assuming a newer export trie."""
import hashlib,json,struct,sys
from pathlib import Path
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def inspect_old(b,expected_filetype):
 magic,cpu,sub,ft,n,sz,flags,res=struct.unpack_from('<8I',b)
 assert magic==0xfeedfacf and cpu==0x100000c and ft==expected_filetype and 32+sz<=len(b)
 pos=32;st=None;dt=None;sections=[];commands=[];ver=[];loads=[];ids=[];rpaths=[]
 for _ in range(n):
  c,l=struct.unpack_from('<II',b,pos);assert l>=8 and pos+l<=32+sz
  q=b[pos:pos+l];commands.append(hex(c))
  if c==2: assert st is None;st=struct.unpack_from('<IIII',q,8)
  if c==0xb: assert dt is None;dt=struct.unpack_from('<6I',q,8)
  if c==0x32:ver.append(struct.unpack_from('<III',q,8))
  if c in (0xc,0xd,0x8000001c):
   a=struct.unpack_from('<I',q,8)[0];assert 0<a<l
   name=q[a:q.index(b'\0',a)].decode()
   if c==0xc:loads.append({'path':name,'current':struct.unpack_from('<I',q,16)[0],'compat':struct.unpack_from('<I',q,20)[0]})
   if c==0xd:ids.append(name)
   if c==0x8000001c:rpaths.append(name)
  if c==0x19:
   for i in range(struct.unpack_from('<I',q,64)[0]):
    x=q[72+80*i:152+80*i];assert len(x)==80
    name=x[:16].split(b'\0',1)[0].decode();seg=x[16:32].split(b'\0',1)[0].decode();a,size=struct.unpack_from('<QQ',x,32)
    sections.append({'name':name,'segment':seg,'addr':a,'size':size})
  pos+=l
 assert pos==32+sz and len(ver)==1 and ver[0][:2]==(2,0xf0000)
 assert st is not None and dt is not None
 so,ns,stro,ss=st;local_idx,local_count,ext_idx,ext_count,undef_idx,undef_count=dt
 assert local_idx==0 and ext_idx==local_count and undef_idx==ext_idx+ext_count and ns==undef_idx+undef_count and undef_count==0
 assert so+16*ns<=len(b) and stro+ss<=len(b)
 external={}
 for i in range(ext_idx,ext_idx+ext_count):
  ni,t,s,d,v=struct.unpack_from('<IBBHQ',b,so+16*i)
  assert 0<ni<ss and t==0xf and 1<=s<=len(sections)
  name=b[stro+ni:b.index(b'\0',stro+ni,stro+ss)].decode();sec=sections[s-1]
  assert sec['addr']<=v<sec['addr']+sec['size']
  assert name not in external;external[name]={'nlist_type':hex(t),'section':sec,'value':v,'desc':d,'dynamic_external_index':i}
 return {'sha256':sha(b),'bytes':len(b),'platform':ver,'filetype':ft,'flags':hex(flags),'load_commands':commands,'loads':loads,'ids':ids,'rpaths':rpaths,'actual_dynamic_external_definitions':external,'actual_undefined_count':undef_count,'actual_dynamic_symbol_table':dt,'export_trie_or_dyld_info_present':any(c in commands for c in ('0x80000033','0x22','0x80000022'))}
def main():
 w,out=map(Path,sys.argv[1:]);m=(w/'old-macho.cc').read_bytes();a=(w/'old-dart-api.h').read_bytes()
 assert blob(m)=='d764331dc01a37684d1fb50ad1945399af5765be' and blob(a)=='e4d6db4402b84997371f9f11d3c59cb9b7ee2c2f'
 for x in (b'class MachODynamicSymbolTable', b'static constexpr uint32_t kCommandCode = mach_o::LC_DYSYMTAB', b'No undefined symbols.', b'AddSymbol(portion.symbol_name, mach_o::N_SECT | mach_o::N_EXT', b'/usr/lib/libSystem.B.dylib'):
  assert x in m
 assert b'LC_DYLD_EXPORTS_TRIE' not in m and b'LC_DYLD_INFO' not in m
 assert b'#define kSnapshotDataAsmSymbol "_kDartSnapshotData"' in a and b'#define kSnapshotTextAsmSymbol "_kDartSnapshotText"' in a
 actual={}
 for n,p,ft in [('App',w/'App.framework/App',6),('app.o',w/'app.o',1)]:
  actual[n]=inspect_old(p.read_bytes(),ft)
  print('MEASURED_OLD_AOT',n,json.dumps(actual[n]),flush=True)
 receipt={'schema':'old-dart-3.13.7-macho-dynamic-symbol-writer-actual-v1','dart_revision':'416e33b0ffaef062a60ec966bb8c82ed2b83f128','writer_blob':blob(m),'api_blob':blob(a),'old_writer_uses_LC_DYSYMTAB_N_SECT_N_EXT_not_export_trie':True,'actual_outputs':actual,'device_dlsym_runtime_verified':False}
 (out/'old-aot-native-measurement.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
 expected={'_kDartSnapshotData','_kDartSnapshotText'}
 for n,r in actual.items():
  assert set(r['actual_dynamic_external_definitions'])==expected,(n,r)
  assert r['actual_dynamic_external_definitions']['_kDartSnapshotData']['section']['name']=='__const'
  assert r['actual_dynamic_external_definitions']['_kDartSnapshotText']['section']['name']=='__text'
  assert not r['export_trie_or_dyld_info_present']
 d=actual['App'];assert d['ids']==['@rpath/App.framework/App'] and set(d['rpaths'])=={'@executable_path/Frameworks','@loader_path/Frameworks'}
 assert d['loads']==[{'path':'/usr/lib/libSystem.B.dylib','current':1351<<16,'compat':1<<16}],d['loads']
 assert not actual['app.o']['loads']
 receipt['actual_source_derived_old_export_and_provider_gate']=True
 (out/'old-aot-native-measurement.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
 print('ACTUAL_OLD_AOT_DYNAMIC_EXTERNAL_DEFINITIONS_VERIFIED',flush=True)
if __name__=='__main__':main()
