"""Public Release-only exact logical member reader; never Actions or cache."""
import json, pathlib, hashlib, io, tarfile, zipfile, subprocess, atexit
P=pathlib.Path
TAG='lab-engine-v3.50.3-pure-linux-product-native-replay-inputs-r1'
INVENTORY=('release-only-input-inventory.json',39926,'402431d5e37a9654c74fcd015c9b8ea6ccbe1047b97a1510072cd7493879b909')
DELTA=('flutter3503-product-pure-linux-replay-delta-r1.tar.gz',2494642,'b4b3b1dfa493cfb7b6eedcc81ede83e59bf4e203b307562b2621a56ecb6fc8b5')
sha=lambda b:hashlib.sha256(b).hexdigest()
def check(b,size,h):
 assert len(b)==size and sha(b)==h,(len(b),sha(b),size,h);return b
class Reader:
 def __init__(self,work,out):
  self.work=P(work)/'release-only-inputs';self.work.mkdir(parents=True,exist_ok=True);self.out=P(out);self.out.mkdir(parents=True,exist_ok=True);self.fetched={};self.events=[]
  self.inventory=json.loads(self.fetch(TAG,*INVENTORY));assert self.inventory['strict_artifact_count']==13 and self.inventory['delta_member_count']==34
  self.delta=tarfile.open(fileobj=io.BytesIO(self.fetch(TAG,*DELTA)),mode='r:gz');assert len(self.delta.getmembers())==34 and all(x.isfile() for x in self.delta.getmembers())
  expected={r['source']['member'] for g in self.inventory['groups'].values() for r in g['consumed'].values() if r['source']['kind']=='delta'};assert set(self.delta.getnames())==expected
  atexit.register(self.finish)
 def fetch(self,tag,name,size,h):
  key=(tag,name)
  if key not in self.fetched:
   p=self.work/(h+'-'+P(name).name)
   # Clean workflow workdir; every asset obtained only from its public Release URL.
   assert not p.exists(),p
   subprocess.run(['curl','-fLsS','--retry','2','--max-time','300','https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/'+tag+'/'+name,'-o',str(p)],check=True)
   self.fetched[key]=check(p.read_bytes(),size,h)
   print('RELEASE_ONLY_EXACT_ASSET',tag,name,size,flush=True)
  return check(self.fetched[key],size,h)
 def read_row(self,r,label):
  s=r['source']
  if s['kind']=='delta':b=self.delta.extractfile(s['member']).read()
  else:
   assert s['kind']=='release';b=self.fetch(s['tag'],s['asset'],s['asset_bytes'],s['asset_sha256'])
   if s['format']=='zip':
    z=zipfile.ZipFile(io.BytesIO(b));assert z.testzip() is None;b=z.read(s['member'])
   elif s['format']=='tar':
    with tarfile.open(fileobj=io.BytesIO(b)) as t:b=t.extractfile(s['member']).read()
   else:assert s['format']=='direct'
  check(b,r['bytes'],r['sha256']);self.events.append({'logical_member':label,'sha256':sha(b),'bytes':len(b),'source':s});return b
 def artifact(self,aid,size,h):
  g=self.inventory['groups'][str(aid)];assert g['original_zip_bytes']==size and g['original_zip_sha256']==h and g['all_original_zip_crc_verified']
  return LogicalArtifact(self,aid,g)
 def cabi_archive(self,aid,original_inner_sha):
  g=self.inventory['groups'][str(aid)]['original_nested_archive'];assert g['sha256']==original_inner_sha and g['original_container_bytes_not_retained']
  return LogicalTar(self,aid,g)
 def finish(self):
  (self.out/'release-only-member-readback.json').write_text(json.dumps({'scope':'Public Release assets original exact members only; never Actions download or cache','source_manifest_sha256':INVENTORY[2],'delta_sha256':DELTA[2],'fetched_assets':[{ 'tag':t,'asset':n,'sha256':sha(b),'bytes':len(b)} for (t,n),b in self.fetched.items()],'actual_member_reads':self.events,'no_actions_artifact_downloads':True,'no_cache':True},indent=2)+'\n')
class LogicalArtifact:
 def __init__(self,reader,aid,g):self.reader=reader;self.aid=aid;self.g=g
 def read(self,n):
  assert n in self.g['consumed'],(self.aid,n)
  return self.reader.read_row(self.g['consumed'][n],f'{self.aid}:{n}')
class LogicalTar:
 """Verified exact logical member projection; does not recreate historical gzip bytes."""
 def __init__(self,reader,aid,g):self.reader=reader;self.aid=aid;self.g=g;self.rows=g['members']
 def __enter__(self):return self
 def __exit__(self,*x):pass
 def getmembers(self):return list(self.rows)
 def extractfile(self,n):return io.BytesIO(self.reader.read_row(self.rows[n],f'{self.aid}:cabi-objects.tar.gz:{n}'))
