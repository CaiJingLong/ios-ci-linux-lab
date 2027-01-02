import pathlib,sys,zipfile,hashlib,struct,json,re,traceback
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_PROT_READ, UC_PROT_EXEC, UC_PROT_WRITE, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm64_const import UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_SP,UC_ARM64_REG_LR,UC_ARM64_REG_PC
import unicorn
P=pathlib.Path;candidate,receipt,ipa,pinfile,out=map(P,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True);sha=lambda b:hashlib.sha256(b).hexdigest()
def save(n,a):(out/n).write_text(json.dumps(a,indent=2,sort_keys=True)+'\n')
def run():
 assert unicorn.__version__=='2.1.4'
 b=candidate.read_bytes();r=json.loads(receipt.read_text())
 assert sha(b)==r['sha256'] and len(b)==r['bytes'] and r['exit']==0 and not r['undefined'] and not r['duplicates']
 with zipfile.ZipFile(ipa) as z:
  assert sha(ipa.read_bytes())=='be7f08566a3487eaf528c3b3f9c269a12f2db68d9581ad8eaf9e9cb9e748082c' and z.testzip() is None
  names=[n for n in z.namelist() if n.endswith('/App.framework/App')];assert len(names)==1
  app=z.read(names[0]);assert sha(app)=='d76be34a2eef5a70590f29be72184b5d574766550f686b1c77ffc62f092a7b22'
 pinb=pinfile.read_bytes();assert hashlib.sha1(b'blob '+str(len(pinb)).encode()+b'\0'+pinb).hexdigest()=='0a49f100bb219c05ba5abae06b351dbd855a9a81'
 pin=pinb.decode();assert re.search(r'enum Kind\s*\{\s*kFull,.*?kFullJIT,.*?kFullAOT,',pin,re.S)
 ver=b'6b959e9909a17b8e29b0663a6d99e646';idx=0x11c014
 assert app[idx:idx+32]==ver
 magic,length,kind=struct.unpack_from('<Iqq',app,idx-20)
 assert magic==0xdcdcf5f5 and kind==2 and length>0
 end=app.index(bytes([0]),idx+32);features=app[idx+32:end].decode('ascii')
 assert features=='product no-asan no-msan no-tsan no-shared_data no-code_comments no-dwarf_stack_traces arm64 ios no-compressed-pointers'
 save('actual-app-snapshot-feature-header.json',{'public_resource_template_ipa_sha256':sha(ipa.read_bytes()),'historical_original_ipa_sha256':'9c7fea9115d522224a1529c3be20b73e3fd81607aa4c32dc25e09d7871c7e534','app_path':names[0],'app_binary_sha256':sha(app),'version_offset':idx,'magic':hex(magic),'snapshot_kind':kind,'snapshot_kind_name':'kFullAOT','snapshot_length_field':length,'version':ver.decode(),'features':features,'actual_header_hex':app[idx-20:end+1].hex(),'source_snapshot_kind_pin':'a1c36d80a694895d4174b7229251261d7d524d2d'})
 h=struct.unpack_from('<8I',b);assert h[:2]==(0xfeedfacf,0x100000c) and h[3]==6
 off=32;segments=[];st=None
 for _ in range(h[4]):
  c,n=struct.unpack_from('<II',b,off);assert n>=8 and off+n<=32+h[5]
  if c==0x19:
   name=b[off+8:off+24].rstrip(bytes([0])).decode();va,vs,fo,fs=struct.unpack_from('<4Q',b,off+24)
   assert fo+fs<=len(b) and fs<=vs;segments.append({'name':name,'va':va,'vmsize':vs,'fileoff':fo,'filesize':fs})
  if c==2:st=struct.unpack_from('<4I',b,off+8)
  off+=n
 assert st is not None
 so,ns,ss,sl=st;syms={}
 for i in range(ns):
  ix,ty,se,de,val=struct.unpack_from('<IBBHQ',b,so+i*16)
  if ix and not ty&0xe0 and ty&0xe==0xe:
   n=b[ss+ix:b.index(bytes([0]),ss+ix,ss+sl)].decode(errors='replace');syms[n]=val
 function='__ZN4dart4Dart14FeaturesStringEPNS_12IsolateGroupENS_8Snapshot4KindE'
 names={'constructor':'__ZN4dart10TextBufferC1El','AddString':'__ZN4dart14BaseTextBuffer9AddStringEPKc','steal':'__ZN4dart10TextBuffer5StealEv','destructor':'__ZN4dart10TextBufferD1Ev'}
 assert function in syms and all(n in syms for n in names.values())
 flag_names=['__ZN4dart29FLAG_experimental_shared_dataE','__ZN4dart18FLAG_code_commentsE','__ZN4dart28FLAG_dwarf_stack_traces_modeE']
 assert all(n in syms for n in flag_names)
 all_flags={v:n for n,v in syms.items() if '4dart' in n and 'FLAG_' in n}
 def original_bytes(va,size):
  for s in segments:
   d=va-s['va']
   if 0<=d and d+size<=s['vmsize']:
    data=b[s['fileoff']+d:s['fileoff']+min(d+size,s['filesize'])] if d<s['filesize'] else b''
    return data+bytes(size-len(data)), 'file-backed' if d+size<=s['filesize'] else 'zero-fill Mach-O segment'
  raise AssertionError('image memory bounds '+hex(va))
 slide=0x100000000;stack=0x200000000;sentinel=0x300000000
 starts=syms[function];endf=min(v for v in syms.values() if starts<v<starts+8192)
 hooks={slide+syms[n]:k for k,n in names.items()}
 def path(snapshot_kind):
  u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
  total=(max(s['va']+s['vmsize'] for s in segments)+4095)&~4095
  assert total<64*1024*1024
  u.mem_map(slide,total)
  for s in segments:
   if s['filesize']:u.mem_write(slide+s['va'],b[s['fileoff']:s['fileoff']+s['filesize']])
  # Image is immutable for this diagnostic. Loader semantics include
  # zero-initialized tail BSS, not any chosen flag value.
  u.mem_protect(slide,total,UC_PROT_READ|UC_PROT_EXEC)
  u.mem_map(stack,0x20000,UC_PROT_READ|UC_PROT_WRITE)
  u.mem_map(sentinel,0x1000,UC_PROT_READ|UC_PROT_EXEC)
  u.reg_write(UC_ARM64_REG_X0,0) # null isolate group: genuine default path
  u.reg_write(UC_ARM64_REG_X1,snapshot_kind)
  u.reg_write(UC_ARM64_REG_SP,stack+0x10000)
  u.reg_write(UC_ARM64_REG_LR,sentinel)
  calls=[];tokens=[];steps=[];reads=[];writes=[];errors=[]
  def bounded_string(a):
   assert slide<=a<slide+total
   raw=bytes(u.mem_read(a,128)).split(bytes([0]),1)[0]
   assert raw and len(raw)<128 and all(32<=x<127 for x in raw)
   old,typ=original_bytes(a-slide,len(raw)+1)
   assert typ=='file-backed' and old==raw+bytes([0])
   return raw.decode('ascii')
  def code_hook(uc,pc,size,arg):
   assert size==4 and len(steps)<1000
   if pc in hooks:
    purpose=hooks[pc];lr=uc.reg_read(UC_ARM64_REG_LR);call=lr-4
    inst=struct.unpack('<I',original_bytes(call-slide,4)[0])[0]
    assert inst&0xfc000000==0x94000000
    disp=inst&0x3ffffff;disp=disp-(1<<26) if disp&(1<<25) else disp
    assert call+disp*4==pc and slide+starts<=call<slide+endf
    row={'call_va':hex(call-slide),'actual_instruction':hex(inst),'callee_va':hex(pc-slide),'callee':names[purpose],'hook_scope':'text-buffer management only; no feature or flag substitution'}
    if purpose=='AddString':
     a=uc.reg_read(UC_ARM64_REG_X1);token=bounded_string(a);tokens.append(token);row['actual_argument_va']=hex(a-slide);row['actual_argument_bytes']=token
    if purpose=='steal':
     # Only the diagnostic text-buffer call boundary is intercepted. This is
     # a pointer sentinel, not a claimed Flutter return-string allocation.
     uc.reg_write(UC_ARM64_REG_X0,stack+0x18000)
    calls.append(row);uc.reg_write(UC_ARM64_REG_PC,lr);return
   assert slide+starts<=pc<slide+endf,(hex(pc),hex(starts),hex(endf))
   inst=bytes(uc.mem_read(pc,4));orig,_=original_bytes(pc-slide,4);assert inst==orig
   steps.append({'va':hex(pc-slide),'bytes':inst.hex()})
  def read_hook(uc,access,addr,size,value,arg):
   if slide<=addr<slide+total:
    va=addr-slide;source,kind=original_bytes(va,size);actual=bytes(uc.mem_read(addr,size));assert actual==source
    reads.append({'function_instruction_va':hex(uc.reg_read(UC_ARM64_REG_PC)-slide),'image_va':hex(va),'actual_bytes_hex':actual.hex(),'source_mapping':kind,'symbol':all_flags.get(va)})
  def write_hook(uc,access,addr,size,value,arg):
   assert stack<=addr and addr+size<=stack+0x20000,(hex(addr),size)
   writes.append({'stack_offset':addr-stack,'size':size})
  u.hook_add(UC_HOOK_CODE,code_hook)
  u.hook_add(UC_HOOK_MEM_READ,read_hook)
  u.hook_add(UC_HOOK_MEM_WRITE,write_hook)
  try:u.emu_start(slide+starts,sentinel,timeout=2000000,count=1000)
  except Exception as ex:
   save('failed-feature-path-'+str(snapshot_kind)+'.json',{'error':str(ex),'actual_steps':steps,'calls':calls,'image_reads':reads,'tokens':tokens})
   raise
  assert u.reg_read(UC_ARM64_REG_PC)==sentinel and calls[0]['callee']==names['constructor'] and calls[-2]['callee']==names['steal'] and calls[-1]['callee']==names['destructor']
  return {'snapshot_kind':snapshot_kind,'isolate_group_pointer':0,'actual_function_va':hex(starts),'actual_function_instructions_executed':len(steps),'actual_instruction_trace':steps,'actual_text_buffer_call_arguments':calls,'observed_feature_tokens':tokens,'observed_feature_string':''.join(tokens),'actual_image_reads':reads,'writes_only_scratch_stack':True,'image_flags_never_overwritten':True,'returned_to_original_caller_sentinel':True}
 a=path(kind);save('actual-AOT-default-feature-path.json',a)
 assert a['observed_feature_string']==features,(a['observed_feature_string'],features)
 # Each flag value used by actual AOT path read from original Mach-O BSS or
 # file-backed data, never provided by the fixture.
 seen={x['symbol'] for x in a['actual_image_reads']};assert set(flag_names)<=seen,seen
 for x in a['actual_image_reads']:
  if x['symbol'] in flag_names:assert x['actual_bytes_hex']=='00'
 neg=path(1);save('negative-JIT-feature-path.json',neg)
 assert neg['observed_feature_string']!=features and any('asserts' in t for t in neg['observed_feature_tokens'])
 report={'candidate_sha256':sha(b),'original_app_sha256':sha(app),'snapshot_version':ver.decode(),'actual_app_aot_snapshot_kind':kind,'actual_app_feature_string':features,'actual_linked_AOT_default_path_observed_feature_string':a['observed_feature_string'],'exact_bytes_equal':True,'actual_AOT_token_count':len(a['observed_feature_tokens']),'actual_AOT_instruction_count':a['actual_function_instructions_executed'],'actual_linked_default_flag_memory_reads':[x for x in a['actual_image_reads'] if x['symbol'] in flag_names],'actual_JIT_different_negative_control':True,'emulator_version':'2.1.4','diagnostic_scope':'actual linked ARM64 feature-function branch path executed, null-isolate-group default flags from original mapped image; intercept text-buffer management calls only to observe actual arguments, not runtime buffer implementation; no Apple system, SDK or device behavior','actual_isolate_group_nonnull_or_runtime_flag_mutations_tested':False,'physical_runtime_verified':False}
 save('result.json',report);print('ACTUAL_FULL_AOT_DEFAULT_FEATURE_MATCH',json.dumps(report),flush=True)
try:run()
except BaseException as e:save('failure.json',{'error':str(e),'traceback':traceback.format_exc(),'physical_runtime_verified':False});raise
