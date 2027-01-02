import json,subprocess,pathlib,sys,os
repo='CaiJingLong/ios-ci-linux-lab';assert os.environ['GITHUB_REPOSITORY']==repo
out=pathlib.Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
tags=['lab-engine-v3.50.3-hybrid-product-framework-r2','lab-engine-v3.50.3-hybrid-product-device-app-r2','lab-engine-v3.50.3-hybrid-product-translation-probe-r2','lab-engine-v3.50.3-pure-linux-product-cabi-overlay-r1']
rows={}
for tag in tags:
 raw=subprocess.check_output(['gh','api','--paginate',f'repos/{repo}/releases?per_page=100','--jq',f'.[] | select(.tag_name=="{tag}")'],text=True,timeout=120)
 found=[json.loads(l) for l in raw.splitlines() if l.strip()]
 vals=[]
 for d in found:
  rec={k:d.get(k) for k in ('id','tag_name','draft','prerelease','published_at','target_commitish','html_url','url','upload_url','name')}
  rec['assets']=[{k:v.get(k) for k in ('name','size','digest','state')} for v in json.loads(subprocess.check_output(['gh','api',f'repos/{repo}/releases/{d["id"]}/assets?per_page=100'],timeout=60))]
  vals.append(rec)
 rows[tag]=vals
(out/'observed-drafts.json').write_text(json.dumps(rows,indent=2)+'\n')
print('OBSERVED_FOUR_DRAFTS_READONLY',json.dumps(rows),flush=True)
