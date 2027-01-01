#!/usr/bin/env python3
"""Publish source-built current canonical cache only, not an SDK or Flutter release."""
import collections as C, gzip, hashlib, io, json, os, pathlib, posixpath, re, shutil, sqlite3, struct, subprocess, sys, tarfile, tempfile, zipfile
W,O=map(pathlib.Path,sys.argv[1:]);W.mkdir(parents=True,exist_ok=True);O.mkdir(parents=True,exist_ok=True)
W=W.resolve();O=O.resolve()
REPO="CaiJingLong/ios-ci-linux-lab";ENGINE="95122026668d749d712dbdb069255e7385e5029f";TAG="lab-engine-v3.50.3-pure-linux-build-cache-r1"
assert os.environ["GITHUB_REPOSITORY"].lower()==REPO.lower()
P=pathlib.Path(__file__).parent
A=W/"assets";A.mkdir()
sha=lambda b:hashlib.sha256(b).hexdigest()
def F(p):
 with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def jwrite(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
def gh(*args):return subprocess.check_output(["gh",*map(str,args)],timeout=120).decode()
def api(path):return json.loads(gh("api",path))
def download(aid,expected,digest,run=None,head=None):
 meta=api(f"repos/{REPO}/actions/artifacts/{aid}")
 assert meta["id"]==aid and not meta["expired"] and meta["size_in_bytes"]==expected and meta["digest"]=="sha256:"+digest,(aid,meta)
 if run:assert meta["workflow_run"]["id"]==run
 if head:assert meta["workflow_run"]["head_sha"]==head
 p=W/(str(aid)+".zip")
 with p.open("xb") as f:subprocess.run(["gh","api",f"repos/{REPO}/actions/artifacts/{aid}/zip"],stdout=f,check=True,timeout=300)
 assert p.stat().st_size==expected and F(p)==digest
 with zipfile.ZipFile(p) as z:assert len(set(z.namelist()))==len(z.namelist()) and z.testzip() is None
 return p
def kind(b):
 if b[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"):return "ir"
 assert len(b)>=32 and struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==1
 n,size=struct.unpack_from("<II",b,16);p=32;platforms=[]
 for _ in range(n):
  cmd,span=struct.unpack_from("<II",b,p);assert span>=8 and p+span<=32+size<=len(b)
  if cmd==0x32:platforms.append(struct.unpack_from("<II",b,p+8))
  if cmd==0x25:platforms.append((2,struct.unpack_from("<I",b,p+8)[0]))
  p+=span
 assert platforms==[(2,0xf0000)]
 return "native"
def safe(p):
 q=pathlib.PurePosixPath(p);return not q.is_absolute() and ".." not in q.parts and "\0" not in p
# Existing owner-created draft only. Read-only admission first; never create/recreate.
EXPECTED_BRANCH="engine-index-canonical-3035-external-metal"
EXPECTED_HEAD="d591279508481bbdaf51a2c3ba249f0b1caa4302"
matches=[r for r in api(f"repos/{REPO}/releases?per_page=100") if r["tag_name"]==TAG and r["draft"]]
assert len(matches)==1,("exact owner-created draft not accessible",len(matches))
draft=matches[0];rid=draft["id"]
assert draft["draft"] and draft["prerelease"] and draft["tag_name"]==TAG and not draft["assets"]
assert draft["target_commitish"] in (EXPECTED_BRANCH,EXPECTED_HEAD)
if draft["target_commitish"]==EXPECTED_BRANCH:
 branch=api(f"repos/{REPO}/branches/{EXPECTED_BRANCH}")
 assert branch["commit"]["sha"]==EXPECTED_HEAD
check=api(f"repos/{REPO}/releases/{rid}")
assert check["id"]==rid and check["draft"] and check["tag_name"]==TAG and not check["assets"]
release=json.loads(gh("release","view",TAG,"--repo",REPO,"--json","isDraft,isPrerelease,tagName,url"))
assert release["isDraft"] and release["isPrerelease"] and release["tagName"]==TAG
jwrite(O/"existing-draft-provenance-admission.json",{"release_id":rid,"tag":TAG,"actual_canonical_producer":EXPECTED_HEAD,"target_commitish":draft["target_commitish"],"draft":True,"initial_asset_count":0,"no_payload_downloaded":True})
print("EXISTING_OWNER_DRAFT_READ_VERIFIED",rid,flush=True)
# Prove authorized existing-draft asset-write permission with one already-audited,
# tiny exact BSD notice, before retrieving any retained cache payloads.
plan=json.loads((P/"prior-verified-release-plan.json").read_text())
notice_name="Flutter-engine-BSD-LICENSE.txt"
notice_expected=next(x for x in plan["assets"] if x["name"]==notice_name)
notice=A/notice_name
subprocess.run(["curl","-fLsS","--retry","2","--max-time","60",f"https://raw.githubusercontent.com/flutter/flutter/{ENGINE}/engine/src/flutter/LICENSE","-o",str(notice)],check=True,timeout=90)
assert notice.stat().st_size==notice_expected["bytes"] and F(notice)==notice_expected["sha256"]
subprocess.run(["gh","release","upload",TAG,str(notice),"--repo",REPO],check=True,timeout=120)
dcheck=api(f"repos/{REPO}/releases/{rid}")
assert dcheck["draft"] and len(dcheck["assets"])==1
ny=dcheck["assets"][0];assert ny["name"]==notice_name and ny["size"]==notice_expected["bytes"] and ny["digest"]=="sha256:"+notice_expected["sha256"] and ny["state"]=="uploaded"
jwrite(O/"existing-draft-notice-write-admission.json",{"release_id":rid,"asset_id":ny["id"],"name":notice_name,"sha256":notice_expected["sha256"],"bytes":notice_expected["bytes"],"existing_draft_asset_write_verified":True,"no_cache_payload_downloaded":True})
print("EXISTING_OWNER_DRAFT_WRITE_VERIFIED",rid,ny["id"],flush=True)
entries=json.loads((P/"entries.json").read_text());assert len(entries)==15 and sum(x["zip_bytes"] for x in entries)==567049808
seen={};records=[]
for s in entries:
 aid=s["artifact_id"];p=download(aid,s["zip_bytes"],s["zip_sha256"],s["run_id"],s.get("producer_head"))
 with zipfile.ZipFile(p) as z:
  # Bounded and all 14 shard producers use only receipt + verified content-addressed tar.
  assert set(z.namelist())=={"bundle-verification.json","verified-retained-link-inputs.tar.gz"},(aid,z.namelist())
  verify=json.loads(z.read("bundle-verification.json"))
  data=z.read("verified-retained-link-inputs.tar.gz")
  assert sha(data)==s["bundle_sha256"]==verify["bundle_sha256"]
  if "bundle_bytes" in s:assert len(data)==s["bundle_bytes"]
  with tarfile.open(fileobj=io.BytesIO(data),mode="r:gz") as tf:
   ms=tf.getmembers();assert len(set(m.name for m in ms))==len(ms)
   mf=json.load(tf.extractfile("retained-manifest.json"));assert mf["engine"]==ENGINE
   rows=mf["objects"];assert len(rows)==s["objects"]
   expected={r["file"]:r for r in rows};assert len(expected)==len(rows)
   assert set(expected)|{"retained-manifest.json"}=={m.name for m in ms}
   counts=C.Counter()
   for m in ms:
    assert m.isfile() and safe(m.name)
    if m.name=="retained-manifest.json":continue
    r=expected[m.name];h=r["sha256"];assert re.fullmatch(r"[0-9a-f]{64}",h) and h not in seen
    b=tf.extractfile(m).read();assert len(b)==m.size==r["bytes"] and sha(b)==h
    k=kind(b);assert m.name=="objects/"+h+(".o" if k=="native" else ".bc")
    assert r.get("target_mappings") and isinstance(r.get("source_artifact"),int)
    for target in r["target_mappings"]:
     assert safe(target["target"]) and target["target"].startswith("obj/") and target["target"].endswith(".o")
    seen[h]={"kind":k,"bytes":len(b),"asset":s["shard_id"],"source_artifact":r["source_artifact"],"location":m.name}
    counts[k]+=1
   assert counts["native"]==s["native"] and counts["ir"]==s["ir"],(aid,counts)
  assert verify.get("verified_by_bundle_readback",s["objects"])==s["objects"]
 name="current-cache-"+s["shard_id"]+".zip";p.rename(A/name)
 records.append({"asset":name,"artifact_id":aid,"run_id":s["run_id"],"zip_bytes":s["zip_bytes"],"zip_sha256":s["zip_sha256"],"inner_sha256":s["bundle_sha256"],"verified_native":counts["native"],"verified_ir":counts["ir"],"essential":s["essential"]})
 print("AUDITED_EXACT_SHARD",aid,name,counts,flush=True)
assert len(seen)==4549 and C.Counter(x["kind"] for x in seen.values())=={"native":2703,"ir":1846}
jwrite(O/"all-original-cache-shards-audited.json",records)
# Latest canonical source index only, not an SDK or stock binary. Publish minimal source/graph map,
# not whole SQLite DB or original archived logs.
idx=download(18328778246,19817213,"8ac2845f917dc0d3edf4b762629bf144df66e4f6b83a9559d57632d37670da80",52964163967,"d591279508481bbdaf51a2c3ba249f0b1caa4302")
with zipfile.ZipFile(idx) as z:
 rows=json.loads(z.read("link-required-map.json"));fl=json.loads(z.read("real-solink-filelist.json"));arch=json.loads(z.read("original-link-archives.json"))
 (W/"index.sqlite").write_bytes(z.read("symbol-provider-index.sqlite"))
assert len(rows)==3077 and len(fl["ordered_explicit_inputs"])==3005 and len(arch)==6
norm=posixpath.normpath;archive_keys={norm(p):p for p in arch};expanded=[]
for i,x in enumerate(fl["ordered_explicit_inputs"]):
 x=norm(x)
 if x in archive_keys:
  for j,m in enumerate(arch[archive_keys[x]]["ordered_members"]):expanded.append((norm(m),i,x,j))
 else:expanded.append((x,i,None,None))
assert expanded==[(r["target"],r["filelist_order"],r["archive"],r["archive_member_order"]) for r in rows]
assert sum(bool(r["native_sha256"] or r["ir_sha256"]) for r in rows)==3035
db=sqlite3.connect((W/"index.sqlite").as_uri()+"?mode=ro",uri=True);db.row_factory=sqlite3.Row
assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
obj={r["sha256"]:dict(r) for r in db.execute("SELECT * FROM objects")}
arts={r["id"]:dict(r) for r in db.execute("SELECT * FROM artifacts")}
# Only exact canonical selected native and retained IR hashes. Preserve additional target variants
# if indexed in the 15 shards, but no need re-download irrelevant candidates.
wanted=set();targetmap=[]
for r in rows:
 t=r["target"];assert safe(t) and t.startswith("obj/") and t.endswith(".o")
 natives=r["active_native_sha256"] or r["native_sha256"]
 raw=r["ir_sha256"]
 wanted.update(natives);wanted.update(raw)
 targetmap.append({k:r[k] for k in ("target","source","status","filelist_order","archive","archive_member_order","native_sha256","active_native_sha256","ir_sha256")})
assert all(h in obj for h in wanted)
remaining=wanted-set(seen);initial_remaining=len(remaining)
print("EXACT_CANONICAL_FALLBACKS",initial_remaining,flush=True)
# Exact source occurrence fallback from authoritative immutable index (same rule as successful strict diagnostics).
oc=C.defaultdict(dict)
allowed={"candidate","canonical-runtime","overlay","openat-overlay","historical-runtime"}
for row in db.execute("SELECT * FROM occurrences"):
 h,aid,loc=row["sha256"],row["artifact_id"],row["location"];a=arts[aid]
 if h in remaining and a["status"]=="verified" and a["policy"] in allowed and a["bytes"] and a["zip_sha256"]:
  oc[aid].setdefault(h,[]).append(loc)
fallback=W/"fallback";fallback.mkdir();fresh={};fallback_sources=[]
def read_exact(f,n):
 b=f.read(n);assert len(b)==n;return b
def scan(aid,loc,f,size,want,depth=0):
 if depth>4:return
 low=loc.lower()
 if low.endswith(".o"):
  if size>512_000_000:return
  b=read_exact(f,size);h=sha(b)
  if h in want and h not in fresh:
   assert loc in oc[aid][h] and len(b)==obj[h]["bytes"] and h not in seen
   k=kind(b);assert k==("native" if obj[h]["status"]=="verified-native" else "ir")
   name=h+(".o" if k=="native" else ".bc");p=fallback/name;p.write_bytes(b);assert F(p)==h
   fresh[h]={"kind":k,"bytes":len(b),"source_artifact":aid,"source_occurrence":loc,"location":"objects/"+name}
 elif low.endswith(".a"):
  if read_exact(f,8)!=b"!<arch>\n":return
  gnu=b""
  while head:=f.read(60):
   assert len(head)==60 and head[-2:]==b"\x60\n"
   raw=head[:16].decode("ascii").strip();n=int(head[48:58]);b=read_exact(f,n)
   if n%2:read_exact(f,1)
   if raw.startswith("#1/"):
    l=int(raw[3:]);name=b[:l].rstrip(b"\0").decode();b=b[l:]
   elif raw=="//":gnu=b;continue
   elif raw.startswith("/") and raw[1:].isdigit():
    off=int(raw[1:]);end=gnu.find(b"/\n",off);assert end>=0;name=gnu[off:end].decode()
   else:name=raw.rstrip("/")
   if name.endswith(".o"):scan(aid,loc+"!"+name,io.BytesIO(b),len(b),want,depth+1)
 elif low.endswith((".tar.gz",".tgz",".tar")):
  with tarfile.open(fileobj=f,mode="r|*") as tf:
   for m in tf:
    if m.isfile() and m.name.lower().endswith((".o",".a",".tar.gz",".tgz",".tar",".zip")):
     with tf.extractfile(m) as q:scan(aid,loc+"!"+m.name,q,m.size,want,depth+1)
 elif low.endswith(".zip"):
  with tempfile.SpooledTemporaryFile(max_size=16_000_000,dir=W) as q:
   while b:=f.read(1<<20):q.write(b)
   q.seek(0)
   with zipfile.ZipFile(q) as z:
    for m in z.infolist():
     if not m.is_dir() and m.filename.lower().endswith((".o",".a",".tar.gz",".tgz",".tar",".zip")):
      with z.open(m) as rr:scan(aid,loc+"!"+m.filename,rr,m.file_size,want,depth+1)
while remaining:
 options=[(arts[aid]["bytes"]/len(set(hs)&remaining),arts[aid]["bytes"],aid) for aid,hs in oc.items() if set(hs)&remaining]
 assert options,("missing exact occurrence",len(remaining),sorted(remaining)[:15])
 _,_,aid=min(options);a=arts[aid];want=set(oc[aid])&remaining
 p=download(aid,a["bytes"],a["zip_sha256"],a["run_id"],a["head_sha"])
 roots={loc.split("!",1)[0] for h in want for loc in oc[aid][h]}
 with zipfile.ZipFile(p) as z:
  for name in sorted(roots):
   m=z.getinfo(name)
   with z.open(m) as f:scan(aid,name,f,m.file_size,want)
 assert want<=set(fresh),("verified occurrence failed",aid,sorted(want-set(fresh))[:10])
 remaining-=want;p.unlink()
 fallback_sources.append({"artifact_id":aid,"run_id":a["run_id"],"head":a["head_sha"],"zip_bytes":a["bytes"],"zip_sha256":a["zip_sha256"],"selected":len(want)})
 print("FALLBACK_EXACT",aid,len(want),"remaining",len(remaining),flush=True)
assert len(fresh)==initial_remaining and wanted<=set(seen)|set(fresh)
# Deterministic plain JSON + gzip tar of selected content-addressed original objects only.
def tar_add(tf,name,b,mode=0o644):
 t=tarfile.TarInfo(name);t.size=len(b);t.mode=mode;t.mtime=0;t.uid=t.gid=0;tf.addfile(t,io.BytesIO(b))
fallback_receipt={"engine":ENGINE,"scope":"exact latest canonical index selected original object bytes only","index":18328778246,"source_artifacts":fallback_sources,"objects":fresh}
fallback_asset=A/"current-cache-canonical-fallback-objects.tar.gz"
with fallback_asset.open("xb") as f,gzip.GzipFile(fileobj=f,mode="wb",filename="",mtime=0,compresslevel=6) as gz,tarfile.open(fileobj=gz,mode="w|") as tf:
 tar_add(tf,"fallback-manifest.json",(json.dumps(fallback_receipt,indent=2,sort_keys=True)+"\n").encode())
 for h,row in sorted(fresh.items()):tar_add(tf,row["location"],(fallback/pathlib.Path(row["location"]).name).read_bytes())
with tarfile.open(fallback_asset,"r:gz") as tf:
 assert len(tf.getmembers())==len(fresh)+1 and json.load(tf.extractfile("fallback-manifest.json"))==fallback_receipt
 for h,row in fresh.items():
  m=tf.getmember(row["location"]);b=tf.extractfile(m).read();assert m.isfile() and len(b)==row["bytes"] and sha(b)==h and kind(b)==row["kind"]
jwrite(O/"fallback-receipt.json",{"fallback_assets":len(fresh),"fallback_sources":fallback_sources,"asset_bytes":fallback_asset.stat().st_size,"asset_sha256":F(fallback_asset),"all_selected_canonical_hashes_covered":True,"selected_canonical_hashes":len(wanted)})
jwrite(A/"current-cache-canonical-target-map.json",{"engine":ENGINE,"index_artifact":18328778246,"index_zip_sha256":"8ac2845f917dc0d3edf4b762629bf144df66e4f6b83a9559d57632d37670da80","canonical_covered_slots":3035,"total_slots":3077,"targetmap":targetmap,"ordered_filelist":fl["ordered_explicit_inputs"],"original_archives":{k:{"ordered_members":v["ordered_members"]} for k,v in arch.items()},"original_shards":records,"fallback":fallback_receipt,"payload_index":seen})
# Copy actual exact copyright notices: official aggregate public Flutter package notice and
# public compatibility header project LICENSE/NOTICE, no code or headers from source package.
sky=W/"sky_engine.zip"
u=f"https://storage.googleapis.com/flutter_infra_release/flutter/{ENGINE}/sky_engine.zip"
subprocess.run(["curl","-fLsS","--retry","2","--max-time","120",u,"-o",str(sky)],check=True,timeout=150)
assert sky.stat().st_size==1550975 and F(sky)=="38d5df22f53306ae0cbf57e55dd6f5c1ff0ada4e4b0346d8e64fca105eb0182b"
with zipfile.ZipFile(sky) as z:
 lic=z.read("sky_engine/LICENSE");assert len(lic)==1331982 and sha(lic)=="0d5050142d6b4605704d8844fcd5656ac23e718cf8f7d1e41149950da5edb4ef"
 (A/"Flutter-3.50.3-THIRD-PARTY-LICENSES.txt").write_bytes(lic)
for name,blob in [("LICENSE","d645695673349e3947e8e5ae42332d0ac3164cd7"),("NOTICE","30e12710d5b226e67495ed5162c81abb8b274574")]:
 p=A/("isim-v0.36.0-"+name+".txt")
 subprocess.run(["curl","-fLsS","--retry","2","--max-time","60",f"https://raw.githubusercontent.com/kolabs-dev/isim/a9d8a1b82ef570e925c3d950706c8e8447f59a91/{name}","-o",str(p)],check=True,timeout=90)
 b=p.read_bytes();assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==blob
p=A/"Flutter-engine-BSD-LICENSE.txt"
assert p.is_file() and F(p)==notice_expected["sha256"]
b=p.read_bytes();assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()=="c6823b81eb845db89cee59cbbc7ee0b0b63d86ec"
# Release only known exact files; no logs, SDK files, source/header/toolchain archives or secrets.
assets=[{"name":p.name,"bytes":p.stat().st_size,"sha256":F(p)} for p in sorted(A.iterdir())]
assert sum(x["bytes"] for x in assets)<3_000_000_000
manifest={"schema":"source-built-current-cache-release-v1","engine":ENGINE,"flutter":"3.50.3","tag":TAG,"scope":"Exact source-built object/IR cache only. Canonical coverage 3035/3077, not full link, framework, Apple SDK, device or signing result. Hybrid Mac Translation, modified-port artifacts, dependency tool binaries and provider projections intentionally excluded.","original_cache_shards":15,"source_payload_hashes":4549,"canonical_fallback_hashes":len(fresh),"canonical_selected_hashes":len(wanted),"all_selected_canonical_hashes_verified":True,"assets":assets,"licenses":{"flutter_aggregate":"exact sky_engine LICENSE, official engine pin","flutter_engine":"exact BSD source LICENSE","isim":"Apache2 LICENSE + NOTICE v0.36.0, used public compatibility declarations; no header package copied"}}
jwrite(A/"release-manifest.json",manifest);assets.append({"name":"release-manifest.json","bytes":(A/"release-manifest.json").stat().st_size,"sha256":F(A/"release-manifest.json")})
jwrite(O/"verified-release-plan.json",{"tag":TAG,"assets":assets,"total_bytes":sum(x["bytes"] for x in assets),"all_content_audited":True})
prior=json.loads((P/"prior-verified-release-plan.json").read_text())
assert prior["tag"]==TAG and prior["assets"]==assets and prior["total_bytes"]==sum(x["bytes"] for x in assets),("audited release plan changed",prior,assets)
for x in assets:
 if x["name"]==notice_name:continue
 subprocess.run(["gh","release","upload",TAG,str(A/x["name"]),"--repo",REPO],check=True,timeout=300)
 print("DRAFT_ASSET_UPLOADED",x["name"],x["bytes"],flush=True)
def verify_assets(expected_draft):
 r=api(f"repos/{REPO}/releases/{rid}");assert r["tag_name"]==TAG and r["draft"]==expected_draft and r["prerelease"]
 actual={x["name"]:x for x in r["assets"]};assert set(actual)=={x["name"] for x in assets}
 for x in assets:
  y=actual[x["name"]];assert y["state"]=="uploaded" and y["size"]==x["bytes"] and y["digest"]=="sha256:"+x["sha256"]
  q=W/"readback.asset"
  if expected_draft:
   d=W/"draft-readback";d.mkdir(exist_ok=True);subprocess.run(["gh","release","download",TAG,"--repo",REPO,"--dir",str(d),"--pattern",x["name"]],check=True,timeout=300);(d/x["name"]).rename(q)
  else:
   # Anonymous public link verification only, no Authorization header.
   subprocess.run(["curl","-fLsS","--retry","5","--retry-all-errors","--max-time","300",y["browser_download_url"],"-o",str(q)],check=True,timeout=320)
  assert q.stat().st_size==x["bytes"] and F(q)==x["sha256"],(x["name"],q.stat().st_size,F(q))
  q.unlink()
  x["draft_readback_verified" if expected_draft else "public_readback_verified"]=True;x["asset_id"]=y["id"];x["public_url"]=y["browser_download_url"]
  print("DRAFT_READBACK" if expected_draft else "PUBLIC_READBACK",x["name"],flush=True)
 return r
verify_assets(True);jwrite(O/"exact-draft-readback.json",{"release_id":rid,"assets":assets})
subprocess.run(["gh","release","edit",TAG,"--repo",REPO,"--draft=false","--prerelease","--latest=false"],check=True,timeout=120)
r=verify_assets(False)
jwrite(O/"published-release-receipt.json",{"release_id":rid,"tag":TAG,"public_url":r["html_url"],"assets":assets,"total_bytes":sum(x["bytes"] for x in assets),"all_draft_and_public_readback_verified":True})
print("CACHE_RELEASE_VERIFIED",r["html_url"],sum(x["bytes"] for x in assets),len(assets),flush=True)
