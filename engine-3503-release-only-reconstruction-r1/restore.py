#!/usr/bin/env python3
"""Release-only reconstruction of the exact historical current source-profile link inputs.
No Actions artifacts, no source build, no SDK, no projections, no ld invocation."""
import collections, hashlib, io, json, os, pathlib, posixpath, re, shutil, struct, subprocess, sys, tarfile, zipfile
W,O=map(pathlib.Path,sys.argv[1:]);W.mkdir(parents=True,exist_ok=True);O.mkdir(parents=True,exist_ok=True);W=W.resolve();O=O.resolve()
ENGINE="95122026668d749d712dbdb069255e7385e5029f"
BASE="https://github.com/CaiJingLong/ios-ci-linux-lab/releases/download/"
CACHE="lab-engine-v3.50.3-pure-linux-build-cache-r1"
NATIVE="lab-engine-v3.50.3-pure-linux-native-objects-r1"
SHA=lambda b:hashlib.sha256(b).hexdigest()
def F(p):
 with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def J(p):return json.loads(p.read_text())
def write(n,x):(O/n).write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
def safe(s):
 q=pathlib.PurePosixPath(s);return not q.is_absolute() and ".." not in q.parts and "\0" not in s
# Exact public open-source host toolchain used by historical current strict link.
# Engine inputs below remain Release-only; this separate legitimate host-tool dependency is pinned.
TOOL_PIN="07d67299a15ce03b053736e2d31a668ee0576987"
TOOL_ZIP_SHA="6b657ccd9ca05c6b9e4458181ec71f1dbaf7122a5e6df7aaaec381a31ab34bd3"
toolurl="https://chrome-infra-packages.appspot.com/dl/fuchsia/third_party/clang/linux-amd64/+/git_revision:"+TOOL_PIN
toolzip=W/"public-pinned-clang24.zip"
subprocess.run(["curl","-fLsS","--retry","2","--max-time","600",toolurl,"-o",str(toolzip)],check=True,timeout=620)
assert F(toolzip)==TOOL_ZIP_SHA
assert toolzip.stat().st_size==567516080
tool=W/"pinned-llvm-ar";tool.mkdir();p=tool/"llvm";link=tool/"llvm-ar"
with zipfile.ZipFile(toolzip) as z:
 info=z.getinfo("bin/llvm-ar");raw=z.read(info)
 assert (info.external_attr>>16)&0o170000==0o120000 and raw==b"llvm" and SHA(raw)=="ef5a927f5a4ae8bdfa7d187079fa7b2aabc8d72ce219c564f78c9498ff59d2f9"
 resolved=posixpath.normpath(posixpath.join("bin",raw.decode()));assert resolved=="bin/llvm"
 inf=z.getinfo(resolved);assert (inf.external_attr>>16)&0o170000==0o100000 and inf.file_size==164053768
 with z.open(inf) as src,p.open("xb") as dst:shutil.copyfileobj(src,dst)
 assert p.stat().st_size==164053768 and F(p)=="01a6ac9dcb2b773537a4f17cc4cf90646e3bcede32d0f085ab80d63d1b987663"
 with p.open("rb") as f:assert f.read(4)==b"\x7fELF"
p.chmod(0o755);link.symlink_to("llvm");assert link.resolve()==p.resolve() and os.readlink(link)=="llvm";ar=str(link)
v=subprocess.run([ar,"--version"],capture_output=True,text=True,timeout=30);assert v.returncode==0 and "24.0.0git" in v.stdout,(v.stdout,v.stderr)
arversion=v.stdout
write("actual-pinned-host-archiver.json",{"pin":TOOL_PIN,"public_url":toolurl,"tool_archive_bytes":toolzip.stat().st_size,"tool_archive_sha256":F(toolzip),"original_symlink_in_archive":"bin/llvm-ar","symlink_payload":"llvm","resolved_executable_path_in_archive":"bin/llvm","actual_executable_bytes":p.stat().st_size,"actual_executable_sha256":F(p),"actual_version":arversion.strip(),"only_exact_multicall_executable_extracted":True,"only_llvm_ar_invoked":True,"no_sdk_or_compiler_executed":True})
toolzip.unlink()
print("PINNED_LLVM24_ARCHIVER_VERIFIED",arversion.strip(),flush=True)
downloads=[]
def get(group,name,size,h):
 assert safe(name) and "/" not in name and re.fullmatch("[0-9a-f]{64}",h)
 p=W/name;assert not p.exists()
 url=BASE+group+"/"+name
 # Anonymous public downloads only. No GH token, private artifacts, stock artifacts or source fetch.
 subprocess.run(["curl","-fLsS","--retry","3","--max-time","240",url,"-o",str(p)],check=True,timeout=270)
 assert p.stat().st_size==size and F(p)==h
 downloads.append({"release":group,"name":name,"bytes":size,"sha256":h})
 print("PUBLIC_INPUT_VERIFIED",name,size,flush=True)
 return p
def manifest_asset(m,name):
 a=[x for x in m["assets"] if x["name"]==name];assert len(a)==1;return a[0]
def get_asset(group,m,name):
 a=manifest_asset(m,name);return get(group,name,a["bytes"],a["sha256"])
# Avoid basename collision for both release manifests.
m1=get(CACHE,"release-manifest.json",4588,"9f3d9f5e408a2744ab1b0a4051e45184c59ea836c2f48a4bc9563e5ba6553f61");cmanifest=J(m1);m1.rename(W/"canonical-release-manifest.json")
m2=get(NATIVE,"release-manifest.json",4031,"32dfebed8928a13021fc0edf3d81f761883d26f982999533ea96285e44ee7c5e");nmanifest=J(m2);m2.rename(W/"companion-release-manifest.json")
assert cmanifest["engine"]==nmanifest["engine"]==ENGINE and cmanifest["tag"]==CACHE and nmanifest["tag"]==NATIVE
c=J(get(CACHE,"current-cache-canonical-target-map.json",3579437,"effe7dcdb92872aafb3d3e32c31eee9443091bd7e3a55611aed30fb1cdbf9d1d"))
n=J(get(NATIVE,"pure-linux-native-replay-selection.json",910361,"29f04c80021f26c301ec28a3ed127951a1a726e039fb8ac803270b958c2e1da9"))
facts=J(get(NATIVE,"historical-pure-linux-strict-replay-facts.json",18675,"b34fc358d6c7b2bc0478259baa4120a55e84430920a8db3d78a26d3ecc11da11"))
assert c["engine"]==facts["engine"]==ENGINE and c["canonical_covered_slots"]==3035 and c["total_slots"]==3077
assert len(n["all_selection"])==3072 and n["selected_unique_missing_count"]==151 and n["total_selected_slots"]==3072
assert len(c["payload_index"])==4549 and len(c["fallback"]["objects"])==355 and not set(c["payload_index"])&set(c["fallback"]["objects"])
assert not set(n["selected"])&(set(c["payload_index"])|set(c["fallback"]["objects"]))
assert facts["historical_strict_run"]==52980983662 and facts["historical_strict_artifact"]==18337320300
assert facts["provider_projection_files_excluded"] and facts["mac_translation_excluded"] and not facts["device_runtime_verified"]
assert all("_OBJC_CLASS_$_FlutterTranslateViewController" in x for x in facts["observed_unresolved"])
sel=n["all_selection"]
alt="2a0b4da8b0fc48ce95ae6e5d885433b1849fe4769579122122710654a07184c7"
axhistorical="a869236833feffc6779efac04209687464dcdab015e4d6b8c7d43cf992a3e3a7"
axt="obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/AccessibilityFeatures.o"
assert sel[axt]["native"]==sel[axt]["mixed"]==axhistorical and alt not in {x[k] for x in sel.values() for k in ("native","mixed")}
assert facts["separate_corrected_AX_source_port"]["native_sha256"]==alt
needed={x[k] for x in sel.values() for k in ("native","mixed")}|set(n["supplemental"].values())|{n["archive"],alt}
assert len(needed)==3045
primary=c["payload_index"];fallback=c["fallback"]["objects"];comp=n["selected"]
assert needed<=set(primary)|set(fallback)|set(comp)
essential=collections.Counter(primary[h]["asset"] for h in needed if h in primary)
assert len(essential)==9 and sum(essential.values())==2761 and len(needed&set(fallback))==133 and len(needed&set(comp))==151
assert len({x["native"] for x in sel.values()})==2929 and len({x["mixed"] for x in sel.values()})==2930
assert sum(x["native"]!=x["mixed"] for x in sel.values())==112
# Exact original ordered response file (the historical digest excludes trailing newline).
orig=c["ordered_filelist"];archives=c["original_archives"];rows=c["targetmap"]
assert len(orig)==3005 and len(archives)==6 and len(rows)==3077
origbytes="\n".join(orig).encode()
assert len(origbytes)==204192 and SHA(origbytes)=="533d1200421052b87c3064783850bb824a93e0c1c6b9d84018b3c69e983f7a83"
(O/"original-ordered-filelist.rsp").write_bytes(origbytes)
norm=posixpath.normpath;akey={norm(p):p for p in archives}
expanded=[]
for i,x in enumerate(orig):
 x=norm(x)
 if x in akey:
  for k,m in enumerate(archives[akey[x]]["ordered_members"]):expanded.append((norm(m),i,x,k))
 else:expanded.append((x,i,None,None))
assert expanded==[(r["target"],r["filelist_order"],r["archive"],r["archive_member_order"]) for r in rows]
assert all(safe(t) and t.startswith("obj/") and t.endswith(".o") for t in sel)
absent=[r["target"] for r in rows if r["target"] not in sel]
assert absent==n["prior_missing"] and len(absent)==5
assert absent==["obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/TranslateViewController.o","obj/BUILD_DIR/gen/flutter/impeller/renderer/mtl/embed_mtl_compute_shaders.compute_shaders.o","obj/BUILD_DIR/gen/flutter/impeller/renderer/reflect_mtl_compute_shaders.compute_3d_test.comp.o","obj/BUILD_DIR/gen/flutter/impeller/renderer/reflect_mtl_compute_shaders.prefix_sum_test.comp.o","obj/BUILD_DIR/gen/flutter/impeller/renderer/reflect_mtl_compute_shaders.threadgroup_sizing_test.comp.o"]
# Validate native/IR actual bytes, and real source-built supplemental archive member contents.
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
 assert b[:8]==b"!<arch>\n";f=io.BytesIO(b);f.seek(8);order=[];seen=set()
 while hdr:=f.read(60):
  assert len(hdr)==60 and hdr[-2:]==b"\x60\n"
  name=hdr[:16].decode("ascii").strip();n=int(hdr[48:58]);data=f.read(n);assert len(data)==n
  if n%2:assert len(f.read(1))==1
  if name.startswith("#1/"):
   l=int(name[3:]);name=data[:l].rstrip(b"\0").decode();data=data[l:]
  else:name=name.rstrip("/")
  if name in ("__.SYMDEF","__.SYMDEF SORTED",""):continue
  assert name in r["native_member_audit"] and name not in seen
  d=r["native_member_audit"][name];assert SHA(data)==d["sha256"];native_check(data,d["minos"]);seen.add(name);order.append(name)
 assert order==r["ordered_members"] and len(order)==15
def verify(b,h,k):
 assert SHA(b)==h
 if k=="native":native_check(b)
 elif k=="ir":assert b[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b")
 else:assert k=="archive" and h==n["archive"];archive_check(b,comp[h])
obj=W/"objects";obj.mkdir();stored={}
def save(h,b,kind,source,expected_size):
 assert h in needed and h not in stored and len(b)==expected_size;verify(b,h,kind)
 p=obj/(h+{"native":".o","ir":".bc","archive":".a"}[kind]);p.write_bytes(b);assert F(p)==h
 stored[h]={"path":p,"kind":kind,"bytes":len(b),"public_source":source}
for d in c["original_shards"]:
 name=d["asset"];sid=name.removeprefix("current-cache-").removesuffix(".zip")
 if sid not in essential:continue
 m=manifest_asset(cmanifest,name);assert m["bytes"]==d["zip_bytes"] and m["sha256"]==d["zip_sha256"]
 p=get_asset(CACHE,cmanifest,name)
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None and set(z.namelist())=={"verified-retained-link-inputs.tar.gz","bundle-verification.json"}
  b=z.read("verified-retained-link-inputs.tar.gz");assert SHA(b)==d["inner_sha256"]
  with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz") as t:
   members=t.getmembers();assert len({m.name for m in members})==len(members) and all(m.isfile() and safe(m.name) for m in members)
   mf=json.load(t.extractfile("retained-manifest.json"));assert mf["engine"]==ENGINE
   ix={x["sha256"]:x for x in mf["objects"]};assert len(ix)==len(mf["objects"]) and set(t.getnames())=={"retained-manifest.json",*[x["file"] for x in ix.values()]}
   want={h for h in needed if h in primary and primary[h]["asset"]==sid}
   assert len(want)==essential[sid] and want<=set(ix)
   for h in sorted(want):
    r=primary[h];j=ix[h];assert j["file"]==r["location"] and j["bytes"]==r["bytes"]
    mm=t.getmember(r["location"]);assert mm.isfile()
    save(h,t.extractfile(mm).read(),r["kind"],name,r["bytes"])
 p.unlink();print("RESTORED_ESSENTIAL",sid,len(want),flush=True)
p=get_asset(CACHE,cmanifest,"current-cache-canonical-fallback-objects.tar.gz")
with tarfile.open(p,"r:gz") as t:
 mf=json.load(t.extractfile("fallback-manifest.json"));assert mf==c["fallback"]
 assert all(m.isfile() and safe(m.name) for m in t.getmembers()) and set(t.getnames())=={"fallback-manifest.json",*[x["location"] for x in fallback.values()]}
 for h in sorted(needed&set(fallback)):
  r=fallback[h];m=t.getmember(r["location"]);save(h,t.extractfile(m).read(),r["kind"],p.name,r["bytes"])
p.unlink()
p=get_asset(NATIVE,nmanifest,"pure-linux-selected-native-objects.tar.gz")
with tarfile.open(p,"r:gz") as t:
 mf=json.load(t.extractfile("payload-manifest.json"));assert mf["engine"]==ENGINE and set(mf["actual"])==set(comp)
 assert len(t.getmembers())==152 and all(m.isfile() and safe(m.name) for m in t.getmembers()) and set(t.getnames())=={"payload-manifest.json",*[r["payload"] for r in mf["actual"].values()]}
 for h in sorted(needed&set(comp)):
  r=mf["actual"][h];j=comp[h];assert r["sha256"]==h and r["kind"]==j["kind"] and r["source_artifact"]==j["artifact"]
  mm=t.getmember(r["payload"]);save(h,t.extractfile(mm).read(),r["kind"],p.name,r["bytes"])
p.unlink()
assert set(stored)==needed and len(stored)==3045
assert len([x for x in downloads if x["name"].endswith((".zip",".tar.gz"))])==11
assert sum(x["bytes"] for x in downloads if x["name"].endswith((".zip",".tar.gz")))==344353340
assert sum(x["bytes"] for x in downloads)==348870432
assert all(F(r["path"])==h and r["path"].stat().st_size==r["bytes"] for h,r in stored.items())
write("actual-public-downloads.json",{"total_public_download_bytes":sum(x["bytes"] for x in downloads),"payload_download_bytes":344353340,"files":downloads,"actual_unique_selected_payloads":len(stored),"selected_object_expanded_bytes":sum(x["bytes"] for x in stored.values()),"no_optional_ir_shards":True,"no_actions_artifact_download":True})
# Physical profiles, exact path layout and actual reconstructed regular archives.
# Use only preinstalled open-source archiver. Each archive readback proves actual contents/order.
profiles={};receipts=[]
for mode in ("mixed",):
 stage=W/mode;stage.mkdir()
 for t,x in sel.items():
  h=x[mode];record=stored[h]
  if mode=="native":assert record["kind"]=="native"
  else:assert record["kind"] in ("native","ir")
  p=stage/t;p.parent.mkdir(parents=True,exist_ok=True);assert not p.exists()
  os.link(record["path"],p);assert F(p)==h and p.stat().st_size==record["bytes"]
  receipts.append({"mode":mode,"target":t,"sha256":h,"kind":record["kind"],"bytes":record["bytes"],"public_source":record["public_source"]})
 archive_rows=[]
 for path in orig:
  key=norm(path)
  if key not in akey:continue
  ms=[norm(x) for x in archives[akey[key]]["ordered_members"]]
  assert all(m in sel for m in ms) and len({pathlib.Path(m).name for m in ms})==len(ms)
  p=stage/key;p.parent.mkdir(parents=True,exist_ok=True)
  subprocess.run([ar,"--format=darwin","rcsD",str(p),*[str(stage/m) for m in ms]],check=True,timeout=120)
  listing=subprocess.check_output([ar,"t",str(p)],text=True).splitlines()
  assert listing==[pathlib.Path(m).name for m in ms]
  member_receipts=[]
  for m,name in zip(ms,listing):
   h=sel[m][mode];b=subprocess.check_output([ar,"p",str(p),name]);assert SHA(b)==h and len(b)==stored[h]["bytes"]
   member_receipts.append({"target":m,"name":name,"sha256":h,"bytes":len(b),"kind":stored[h]["kind"]})
  archive_rows.append({"path":key,"sha256":F(p),"bytes":p.stat().st_size,"ordered_members":member_receipts})
 assert len(archive_rows)==6 and sum(len(r["ordered_members"]) for r in archive_rows)==78
 # Relative ordered file list exact original order, with only known omissions excluded.
 entries=[norm(x) for x in orig if norm(x) in akey or norm(x) in sel]
 assert len(entries)==3000 and len(set(entries))==3000 and all((stage/e).is_file() for e in entries)
 expected_omitted=[norm(x) for x in orig if norm(x) not in akey and norm(x) not in sel]
 assert expected_omitted==absent
 rsp="\n".join(entries).encode();(O/(mode+"-selected-ordered.rsp")).write_bytes(rsp)
 # Genuine supplemental 2 native objects + exact 15-member Swift archive mapped outside original RSP.
 suppdir=stage/"supplemental";suppdir.mkdir();sr=[]
 for name,h in [*sorted(n["supplemental"].items()),("SwiftCompatibility56",n["archive"])]:
  r=stored[h];p=suppdir/(name+(".a" if r["kind"]=="archive" else ".o"));os.link(r["path"],p);assert F(p)==h
  sr.append({"relative_path":str(p.relative_to(stage)),"sha256":h,"bytes":r["bytes"],"kind":r["kind"]})
 assert len(sr)==3
 profiles[mode]={"actual_selected_slots":len(sel),"actual_ordered_rsp_entries":len(entries),"relative_rsp_sha256":SHA(rsp),"relative_rsp_bytes":len(rsp),"physical_target_bytes":sum(stored[x[mode]]["bytes"] for x in sel.values()),"original_archives":archive_rows,"supplemental":sr,"all_physical_target_sha_verified":True}
 print("RESTORED_PROFILE",mode,len(sel),len(entries),SHA(rsp),flush=True)
assert profiles["mixed"]["relative_rsp_sha256"]=="6866449a37a7b6152399165ea3123baeb009181752a32d5c5f7acf2d48645551"
# Historical AX remains selected; materialize separate exact corrected candidate only.
altpath=W/"separate-AX-corrected-alternative.o";os.link(stored[alt]["path"],altpath);assert F(altpath)==alt
assert F(W/"mixed"/axt)==axhistorical and F(stored[axhistorical]["path"])==axhistorical
write("actual-selected-target-receipts.json",receipts)
write("actual-restored-archive-and-order-receipts.json",profiles)
summary={"scope":"Historical Mixed IR physical/real indexed archive reconstruction using Release-only Engine inputs and exact public pinned host LLVM24, prior Native verified separately; no ld invocation","engine":ENGINE,"canonical_release":CACHE,"native_companion_release":NATIVE,"actual_public_download_bytes":348870432,"actual_payload_download_bytes":344353340,"physical_unique_contents":len(stored),"prior_actual_native_reconstruction":{"run":53188372091,"job":164707773385,"receipt_artifact":18421596097,"receipt_sha256":"9aacce47e945937cfbacfb91875eabd941f454d4a78ef43c9e34df288621e4b4","native_target_slots":3072,"ordered_rsp_entries":3000,"native_archive_count":6,"native_archive_members":78,"selected_relative_rsp_sha256":"6866449a37a7b6152399165ea3123baeb009181752a32d5c5f7acf2d48645551","native_not_repeated":True},"mixed_target_slots":3072,"native_mixed_different_slots":112,"actual_ordered_rsp_entries_per_profile":3000,"actual_historical_original_rsp_sha256":SHA(origbytes),"selected_relative_rsp_sha256":profiles["mixed"]["relative_rsp_sha256"],"original_archives_per_profile":6,"original_archive_members_per_profile":78,"actual_supplemental_native_objects":2,"actual_source_built_supplemental_archive_members":15,"missing_original_exact":absent,"corrected_AX_separate_alternate":{"sha256":alt,"historical_selected_sha256":axhistorical,"not_historical_selection":True},"archiver":arversion.strip(),"separate_public_pinned_host_tool_archive_sha256":TOOL_ZIP_SHA,"host_tool_archive_not_engine_input":True,"historical_strict_unresolved":facts["observed_unresolved"],"no_link_run":True,"no_actions_artifacts":True,"no_recompile":True,"no_sdk_or_stock_engine_or_system_projections":True,"device_runtime_verified":False}
write("release-only-reconstruction-summary.json",summary)
print("RELEASE_ONLY_MIXED_INDEXED_RECONSTRUCTION_VERIFIED",json.dumps(summary),flush=True)
