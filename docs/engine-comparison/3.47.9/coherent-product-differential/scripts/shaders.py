import re,struct,hashlib,pathlib,json,collections
def sha(x):return hashlib.sha256(x).hexdigest()
def parse(n):
 b=pathlib.Path(n).read_bytes();out={}
 for m in re.finditer(rb'MTLB\x01\x00\x02\x00\x02\x00',b):
  p=m.start();sz,*fields=struct.unpack_from('<9Q',b,p+16);a=b[p:p+sz];count=struct.unpack_from('<I',a,fields[0])[0];pos=fields[0]+4
  ff=[]
  for idx in range(count):
   start=pos;size=struct.unpack_from('<I',a,pos)[0];pos+=4;tags={}
   while True:
    tag=a[pos:pos+4].decode();pos+=4
    if tag=='ENDT':break
    length=struct.unpack_from('<H',a,pos)[0];pos+=2;tags[tag]=a[pos:pos+length];pos+=length
   assert pos-start==size,(n,pos-start,size)
   name=tags['NAME'].rstrip(b'\0').decode()
   oo1,oo2,oo3=struct.unpack('<3Q',tags['OFFT'])
   ff.append({'name':name,'type':tags['TYPE'][0],'vers':tags['VERS'].hex(),'hash':tags['HASH'].hex(),'mdsz':struct.unpack('<Q',tags['MDSZ'])[0],'offt':[oo1,oo2,oo3]})
  out[count]={'size':sz,'sha256':sha(a),'offset':p,'functions':ff,'public_metadata_hex':a[fields[2]:fields[2]+fields[3]].hex(),'private_metadata_hex':a[fields[4]:fields[4]+fields[5]].hex(),'bytecode_bytes':fields[7],'function_table_length':fields[1]}
 return out
a=parse('official');c=parse('candidate');o={}
for count in a:
 x,y=a[count],c[count]
 q={k:x[k] for k in ['size','sha256','offset','bytecode_bytes','function_table_length']}
 w={k:y[k] for k in q}
 assert [(f['name'],f['type'],f['vers']) for f in x['functions']]==[(f['name'],f['type'],f['vers']) for f in y['functions']]
 print(count, q,w, 'public metadata equal',x['public_metadata_hex']==y['public_metadata_hex'],'private equal',x['private_metadata_hex']==y['private_metadata_hex'], 'tag hash overlap',sum(f['hash']==g['hash'] for f,g in zip(x['functions'],y['functions'])))
 o[count]={'official':q,'candidate':w,'public_metadata_equal':x['public_metadata_hex']==y['public_metadata_hex'],'private_metadata_equal':x['private_metadata_hex']==y['private_metadata_hex'],'function_order_name_type_version_equal':True,'functions':[{'name':f['name'],'type':f['type'],'version':f['vers'],'official_size':f['mdsz'],'candidate_size':g['mdsz'],'official_hash':f['hash'],'candidate_hash':g['hash'],'metadata_offset_equal':f['offt'][:2]==g['offt'][:2]} for f,g in zip(x['functions'],y['functions'])]}
pathlib.Path('shader-diff.json').write_text(json.dumps(o,indent=2))
