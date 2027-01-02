"""Assemble only verified source-derived PRODUCT objects and license notices.
No SDK, headers, stock Apple/Flutter binary, Graph logs or source code is packaged.
No release publication; retained as GitHub Actions artifact for human review.
"""
import base64,collections,gzip,hashlib,io,json,pathlib,re,sys,tarfile,time,urllib.request,zipfile
cfg=json.loads(pathlib.Path(sys.argv[1]).read_text());archive=pathlib.Path(sys.argv[2]);out=pathlib.Path(sys.argv[3]);out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def get(item):
 for i in range(3):
  try:
   b=urllib.request.urlopen(item['url'],timeout=60).read()
   break
  except Exception:
   if i==2:raise
   time.sleep(i+1)
 if item.get('format')=='gitiles-base64':b=base64.b64decode(b,validate=False)
 assert b
 if item.get('sha256'):assert sha(b)==item['sha256'],item['name']
 if item.get('git_blob_sha1'):assert blob(b)==item['git_blob_sha1'],item['name']
 return b
def safe(n):
 p=pathlib.PurePosixPath(n);assert not p.is_absolute() and '..' not in p.parts
raw=archive.read_bytes();assert len(raw)==cfg['zip_bytes'] and sha(raw)==cfg['zip_sha256']
files={}
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 for n in cfg['data_members']:
  safe(n);files['stage/'+n]=z.read(n)
m=json.loads(files['stage/product-closure-receipt.json']);r=json.loads(files['stage/product-rsp-census.json']);inner=files['stage/dart-aot-target-objects-and-archives.tar.gz']
assert len(inner)==m['package_bytes'] and sha(inner)==m['package_sha256']==cfg['inner_tar_sha256']
rows={x['target']:x for x in m['all_object_receipts']};arcs={x['path']:x for x in m['archives']}
assert len(rows)==495 and len(arcs)==1
extras={'dart-aot-closure-manifest.json','dart-aot-gn-description.txt','dart-aot-dependencies.txt','dart-aot-ninja-target.txt','ninja-commands.txt'}
with tarfile.open(fileobj=io.BytesIO(inner)) as t:
 assert len(t.getmembers())==501 and set(t.getnames())==set(rows)|set(arcs)|extras
 for entry in t.getmembers():safe(entry.name);assert entry.isfile()
 for n,v in rows.items():
  b=t.extractfile(n).read();assert sha(b)==v['product_raw_sha256'] and len(b)==v['bytes']
 for n,v in arcs.items():assert sha(t.extractfile(n).read())==v['sha256']
assert r['expanded_unique_link_slots']==3038 and r['direct_ordered_filelist_entries']==2966 and len(r['removed_expanded'])==39 and not r['added_expanded'] and all(r['archive_membership_same_as_legacy'].values())
assert sha(files['stage/libFlutter.dylib.rsp.exact-in_newline'])==cfg['rsp_sha256']
assert sum(not x['raw_bytes_identical'] for x in rows.values())==157
inventory=[]
for item in cfg['licenses']:
 b=get(item);name='licenses/'+item['name'];files[name]=b
 inventory.append({'name':name,'source_url':item['url'],'source_sha256':sha(b),'bytes':len(b),'policy':'complete exact pinned public license/notice text'})
for item in cfg['public_declaration_license_notices']:
 b=get(item);s=b.decode()
 prefix=re.split(r'\n\s*#\s*(?:ifndef|if|define|include|pragma)\b',s,maxsplit=1)[0]
 comments=[c for c in re.findall(r'/\*[\s\S]*?\*/',prefix) if re.search(r'Copyright|[Ll]icense|Permission to use|Redistribution',c)]
 assert comments,item['url']
 notice=('License/copyright notices extracted from '+item['url']+'\nSource git blob '+item['git_blob_sha1']+'\n\n'+'\n\n'.join(comments)+'\n').encode()
 name='licenses/public-declaration-notices/'+item['name'];files[name]=notice
 inventory.append({'name':name,'source_url':item['url'],'source_git_blob_sha1':blob(b),'source_sha256':sha(b),'notice_sha256':sha(notice),'bytes':len(notice),'policy':'only leading license/copyright comments, no header source or code'})
files['licenses/license-inventory.json']=(json.dumps(inventory,indent=2)+'\n').encode()
files['SOURCE-PROVENANCE.md']=pathlib.Path(sys.argv[4]).read_bytes()
files['stage-input-config.json']=pathlib.Path(sys.argv[1]).read_bytes()
receipt={'status':'source-derived stage candidate, no publication','stage':cfg['stage'],'source_run':cfg['run_id'],'source_job':cfg['job_id'],'source_artifact':cfg['artifact_id'],'source_zip_sha256':cfg['zip_sha256'],'objects':495,'payloads_changed':157,'payloads_byte_identical':338,'actual_archive':m['archives'],'exact_rsp_sha256':cfg['rsp_sha256'],'direct_slots':2966,'expanded_slots':3038,'removed_old_targets':39,'no_apple_sdk_stock_binaries_headers':True,'actual_licenses':len(cfg['licenses']),'public_declaration_notice_extracts':len(cfg['public_declaration_license_notices']),'files':{n:{'sha256':sha(b),'bytes':len(b)} for n,b in sorted(files.items())},'publication_gate':'Owner/root review required; no standalone Engine link, IO10 repairs pending, no device validation; provenance caveat on historical main-ref declarations.'}
receipt_bytes=(json.dumps(receipt,indent=2)+'\n').encode()
files['stage-manifest.json']=receipt_bytes
archive=out/'flutter3503-product-dart-aot-stage-r1.tar'
with tarfile.open(archive,'w') as t:
 for n,b in sorted(files.items()):
  safe(n);x=tarfile.TarInfo(n);x.size=len(b);x.mtime=0;x.uid=x.gid=0;x.mode=0o644;t.addfile(x,io.BytesIO(b))
with tarfile.open(archive) as t:
 assert set(t.getnames())==set(files)
 for n,b in files.items():assert sha(t.extractfile(n).read())==sha(b),n
(out/'stage-manifest.json').write_bytes(receipt_bytes)
digest={'asset':archive.name,'bytes':archive.stat().st_size,'sha256':sha(archive.read_bytes()),'manifest_sha256':sha(receipt_bytes),'license_inventory_sha256':sha(files['licenses/license-inventory.json'])}
(out/'asset-sha256.json').write_text(json.dumps(digest,indent=2)+'\n')
print('PRODUCT_STAGE_CANDIDATE_VERIFIED',json.dumps(digest),flush=True)
