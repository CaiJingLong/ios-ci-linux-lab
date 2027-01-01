# Minimal LLVM bitstream target-triple reader; no compilation or private SDK needed.
# Format facts: LLVM BitCodeFormat.rst and LLVMBitCodes.h at 80743bd43fd5b38fedc503308e7a652e23d3ec93.
import struct,re
class Reader:
 def __init__(self,b):self.b=b;self.bit=0;self.end=len(b)*8
 def bits(self,n):
  assert 0<=n<=64 and self.bit+n<=self.end,"bitstream bounds"
  if n==0:return 0
  p=self.bit//8;k=self.bit%8;self.bit+=n
  return (int.from_bytes(self.b[p:p+(k+n+7)//8],'little')>>k)&((1<<n)-1)
 def vbr(self,n):
  assert 2<=n<=32
  out=shift=0
  while True:
   a=self.bits(n);out|=(a&((1<<(n-1))-1))<<shift
   if a>>(n-1)==0:return out
   shift+=n-1;assert shift<64,"bad VBR"
 def align32(self):self.bit=(self.bit+31)&~31;assert self.bit<=self.end
 def sub(self):
  bid=self.vbr(8);width=self.vbr(4);self.align32();words=self.bits(32);end=self.bit+words*32
  assert 2<=width<=32 and self.bit<end<=self.end,"invalid subblock"
  return bid,width,end
 def define(self):
  n=self.vbr(5);assert 1<=n<=128
  out=[]
  for i in range(n):
   if self.bits(1):out.append((0,self.vbr(8)));continue
   kind=self.bits(3);assert kind in (1,2,3,4,5)
   width=self.vbr(5) if kind in (1,2) else None
   if kind==1:assert 0<=width<=32
   if kind==2:assert 2<=width<=32
   out.append((kind,width))
  return out
 def val(self,op):
  kind,num=op
  if kind==0:return num
  if kind==1:return self.bits(num)
  if kind==2:return self.vbr(num)
  if kind==4:return ord('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._'[self.bits(6)])
  raise AssertionError("invalid scalar")
 def record(self,code,abbrevs):
  if code==3:
   c=self.vbr(6);n=self.vbr(6);assert n<=2_000_000
   return c,[self.vbr(6) for _ in range(n)]
  a=abbrevs[code-4];assert a and a[0][0] not in (3,5)
  c=self.val(a[0]);values=[];i=1
  while i<len(a):
   kind,width=a[i]
   if kind==3:
    n=self.vbr(6);assert n<=2_000_000 and i+2==len(a)
    values.extend(self.val(a[i+1]) for _ in range(n));i+=2
   elif kind==5:
    n=self.vbr(6);assert n<=len(self.b) and i+1==len(a)
    self.align32();start=self.bit//8;self.bit+=8*n;assert self.bit<=self.end
    values.extend(self.b[start:start+n]);self.align32();i+=1
   else:values.append(self.val(a[i]));i+=1
  return c,values
def bitcode_triple(blob):
 if blob[:4]==b'\xde\xc0\x17\x0b':
  assert len(blob)>=20
  magic,ver,offset,size,cpu=struct.unpack_from('<5I',blob)
  assert ver==0 and 20<=offset<=len(blob) and 4<=size<=len(blob)-offset
  b=blob[offset:offset+size]
 else:b=blob
 assert b[:4]==b'BC\xc0\xde',"bitcode magic mismatch"
 reader=Reader(b[4:]);tables={}
 def blockinfo(width,end):
  ab=[];bid=None
  while reader.bit<end:
   code=reader.bits(width)
   if code==0:reader.align32();break
   if code==1:_,_,e=reader.sub();assert e<=end;reader.bit=e;continue
   if code==2:
    assert bid is not None
    tables.setdefault(bid,[]).append(reader.define());continue
   c,v=reader.record(code,ab)
   if c==1:assert len(v)==1;bid=v[0]
  assert reader.bit<=end;reader.bit=end
 def module(width,end):
  ab=list(tables.get(8,[]))
  while reader.bit<end:
   code=reader.bits(width)
   if code==0:break
   if code==1:
    bid,w,e=reader.sub();assert e<=end
    if bid==0:blockinfo(w,e)
    else:reader.bit=e
    continue
   if code==2:ab.append(reader.define());continue
   c,v=reader.record(code,ab)
   if c==2:
    assert 0<len(v)<512 and all(0<=x<128 for x in v)
    triple=bytes(v).decode('ascii');return triple
  raise AssertionError('module has no actual target triple')
 while reader.bit<reader.end:
  code=reader.bits(2)
  if code==0:break
  assert code==1,'unexpected top-level LLVM record'
  bid,width,end=reader.sub()
  if bid==0:blockinfo(width,end)
  elif bid==8:return module(width,end)
  else:reader.bit=end
 raise AssertionError('LLVM module block missing')
def classify(blob):
 if blob[:4] in (b'BC\xc0\xde',b'\xde\xc0\x17\x0b'):
  triple=bitcode_triple(blob);assert re.fullmatch(r'(arm64|aarch64)-apple-ios15(?:\.0){0,2}',triple),f'unexpected old iOS bitcode target {triple}'
  return {'kind':'llvm-bitcode','triple':triple,'magic':blob[:4].hex()}
 if blob[:4]==b'\xcf\xfa\xed\xfe':
  magic,cpu,sub,typ,ncmd,sz,flags,res=struct.unpack_from('<8I',blob)
  assert cpu==0x100000c and typ==1 and 32+sz<=len(blob)
  o=32;platform=[]
  for _ in range(ncmd):
   cmd,n=struct.unpack_from('<II',blob,o);assert n>=8 and o+n<=32+sz
   if cmd==0x32:assert n>=24;platform.append(struct.unpack_from('<II',blob,o+8))
   elif cmd==0x25:assert n>=16;platform.append((2,struct.unpack_from('<I',blob,o+8)[0]))
   o+=n
  assert o==32+sz and platform==[(2,0x000f0000)],'non-IR raw Mach-O wrong platform/minimum'
  return {'kind':'native-mach-o-raw-alternative','triple':None,'magic':blob[:4].hex(),'platform':2,'min_os':'15.0'}
 raise AssertionError('distinct raw has unknown magic')
