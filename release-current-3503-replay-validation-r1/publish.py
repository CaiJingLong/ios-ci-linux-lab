#!/usr/bin/env python3
"""Publish factual reconstruction receipts only. No Engine data, no compiler or SDK."""
import hashlib, json, os, pathlib, subprocess, sys, zipfile
W,O=map(pathlib.Path,sys.argv[1:]);W.mkdir(parents=True,exist_ok=True);O.mkdir(parents=True,exist_ok=True);W=W.resolve();O=O.resolve()
A=W/"assets";A.mkdir();REPO="CaiJingLong/ios-ci-linux-lab";TAG="lab-engine-v3.50.3-pure-linux-replay-validation-r1";ENGINE="95122026668d749d712dbdb069255e7385e5029f"
EXPECTED_BRANCH="engine-3503-release-only-reconstruction-r1";EXPECTED_HEAD="da51905a9837c0b72ba19a12f563105dcad13dc2"
assert os.environ["GITHUB_REPOSITORY"].lower()==REPO.lower()
def F(p):
 with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def write(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
def gh(*args):return subprocess.check_output(["gh",*map(str,args)],timeout=120).decode()
def api(path):return json.loads(gh("api",path))
# Existing owner-created draft only; no create or overwrite.
matches=[r for r in api(f"repos/{REPO}/releases?per_page=100") if r["tag_name"]==TAG and r["draft"]]
assert len(matches)==1
draft=matches[0];rid=draft["id"];assert draft["prerelease"] and not draft["assets"] and draft["target_commitish"] in (EXPECTED_BRANCH,EXPECTED_HEAD)
if draft["target_commitish"]==EXPECTED_BRANCH:assert api(f"repos/{REPO}/branches/{EXPECTED_BRANCH}")["commit"]["sha"]==EXPECTED_HEAD
assert api(f"repos/{REPO}/releases/{rid}")["id"]==rid
check=json.loads(gh("release","view",TAG,"--repo",REPO,"--json","isDraft,isPrerelease,tagName,url"));assert check["isDraft"] and check["isPrerelease"] and check["tagName"]==TAG
notice=A/"Flutter-engine-BSD-LICENSE.txt"
subprocess.run(["curl","-fLsS","--retry","2","--max-time","60",f"https://raw.githubusercontent.com/flutter/flutter/{ENGINE}/engine/src/flutter/LICENSE","-o",str(notice)],check=True,timeout=90)
assert notice.stat().st_size==1519 and F(notice)=="89519eca6f7b9529b35bdddd623a58c3af06a88c458dbd6531ddb4675acf75a9"
subprocess.run(["gh","release","upload",TAG,str(notice),"--repo",REPO],check=True,timeout=90)
d=api(f"repos/{REPO}/releases/{rid}");assert d["draft"] and len(d["assets"])==1 and d["assets"][0]["name"]==notice.name and d["assets"][0]["digest"]=="sha256:"+F(notice)
write(O/"existing-draft-admission.json",{"release_id":rid,"target":EXPECTED_HEAD,"notice_write_verified":True})
def retrieve(aid,name,size,sha,run,head,expected_names):
 m=api(f"repos/{REPO}/actions/artifacts/{aid}")
 assert m["id"]==aid and not m["expired"] and m["size_in_bytes"]==size and m["digest"]=="sha256:"+sha and m["workflow_run"]["id"]==run and m["workflow_run"]["head_sha"]==head
 p=A/name
 with p.open("xb") as f:subprocess.run(["gh","api",f"repos/{REPO}/actions/artifacts/{aid}/zip"],stdout=f,check=True,timeout=120)
 assert p.stat().st_size==size and F(p)==sha
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None and set(z.namelist())==set(expected_names) and len(z.namelist())==len(expected_names)
  # Only previously verified paths/JSON and response-list text, no binary/source/SDK/secret content.
  for n in z.namelist():
   assert n.endswith((".json",".rsp")) and "/" not in n
   data=z.read(n);assert b"\0" not in data
   txt=data.decode()
   if n.endswith(".json"):json.loads(txt)
   else:assert all(x.startswith("obj/") and ".." not in pathlib.PurePosixPath(x).parts for x in txt.splitlines())
 return p
native=retrieve(18421596097,"native-reconstruction-partial-receipt.zip",44129,"9aacce47e945937cfbacfb91875eabd941f454d4a78ef43c9e34df288621e4b4",53188372091,"0f151cc33396acd134772be589a862c056d0245e",["actual-public-downloads.json","native-selected-ordered.rsp","original-ordered-filelist.rsp"])
mixed=retrieve(18421273274,"mixed-reconstruction-complete-receipt.zip",209880,"7e43b8b20d69ccef3474a5b274a74452874ce515675731c8ca8b8685b17db268",53188924447,EXPECTED_HEAD,["actual-pinned-host-archiver.json","actual-restored-archive-and-order-receipts.json","actual-public-downloads.json","actual-selected-target-receipts.json","mixed-selected-ordered.rsp","original-ordered-filelist.rsp","release-only-reconstruction-summary.json"])
with zipfile.ZipFile(native) as nz,zipfile.ZipFile(mixed) as mz:
 assert nz.read("actual-public-downloads.json")==mz.read("actual-public-downloads.json")
 assert nz.read("original-ordered-filelist.rsp")==mz.read("original-ordered-filelist.rsp")
 assert nz.read("native-selected-ordered.rsp")==mz.read("mixed-selected-ordered.rsp")
 assert hashlib.sha256(nz.read("original-ordered-filelist.rsp")).hexdigest()=="533d1200421052b87c3064783850bb824a93e0c1c6b9d84018b3c69e983f7a83"
 assert hashlib.sha256(nz.read("native-selected-ordered.rsp")).hexdigest()=="6866449a37a7b6152399165ea3123baeb009181752a32d5c5f7acf2d48645551"
 sumry=json.loads(mz.read("release-only-reconstruction-summary.json"));assert sumry["physical_unique_contents"]==3045 and sumry["mixed_target_slots"]==3072 and sumry["prior_actual_native_reconstruction"]["native_target_slots"]==3072 and sumry["no_link_run"] and sumry["no_sdk_or_stock_engine_or_system_projections"]
 arch=json.loads(mz.read("actual-restored-archive-and-order-receipts.json"))["mixed"];assert len(arch["original_archives"])==6 and sum(len(x["ordered_members"]) for x in arch["original_archives"])==78
 target=json.loads(mz.read("actual-selected-target-receipts.json"));assert len(target)==3072 and len({x["target"] for x in target})==3072
 tool=json.loads(mz.read("actual-pinned-host-archiver.json"));assert "24.0.0git" in tool["actual_version"] and tool["actual_executable_sha256"]=="01a6ac9dcb2b773537a4f17cc4cf90646e3bcede32d0f085ab80d63d1b987663"
# Factual normalized native outcome; its later mixed failure meant prior ZIP has only 3 receipts.
facts={"engine":ENGINE,"scope":"Facts-only public Release Engine input rehydration. No Engine object, proprietary SDK, compiler, provider projection, stock binary or signing content.","native_observed_run":{"run":53188372091,"job":164707773385,"head":"0f151cc33396acd134772be589a862c056d0245e","actual_native_completion_log":"2027-01-01T19:32:28.9834737Z RESTORED_PROFILE native 3072 3000 6866449a37a7b6152399165ea3123baeb009181752a32d5c5f7acf2d48645551","actual_native_targets":3072,"actual_native_ordered_rsp":3000,"actual_native_archive_count":6,"actual_native_archive_members":78,"later_mixed_failure_normalized":"LLVM 18.1.3 could not read LLVM24.0.0git skcms bitcode (Invalid attribute group entry).","partial_receipt_note":"The later unrelated mixed archive tool failure meant the native detailed per-target receipt had not been written; the immutable native script's gated completion log and exact selected RSP are retained."},"pinned_host_package_detour":{"run":53188637930,"job":164708608718,"reason":"Exact ZIP verified, bin/llvm-ar was a symlink, not regular ELF. Stopped before engine inputs."},"mixed_observed_run":{"run":53188924447,"job":164709493314,"head":EXPECTED_HEAD,"summary":sumry},"docs":"https://github.com/CaiJingLong/ios-ci-linux-lab/blob/f12f2cb7dd7c7cb28732c266db1588da8f11c041/RELEASE_REPLAY.md","reproducible_script":"https://github.com/CaiJingLong/ios-ci-linux-lab/blob/da51905a9837c0b72ba19a12f563105dcad13dc2/engine-3503-release-only-reconstruction-r1/restore.py","no_new_link_success":True}
write(A/"release-only-reconstruction-validation-facts.json",facts)
assets=[{"name":p.name,"bytes":p.stat().st_size,"sha256":F(p)} for p in sorted(A.iterdir())]
write(A/"release-manifest.json",{"tag":TAG,"engine":ENGINE,"facts_only":True,"historical_native_and_mixed_input_restoration_verified":True,"no_link_success":True,"assets":assets})
assets.append({"name":"release-manifest.json","bytes":(A/"release-manifest.json").stat().st_size,"sha256":F(A/"release-manifest.json")})
assert sum(x["bytes"] for x in assets)<1_000_000
write(O/"verified-release-plan.json",{"tag":TAG,"assets":assets,"total_bytes":sum(x["bytes"] for x in assets)})
for x in assets:
 if x["name"]!=notice.name:subprocess.run(["gh","release","upload",TAG,str(A/x["name"]),"--repo",REPO],check=True,timeout=120)
def verify(draft):
 r=api(f"repos/{REPO}/releases/{rid}");assert r["draft"]==draft and r["prerelease"] and r["tag_name"]==TAG
 am={x["name"]:x for x in r["assets"]};assert set(am)=={x["name"] for x in assets}
 for x in assets:
  y=am[x["name"]];assert y["state"]=="uploaded" and y["size"]==x["bytes"] and y["digest"]=="sha256:"+x["sha256"]
  p=W/"readback"
  if draft:
   d=W/"draft-readback";d.mkdir(exist_ok=True);subprocess.run(["gh","release","download",TAG,"--repo",REPO,"--dir",str(d),"--pattern",x["name"]],check=True,timeout=60);(d/x["name"]).rename(p)
  else:subprocess.run(["curl","-fLsS","--retry","3","--max-time","90",y["browser_download_url"],"-o",str(p)],check=True,timeout=110)
  assert p.stat().st_size==x["bytes"] and F(p)==x["sha256"];p.unlink()
  x["draft_readback_verified" if draft else "public_readback_verified"]=True;x["asset_id"]=y["id"];x["public_url"]=y["browser_download_url"]
 return r
verify(True);write(O/"draft-readback.json",{"release_id":rid,"assets":assets})
subprocess.run(["gh","release","edit",TAG,"--repo",REPO,"--draft=false","--prerelease","--latest=false"],check=True,timeout=120)
r=verify(False);write(O/"published-release-receipt.json",{"release_id":rid,"public_url":r["html_url"],"tag":TAG,"assets":assets,"total_bytes":sum(x["bytes"] for x in assets),"all_draft_and_public_readback_verified":True})
print("FACTS_ONLY_VALIDATION_RELEASE_VERIFIED",r["html_url"],len(assets),sum(x["bytes"] for x in assets),flush=True)
