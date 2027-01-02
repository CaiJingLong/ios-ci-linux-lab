import lief, struct, pathlib, collections, json
U=lambda b,o:struct.unpack_from('<I',b,o)[0]
Q=lambda b,o:struct.unpack_from('<Q',b,o)[0]
S=lambda b,o:struct.unpack_from('<i',b,o)[0]
class Metadata:
 def __init__(self,n):
  self.n=n; self.x=lief.MachO.parse(n).at(0);self.b=pathlib.Path(n).read_bytes()
  self.reloc={r.address:r.target for r in self.x.relocations};self.bind={r.address:r.symbol.name for r in self.x.bindings if r.has_symbol}
  self.sections={s.name:s for s in self.x.sections}
  self.segs=[(s.virtual_address,s.virtual_address+s.file_size,s.file_offset) for s in self.x.segments if s.file_size]
 def off(self,a):
  for v,e,f in self.segs:
   if v<=a<e:return f+a-v
  raise ValueError('unmapped',hex(a))
 def q(self,a):return Q(self.b,self.off(a))
 def u(self,a):return U(self.b,self.off(a))
 def d(self,a):return S(self.b,self.off(a))
 def ptr(self,a):return self.bind.get(a,self.reloc.get(a,self.q(a)))
 def str(self,a):
  if isinstance(a,str):return a
  o=self.off(a);return self.b[o:self.b.find(b'\0',o)].decode('utf8','replace')
 def clsname(self,a):return self.str(self.ptr((self.ptr(a+32)&~7)+24))
 def methods(self,a):
  if not a:return []
  ents,ct=self.u(a),self.u(a+4)
  assert ct<10000,(hex(a),ents,ct)
  size=ents&0xfffc
  small=bool(ents&0x80000000)
  direct=bool(ents&0x40000000)
  assert size==(12 if small else 24),(hex(a),hex(ents),ct)
  ret=[]
  for j in range(ct):
   p=a+8+j*size
   if small:
    name=p+self.d(p)
    name=name if direct else self.ptr(name)
    typ=p+4+self.d(p+4)
    imp=p+8+self.d(p+8)
   else:name,typ,imp=(self.ptr(p),self.ptr(p+8),self.ptr(p+16))
   ret.append((self.str(name),self.str(typ),imp))
  return ret
 def ivars(self,a):
  if not a:return []
  size,ct=self.u(a),self.u(a+4)
  assert size==32 and ct<1000,(hex(a),size,ct)
  return [(self.str(self.ptr(a+8+j*32+8)),self.str(self.ptr(a+8+j*32+16)),self.u(self.ptr(a+8+j*32)),self.u(a+8+j*32+28)) for j in range(ct)]
 def classdata(self,a):
  ro=self.ptr(a+32)&~7
  return {'name':self.str(self.ptr(ro+24)), 'instance_start':self.u(ro+4),'instance_size':self.u(ro+8),'methods':self.methods(self.ptr(ro+32)), 'ivars':self.ivars(self.ptr(ro+48))}
 def plist(self,s):
  sec=self.sections[s]
  return [self.ptr(a) for a in range(sec.virtual_address,sec.virtual_address+sec.size,8)]
 def all(self):
  classes={}; categories={};protos={}
  for a in self.plist('__objc_classlist'):
   try:
    c=self.classdata(a);meta=self.ptr(a);m=self.classdata(meta);c['class_methods']=m['methods'];c['superclass']=self.ptr(a+8)
    if isinstance(c['superclass'],int):
     c['superclass']=self.clsname(c['superclass']) if c['superclass'] else None
    c['superclass']=c['superclass'].removeprefix('_OBJC_CLASS_$_') if isinstance(c['superclass'],str) else None
    classes[c['name']]=c
   except Exception as e:print(self.n,'class error',hex(a),repr(e))
  for a in self.plist('__objc_catlist'):
   try:
    name=self.str(self.ptr(a));cls=self.ptr(a+8)
    if isinstance(cls,int):cls=self.clsname(cls)
    else:cls=cls.removeprefix('_OBJC_CLASS_$_')
    categories[cls+'('+name+')']={'methods':self.methods(self.ptr(a+16)),'class_methods':self.methods(self.ptr(a+24))}
   except Exception as e:print(self.n,'cat error',hex(a),repr(e))
  for a in self.plist('__objc_protolist'):
   try:
    name=self.str(self.ptr(a+8))
    # protocol method lists carry no IMP and may be large 24-byte entry with null IMP.
    protos[name]=a
   except Exception as e:print(self.n,'proto error',hex(a),repr(e))
  return classes,categories,protos
A=Metadata('official'); C=Metadata('candidate')
a,ac,ap=A.all();c,cc,cp=C.all()
print('class count',len(a),len(c),'common',len(a.keys()&c.keys()),'missing',sorted(a.keys()-c.keys()),'extra',sorted(c.keys()-a.keys()))
print('cat count',len(ac),len(cc),'common',len(ac.keys()&cc.keys()),'missing',sorted(ac.keys()-cc.keys()),'extra',sorted(cc.keys()-ac.keys()))
print('protocol count',len(ap),len(cp),'common',len(ap.keys()&cp.keys()),'missing',sorted(ap.keys()-cp.keys()),'extra',sorted(cp.keys()-ap.keys()))
def rows(x,field):
 return {(cls,('-' if field=='methods' else '+')+m[0]):m[1] for cls,d in x.items() for m in d[field]}
allrows={}
for field in ['methods','class_methods']:
 ra=rows(a|ac,field);rc=rows(c|cc,field)
 print(field,len(ra),len(rc),len(ra.keys()&rc.keys()),len(ra.keys()-rc.keys()),len(rc.keys()-ra.keys()))
 miss=[(k[0],k[1],ra[k]) for k in sorted(ra.keys()-rc.keys())];extra=[(k[0],k[1],rc[k]) for k in sorted(rc.keys()-ra.keys())];typ=[(k[0],k[1],ra[k],rc[k]) for k in sorted(ra.keys()&rc.keys()) if ra[k]!=rc[k]]
 print('missing',miss);print('extra',extra);print('changed_types',typ)
 allrows[field]={'official_only':miss,'candidate_only':extra,'changed_types':typ,'common':len(ra.keys()&rc.keys()),'official_total':len(ra),'candidate_total':len(rc)}
iv=[]
for k in sorted(a.keys()&c.keys()):
 if a[k]['ivars']!=c[k]['ivars'] or (a[k]['instance_start'],a[k]['instance_size'])!=(c[k]['instance_start'],c[k]['instance_size']):
  iv.append((k,{k2:a[k][k2] for k2 in ['instance_start','instance_size','ivars']},{k2:c[k][k2] for k2 in ['instance_start','instance_size','ivars']}))
print('ivar/layout changed',len(iv)); print('\n'.join(map(str,iv)))
out={'official_classes':sorted(a),'candidate_classes':sorted(c),'official_categories':sorted(ac),'candidate_categories':sorted(cc),'official_protocols':sorted(ap),'candidate_protocols':sorted(cp),'methods':allrows,'layout_changed':iv}
pathlib.Path('objc-diff.json').write_text(json.dumps(out,indent=2))
