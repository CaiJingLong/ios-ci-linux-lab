import os,sys,subprocess,hashlib,json,pathlib
repo='CaiJingLong/ios-ci-linux-lab';assert os.environ['GITHUB_REPOSITORY']==repo
pin='3ba79fb8df85bbd8ce98ce4709e2fe2685b4e5f5';branch='engine-3503-product-pure-linux-release-asset-sets-r2'
expected={"lab-engine-v3.50.3-pure-linux-product-framework-r2":["untagged-4f5ddcf3f5fb3a1374b6","Flutter 3.50.3 pure Linux PRODUCT Native Framework r2 (experimental)"],"lab-engine-v3.50.3-pure-linux-product-device-app-r2":["untagged-7cc249692a79923dcdb3","Flutter 3.50.3 pure Linux PRODUCT Native unsigned device app r2 (experimental)"],"lab-engine-v3.50.3-pure-linux-product-translation-probe-r2":["untagged-8c3ac5818ea30f7399e8","Flutter 3.50.3 pure Linux PRODUCT Native Translation probe r2 (experimental)"]}
def api(path,*args):return json.loads(subprocess.check_output(['gh','api',*args,path],timeout=120))
sha=lambda x:hashlib.sha256(x.encode()).hexdigest()
out=pathlib.Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
assert api(f'repos/{repo}/git/ref/heads/{branch}')['object']['sha']==pin
rows=subprocess.check_output(['gh','api','--paginate',f'repos/{repo}/releases?per_page=100','--jq','.[] | select(.draft==true)'],text=True,timeout=120)
ds=[json.loads(x) for x in rows.splitlines() if x.strip()];res={}
for tag,(slug,title) in expected.items():
 matches=[x for x in ds if x['name']==title and (x['html_url'].split('/')[-1]==slug or x['tag_name'] in (slug,tag))]
 print('EXACT_TARGET_DRAFT_LIST_RESULT',tag,len(ds),len(matches),[{'id':x['id'],'name':x['name'],'tag_name':x['tag_name'],'html_url':x['html_url'],'target_commitish':x['target_commitish']} for x in ds if x['name']==title or x['tag_name'] in (tag,slug)],flush=True)
 assert len(matches)==1,(tag,len(matches));d=api(f'repos/{repo}/releases/{matches[0]["id"]}')
 assert d['id']==matches[0]['id'] and d['name']==title and d['html_url'].split('/')[-1] in (slug,tag) and d['draft'] and d['prerelease'] and d['published_at'] is None and not d['assets']
 assert d['tag_name'] in (tag,slug) and d['target_commitish'] in (branch,pin,'main'),(tag,d['tag_name'],d['target_commitish'])
 assert pin in d['body'] and 'experimental' in d['body'].lower() and d['body'].strip()
 assert api(f'repos/{repo}/releases/{d["id"]}/assets?per_page=100')==[]
 assert not [x for x in api(f'repos/{repo}/git/matching-refs/tags/{tag}') if x['ref']=='refs/tags/'+tag]
 assert len([x for x in ds if x['tag_name']==tag])==(1 if d['tag_name']==tag else 0)
 res[tag]={'id':d['id'],'name':d['name'],'name_sha256':sha(d['name']),'body_sha256':sha(d['body']),'html_url':d['html_url'],'slug':d['html_url'].split('/')[-1],'persisted_tag':d['tag_name'],'target_commitish':d['target_commitish'],'body':d['body']}
 (out/(slug+'.json')).write_text(json.dumps(d,indent=2,sort_keys=True)+'\n')
assert len(set(v['id'] for v in res.values()))==3
(out/'owner-drafts-readback.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
print('EXACT_OWNER_DRAFTS_READBACK',json.dumps({k:{kk:vv for kk,vv in v.items() if kk!='body'} for k,v in res.items()}),flush=True)
