"""Read actual LLVM AIR raw typed-pointer records (no LLVM opaque conversion)."""
import struct,re
def raw_types(a):
 magic,v,off,n,cpu=struct.unpack_from('<5I',a);assert magic==0x0b17c0de
 x=a[off:off+n];assert x[:4]==b'BC\xc0\xde'
 pos=32;blocks={};types=[];funcs=[];strtab=b''
 def read(n):
  nonlocal pos
  v=int.from_bytes(x[pos//8:(pos+n+7)//8],'little')>>(pos%8);pos+=n;return v&((1<<n)-1)
 def vbr(n):
  v=shift=0
  while True:
   y=read(n);v|=(y&((1<<(n-1))-1))<<shift
   if y>>(n-1)==0:return v
   shift+=n-1
 def align():
  nonlocal pos;pos=(pos+31)//32*32
 def abbr():
  o=[]
  for j in range(vbr(5)):
   if read(1):o.append(('L',vbr(8)))
   else:
    k=read(3);o.append((k,vbr(5) if k in (1,2) else None))
  return o
 def op(t):
  k,n=t
  if k=='L':return n
  if k==1:return read(n)
  if k==2:return vbr(n)
  if k==4:return read(6)
  raise ValueError(t)
 def rec(ab):
  o=[];i=0
  while i<len(ab):
   t=ab[i];i+=1
   if t[0]==3:o.extend(op(ab[i]) for _ in range(vbr(6)));i+=1
   elif t[0]==5:
    n=vbr(6);align();o.extend(read(8) for _ in range(n));align()
   else:o.append(op(t))
  return o
 def block(b,w,end):
  nonlocal pos,strtab
  abs=blocks.get(b,[])[:];target=None
  while pos<end:
   k=read(w)
   if k==0:align();break
   if k==1:
    nb=vbr(8);nw=vbr(4);align();n=read(32);stop=pos+n*32
    if nb in (0,8,17,23):block(nb,nw,stop)
    pos=stop;continue
   if k==2:
    a=abbr()
    if b==0:blocks.setdefault(target,[]).append(a)
    else:abs.append(a)
    continue
   if k==3:
    r=[vbr(6)];r.extend(vbr(6) for _ in range(vbr(6)))
   else:r=rec(abs[k-4])
   if b==0 and r[0]==1:target=r[1]
   if b==17 and r[0] not in (1,19):types.append(r)
   if b==8 and r[0]==8:funcs.append(r)
   if b==23 and r[0]==1:strtab=bytes(r[1:])
 block(-1,2,len(x)*8)
 return types,funcs,strtab
def desc(ts,i,depth=0):
 if depth>10:return 'recursive'
 t=ts[i];c=t[0]
 if c==7:return 'i'+str(t[1])
 if c==3:return 'float'
 if c==10:return 'half'
 if c==4:return 'double'
 if c in (11,12):return ('[' if c==11 else '<')+str(t[1])+'x'+desc(ts,t[2],depth+1)+(']' if c==11 else '>')
 if c in (18,20):return '{'+','.join(desc(ts,k,depth+1) for k in t[2:])+'}'
 if c==8:return 'AS'+str(t[2])+'*'+desc(ts,t[1],depth+1)
 if c==25:return 'opaque AS'+str(t[1])
 return 'typecode'+str(c)

def entry_params(air, entry):
    types,funcs,tab=raw_types(air)
    named=[f for f in funcs if tab[f[1]:f[1]+f[2]].decode()==entry]
    if len(named)!=1:named=[f for f in funcs if f[5]==0]
    assert len(named)==1,(entry,funcs,tab)
    ft=types[named[0][3]]
    assert ft[0]==21
    return types,ft[3:]

def alloc_layout(types,tid):
    """Natural typed AIR layouts matching the recorded AIR datalayout."""
    r=types[tid];c=r[0]
    def align(x,a):return (x+a-1)//a*a
    if c==7:
        bits=r[1];size=max(1,(bits+7)//8)
        return dict(kind='int'+str(bits),size=size,align=size)
    if c in (3,4,10):
        bits={3:32,4:64,10:16}[c];return dict(kind='float'+str(bits),size=bits//8,align=bits//8)
    if c in (11,12):
        n,item=r[1],alloc_layout(types,r[2])
        if c==12:
            al=1<<(item['size']*n-1).bit_length()
            return dict(kind='vec',count=n,size=al,align=al,item=item)
        return dict(kind='array',count=n,size=item['size']*n,align=item['align'],stride=item['size'],item=item)
    if c in (18,20):
        packed=r[1];off=0;al=1;members=[]
        for x in r[2:]:
            l=alloc_layout(types,x);a=1 if packed else l['align'];off=align(off,a)
            members.append(dict(offset=off,layout=l));off+=l['size'];al=max(al,a)
        return dict(kind='struct',size=align(off,al),align=al,members=members)
    raise ValueError((tid,r))

def pointer_layout(air, entry, arg):
    ts,params=entry_params(air,entry);ptr=ts[params[arg]]
    assert ptr[0]==8,(entry,arg,ptr)
    return dict(address_space=ptr[2],pointee=alloc_layout(ts,ptr[1]),raw_type=desc(ts,params[arg]))

def source_shape(layout):
    """Drop source names only; convert matrix to actual LLVM array of columns."""
    k=layout['kind']
    base={a:layout[a] for a in ('size','align')}
    if k=='struct':
        return dict(kind=k,**base,members=[dict(offset=m['offset'],layout=source_shape(m['layout'])) for m in layout['members']])
    if k in ('matrix','array'):
        return dict(kind='array',**base,count=layout['count'],stride=layout['stride'],item=source_shape(layout['item']))
    if k=='vec':
        return dict(kind=k,**base,count=layout['count'],item=source_shape(layout['item']))
    return dict(kind=k,**base)
