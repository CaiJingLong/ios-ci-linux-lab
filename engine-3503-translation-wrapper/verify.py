import struct,pathlib,hashlib,json,sys
p=pathlib.Path(sys.argv[1]); files={}
def parse(path):
 b=path.read_bytes();assert b[:4]==b'\xcf\xfa\xed\xfe'
 _,cpu,sub,ft,n,sz,flags,_=struct.unpack_from('<8I',b);assert cpu==0x100000c and ft==1
 off=32;table=None;versions=[];sections=[]
 for _ in range(n):
  cmd,size=struct.unpack_from('<II',b,off);assert size>=8
  if cmd==2:table=struct.unpack_from('<IIII',b,off+8)
  if cmd==0x32:versions.append(list(struct.unpack_from('<III',b,off+8)))
  if cmd==0x19:
   nsect=struct.unpack_from('<I',b,off+64)[0]
   for i in range(nsect):
    sect=off+72+80*i;name=b[sect:sect+16].split(b'\0')[0].decode();seg=b[sect+16:sect+32].split(b'\0')[0].decode()
    addr,length,offset=struct.unpack_from('<QQI',b,sect+32);sections.append([seg,name,offset,length])
  off+=size
 assert off==32+sz and table and any(v[0]==2 and v[1]==0xf0000 for v in versions)
 symoff,nsyms,stroff,strsize=table;defs=[];refs=[]
 for i in range(nsyms):
  idx,typ,sect,desc,val=struct.unpack_from('<IBBHQ',b,symoff+16*i)
  if not typ&1 or typ&0xe0:continue
  name=b[stroff+idx:b.index(b'\0',stroff+idx,stroff+strsize)].decode()
  if typ&0xe==0:refs.append(name)
  elif typ&0xe in (2,0xe):defs.append(name)
 return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'platform':versions,'defined':defs,'undefined':refs,'sections':[x[:2] for x in sections]},b,sections
for name in ('expression.o','allocator.o','bridge.o','adapter.o','controller.o'):
 rec,b,sects=parse(p/name);files[name]=rec
 if name=='controller.o':
  assert '_OBJC_CLASS_$_FlutterTranslateViewController' in rec['defined'] and '_OBJC_METACLASS_$_FlutterTranslateViewController' in rec['defined']
  for n in ('_OBJC_CLASS_$_UIViewController','_OBJC_METACLASS_$_UIViewController','_lab_translation_host_from_utf16','_dispatch_async','__dispatch_main_q','_objc_storeWeak','_objc_loadWeakRetained','_objc_destroyWeak'):
   assert n in rec['undefined'],n
  names=[]
  for seg,sect,off,size in sects:
   if sect=='__objc_methname':names+=b[off:off+size].decode(errors='strict').strip('\0').split('\0')
  required=['initWithTerm:','initWithTerm:popoverSourceRect:','initWithCoder:','viewDidLoad','addChildViewController:','addSubview:','setTranslatesAutoresizingMaskIntoConstraints:','constraintEqualToAnchor:','activateConstraints:','didMoveToParentViewController:','willMoveToParentViewController:','removeFromSuperview','removeFromParentViewController','getCharacters:range:','clearColor','setBackgroundColor:','topAnchor','bottomAnchor','leadingAnchor','trailingAnchor']
  assert set(required)<=set(names),set(required)-set(names)
  rec['required_selectors']=required;rec['actual_selector_names']=names
  rec['method_type_encodings']=[x.decode(errors='replace') for seg,sect,off,size in sects if sect=='__objc_methtype' for x in b[off:off+size].strip(b'\0').split(b'\0')]
# Actual own native Objective-C instance method-list entries, following exact
# relocation symbol indices rather than relying on mere selector-string presence.
def actual_method_list(b):
 n=struct.unpack_from('<I',b,16)[0];o=32;sections=[];table=None
 for _ in range(n):
  cmd,size=struct.unpack_from('<II',b,o)
  if cmd==0x19:
   ns=struct.unpack_from('<I',b,o+64)[0]
   for k in range(ns):
    p=o+72+k*80
    name=b[p:p+16].split(b'\0')[0].decode()
    addr,length,offset,align,reloff,nrel=struct.unpack_from('<QQIIII',b,p+32)
    sections.append((name,addr,length,offset,reloff,nrel))
  if cmd==2:table=struct.unpack_from('<IIII',b,o+8)
  o+=size
 so,num,st,sz=table;symbols=[]
 for i in range(num):
  idx,typ,sect,desc,val=struct.unpack_from('<IBBHQ',b,so+16*i)
  name=b[st+idx:b.index(b'\0',st+idx,st+sz)].decode(errors='replace')
  symbols.append((name,sect,val))
 def getstr(sym):
  name,sect,val=sym;_,addr,length,off,_,_=sections[sect-1]
  p=off+val-addr
  return b[p:b.index(b'\0',p,off+length)].decode()
 _,sect,val=next(x for x in symbols if x[0]=='__OBJC_$_INSTANCE_METHODS_FlutterTranslateViewController')
 _,addr,length,off,reloff,nrel=sections[sect-1]
 p=off+val-addr;stride,count=struct.unpack_from('<II',b,p)
 assert stride==24
 relocs={}
 for i in range(nrel):
  ro,word=struct.unpack_from('<II',b,reloff+i*8)
  if (word>>27)&1 and (word>>28)&15==0:
   relocs[ro]=symbols[word&0xffffff]
 methods={}
 for i in range(count):
  a=val-addr+8+i*stride
  selector=getstr(relocs[a]);encoding=getstr(relocs[a+8]);imp=relocs[a+16][0]
  assert imp=='-[FlutterTranslateViewController '+selector+']'
  methods[selector]=encoding
 return methods
expected_methods={"initWithTerm:":"@24@0:8@16","initWithTerm:popoverSourceRect:":"@56@0:8@16{CGRect={CGPoint=dd}{CGSize=dd}}24","initWithCoder:":"@24@0:8@16","viewDidLoad":"v16@0:8","initWithNibName:bundle:":"@32@0:8@16@24",".cxx_destruct":"v16@0:8"}
actual=actual_method_list((p/'controller.o').read_bytes())
files['controller.o']['actual_class_method_list']=actual
files['controller.o']['same_pin_official_method_list_expected']=expected_methods
assert actual==expected_methods,(actual,expected_methods)
facts={'scope':'Actual own Linux native Mach-O objects; no Apple SDK or runtime execution','objects':files,'actual_class_and_public_selectors':True,'metadata_checks':True}
(p/'wrapper-object-facts.json').write_text(json.dumps(facts,indent=2)+'\n')
print('ACTUAL_LINUX_FLUTTER_TRANSLATE_OBJC_CLASS_AND_REAL_EXTERNAL_PROVIDER_REFERENCES')
