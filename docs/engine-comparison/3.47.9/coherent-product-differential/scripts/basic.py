import struct, pathlib, collections, json
p=lambda f: pathlib.Path(f).read_bytes()
U=lambda x,o:struct.unpack_from('<I',x,o)[0]
Q=lambda x,o:struct.unpack_from('<Q',x,o)[0]
N=lambda s:s.rstrip(b'\0').decode('utf8','replace')
z=lambda x,o:x[o:x.find(b'\0',o)].decode('utf8','replace')
def leb(x,o):
 v=0;s=0
 while True:
  c=x[o];o+=1;v|=(c&127)<<s
  if not(c&128):return v,o
  s+=7
def exptrie(x):
 if len(x)==0:return {}
 out={}
 def visit(o,n,seen):
  assert o not in seen
  s,b=leb(x,o)
  if s:
   flags,c=leb(x,b)
   out[n]=flags
  b+=s
  cnt=x[b];b+=1
  for j in range(cnt):
   i=x.find(b'\0',b);e=x[b:i].decode();b=i+1;a,b=leb(x,b);visit(a,n+e,seen|{o})
 visit(0,'',set())
 return out
def parse(n):
 b=p(n);h=struct.unpack_from('<IiiIIIII',b);assert h[0]==0xfeedfacf
 off=32;secs={};segs={};commands=[];dylibs=[];exp=None;stab=None
 for i in range(h[4]):
  cmd,size=struct.unpack_from('<II',b,off);v=b[off:off+size];commands.append((hex(cmd),size))
  if cmd==0x19:
   segname=N(v[8:24]); addr,sz,fo,fs=struct.unpack_from('<QQQQ',v,24);segs[segname]=(addr,sz,fo,fs)
   cnt=U(v,64)
   for j in range(cnt):
    s=v[72+j*80:72+j*80+80];sn=N(s[0:16]);addr,sz,fo=struct.unpack_from('<QQI',s,32)
    secs[segname+','+sn]=(addr,sz,fo,U(s,64))
  if cmd in [0xc,0x80000018,0x8000001f,0x80000023,0x20]:dylibs.append((hex(cmd),z(v,U(v,8))))
  if cmd==2: stab=struct.unpack_from('<IIII',v,8)
  if cmd==0x80000033: exp=struct.unpack_from('<II',v,8)
  if cmd in [0x22,0x80000022]:
   eo,es=struct.unpack_from('<II',v,40)
   if es and not exp:exp=(eo,es)
  if cmd==0x1b: uuid=v[8:24].hex()
  if cmd==0x32:build=[U(v,8),U(v,12),U(v,16)]; print(n,'build',build)
  if cmd==0xd: install=z(v,U(v,8))
  off+=size
 symtab=[]
 if stab:
  so,ns,st,ss=stab
  for i in range(ns):
   ni,t,s,d,val=struct.unpack_from('<IBBHQ',b,so+16*i)
   name=z(b,st+ni) if ni else ''
   symtab.append((name,t,s,d,val))
 ext={s[0] for s in symtab if not s[1]&0xe0 and s[1]&1 and s[1]&0xe!=0 and s[2]}
 imps={s[0]:(s[3]>>8,s[3]&0x40) for s in symtab if not s[1]&0xe0 and s[1]&1 and s[1]&0xe==0 and not s[4]}
 syms={s[0] for s in symtab if not s[1]&0xe0 and s[0]}
 e=exptrie(b[exp[0]:sum(exp)]) if exp else {}
 print(n,'header',h,'uuid',uuid,'install',install,'exports',len(e),'symbols',len(symtab),'nonstab',len(syms),'extdefs',len(ext),'undef',len(imps))
 return b,secs,segs,e,imps,syms,dylibs,symtab,commands
results={}
for n in ['official','official_ext','candidate']:
 b,secs,segs,e,imps,syms,dylibs,symtab,commands=parse(n)
 def strings(name):
  v=next((v for s,v in secs.items() if s.endswith(','+name)),None)
  return set(k.decode('utf8','replace') for k in b[v[2]:v[2]+v[1]].split(b'\0') if k) if v else set()
 classes=strings('__objc_classname');sels=strings('__objc_methname');types=strings('__objc_methtype')
 results[n]=(set(e),imps,syms,classes,sels,types,{x[1] for x in dylibs},secs,e,dylibs,symtab)
 print('classes',len(classes),'selectors',len(sels),'types',len(types),'dylibs',len(dylibs),'load commands',commands)
 print('sections',[(s,x[1]) for s,x in secs.items()])
 print('dylibs',dylibs)
for n in ['official','official_ext']:
 a=results[n];c=results['candidate']
 for label,i in [('exports',0),('imports',1),('symbols',2),('objc_classname',3),('objc_methname',4),('objc_methtype',5),('dylibs',6)]:
  l=set(a[i]);r=set(c[i]);print(n,label,'common',len(l&r),'official_only',len(l-r),'lab_only',len(r-l))
  for name,rows in [('missing',l-r),('extra',r-l)]:
   pathlib.Path(n+'_'+label+'_'+name+'.txt').write_text('\n'.join(sorted(rows)))
   print(name, sorted(rows)[:40])
 print('weak/global/provider differences imports common')
 ai=a[1];ci=c[1];ad=a[9];cd=c[9]
 def prov(d,x):return d[x[0]-1][1] if x[0] in range(1,len(d)+1) else ('special ordinal',x[0])
 for x in sorted(set(ai)&set(ci)):
  if prov(ad,ai[x])!=prov(cd,ci[x]) or ai[x][1]!=ci[x][1]:print(x,prov(ad,ai[x]),bool(ai[x][1]),prov(cd,ci[x]),bool(ci[x][1]))
