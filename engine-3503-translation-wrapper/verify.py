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
facts={'scope':'Actual own Linux native Mach-O objects; no Apple SDK or runtime execution','objects':files,'actual_class_and_public_selectors':True,'metadata_checks':True}
(p/'wrapper-object-facts.json').write_text(json.dumps(facts,indent=2)+'\n')
print('ACTUAL_LINUX_FLUTTER_TRANSLATE_OBJC_CLASS_AND_REAL_EXTERNAL_PROVIDER_REFERENCES')
