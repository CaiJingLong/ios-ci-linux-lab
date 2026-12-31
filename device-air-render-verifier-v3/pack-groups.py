#!/usr/bin/env python3
""" independently validate complete source-generated group payloads and immutable v2 controls.
No shader generation or Apple system code. Inputs are digest-pinned artifacts restored by workflow."""
import pathlib,sys,json,struct,hashlib,shutil,plistlib
entity,modern,framebuffer,app,out=map(pathlib.Path,sys.argv[1:6])
entity_file,entity_sha=sys.argv[6:8]
def sha(v):
 if isinstance(v,pathlib.Path):v=v.read_bytes()
 return hashlib.sha256(v).hexdigest()
def read(p):return json.loads(p.read_text())
def tags(s):
 i=0;r={}
 while i<len(s):
  k=s[i:i+4].decode();i+=4
  if k=='ENDT':assert i==len(s);return r
  n=struct.unpack_from('<H',s,i)[0];i+=2
  assert k not in r and i+n<=len(s);r[k]=s[i:i+n];i+=n
 raise AssertionError('missing ENDT')
# exact unchanged v2 controls: all package bytes checked against original manifests.
base=plistlib.loads((app/'AIRManifest.plist').read_bytes())
legacy=plistlib.loads((app/'LegacyManifest.plist').read_bytes())
assert len(base)==6 and len(legacy)==10
for r in base:
 for k in ('metallib','msl','reflection'):
  p=app/r[k];assert p.resolve().is_relative_to(app.resolve()) and sha(p)==r[k+'_sha256']
for r in legacy:
 for k in ('metallib','combined'):
  p=app/r[k];assert p.resolve().is_relative_to(app.resolve()) and sha(p)==r[k+'_sha256']
assert len(list(app.rglob('*.metallib')))==17 and not list(app.rglob('Flutter.framework')) and not list(app.rglob('embedded.mobileprovision'))
dest=app/'Shaders'/'FullGroups';dest.mkdir()
profiles=[
 ('Entity',entity,entity_file,entity_sha,'entity-closure.json',57),
 ('Modern',modern,'complete-modern-ssbo-candidate.metallib','0316044e6d74dcffdd6e720eb55ff47260ac366fabc5a85aef6a444bef0e393b','modern-closure.json',5),
 ('Framebuffer',framebuffer,'framebuffer-group-candidate.metallib','fc8398baaeca8880fb681d8bfdee945f52d222a399b1797e2937c74903116248','framebuffer-closure.json',2)]
all_groups={}
for name,directory,member,digest,closure,n in profiles:
 p=directory/member;b=p.read_bytes();assert sha(b)==digest
 rows=read(directory/closure);assert len(rows)==n and len({r['entry'] for r in rows})==n
 assert all(r['verified_legacy_individual'] and r['stage'] in (0,1) and r['profile']==[2,0,1,2] for r in rows)
 validation=read(directory/'partial-library-validation.json')
 # Require the independently published overall hash, exact count and original order; never construct missing entries.
 assert validation['sha256']==digest and validation['partial_library_entries']==n and validation['remaining']==0
 assert validation['physical_gpu_verified'] is False and validation['all_embedded_air_exact_verified_source_outputs'] is True and validation['deterministic'] is True
 assert validation['whole_'+name.lower()+'_structural_source_candidate'] is True
 assert validation['entries_in_original_relative_order']==[r['entry'] for r in rows]
 assert b[:4]==b'MTLB' and struct.unpack_from('<3H',b,4)==(1,2,2) and b[10:16]==bytes(6)
 total,fo,fs,po,ps,qo,qs,bo,bs=struct.unpack_from('<9Q',b,16)
 assert total==len(b)==bo+bs and fo+4+fs+4==po and po+ps==qo and qo+qs==bo
 assert struct.unpack_from('<I',b,fo)[0]==n
 prev=(0,0,0);cursor=fo+4;result=[]
 rel='Shaders/FullGroups/'+name+'.metallib'
 for row in rows:
  size=struct.unpack_from('<I',b,cursor)[0];t=tags(b[cursor+4:cursor+size]);cursor+=size
  entry=t['NAME'].rstrip(b'\0').decode();stage=t['TYPE'][0]
  assert entry==row['entry'] and stage==row['stage'] and struct.unpack('<4H',t['VERS'])==(2,0,1,2)
  offsets=struct.unpack('<3Q',t['OFFT']);assert offsets==prev
  airsize=struct.unpack('<Q',t['MDSZ'])[0];air=b[bo+offsets[2]:bo+offsets[2]+airsize]
  assert len(air)==airsize and air[:4]==b'\xde\xc0\x17\x0b' and t['HASH']==hashlib.sha256(air).digest()
  pn=struct.unpack_from('<I',b,po+offsets[0])[0];pt=tags(b[po+offsets[0]+4:po+offsets[0]+4+pn])
  qn=struct.unpack_from('<I',b,qo+offsets[1])[0];qt=tags(b[qo+offsets[1]+4:qo+offsets[1]+4+qn]);assert not qt
  assert {k:v.hex() for k,v in pt.items()}==row['public_attribute_tags']
  prev=(offsets[0]+4+pn,offsets[1]+4+qn,offsets[2]+airsize)
  constants=[]
  if 'CNST' in pt:
   v=pt['CNST'];count=struct.unpack_from('<H',v)[0];at=2
   for _ in range(count):
    e=v.index(0,at);label=v[at:e].decode();ty=v[e+1];idx=struct.unpack_from('<H',v,e+2)[0];req=v[e+4];at=e+5
    assert label.isidentifier() and ty==3 and req==0
    constants.append(dict(name=label,type=ty,index=idx,required=req))
   assert at==len(v) and len({c['index'] for c in constants})==len(constants)
  result.append(dict(entrypoint=entry,stage=stage+1,library=rel,library_sha256=digest,air_sha256=sha(air),air_bytes=airsize,public_attribute_tags=row['public_attribute_tags'],constants=constants))
 assert prev==(ps,qs,bs) and cursor+4==po and b[cursor:po]==b'ENDT'
 shutil.copyfile(p,app/rel);assert sha(app/rel)==digest
 (app/(name+'GroupManifest.plist')).write_bytes(plistlib.dumps(result))
 (out/(name.lower()+'-group-manifest.json')).write_text(json.dumps(result,indent=2)+'\n')
 shutil.copyfile(directory/closure,out/(name.lower()+'-producer-closure.json'))
 shutil.copyfile(directory/'partial-library-validation.json',out/(name.lower()+'-producer-validation.json'))
 all_groups[name]={'entries':n,'bytes':len(b),'sha256':digest}
 print('VERIFIED_COMPLETE_SOURCE_GROUP',name,n,len(b),digest,flush=True)
assert len(list(app.rglob('*.metallib')))==20
(out/'group-inventory-report.json').write_text(json.dumps(all_groups,indent=2)+'\n')
