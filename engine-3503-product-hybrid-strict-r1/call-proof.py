"""Validate actual native ARM64 snapshot reader call chain and chained version pointer.
No runtime execution or replacement; separate feature_path.py executes bounded feature arguments.
"""
import pathlib,hashlib,struct,json,sys,re
P=pathlib.Path;candidate,receipt,source,out=map(P,sys.argv[1:]);b=candidate.read_bytes();r=json.loads(receipt.read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(b)==r['sha256'] and len(b)==r['bytes'] and r['exit']==0
src=source.read_bytes();assert hashlib.sha1(b'blob '+str(len(src)).encode()+b'\0'+src).hexdigest()=='aabf63d70192bfd510bf52ab5ec64a97ad4d179f'
t=src.decode();start=t.index('char* SnapshotHeaderReader::VerifyFeatures(');vf=t[start:t.index('char* SnapshotHeaderReader::ReadFeatures(',start)]
assert 'Dart::FeaturesString(isolate_group, kind_)' in vf and 'strlen(expected_features)' in vf and 'strncmp(features, expected_features, expected_len)' in vf and 'features_length != expected_len' in vf
h=struct.unpack_from('<8I',b);assert h[:2]==(0xfeedfacf,0x100000c) and h[3]==6
off=32;secs=[];stubs=[];segments=[]
for _ in range(h[4]):
 c,size=struct.unpack_from('<II',b,off);assert size>=8 and off+size<=32+h[5]
 if c==0x19:
  segments.append((b[off+8:off+24].split(b'\0')[0],*struct.unpack_from('<4Q',b,off+24)))
  for j in range(struct.unpack_from('<I',b,off+64)[0]):
   p=off+72+80*j;sn=b[p:p+16].split(b'\0')[0];va,n,fo,al,rel,nrel,flags,r1,r2,r3=struct.unpack_from('<QQIIIIIIII',b,p+32)
   secs.append((sn,va,n,fo))
   if flags&255==8:stubs.append((va,n,r1,r2))
 if c==2:so,ns,st,ss=struct.unpack_from('<4I',b,off+8)
 if c==0xb:dys=struct.unpack_from('<20I',b,off)
 if c==0x80000034:fix=struct.unpack_from('<II',b,off+8)
 off+=size
names={};code={};byname={}
def symname(ix):return b[st+ix:b.index(b'\0',st+ix,st+ss)].decode(errors='replace')
for i in range(ns):
 ix,ty,sect,desc,val=struct.unpack_from('<IBBHQ',b,so+16*i)
 if ix and val and ty&0xe0==0 and ty&0xe==0xe:
  n=symname(ix);names.setdefault(val,[]).append(n);byname[n]=val
  if secs[sect-1][0]==b'__text':code.setdefault(val,[]).append(n)
for start,n,r1,r2 in stubs:
 assert n%r2==0
 for va in range(start,start+n,r2):
  si=struct.unpack_from('<I',b,dys[14]+(r1+(va-start)//r2)*4)[0]
  if si<ns:names[va]=[symname(struct.unpack_from('<I',b,so+16*si)[0])]
def data(va,ln):
 for sn,a,n,fo in secs:
  if fo and a<=va<va+ln<=a+n:return b[fo+va-a:fo+va-a+ln]
 raise AssertionError(('data',hex(va),ln))
def sig(x,n):return x-(1<<n) if x>>(n-1)&1 else x
want={'read':'__ZN4dart18FullSnapshotReader19ReadProgramSnapshotEv','verify_features':'__ZN4dart20SnapshotHeaderReader14VerifyFeaturesEPNS_12IsolateGroupE','verify_version':'__ZN4dart20SnapshotHeaderReader13VerifyVersionEv','features':'__ZN4dart4Dart14FeaturesStringEPNS_12IsolateGroupENS_8Snapshot4KindE','version':'__ZN4dart7Version14SnapshotStringEv'}
def inspect(name):
 va=byname[name];end=min(k for k in code if k>va);assert 0<end-va<32768
 words=struct.unpack('<'+'I'*((end-va)//4),data(va,end-va));calls=[]
 for i,w in enumerate(words):
  pc=va+4*i
  if w&0xfc000000==0x94000000:
   dest=pc+sig(w&0x3ffffff,26)*4;calls.append({'pc':hex(pc),'word':hex(w),'destination':hex(dest),'actual_symbols':names.get(dest,[])})
 return {'symbol':name,'start':hex(va),'end':hex(end),'calls':calls}
rs={k:inspect(v) for k,v in want.items()}
def edge(a,n):return [x for x in rs[a]['calls'] if n in x['actual_symbols']]
for a,n in [('read',want['verify_features']),('read',want['verify_version']),('verify_features',want['features']),('verify_version',want['version']),('verify_features','_strlen'),('verify_features','_strncmp'),('verify_version','_strlen'),('verify_version','_strncmp')]:assert edge(a,n),(a,n)
# Actual ARM64 version getter uses ADRP Xn, LDR X0,[Xn,#imm], RET.
v=byname[want['version']];w,q,ret=struct.unpack('<III',data(v,12));reg=w&31
assert w&0x9f000000==0x90000000 and q&0xffc00000==0xf9400000 and q&31==0 and (q>>5)&31==reg and ret==0xd65f03c0
page=(v&~4095)+(sig(((w>>29)&3)|(((w>>5)&0x7ffff)<<2),21)<<12)
ptr=page+((q>>10)&4095)*8
# Verify pointer address is actually a rebase in the load command page chain,
# not just a same-looking word. Ordinary 64-bit pointer format 2.
f=fix[0];hdr=struct.unpack_from('<7I',b,f);starts=f+hdr[1];count=struct.unpack_from('<I',b,starts)[0];assert count==len(segments)
matches=[]
for i,(sn,va,vs,fo,fs) in enumerate(segments):
 if not va<=ptr<va+fs:continue
 si=struct.unpack_from('<I',b,starts+4+i*4)[0];assert si
 sz,pg,pf,seg,mp,pc=struct.unpack_from('<IHHQIH',b,starts+si);assert pf==2 and seg==va
 j=(ptr-seg)//pg;assert j<pc
 start=struct.unpack_from('<H',b,starts+si+22+j*2)[0];assert start<pg
 p=seg+j*pg+start
 for step in range(pg//4):
  val=struct.unpack_from('<Q',b,fo+p-va)[0];nex=(val>>51)&0xfff
  if p==ptr:
   assert not val>>63 and ((val>>44)&0x7f)==0
   target=(val&((1<<36)-1))|(((val>>36)&255)<<56)
   matches.append({'pointer_va':hex(ptr),'encoded_pointer':hex(val),'target_va':hex(target),'format':pf,'chain_page_index':j,'chain_steps':step,'segment':sn.decode()});break
  if not nex:break
  p+=nex*4;assert p<seg+(j+1)*pg
assert len(matches)==1
target=int(matches[0]['target_va'],16);raw=data(target,33);assert raw==b'6b959e9909a17b8e29b0663a6d99e646\0'
report={'candidate_sha256':sha(b),'pinned_app_snapshot_source_blob':'aabf63d70192bfd510bf52ab5ec64a97ad4d179f','actual_calls':rs,'source_backed_correct_SnapshotHeaderReader_class':True,'actual_version_getter_arm64_words':[hex(x) for x in (w,q,ret)],'actual_chained_version_rebase':matches[0],'actual_version_bytes':raw[:-1].decode(),'actual_version_and_feature_compare_imports_verified':True,'physical_runtime_verified':False}
out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('ACTUAL_NATIVE_SNAPSHOT_HEADER_CALL_CHAIN_VERIFIED',sha(b),flush=True)
