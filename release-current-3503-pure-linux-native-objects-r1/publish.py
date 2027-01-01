#!/usr/bin/env python3
"""Preserve selected current pure-Linux source-built native replay companion only."""
import collections, gzip, hashlib, io, json, os, pathlib, posixpath, re, shutil, struct, subprocess, sys, tarfile, tempfile, urllib.request, zipfile
W,O=map(pathlib.Path,sys.argv[1:]);W.mkdir(parents=True,exist_ok=True);O.mkdir(parents=True,exist_ok=True);W=W.resolve();O=O.resolve()
A=W/"assets";A.mkdir();REPO="CaiJingLong/ios-ci-linux-lab";TAG="lab-engine-v3.50.3-pure-linux-native-objects-r1";ENGINE="95122026668d749d712dbdb069255e7385e5029f"
EXPECTED_HEAD="d1b63e0ccef8269a1d54a09545c8a7165d3bc946"
assert os.environ["GITHUB_REPOSITORY"].lower()==REPO.lower()
def fsha(p):
 with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def jwrite(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
def gh(*args):return subprocess.check_output(["gh",*map(str,args)],timeout=120).decode()
def api(path):return json.loads(gh("api",path))
def download(aid,expected,digest,run,head):
 m=api(f"repos/{REPO}/actions/artifacts/{aid}")
 assert m["id"]==aid and not m["expired"] and m["size_in_bytes"]==expected and m["digest"]=="sha256:"+digest and m["workflow_run"]["id"]==run and m["workflow_run"]["head_sha"]==head
 p=W/(str(aid)+".zip")
 with p.open("xb") as f:subprocess.run(["gh","api",f"repos/{REPO}/actions/artifacts/{aid}/zip"],stdout=f,check=True,timeout=240)
 assert p.stat().st_size==expected and fsha(p)==digest
 with zipfile.ZipFile(p) as z:assert len(set(z.namelist()))==len(z.namelist()) and z.testzip() is None
 return p
def safe(name):
 q=pathlib.PurePosixPath(name);return not q.is_absolute() and ".." not in q.parts and "\0" not in name
def url_into(u,p):
 subprocess.run(["curl","-fLsS","--retry","3","--max-time","120",u,"-o",str(p)],check=True,timeout=150)
# Release preflight before retrieving any cache payload. No automatic create retry.
check=subprocess.run(["gh","release","view",TAG,"--repo",REPO],capture_output=True,text=True,timeout=60)
assert check.returncode!=0 and "release not found" in check.stderr.lower(),check.stderr
notes="Experimental Flutter 3.50.3 Linux-built selected native/LLVM IR companion for exact strict diagnostic 52980983662, source-derived overlays, generated shader embeddings, actual supplementary native and Swift compatibility archive. The historical 3072-target pure Linux link failed on exactly one real Translation class; no Mac translation object or SDK/projection bytes included. Separate corrected AX alternative is not part of historical selection; no physical device/GPU/runtime or official release claim. Requires canonical cache r1; source shader data already separately published. Exact licenses and proof manifest included."
subprocess.run(["gh","release","create",TAG,"--repo",REPO,"--target",EXPECTED_HEAD,"--title","Experimental Flutter 3.50.3 pure-Linux selected native replay companion r1","--draft","--prerelease","--latest=false","--notes",notes],check=True,timeout=120)
matches=[r for r in api(f"repos/{REPO}/releases?per_page=100") if r["tag_name"]==TAG and r["draft"]]
assert len(matches)==1;draft=matches[0];rid=draft["id"];assert draft["prerelease"] and not draft["assets"] and draft["target_commitish"]==EXPECTED_HEAD
assert api(f"repos/{REPO}/releases/{rid}")["id"]==rid
notice=A/"Flutter-engine-BSD-LICENSE.txt"
url_into(f"https://raw.githubusercontent.com/flutter/flutter/{ENGINE}/engine/src/flutter/LICENSE",notice)
assert notice.stat().st_size==1519 and fsha(notice)=="89519eca6f7b9529b35bdddd623a58c3af06a88c458dbd6531ddb4675acf75a9"
subprocess.run(["gh","release","upload",TAG,str(notice),"--repo",REPO],check=True,timeout=90)
d=api(f"repos/{REPO}/releases/{rid}");assert d["draft"] and len(d["assets"])==1 and d["assets"][0]["name"]==notice.name and d["assets"][0]["digest"]=="sha256:"+fsha(notice)
jwrite(O/"draft-write-admission.json",{"release_id":rid,"target":EXPECTED_HEAD,"tag":TAG,"no_cache_downloaded":True,"notice_write_verified":True})
print("DRAFT_ADMITTED",rid,flush=True)

import urllib.request,zipfile,io,json,hashlib,collections
SHA=lambda b:hashlib.sha256(b).hexdigest()
def fetch(u,d):
 b=urllib.request.urlopen(u,timeout=60).read();assert SHA(b)==d;return b
z=zipfile.ZipFile(download(18337320300,767590,"598c39744d7494d9ea95e89ee8a96e1fe8ac0682f91a117bc5978114bf6a85e2",52980983662,EXPECTED_HEAD));assert z.testzip() is None
J=lambda n:json.loads(z.read(n))
base="https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/"
can=json.loads(fetch(base+"lab-engine-v3.50.3-pure-linux-build-cache-r1/current-cache-canonical-target-map.json","effe7dcdb92872aafb3d3e32c31eee9443091bd7e3a55611aed30fb1cdbf9d1d"))
shader=json.loads(fetch(base+"lab-engine-v3.50.3-pure-linux-shader-data-r1/PROVENANCE.json","91bd48f30015946090849cea044d21e50d3aebaa2bfb71454d30a544e633fb1f"))
published=set(can["payload_index"])|set(can["fallback"]["objects"]);assert len(published)==4904
shader_hashes={v["sha256"] for a in shader["assets"] for v in a.get("members",{}).values()}
published|=shader_hashes
a=J("selected-inputs.json");meta=J("verified-artifact-inputs.json");b=J("batch-variant-inputs.json")
prov=a["payload_provenance"];selection={}
def candidate(h,artifact,path,kind=None,container=None):
 if not h:return None
 return {"sha256":h,"artifact":artifact,"member":path,"kind":kind,"container":container}
def old(h):
 if not h:return None
 p=prov[h];return candidate(h,p["artifact"],p["location"],p["kind"],"lowered-native.tar.gz" if p["artifact"]==18320513967 else None)
for r in a["target_order"]:
 if not r["native_sha256"]:continue
 t=r["target"];n=old(r["native_sha256"]);raw=old(r["raw_ir_sha256"]) if r["raw_ir_sha256"] else n
 selection[t]={"native":n,"mixed":raw,"profile":"prior canonical or corrected native"}
profile=J("profile-only-variant-inputs.json")
def variant(r):
 t=r["target"];aid=r["artifact"];e=r.get("evidence",{});n=r.get("native",r.get("native_sha256"));raw=r.get("raw")
 p=r.get("member") or e.get("native_path")
 if aid==18220471653 and t.endswith("Logger.o"):p="FlutterLogger.o"
 if aid==18220471653 and t.endswith("FlutterBinaryMessengerRelay.o"):p="*FlutterBinaryMessengerRelay.o"
 if not p:p="sha-match-only"
 nrow=candidate(n,aid,p,"native")
 rrow=candidate(raw,aid,e.get("original_path") or "sha-match-only",r.get("kind","ir")) if raw else nrow
 return t,{"native":nrow,"mixed":rrow,"profile":"source-port/variant or canonical delta"}
for k in ("scene","category","texture","logger"):
 t,x=variant(profile[k]);selection[t]=x
for r in b["new_variants"]:
 if "target" in r and r["artifact"]!=18333632746:
  t,x=variant(r);selection[t]=x
# Last selected TraceScope true standard bridge and AX observed getter variant only.
std=J("genuine-swift-standard-bridge-replacement-evidence.json");n=candidate(std["native_sha256"],std["artifact"],"TraceScope.o","native")
selection[std["actual_target"]]={"native":n,"mixed":n,"profile":"actual Swift standard bridge native port"}
ax=J("actual-accessibility-observed-swift-sourceport.json");n=candidate(ax["native"],ax["artifact"],ax["source_and_abi_evidence"]["native_path"],"native")
selection[ax["target"]]={"native":n,"mixed":n,"profile":"actual historic observed weak getter native port"}
# Geometry selected replacements override previous variants; Skia native in both.
for r,aid in zip(J("actual-geometry-control-overlays.json"),[18328352721,18328362429,18327559234,18329037010,18329485617]):
 t=r["target"];n=candidate(r["native_sha256"],aid,r["native_path"],"native")
 raw=n if r.get("current_replay_selection")=="native_only_both_profiles" else candidate(r["original_sha256"],aid,"corrected-raw/"+t,"ir")
 assert selection[t]["native"]["sha256"]==r["old_native_sha256"]
 selection[t]={"native":n,"mixed":raw,"profile":"source-local geometry correction"}
assert len(selection)==3072 and not any("TranslateViewController" in t for t in selection)
# Native supplementary actual link objects; preserve only current selected version.
crt=J("supplemental-compiler-rt-provider.json")["actual_compiler_rt"]
supp={"compiler-rt":candidate(crt["native_sha256"],18325339973,crt["native_path"],"native"),"TracePort":candidate(std["supplementary_wrapper_sha256"],std["artifact"],"TracePort.o","native")}
compat=J("actual-swiftCompatibility56-archive-evidence.json")
archive={"sha256":compat["archive_sha256"],"artifact":compat["artifact"],"member":"libswiftCompatibility56-candidate.a","kind":"archive","ordered_members":compat["actual_archive_members"],"native_member_audit":{r["path"].replace("/","_")+".o":{"sha256":r["native_sha256"],"minos":r["native_audit"]["minos"]} for r in compat["native_member_audit"]["results"]}}
# One explicit additional corrected AX candidate tested in hybrid v3, source-derived on Linux.
# Not silently selected as the exact previous pure strict replay.
corrected_ax=candidate("2a0b4da8b0fc48ce95ae6e5d885433b1849fe4769579122122710654a07184c7",18415165317,"FlutterAccessibilityFeatures.o","native")
selected={}
for t,x in selection.items():
 for profile in ("native","mixed"):
  r=x[profile];h=r["sha256"]
  if h not in published:
   if h not in selected:selected[h]={**r,"used_by":[]}
   selected[h]["used_by"].append({"target":t,"profile":profile})
for t,r in supp.items():
 h=r["sha256"]
 if h not in published:selected[h]={**r,"used_by":[{"target":t,"profile":"supplemental-native"}]}
selected[archive["sha256"]]={**archive,"used_by":[{"target":"SwiftCompatibility56","profile":"supplemental-archive"}]}
selected[corrected_ax["sha256"]]={**corrected_ax,"used_by":[{"target":ax["target"],"profile":"separate-current-AX-corrected-alternative-only"}]}
artifact_ids=sorted({r["artifact"] for r in selected.values()})
sources={}
for aid in artifact_ids:
 if str(aid) in meta:
  m=meta[str(aid)];sources[str(aid)]={"id":aid,"zip_bytes":m["size_in_bytes"],"zip_sha256":m["digest"].split(":")[1],"run":m["workflow_run"]["id"],"head":m["workflow_run"]["head_sha"]}
 else:
  assert aid==18415165317
  sources[str(aid)]={"id":aid,"zip_bytes":48979,"zip_sha256":"eb3faa7c3318ff56514833ff03f3e2a31c3366d3fbf39d6ebd26deb349fa96fe","run":53171628623,"head":"f64a2a616131c65c4cdca3fa229f6afd81c58301"}
result={"selected":selected,"source":sources,"total_selected_slots":len(selection),"published_hashes":len(published),"shader_hashes":len(shader_hashes),"selected_unique_missing_count":len(selected),"source_zip_bytes":sum(x["zip_bytes"] for x in sources.values()),"all_selection":{t:{"native":x["native"]["sha256"],"mixed":x["mixed"]["sha256"],"profile":x["profile"]} for t,x in selection.items()},"supplemental":{k:v["sha256"] for k,v in supp.items()},"archive":archive["sha256"],"prior_missing":[r["target"] for r in can["targetmap"] if r["target"] not in selection]}

plan=A/"pure-linux-native-replay-selection.json";plan.write_text(json.dumps(result,separators=(",",":")))
assert plan.stat().st_size==910361 and fsha(plan)=="29f04c80021f26c301ec28a3ed127951a1a726e039fb8ac803270b958c2e1da9"
assert len(selected)==151 and len(sources)==43 and result["source_zip_bytes"]==37489613
assert collections.Counter(x["kind"] for x in selected.values())=={"native":114,"ir":36,"archive":1}
print("EXACT_PREAUDITED_SELECTION",len(selected),len(sources),result["source_zip_bytes"],flush=True)

# Selected bytes only. Never extract arbitrary ZIP source folders, header or system interfaces.
def native_check(b,minimum=0xf0000):
 assert len(b)>=32 and struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==1
 n,size=struct.unpack_from("<II",b,16);p=32;platforms=[]
 for _ in range(n):
  cmd,span=struct.unpack_from("<II",b,p);assert span>=8 and p+span<=32+size<=len(b)
  if cmd==0x32:platforms.append(struct.unpack_from("<II",b,p+8))
  if cmd==0x25:platforms.append((2,struct.unpack_from("<I",b,p+8)[0]))
  p+=span
 assert platforms==[(2,minimum)]
def archive_check(b,r):
 assert b[:8]==b"!<arch>\n"
 f=io.BytesIO(b);f.seek(8);order=[];seen=set()
 while hdr:=f.read(60):
  assert len(hdr)==60 and hdr[-2:]==b"\x60\n"
  name=hdr[:16].decode("ascii").strip();n=int(hdr[48:58]);data=f.read(n);assert len(data)==n
  if n%2:assert len(f.read(1))==1
  if name.startswith("#1/"):
   l=int(name[3:]);name=data[:l].rstrip(b"\0").decode();data=data[l:]
  else:name=name.rstrip("/")
  if name in ("__.SYMDEF","__.SYMDEF SORTED",""):continue
  assert name in r["native_member_audit"] and name not in seen
  d=r["native_member_audit"][name];assert SHA(data)==d["sha256"];native_check(data,d["minos"])
  seen.add(name);order.append(name)
 assert order==r["ordered_members"] and len(order)==15
def validate(b,r):
 assert SHA(b)==r["sha256"]
 if r["kind"]=="native":native_check(b)
 elif r["kind"]=="ir":assert b[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b")
 else:assert r["kind"]=="archive";archive_check(b,r)
by_art=collections.defaultdict(list)
for h,r in selected.items():by_art[r["artifact"]].append(r)
objdir=W/"objects";objdir.mkdir();actual={}
for aid,rows2 in sorted(by_art.items()):
 p0=sources[str(aid)]
 f=download(aid,p0["zip_bytes"],p0["zip_sha256"],p0["run"],p0["head"])
 with zipfile.ZipFile(f) as zz:
  inner=None
  if aid==18320513967:
   raw=zz.read("lowered-native.tar.gz");assert SHA(raw)=="4e1c76d699188a652a80b2f4b506a351da99b692de2dbe15e4005ee4c1fb362a"
   inner=tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")
  for r in rows2:
   member=r["member"]
   if member.startswith("*"):
    hits=[x for x in zz.namelist() if x.endswith(member[1:]) and SHA(zz.read(x))==r["sha256"]]
    assert len(hits)==1;member=hits[0]
   assert safe(member) and member.endswith((".o",".a",".bc")) and member!="sha-match-only"
   if inner:
    m=inner.getmember(member);assert m.isfile();b=inner.extractfile(m).read()
   else:b=zz.read(member)
   validate(b,r);h=r["sha256"];ext={"native":".o","ir":".bc","archive":".a"}[r["kind"]]
   op=objdir/(h+ext);assert not op.exists();op.write_bytes(b);assert fsha(op)==h
   actual[h]={"source_artifact":aid,"source_member":member,"source_container":r.get("container"),"kind":r["kind"],"bytes":len(b),"payload":"objects/"+op.name,"sha256":h}
  if inner:inner.close()
 f.unlink();print("ACTUAL_SELECTED_SOURCE",aid,len(rows2),flush=True)
assert len(actual)==151 and set(actual)==set(selected) and not set(actual)&published
# Derived source-built object bytes only, exact no duplicate payload files.
pack=A/"pure-linux-selected-native-objects.tar.gz"
def taradd(tf,name,b):
 t=tarfile.TarInfo(name);t.size=len(b);t.mode=0o644;t.mtime=0;t.uid=t.gid=0;tf.addfile(t,io.BytesIO(b))
with pack.open("xb") as f,gzip.GzipFile(fileobj=f,mode="wb",filename="",mtime=0,compresslevel=6) as gz,tarfile.open(fileobj=gz,mode="w|") as tf:
 taradd(tf,"payload-manifest.json",(json.dumps({"engine":ENGINE,"actual":actual,"source_zip_bytes":result["source_zip_bytes"],"selected_only":True},indent=2,sort_keys=True)+"\n").encode())
 for h,r in sorted(actual.items()):taradd(tf,r["payload"],(objdir/pathlib.Path(r["payload"]).name).read_bytes())
with tarfile.open(pack,"r:gz") as tf:
 assert len(tf.getmembers())==152 and set(tf.getnames())=={"payload-manifest.json",*[x["payload"] for x in actual.values()]}
 for h,r in actual.items():
  m=tf.getmember(r["payload"]);b=tf.extractfile(m).read();assert m.isfile() and len(b)==r["bytes"];validate(b,selected[h])
jwrite(O/"selected-native-companion-audit.json",{"selected_payloads":len(actual),"source_zips":len(sources),"source_zip_bytes":result["source_zip_bytes"],"native_slots":3072,"canonical_release_hashes":4904,"generated_shader_source_release_hashes":len(shader_hashes),"pack_sha256":fsha(pack),"pack_bytes":pack.stat().st_size,"all_payloads_independently_readback":True,"no_published_duplicates":True,"no_sdk_or_provider_projections":True,"no_macos_translation":True})
# Factual original link contract only. Never copy the source-port header or link projection file.
facts={"engine":ENGINE,"historical_strict_run":52980983662,"historical_strict_artifact":18337320300,"historical_strict_zip_sha256":"598c39744d7494d9ea95e89ee8a96e1fe8ac0682f91a117bc5978114bf6a85e2","selected_source_profile_targets":3072,"historical_result":"actual Linux native and mixed strict link both failed, one unresolved Translation class","canonical_release":"https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-pure-linux-build-cache-r1","shader_source_release":"https://github.com/CaiJingLong/ios-ci-linux-lab/releases/tag/lab-engine-v3.50.3-pure-linux-shader-data-r1","historical_exact_link_flags":J("original-link-flags.json"),"commands":[J("native-batched-source-profile.command.json"),J("raw-ir-batched-source-profile.command.json")],"observed_unresolved":[z.read("native-batched-source-profile.undefined.txt").decode(),z.read("raw-ir-batched-source-profile.undefined.txt").decode()],"supplemental_compiler_rt":J("supplemental-compiler-rt-provider.json"),"supplemental_archive_member_proof":archive,"actual_generated_payloads":[{k:r[k] for k in ("target","native_sha256","original_sha256","payload_sha256","payload_bytes","producer_artifact","producer_artifact_zip_sha256","payload_mtlb_profile")} for r in J("actual-generated-shader-payload-variants.json")["payloads"]],"separate_corrected_AX_source_port":{"artifact":18415165317,"native_sha256":corrected_ax["sha256"],"scope":"Actual Linux-built observed weak getter ABI replacement, tested in hybrid v3, not part of historical pure strict selection."},"provider_projection_files_excluded":True,"mac_translation_excluded":True,"device_runtime_verified":False,"voucher_adopt_upstream_runtime_SPI":True}
assert all("_OBJC_CLASS_$_FlutterTranslateViewController" in x for x in facts["observed_unresolved"])
jwrite(A/"historical-pure-linux-strict-replay-facts.json",facts)
# Complete original and external-source notices distributed with each companion.
license_asset=A/"Flutter-3.50.3-THIRD-PARTY-LICENSES.txt"
url_into("https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/lab-engine-v3.50.3-pure-linux-build-cache-r1/"+license_asset.name,license_asset)
assert license_asset.stat().st_size==1331982 and fsha(license_asset)=="0d5050142d6b4605704d8844fcd5656ac23e718cf8f7d1e41149950da5edb4ef"
notices=[{"repo":"swiftlang/swift","ref":"51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2","path":"LICENSE.txt","name":"Swift-LICENSE.txt","blob":"61b0c78195f2d00acaf658000eeca6ad406a3a29","len":11751},{"repo":"llvm/llvm-project","ref":"07d67299a15ce03b053736e2d31a668ee0576987","path":"compiler-rt/LICENSE.TXT","name":"compiler-rt-LICENSE.txt","blob":"5a79a1b9d5cb0af9a779751f07033e44ca3b14d8","len":16708},{"repo":"xenios-jp/spirv2air","ref":"b8075d8e5ed43f5f0f4c2554629226daffb13370","path":"LICENSE","name":"spirv2air-LICENSE.txt","blob":"18bfaaf5ec613e1cb0d08ec9307f0392416c877d","len":1505},{"repo":"KhronosGroup/SPIRV-Headers","ref":"ce4f29cd5a7b810166292fcf2bb0f7fb9918c60e","path":"LICENSE","name":"SPIRV-Headers-LICENSE.txt","blob":"a63e9c620ee123267192113ab0be3814782ba909","len":23499},{"repo":"kolabs-dev/isim","ref":"a9d8a1b82ef570e925c3d950706c8e8447f59a91","path":"LICENSE","name":"isim-v0.36.0-LICENSE.txt","blob":"d645695673349e3947e8e5ae42332d0ac3164cd7","len":11358},{"repo":"kolabs-dev/isim","ref":"a9d8a1b82ef570e925c3d950706c8e8447f59a91","path":"NOTICE","name":"isim-v0.36.0-NOTICE.txt","blob":"30e12710d5b226e67495ed5162c81abb8b274574","len":675}]
for n in notices:
 p=A/n["name"];url_into(f"https://raw.githubusercontent.com/{n['repo']}/{n['ref']}/{n['path']}",p)
 b=p.read_bytes();assert len(b)==n["len"] and hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==n["blob"],n
assets=[{"name":p.name,"bytes":p.stat().st_size,"sha256":fsha(p)} for p in sorted(A.iterdir())]
manifest={"tag":TAG,"engine":ENGINE,"source_derived_native_companion_only":True,"historical_strict_result":"failed, one unresolved Translation class, no pure Linux link success","previous_canonical_cache_and_source_shader_data_reused":True,"selected_additional_unique_payloads":151,"historical_native_slots":3072,"separate_current_corrected_AX_not_historical_selection":True,"all_payloads_sha_verified":True,"source_zip_count":43,"source_zip_bytes":37489613,"licenses":notices,"assets":assets,"no_sdk_os_stock_engine_mac_translation_or_system_provider_projection_bytes":True}
jwrite(A/"release-manifest.json",manifest)
assets.append({"name":"release-manifest.json","bytes":(A/"release-manifest.json").stat().st_size,"sha256":fsha(A/"release-manifest.json")})
assert sum(x["bytes"] for x in assets)<100_000_000
jwrite(O/"verified-release-plan.json",{"tag":TAG,"assets":assets,"total_bytes":sum(x["bytes"] for x in assets)})
for x in assets:
 if x["name"]==notice.name:continue
 subprocess.run(["gh","release","upload",TAG,str(A/x["name"]),"--repo",REPO],check=True,timeout=180)
def verify_assets(expected_draft):
 r=api(f"repos/{REPO}/releases/{rid}");assert r["tag_name"]==TAG and r["draft"]==expected_draft and r["prerelease"]
 am={x["name"]:x for x in r["assets"]};assert set(am)=={x["name"] for x in assets}
 for x in assets:
  y=am[x["name"]];assert y["state"]=="uploaded" and y["size"]==x["bytes"] and y["digest"]=="sha256:"+x["sha256"]
  q=W/"readback.asset"
  if expected_draft:
   d=W/"draft-readback";d.mkdir(exist_ok=True)
   subprocess.run(["gh","release","download",TAG,"--repo",REPO,"--dir",str(d),"--pattern",x["name"]],check=True,timeout=180);(d/x["name"]).rename(q)
  else: url_into(y["browser_download_url"],q)
  assert q.stat().st_size==x["bytes"] and fsha(q)==x["sha256"];q.unlink()
  x["draft_readback_verified" if expected_draft else "public_readback_verified"]=True;x["asset_id"]=y["id"];x["public_url"]=y["browser_download_url"]
  print("DRAFT_READBACK" if expected_draft else "PUBLIC_READBACK",x["name"],flush=True)
 return r
verify_assets(True);jwrite(O/"draft-readback.json",{"release_id":rid,"assets":assets})
subprocess.run(["gh","release","edit",TAG,"--repo",REPO,"--draft=false","--prerelease","--latest=false"],check=True,timeout=120)
r=verify_assets(False);jwrite(O/"published-release-receipt.json",{"release_id":rid,"tag":TAG,"public_url":r["html_url"],"assets":assets,"total_bytes":sum(x["bytes"] for x in assets),"all_draft_and_public_readback_verified":True})
print("NATIVE_COMPANION_RELEASE_VERIFIED",r["html_url"],len(assets),sum(x["bytes"] for x in assets),flush=True)
