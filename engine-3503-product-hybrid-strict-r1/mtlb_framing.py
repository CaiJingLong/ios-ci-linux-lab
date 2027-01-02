"""Repair our measured legacy candidate container format; no official payload copying.
Input can be the exact pinned candidate embedded MTLB or a container extracted from it.
Strictly parse source-derived candidate old convention and the corrected inclusive format.
"""
import re,struct,hashlib,pathlib,json,sys
ROOT=pathlib.Path(__file__).resolve().parent
MAGIC=b'MTLB\x01\x00\x02\x00\x02\x00'+bytes(6)
SHA=lambda x:hashlib.sha256(x).hexdigest()
I=lambda x,o:struct.unpack_from('<I',x,o)[0]
def tags(x):
 out={};p=0
 while True:
  assert p+4<=len(x);t=x[p:p+4];p+=4
  if t==b'ENDT':assert p==len(x);return out
  assert t not in out and p+2<=len(x);n=struct.unpack_from('<H',x,p)[0];p+=2
  assert p+n<=len(x);out[t]=x[p:p+n];p+=n
def parse(b,legacy=False,hash_air=True):
 assert b[:16]==MAGIC and len(b)>=92
 total,fo,fs,po,ps,qo,qs,bo,bs=struct.unpack_from('<9Q',b,16)
 gap=4 if legacy else 0
 assert total==len(b)==bo+bs and fo==88 and fo+4+fs+gap==po and po+ps==qo and qo+qs==bo
 f=fo+4;p=q=a=0
 n=I(b,fo);assert 1<=n<=64
 rows=[];names=set()
 for i in range(n):
  l=I(b,f);assert l>=8 and f+l<=po-gap;mtags=tags(b[f+4:f+l]);f+=l
  nm=mtags[b'NAME'];assert nm not in names;names.add(nm)
  assert mtags[b'TYPE'] in (b'\0',b'\x01')
  assert mtags[b'VERS']==struct.pack('<4H',2,0,1,2)
  assert mtags[b'OFFT']==struct.pack('<3Q',p,q,a)
  k=struct.unpack('<Q',mtags[b'MDSZ'])[0]
  assert a+k<=bs;air=b[bo+a:bo+a+k];a+=k
  if hash_air:assert mtags[b'HASH']==hashlib.sha256(air).digest()
  assert p+4<=ps and q+4<=qs
  pn=I(b,po+p);qn=I(b,qo+q)
  plen=pn+gap;qlen=qn+gap
  assert plen>=8 and qlen>=8 and p+plen<=ps and q+qlen<=qs
  pub=b[po+p+4:po+p+plen];priv=b[qo+q+4:qo+q+qlen]
  assert set(tags(pub))<={b'CNST',b'VATT',b'VATY'} and not tags(priv)
  rows.append(dict(name=nm.decode('ascii').rstrip('\0'),mtags=mtags,air=air,pub=pub,priv=priv,p_record_offset=po+p,q_record_offset=qo+q,p_len=plen,q_len=qlen))
  p+=plen;q+=qlen
 assert f==po-gap and (not legacy or b[f:po]==b'ENDT') and (p,q,a)==(ps,qs,bs)
 return rows
def corrected(old):
 before=parse(old,legacy=True)
 b=bytearray(old)
 for r in before:
  struct.pack_into('<I',b,r['p_record_offset'],r['p_len'])
  struct.pack_into('<I',b,r['q_record_offset'],r['q_len'])
 total,fo,fs,po,ps,qo,qs,bo,bs=struct.unpack_from('<9Q',b,16)
 assert b[po-4:po]==b'ENDT'
 del b[po-4:po]
 struct.pack_into('<9Q',b,16,total-4,fo,fs,po-4,ps,qo-4,qs,bo-4,bs)
 new=bytes(b);after=parse(new)
 assert len(new)==len(old)-4
 for x,y in zip(before,after):
  for key in ('name','mtags','air','pub','priv','p_len','q_len'):
   assert x[key]==y[key],(x['name'],key)
 for data,legacy in [(old,False),(new,True)]:
  try:parse(data,legacy)
  except AssertionError:pass
  else:raise AssertionError('wrong mode accepted')
 try:corrected_wrong_input(new)
 except AssertionError:pass
 else:raise AssertionError('double-correction accepted')
 return new,before
def corrected_wrong_input(new):parse(new,legacy=True)
def extract(n,source):
 data=pathlib.Path(source).read_bytes();assert SHA(data)=='607ae7e4f16e2b14c48b788c1127b8cd6617fe2784d612383170d0a65ca3168e'
 got={}
 for m in re.finditer(re.escape(MAGIC),data):
  start=m.start();sz=struct.unpack_from('<Q',data,start+16)[0];b=data[start:start+sz]
  count=I(b,88)
  if count in n:
   assert SHA(b)==n[count]['sha256'] and len(b)==n[count]['bytes'] and count not in got
   got[count]=b
 assert set(got)==set(n)
 return got
if __name__=='__main__':
 pins={57:dict(sha256='cb4bb00d396a30611975994ba39786e34d9fd38a9e7abba44aacce0f36169f6e',bytes=225121),5:dict(sha256='043eaa2fc5a448b419d3777048ca2798c883af3d266977321a80040ff6262c1d',bytes=30958),2:dict(sha256='245eb3460b96297b5557ac662f88021cfbcf0e1cb370f9963ef2b1bfe1b9631f',bytes=10996)}
 results={}
 for n,old in extract(pins,sys.argv[1] if len(sys.argv)>1 else ROOT/'lab.bin').items():
  new,r=corrected(old)
  label={57:'entity',5:'modern',2:'framebuffer'}[n]
  (ROOT/(label+'.corrected.metallib')).write_bytes(new)
  malformed=bytearray(new);first=parse(new)[0];struct.pack_into('<I',malformed,first['p_record_offset'],0)
  try:parse(bytes(malformed))
  except AssertionError:pass
  else:raise AssertionError('malformed metadata accepted')
  results[label]={'entries':n,'before_bytes':len(old),'before_sha256':SHA(old),'after_bytes':len(new),'after_sha256':SHA(new),'same_function_tags_and_AIR':True,'same_public_private_body':True,'strict_negative_controls':{'legacy_rejected_in_new_mode':True,'corrected_rejected_as_legacy':True,'zero_metadata_size_rejected':True},'physical_gpu_verified':False,'air_hashes':[dict(name=x['name'],sha256=SHA(x['air'])) for x in r]}
 print(json.dumps(results,indent=2));(ROOT/'shader-corrected-receipt.json').write_text(json.dumps(results,indent=2))
