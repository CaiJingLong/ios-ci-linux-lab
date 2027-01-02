import json,struct
from collections import Counter
from pathlib import Path
U=lambda b,o:struct.unpack_from('<Q',b,o)[0]
I=lambda b,o:struct.unpack_from('<I',b,o)[0]
S=lambda b,o:struct.unpack_from('<i',b,o)[0]
def analyze(path,j):
 n=str(path);b=Path(path).read_bytes();s=j['sections'];seg=j['segments']
 def foff(a):
  for name,vm,vmsz,fo,fsz in seg:
   if vm<=a<vm+fsz:return fo+a-vm
  raise Exception(('bad address',hex(a),n))
 def paddr(o):
  x=U(b,foff(o));assert x>>63==0,(hex(o),hex(x))
  a=(x&((1<<36)-1))|(((x>>36)&255)<<56)
  return a
 def cstr(a):
  o=foff(a);return b[o:b.index(0,o)].decode('utf8','replace')
 def methods(a, protocol=False):
  if not a:return {}
  fo=foff(a);flags=I(b,fo);ct=I(b,fo+4);size=flags&0xffff&~3
  assert 0<=ct<2000 and size in (12,24),(hex(a),hex(flags),size,ct)
  ans={}
  for i in range(ct):
   e=a+8+i*size;o=foff(e)
   if flags&0x80000000:
    sel=e+S(b,o)
    if not flags&0x40000000:sel=paddr(sel)
    ty=e+4+S(b,o+4)
    imp=0 if protocol else e+8+S(b,o+8)
   else:
    sel=paddr(e);ty=paddr(e+8);imp=0 if protocol else paddr(e+16)
   name=cstr(sel)
   assert name and all(32<=ord(ch)<127 for ch in name),(n,name,hex(sel),hex(flags))
   ans.setdefault(name,[]).append(dict(type=cstr(ty),imp=imp))
  return ans
 def ro(c):
  x=paddr(c+32)&~7
  # class_ro_t: name offset 24, method list offset 32; properties 64.
  nm=cstr(paddr(x+24));m=methods(paddr(x+32))
  return nm,m
 def ivars(a):
  if not a:return {}
  off=foff(a);ct=I(b,off+4);size=I(b,off)&0xffff&~3;assert size==32 and ct<1000
  out={}
  for i in range(ct):
   q=a+8+i*size;o=foff(q);var=paddr(q);name=cstr(paddr(q+8));typ=cstr(paddr(q+16));val=I(b,foff(var)) if var else None
   out[name]={'offset':val,'type':typ,'alignment':I(b,o+24),'size':I(b,o+28)}
  return out
 def properties(a):
  if not a:return {}
  off=foff(a);ct=I(b,off+4);size=I(b,off)&0xffff&~3;assert size==16 and ct<1000
  return {cstr(paddr(a+8+i*size)):cstr(paddr(a+8+i*size+8)) for i in range(ct)}
 ch=j['chain'][0];_,starts,ioff,symoff,count,fmt,sfmt=struct.unpack_from('<7I',b,ch)
 start_off=ch+starts; segment_count=I(b,start_off)
 for i in range(segment_count):
  rel=I(b,start_off+4+4*i)
  if rel:
   fmt_ptr=struct.unpack_from('<H',b,start_off+rel+6)[0]
   assert fmt_ptr==2,(n,'unsupported chained pointer format',fmt_ptr)
 cl=s['__DATA_CONST:__objc_classlist'];classes={}
 for i in range(cl['size']//8):
  cls=paddr(cl['address']+8*i)
  name,m=ro(cls);metaname,cm=ro(paddr(cls));assert name==metaname
  rr=paddr(cls+32)&~7
  classes[name]={'+':cm,'-':m,'ivars':ivars(paddr(rr+48)),'properties':properties(paddr(rr+64)),'instance_start':I(b,foff(rr)+4),'instance_size':I(b,foff(rr)+8)}
 # note ivars ptr at +48: class_ro_t has layout[16], name[24], methods[32], protocols[40], ivars[48].
 # Chained binding ordinal resolves category class pointer to actual imported ObjC class.
 ch=j['chain'][0];_,starts,ioff,symoff,count,fmt,sfmt=struct.unpack_from('<7I',b,ch)
 assert fmt==1 and sfmt==0
 def target(a):
  q=U(b,foff(a))
  if q>>63:
   ordinal=q&0xffffff;assert ordinal<count
   o=ch+symoff+(I(b,ch+ioff+ordinal*4)>>9);return 'BIND:'+b[o:b.index(0,o)].decode()
  return ro(paddr(a))[0]
 cats={}
 cl=s['__DATA_CONST:__objc_catlist']
 for i in range(cl['size']//8):
  ca=paddr(cl['address']+8*i);nm=cstr(paddr(ca));key=target(ca+8)+':'+nm
  cats[key]={'-':methods(paddr(ca+16)),'+':methods(paddr(ca+24))}
 protocols={}
 cl=s['__DATA_CONST:__objc_protolist']
 for i in range(cl['size']//8):
  pa=paddr(cl['address']+8*i);nm=cstr(paddr(pa+8))
  protocols[nm]={tag:methods(paddr(pa+o),True) for tag,o in [('required_instance',24),('required_class',32),('optional_instance',40),('optional_class',48)]}
 return classes,cats,protocols
