"""Publish only four pre-existing owner drafts and exact candidate payload; no create/delete/overwrite."""
import pathlib,sys,os,hashlib,json,zipfile,io,subprocess,urllib.parse,uuid
P=pathlib.Path;work,out=map(P,sys.argv[1:]);work.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True)
repo='CaiJingLong/ios-ci-linux-lab';assert os.environ['GITHUB_REPOSITORY']==repo;token=os.environ['GH_TOKEN']
pin='9541fe189c8575e1d23a1fab5660cafabcbd2830';branch='engine-3503-product-release-asset-sets-r2'
aid=18450511160;run=53259891861;zipsha='ba01bd201c7eb022e516684e66b17ba21b96fcd0da770be22d91c9c65bf50c31';zipsize=23547813;indexsha='09127736c6e455ec395e3eb477c2dd19a9305c60e5faa1406a697fa8f0bbe9ee'
expected={
 'lab-engine-v3.50.3-hybrid-product-framework-r2':('untagged-b97711b56c8f9b77011e',8,'6c784db3b13ec8959509fe953461d012a1870c55be00fca9877cc78d404dc87c','4f42a215f8fb1cd2983de91c0c11710226fa7ea671b614e620b7992b50b2f979'),
 'lab-engine-v3.50.3-hybrid-product-device-app-r2':('untagged-48d6937928d12e222c78',10,'36c6caaf84e881f8b31835f23761a8960bf1c26b4d110063644339893999d10a','65bb05187cd79a418acb7cb00836e5856011932c2832a7bd6206202c2c6f0286'),
 'lab-engine-v3.50.3-hybrid-product-translation-probe-r2':('untagged-f74f5325e968b8b36771',12,'31283272f90e53614ea2292dfaf815925962e253e7c8fc4f73507e07f1d59163','0f82750e96684e17c0e9cac05af117fd7bc19002720d0f01c9ebf5fd084c7adf'),
 'lab-engine-v3.50.3-pure-linux-product-cabi-overlay-r1':('untagged-84744e541bcc56f612a3',8,'eed729893f1071643ed9f89e53bc1866b3993a32bc4c3f58d146cb079e2c2ea7','8bdb19f18c4e469b51e473c7676de89ba95b2ae36799905b76bde991513a57b2')}
sha=lambda b:hashlib.sha256(b).hexdigest()
def write(n,v):
 p=out/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,indent=2,sort_keys=True)+'\n')
def check(b,n,h):assert len(b)==n and sha(b)==h,(n,h,len(b),sha(b));return b
def api(path,*args):return json.loads(subprocess.check_output(['gh','api',*args,path],timeout=120))
def refcheck():
 x=api(f'repos/{repo}/git/ref/heads/{branch}');assert x['object']['type']=='commit' and x['object']['sha']==pin;return x
def getasset(aid,dest):
 # Exact authenticated asset download, no API response body logs.
 with dest.open('xb') as f:subprocess.run(['curl','-q','--fail-with-body','-sSL','--max-time','300','-H','Authorization: Bearer '+token,'-H','Accept: application/octet-stream',f'https://api.github.com/repos/{repo}/releases/assets/{aid}'],stdout=f,check=True)
meta=api(f'repos/{repo}/actions/artifacts/{aid}');assert meta['id']==aid and meta['size_in_bytes']==zipsize and meta['digest']=='sha256:'+zipsha and meta['workflow_run']['id']==run and meta['workflow_run']['head_sha']==pin and not meta['expired']
write('source-artifact.json',meta)
candidate=work/'candidate.zip'
with candidate.open('xb') as f:subprocess.run(['gh','api',f'repos/{repo}/actions/artifacts/{aid}/zip'],stdout=f,check=True,timeout=300)
z=zipfile.ZipFile(io.BytesIO(check(candidate.read_bytes(),zipsize,zipsha)));assert z.testzip() is None and len(set(z.namelist()))==len(z.namelist())
idxraw=z.read('all-release-candidate-index.json');assert sha(idxraw)==indexsha;idx=json.loads(idxraw)
tags=idx['proposed_tags'];assert set(tags)==set(expected) and sum(len(x) for x in tags.values())==38
assert set(z.namelist())=={'all-release-candidate-index.json'}|{tag+'/'+name for tag,assets in tags.items() for name in assets}
for tag,assets in tags.items():
 slug,count,mh,ih=expected[tag];assert len(assets)==count and assets['release-manifest.json']['sha256']==mh and assets['asset-sha256.json']['sha256']==ih
 for name,v in assets.items():
  assert P(name).name==name and not name.startswith('.');b=check(z.read(tag+'/'+name),v['bytes'],v['sha256'])
  dest=work/'payload'/tag/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
 m=json.loads(z.read(tag+'/release-manifest.json'));a=json.loads(z.read(tag+'/asset-sha256.json'))
 assert m['tag']==tag and m['experimental_prerelease_only'] and set(a)==set(assets)-{'asset-sha256.json'}
 for name,v in a.items():assert v==assets[name]
 assert set(m['asset_files'])==set(assets)-{'asset-sha256.json','release-manifest.json'}
 for name,v in m['asset_files'].items():assert v==assets[name]
write('verified-upload-manifest.json',idx)
# Preflight ALL FOUR before any upload. Unique, empty, exact owner draft,
# no existing exact tag; no release create/delete/replacement paths exist.
write('target-ref-before.json',refcheck());drafts={}
def one_draft(tag):
 rows=subprocess.check_output(['gh','api','--paginate',f'repos/{repo}/releases?per_page=100','--jq',f'.[] | select(.tag_name=="{tag}")'],text=True,timeout=120)
 matches=[json.loads(l) for l in rows.splitlines() if l.strip()];assert len(matches)==1,(tag,len(matches))
 return matches[0]
exact_ids={'lab-engine-v3.50.3-hybrid-product-framework-r2':507315046,'lab-engine-v3.50.3-hybrid-product-device-app-r2':507315973,'lab-engine-v3.50.3-hybrid-product-translation-probe-r2':507316153,'lab-engine-v3.50.3-pure-linux-product-cabi-overlay-r1':507316285}
framework_tag='lab-engine-v3.50.3-hybrid-product-framework-r2'
def draftcheck(x,tag,empty=False,initial=False):
 slug,count,_,_=expected[tag];rid=x['id'];assert rid==exact_ids[tag] and x['tag_name']==tag and x['draft'] is True and x['prerelease'] is True and x['published_at'] is None and x['target_commitish']==('main' if initial and tag!=framework_tag else branch),(tag,x['target_commitish'])
 assert x['url']==f'https://api.github.com/repos/{repo}/releases/{rid}'
 # Owner browser draft slug is independently established. GitHub REST normally
 # returns /releases/tag/untagged-...; if it returns the exact selected tag URL
 # instead, unique exact owner-created draft remains enforced.
 assert x['html_url']==f'https://github.com/{repo}/releases/tag/{slug}',(tag,x['html_url'])
 if empty:assert not x['assets']
 assert x['upload_url'].split('{')[0]==f'https://uploads.github.com/repos/{repo}/releases/{rid}/assets'
 return rid
for tag in expected:
 prior=api(f'repos/{repo}/git/matching-refs/tags/{tag}');assert not [x for x in prior if x['ref']=='refs/tags/'+tag]
 d=one_draft(tag);rid=draftcheck(d,tag,True,initial=True);a=api(f'repos/{repo}/releases/{rid}/assets?per_page=100');assert a==[]
 write(tag+'/draft-before.json',d);write(tag+'/existing-tags-before.json',prior);write(tag+'/assets-before.json',a);drafts[tag]=d
assert len({d['id'] for d in drafts.values()})==4
write('all-drafts-preflight.json',{tag:{'id':d['id'],'html_url':d['html_url'],'tag':tag,'target':d['target_commitish'],'name':d['name']} for tag,d in drafts.items()})
# Sole explicitly authorized correction: the three owner-created empty drafts
# currently have target main because the UI did not persist selection. PATCH
# target_commitish only; framework already correct and remains unchanged.
corrections={}
for tag,d in drafts.items():
 rid=d['id'];refcheck()
 prior=api(f'repos/{repo}/git/matching-refs/tags/{tag}');assert not [x for x in prior if x['ref']=='refs/tags/'+tag]
 current=api(f'repos/{repo}/releases/{rid}');draftcheck(current,tag,True,initial=True);assert all(current[k]==d[k] for k in ('id','tag_name','body','name','target_commitish','draft','prerelease','html_url','published_at'));d=current;drafts[tag]=current
 assert api(f'repos/{repo}/releases/{rid}/assets?per_page=100')==[]
 if tag==framework_tag:
  corrections[tag]={'id':rid,'initial_target':branch,'final_target':branch,'target_patch_performed':False};continue
 x=api(f'repos/{repo}/releases/{rid}','--method','PATCH','-f','target_commitish='+branch)
 write(tag+'/target-only-patch-response.json',x)
 corrected=api(f'repos/{repo}/releases/{rid}');draftcheck(corrected,tag,True)
 assert api(f'repos/{repo}/releases/{rid}/assets?per_page=100')==[]
 # GET must match every persisted field except target and server update time.
 ignored={'target_commitish','updated_at'}
 assert {k:v for k,v in d.items() if k not in ignored}=={k:v for k,v in corrected.items() if k not in ignored},(tag,[k for k in set(d)|set(corrected) if k not in ignored and d.get(k)!=corrected.get(k)])
 write(tag+'/target-only-corrected-get.json',corrected)
 drafts[tag]=corrected
 corrections[tag]={'id':rid,'initial_target':'main','final_target':branch,'target_commit':pin,'target_patch_performed':True,'all_other_fields_preserved':True,'assets_still_empty':True}
 print('TARGET_ONLY_CORRECTION_VERIFIED',tag,rid,flush=True)
# Independently GET all four after all corrections, exact target/fields, zero assets.
refcheck()
for tag,d in drafts.items():
 actual=api(f'repos/{repo}/releases/{d["id"]}');draftcheck(actual,tag,True);assert actual==d
 assert api(f'repos/{repo}/releases/{d["id"]}/assets?per_page=100')==[]
 write(tag+'/all-targets-corrected-before-upload.json',actual)
write('all-target-corrections-verified.json',corrections)
# Upload exact known payload to each existing, still-empty draft and verify
# each asset by metadata and authenticated download. No retries on writes.
for tag,d in drafts.items():
 rid=d['id'];refcheck();current=api(f'repos/{repo}/releases/{rid}');draftcheck(current,tag,True);assert current['body']==d['body'] and current['name']==d['name']
 upload=current['upload_url'].split('{')[0]
 for name,v in sorted(tags[tag].items()):
  src=work/'payload'/tag/name
  p=subprocess.run(['curl','-q','--fail-with-body','-sS','--max-time','300','-X','POST','-H','Authorization: Bearer '+token,'-H','Accept: application/vnd.github+json','-H','Content-Type: application/octet-stream','--data-binary','@'+str(src),upload+'?name='+urllib.parse.quote(name,safe='')],check=True,capture_output=True)
  a=json.loads(p.stdout);assert a['name']==name and a['size']==v['bytes'] and a['digest']=='sha256:'+v['sha256'] and a['state']=='uploaded'
  write(tag+'/asset-metadata/'+name+'.json',a)
  dest=work/'auth-readback'/tag/name;dest.parent.mkdir(parents=True,exist_ok=True);getasset(a['id'],dest);check(dest.read_bytes(),v['bytes'],v['sha256'])
 print('VERIFIED_DRAFT_UPLOAD_AND_READBACK',tag,rid,len(tags[tag]),flush=True)
# All four assets exact, all four drafts still unchanged before any publish.
def readycheck(tag,d,published=False):
 rid=d['id'];x=api(f'repos/{repo}/releases/{rid}');a=api(f'repos/{repo}/releases/{rid}/assets?per_page=100')
 if not published:draftcheck(x,tag)
 else:assert x['draft'] is False and x['prerelease'] is True and x['published_at'] is not None and x['tag_name']==tag and x['id']==rid
 assert x['body']==d['body'] and x['name']==d['name']
 assert len(a)==len(tags[tag]) and {v['name'] for v in a}==set(tags[tag])
 for v in a:
  e=tags[tag][v['name']];assert v['size']==e['bytes'] and v['digest']=='sha256:'+e['sha256'] and v['state']=='uploaded'
 return x,a
write('target-ref-ready.json',refcheck())
for tag,d in drafts.items():
 x,a=readycheck(tag,d);write(tag+'/draft-ready.json',x);write(tag+'/assets-ready.json',a)
# Existing draft PATCH only, force nonlatest prerelease and preserve all notes.
published={}
for tag,d in drafts.items():
 refcheck();readycheck(tag,d);rid=d['id']
 x=api(f'repos/{repo}/releases/{rid}','--method','PATCH','-F','draft=false','-F','prerelease=true','-f','make_latest=false')
 assert x['id']==rid and x['tag_name']==tag and x['draft'] is False and x['prerelease'] is True and x['published_at'] is not None and x['body']==d['body']
 write(tag+'/published-release.json',x);tagref=api(f'repos/{repo}/git/ref/tags/{tag}');assert tagref['object']['type']=='commit' and tagref['object']['sha']==pin;write(tag+'/published-tag.json',tagref)
 _,a=readycheck(tag,d,True);write(tag+'/published-assets.json',a);published[tag]={'release_id':rid,'tag':tag,'published_at':x['published_at'],'html_url':x['html_url'],'tag_commit':pin,'asset_count':len(a)}
 # Anonymous cache-busted download with no Authorization header, no .curlrc.
 for name,v in tags[tag].items():
  path=work/'public-download'/tag/name;path.parent.mkdir(parents=True,exist_ok=True)
  url=f'https://github.com/{repo}/releases/download/{tag}/{urllib.parse.quote(name,safe="")}?verified={aid}-{uuid.uuid4().hex}'
  with path.open('xb') as f:subprocess.run(['curl','-q','--fail-with-body','-sSL','--max-time','300',url],stdout=f,check=True)
  check(path.read_bytes(),v['bytes'],v['sha256'])
 published[tag]['anonymous_public_readbacks_verified']=len(tags[tag]);write(tag+'/public-readback.json',published[tag]);print('PUBLISHED_EXACT_PRERELEASE',tag,rid,len(tags[tag]),flush=True)
write('all-publication-receipts.json',{'source_artifact':aid,'source_sha256':zipsha,'source_index_sha256':indexsha,'target_branch':branch,'target_commit':pin,'four_owner_existing_drafts_only':True,'three_exact_target_only_corrections':corrections,'nonlatest_prerelease_only':True,'no_create_delete_or_replace':True,'public_releases':published,'all_38_anonymous_cache_busted_downloads_verified':sum(x['anonymous_public_readbacks_verified'] for x in published.values())==38})
