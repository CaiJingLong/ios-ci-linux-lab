import hashlib,struct,json,uuid,re,collections
from pathlib import Path
U32='<I'; U64='<Q'
def r32(b,off):return struct.unpack_from(U32,b,off)[0]
def r64(b,off):return struct.unpack_from(U64,b,off)[0]
def string(b,off,end=None):
  if end is None:end=len(b)
  return b[off:b.index(0,off,end)].decode(errors='replace')
def uleb(b,o):
  v=0;shift=0
  while True:
    x=b[o];o+=1;v|=(x&127)<<shift
    if not x&128:return v,o
    shift+=7
    assert shift<70
def trie(b):
  out={};nodes=set()
  def rec(o,prefix,ancestors=frozenset()):
    assert o<len(b) and o not in ancestors
    sz,x=uleb(b,o);end=x+sz
    if sz:
      flags,x=uleb(b,x)
      addr,x=uleb(b,x)
      # Reexport: second value ordinal, c-string follows; resolver: second value resolver address
      v=dict(flags=flags,address=addr)
      if flags&8:v['import_name']=string(b,x,end)
      if flags&16:v['resolver'],x=uleb(b,x)
      assert prefix not in out
      out[prefix]=v
    x=end
    ct=b[x];x+=1
    for _ in range(ct):
      nm=string(b,x);x+=len(nm.encode())+1
      child,x=uleb(b,x);rec(child,prefix+nm,ancestors|{o})
  rec(0,'')
  return out
def unpack(path):
  f=str(path);b=Path(path).read_bytes()
  magic,cpu,sub,ft,n,sz,flags,res=struct.unpack_from('<8I',b)
  assert magic==0xfeedfacf and cpu==0x100000c and ft==6 and 32+sz<=len(b)
  off=32; sections={}; loads=[]; exp=None;sym=None; chain=None; dysym=None; sig=None; ver=[];ids=[];UUID=None;entries=[]
  for _ in range(n):
    c,size=struct.unpack_from('<2I',b,off);assert size>=8 and off+size<=32+sz; seg=b[off:off+size]
    if c==0x19:
      segname=seg[8:24].split(b'\0',1)[0].decode()
      vm,vmsz,file,filesz=struct.unpack_from('<4Q',seg,24)
      entries.append((segname,vm,vmsz,file,filesz))
      for i in range(r32(seg,64)):
        t=seg[72+i*80:72+(i+1)*80];sn=t[:16].split(b'\0',1)[0].decode()
        addr,ss,fo=struct.unpack_from('<QQI',t,32)
        assert sn not in sections or segname+':'+sn not in sections
        sections[segname+':'+sn]={'address':addr,'size':ss,'offset':fo,'flags':r32(t,64)}
    elif c in (0xc,0x80000018,0x8000001f,0x80000023,0x20,0xd):
      no,ts,cur,compat=struct.unpack_from('<4I',seg,8); name=string(seg,no)
      if c==0xd:ids.append(name)
      else:loads.append(dict(path=name,command=hex(c),cur=cur,compat=compat))
    elif c==0x2:sym=struct.unpack_from('<4I',seg,8)
    elif c==0xb:dysym=struct.unpack_from('<18I',seg,8)
    elif c==0x80000033:exp=struct.unpack_from('<2I',seg,8)
    elif c==0x80000034:chain=struct.unpack_from('<2I',seg,8)
    elif c==0x1d:sig=struct.unpack_from('<2I',seg,8)
    elif c==0x32:ver.append(struct.unpack_from('<3I',seg,8))
    elif c==0x1b:UUID=str(uuid.UUID(bytes=seg[8:24])).upper()
    off+=size
  assert off==32+sz and len(ver)==1 and ver[0][0]==2 and ids==['@rpath/Flutter.framework/Flutter']
  syms={}; cts=collections.Counter(); import_sources=collections.defaultdict(set);local_functions=set();undefs={};ndefs={};stabs=[]
  so,ns,st,ss=sym
  assert so+ns*16<=len(b) and st+ss<=len(b)
  for j in range(ns):
    ni,t,s,d,v=struct.unpack_from('<IBBHQ',b,so+16*j)
    name=string(b,st+ni,st+ss) if ni else ''
    isstab=bool(t&0xe0); isext=bool(t&1); kind=t&0xe;cts[str((isstab,isext,kind))]+=1
    if isstab: stabs.append((name,t));continue
    if kind==0 and isext and not v:
      ordinal=(d>>8)&255
      provider=loads[ordinal-1]['path'] if 0<ordinal<=len(loads) else 'SPECIAL:'+str(ordinal)
      undefs[name]=dict(provider=provider,weak=bool(d&0x40),desc=d)
      import_sources[name].add('nlist')
    elif isext: ndefs[name]=dict(kind=kind,section=s)
    else: local_functions.add(name)
  cimports={}; chain_records=[]
  if chain:
    offset,size=chain
    version,starts,ioff,symoff,nimp,fmt,sfmt=struct.unpack_from('<7I',b,offset); assert version==0 and sfmt==0 and fmt in (1,2,3)
    for i in range(nimp):
      if fmt in (1,2):
        packed=r32(b,offset+ioff+i*(4 if fmt==1 else 8));ord=packed&255;weak=(packed>>8)&1;nameoff=packed>>9
        if ord&128:ord-=256
      else:
        packed=r64(b,offset+ioff+i*16);ord=packed&65535;weak=(packed>>16)&1;nameoff=packed>>32
        if ord&32768:ord-=65536
      name=string(b,offset+symoff+nameoff,offset+size)
      provider=loads[ord-1]['path'] if 0<ord<=len(loads) else 'SPECIAL:'+str(ord)
      item=dict(provider=provider,weak=bool(weak))
      chain_records.append((name,item)); cimports[name]=item;import_sources[name].add('chain')
  assert exp and exp[0]+exp[1]<=len(b)
  exports=trie(b[exp[0]:sum(exp)])
  strings={}
  for n,s in sections.items():
    if n.split(':')[1] in ['__objc_methname','__objc_classname','__objc_methtype','__swift5_reflstr','__swift5_typeref','__cstring']:
      fo=s['offset'];sz=s['size']; assert fo and fo+sz<=len(b)
      strings[n.split(':')[1]]=sorted(set(x.decode('utf-8','replace') for x in b[fo:fo+sz].split(b'\0') if x))
  full=dict(filename=f,sha=hashlib.sha256(b).hexdigest(),bytes=len(b),UUID=UUID,header_flags=flags,build_version=ver,install_name=ids,
      segments=entries,sections=sections,load=loads,exports=exports,symtab_counts=cts,symtab_count=ns,string_table_bytes=ss,dysym=dysym,
      ndefs=ndefs,undefs=undefs,chain=chain,chain_records=len(chain_records),chain_imports=cimports,signature=sig,import_sources={k:sorted(v) for k,v in import_sources.items()},localsyms=sorted(local_functions),stab_count=len(stabs),strings=strings)
  return full
