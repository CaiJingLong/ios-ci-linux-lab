#!/usr/bin/env python3
"""Actual old Linux-stage reference link with official Apple SDK on a standard Mac.
No engine compilation, no SDK transfer, no published linked Mac binary."""
import base64,collections,concurrent.futures,hashlib,io,json,os,pathlib,re,shlex,shutil,struct,subprocess,sys,tarfile,zipfile,urllib.request
W,O=map(pathlib.Path,sys.argv[1:]);W.mkdir(parents=True,exist_ok=True);O.mkdir(parents=True,exist_ok=True)
REPO="CaiJingLong/ios-ci-linux-lab";ENGINE="89c39edfdfae2949f6806e4a315c0c08522238b7"
def H(b):return hashlib.sha256(b).hexdigest()
def F(p):
 with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def write(n,x):(O/n).write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
def cmd(name,args,timeout=60,cwd=None,save=True):
 args=list(map(str,args))
 try:
  r=subprocess.run(args,text=True,capture_output=True,timeout=timeout,cwd=cwd)
  x={"exit":r.returncode,"argv":args,"stdout":r.stdout,"stderr":r.stderr}
 except subprocess.TimeoutExpired as e:
  txt=lambda b:b.decode(errors="replace") if isinstance(b,bytes) else b or ""
  x={"exit":124,"argv":args,"stdout":txt(e.stdout),"stderr":txt(e.stderr)+"\nTIMEOUT"}
 if save:write(name+".json",x)
 print(name,x["exit"],flush=True)
 return x
def got(n,args):
 r=cmd(n,args);assert r["exit"]==0,(n,r["stderr"]);return r["stdout"].strip()
def download(aid,n,sha,run=None,head=None):
 meta=json.loads(subprocess.check_output(["gh","api",f"repos/{REPO}/actions/artifacts/{aid}"],timeout=60))
 assert meta["id"]==aid and not meta["expired"] and meta["size_in_bytes"]==n and meta["digest"]=="sha256:"+sha
 if run:assert meta["workflow_run"]["id"]==run
 if head:assert meta["workflow_run"]["head_sha"]==head
 p=W/(str(aid)+".zip")
 with p.open("xb") as f:subprocess.run(["gh","api",f"repos/{REPO}/actions/artifacts/{aid}/zip"],stdout=f,check=True,timeout=300)
 assert p.stat().st_size==n and F(p)==sha
 z=zipfile.ZipFile(p);assert len(set(z.namelist()))==len(z.namelist()) and z.testzip() is None
 return z,{"artifact_id":aid,"zip_bytes":n,"zip_sha256":sha,"workflow_run":meta["workflow_run"]["id"],"head":meta["workflow_run"]["head_sha"],"crc_verified":True}
def nlist(b,kind):
 assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==kind
 n,sz=struct.unpack_from("<II",b,16);off=32;pl=[];sym=None;loads=[];ids=[]
 for _ in range(n):
  c,s=struct.unpack_from("<II",b,off);assert s>=8 and off+s<=32+sz<=len(b)
  if c==0x32:pl.append(struct.unpack_from("<III",b,off+8))
  if c==2:sym=struct.unpack_from("<IIII",b,off+8)
  if c in (0xd,0xc,0x80000018,0x8000001f,0x80000023,0x20):
   q=struct.unpack_from("<I",b,off+8)[0];end=b.index(b"\0",off+q,off+s)
   name=b[off+q:end].decode()
   if c==0xd:ids.append(name)
   else:loads.append({"install_name":name,"weak_load":c==0x80000018,"load_command":hex(c)})
  off+=s
 # A current official Apple ld can emit LC_BUILD_VERSION with actual SDK value;
 # old Linux slot objects are expected to have exact device platform/minOS.
 assert off==32+sz and len(pl)==1 and pl[0][:2]==(2,0xf0000)
 u={};d={}
 if sym:
  so,ns,st,ss=sym;assert so+16*ns<=len(b) and st+ss<=len(b)
  for i in range(ns):
   ix,k,sect,desc,value=struct.unpack_from("<IBBHQ",b,so+16*i)
   if not k&1 or k&0xe0 or not ix:continue
   name=b[st+ix:b.index(b"\0",st+ix,st+ss)].decode(errors="replace")
   if not k&0xe and not value:
    ordinal=desc>>8
    u[name]={"weak_reference":bool(desc&64),"reference_to_weak_definition":bool(desc&128),"n_desc":desc,"ordinal":ordinal,
      "provider":loads[ordinal-1]["install_name"] if kind!=1 and 1<=ordinal<=len(loads) else None,
      "provider_weak_load":loads[ordinal-1]["weak_load"] if kind!=1 and 1<=ordinal<=len(loads) else None}
   else:d[name]={"n_desc":desc,"section":sect}
 return {"sha256":H(b),"bytes":len(b),"platform":pl[0],"filetype":kind,"undefined":u,"defined":d,"loads":loads,"install_name":ids}
# Snapshot and exact prior errors, no rehydration from hundreds of prior ZIPs.
snap,snapmeta=download(18415518741,210597586,"3752142277865b9dcb7840d07af3c51cea6a62653c4dd243ad17bb5f5c4c6460",53175372818,"75396df7c39efb06ef24fd8419a25136baef1d5e")
diag,diagmeta=download(18416088333,354474,"ee9cf1d80fdadb9a1cbe5c6ab20aa241a40190e559c1b0c33210d943d3181921",53175372818,"75396df7c39efb06ef24fd8419a25136baef1d5e")
crt,crtmeta=download(18416032193,84582,"0c3730f561a7375797998175bbd62ba4e822b99549338a9456884b9afedcc210")
os.environ.pop("GH_TOKEN",None);os.environ.pop("GITHUB_TOKEN",None)
assert shutil.disk_usage(W).free>3_000_000_000,"insufficient snapshot disk"
assert set(snap.namelist())=={"old3479-verified-stage.tar.zst","snapshot-receipt.json"}
rraw=snap.read("snapshot-receipt.json");assert len(rraw)==735984 and H(rraw)=="6c1216db28daa08de3b975ad238f796554daaaf6e64e66b33966dcc39959a855"
receipt=json.loads(rraw);members=receipt["members"];assert len(members)==3085
assert collections.Counter(r["kind"] for r in members)=={"native-slot":3070,"original-archive":6,"explicit-support":4,"admission-proof":5}
assert len({r["path"] for r in members})==3085
packed=W/"staged.tar.zst"
with snap.open("old3479-verified-stage.tar.zst") as src,packed.open("xb") as dst:shutil.copyfileobj(src,dst,1024*1024)
assert packed.stat().st_size==209861294 and F(packed)=="1f7b1194d2e787910a4b62a6302c7f7ba2a3b46025d681fc1111c7721e16d126"
zstd=shutil.which("zstd")
if not zstd:
 for p in [pathlib.Path("/opt/homebrew/bin/zstd"),pathlib.Path("/opt/homebrew/opt/zstd/bin/zstd"),pathlib.Path("/usr/local/bin/zstd")]:
  if p.is_file():zstd=str(p);break
assert zstd,"preinstalled zstd required, do not download another tool"
tarpath=W/"stage.tar"
with tarpath.open("xb") as f:subprocess.run([zstd,"-dc",packed],stdout=f,check=True,timeout=240)
assert tarpath.stat().st_size==1079705600 and F(tarpath)=="0801c0aed2badca071f202b4401db87a6b9aed1883ea6fa42590d72d3970c005"
oldstderr=diag.read("production-without-compute-test.stderr")
assert H(oldstderr)=="863c9f8a2d059e27ade6ac6e0a7ed267d5c6e2b70eb6d1d26ba690f14f73159d" and oldstderr==diag.read("original-test-inclusive.stderr")
missing=re.findall(r"undefined symbol: (.+)",oldstderr.decode());assert len(missing)==len(set(missing))==63
refs={n:{"strong":0,"weak":0,"actual_targets":[]} for n in missing}
root=W/"restored";root.mkdir()
counts=collections.Counter()
with tarfile.open(tarpath,mode="r:") as z:
 for i,m in enumerate(z):
  r=members[i];p=pathlib.PurePosixPath(m.name)
  assert m.isfile() and not m.issym() and not p.is_absolute() and ".." not in p.parts and m.name==r["path"] and m.size==r["bytes"]
  dst=root/m.name;dst.parent.mkdir(parents=True,exist_ok=True)
  data=z.extractfile(m).read();assert len(data)==r["bytes"] and H(data)==r["sha256"]
  with dst.open("xb") as f:f.write(data)
  counts[r["kind"]]+=1
  if r["kind"] in ("native-slot","explicit-support"):
   n=nlist(data,1)
   for name,u in n["undefined"].items():
    if name in refs:
     refs[name]["weak" if u["weak_reference"] else "strong"]+=1
     refs[name]["actual_targets"].append(m.name)
assert counts=={"native-slot":3070,"original-archive":6,"explicit-support":4,"admission-proof":5}
write("snapshot-native-restoration-before-apple-ar.json",{"snapshot":snapmeta,"receipt_sha256":H(rraw),"packed_sha256":F(packed),"tar_sha256":F(tarpath),"member_count":sum(counts.values()),"verified_kinds":dict(counts),"all_regular_member_hashes_verified":True,"all_native_platform_minimum_verified":True,"mac_engine_rebuild":False})
# Do not derive a new order. Preserve the exact production relative response path sequence.
stage=root/"stage";original=(root/"proof/original.rsp").read_bytes();production=(root/"proof/production-without-compute-test.rsp").read_bytes()
assert H(original)=="c33d511ef1e471349f47078970dd443a3bc2aa70bd50d1e6376642647313957f"
assert H(production)=="5f22872c90e2661edb56b1267c7a44ac83921b8a0f81d060b4d1d24a23a0bf34"
orig=original.decode().splitlines();prod=production.decode().splitlines()
compute="obj/BUILD_DIR/gen/flutter/impeller/renderer/mtl/embed_mtl_compute_shaders.compute_shaders.o"
assert len(orig)==2998 and len(prod)==2997 and prod==[n for n in orig if n!=compute]
assert len(set(orig))==2998 and all((stage/n).is_file() for n in orig)
archive=json.loads((root/"proof/archive-receipt.json").read_text())
assert archive["all_original_archives_reconstructed"] and archive["archive_count"]==6
ap=[r for r in members if r["kind"]=="original-archive"]
apple_archive_lists=[]
for r,a in zip(ap,archive["archives"]):
 path=root/r["path"];assert F(path)==a["archive_sha256"] and path.stat().st_size==a["archive_bytes"]
 listing=got("apple-ar-list-"+path.name,["xcrun","ar","t",path]).splitlines()
 # BSD/Apple ar t lists the Darwin archive symbol index that LLVM ar t omits.
 # Only a single leading recognized symbol-index pseudo-member is normalized.
 pseudo=listing[0] if listing and listing[0] in ("__.SYMDEF","__.SYMDEF SORTED") else None
 normalized=listing[1:] if pseudo else listing
 assert normalized==a["listing"] and a["all_member_readbacks_verified"]
 apple_archive_lists.append({"archive":r["path"],"actual_archive_sha256":F(path),"apple_ar_symbol_index_pseudo_member":pseudo,"actual_object_member_count":len(normalized),"exact_previous_order":True})
companions=[root/r["path"] for r in members if r["kind"]=="explicit-support"]
assert [p.name for p in companions]==["18381076084-ConnectionCollection-0.o","18413747983-LaunchEngine-0.o","18382007538-Logger-0.o","18379281297-Tracing+TraceScope-0.o"]
rsp=W/"production-native.rsp";rsp.write_text("\n".join(str(stage/n) for n in prod)+"\n")
metadata=json.loads((root/"proof/metadata-selection.json").read_text())
assert metadata["engine"]==ENGINE and metadata["native_original_slots"]==3057 and metadata["alternate_slots"]==13 and metadata["canonical_eligible"]==2453
write("actual-snapshot-restoration.json",{"snapshot":snapmeta,"receipt_sha256":H(rraw),"packed_sha256":F(packed),"tar_sha256":F(tarpath),"exact_members":dict(counts),"original_rsp_sha256":H(original),"production_rsp_sha256":H(production),"absolute_rsp_sha256":F(rsp),"all_6_archive_lists_verified":True,"apple_archive_lists":apple_archive_lists,"no_objects_recompiled":True,"actual_prior_63_undefined":refs})
# Official linker/SDK on THIS Apple host. Original explicit library/framework order comes from prior pinned driver.
assert got("host-arch",["uname","-m"])=="arm64"
got("xcode-version",["xcodebuild","-version"])
sdk=got("actual-sdk-path",["xcrun","--sdk","iphoneos","--show-sdk-path"]);version=got("actual-sdk-version",["xcrun","--sdk","iphoneos","--show-sdk-version"])
ld=got("actual-apple-ld",["xcrun","--sdk","iphoneos","--find","ld"]);clang=got("actual-apple-clang",["xcrun","--sdk","iphoneos","--find","clang"]);cmd("actual-ld-version",[ld,"-v"]);cmd("actual-apple-ld-help",[ld,"-help"])
driver=json.loads(diag.read("driver.json"))
flags=driver["explicit_framework_and_library_order"]
assert flags[:2]==["libdl","libpthread"] and len(flags)==19
frameworks=[f.split(":",1)[1] for f in flags[2:]]
assert len(frameworks)==17
original_libs=["-ldl","-lpthread",*[x for f in frameworks for x in ("-framework",f)],"-lSystem"]
target_info=cmd("actual-swift-target-info",["xcrun","--sdk","iphoneos","swiftc","-target","arm64-apple-ios15.0","-sdk",sdk,"-print-target-info"])
swift_dirs=[]
if target_info["exit"]==0:
 try:
  swift_dirs=[p for p in json.loads(target_info["stdout"])["paths"]["runtimeLibraryPaths"] if pathlib.Path(p).is_dir()]
 except (ValueError,KeyError):pass
swift_search=[x for d in swift_dirs for x in ("-L",d)]
# Exact pinned public LLVM export list from prior old driver, not an SDK file.
url="https://llvm.googlesource.com/llvm-project/libcxxabi/+/a4dda1589d37a7e4b4f7a81ebad01b1083f2e726/lib/new-delete.exp?format=TEXT"
b=base64.b64decode(subprocess.check_output(["curl","-fLsS","--retry","2","--max-time","120",url],timeout=150))
assert H(b)=="c91e6574491b8b45f003e85a18f201b4ad3df976b4294fd609295a5df67b1a11"
exp=W/"new-delete.exp";exp.write_bytes(b)
common=[ld,"-dylib","-arch","arm64","-platform_version","ios","15.0",version,"-syslibroot",sdk,"-install_name","@rpath/Flutter.framework/Flutter","-application_extension","-dead_strip","-unexported_symbols_list",exp,"-undefined","error","-filelist",rsp,"-why_load"]
full=[]
def actual_reference(label,extra):
 dest=W/(label+".dylib");mapfile=W/(label+".map")
 # Both attempts select same unchanged Linux native snapshot and same real SDK/order.
 rr=cmd(label,common+["-map",mapfile,"-o",dest,*companions,*extra,*swift_search,*original_libs],240,cwd=stage)
 rec={"profile":label,"actual_apple_sdk_version":version,"strict_exit":rr["exit"],"actual_native_objects_unchanged":True,"extra Linux CRT native_sha256":F(extra[0]) if extra else None,"actual_map_created":mapfile.exists(),"binary_created":dest.exists(),"no_engine_rebuilt":True,"runtime_verified":False}
 if rr["exit"]==0 and dest.exists():
  n=nlist(dest.read_bytes(),6);rec["actual_linked_reference"]={k:v for k,v in n.items() if k!="defined"};rec["reference_binary_sha256"]=n["sha256"]
 full.append(rec);write("apple-reference-full-links.json",full)
actual_reference("baseline-exact-old-native-sdk-reference",[])
mb=crt.read("manifest.json");assert H(mb)=="e79569fdcd4132718947fb849201dba92addeef1da707b47bb527d12a1d80460"
ob=crt.read("os_version_check.ios-arm64.o");assert len(ob)==4552 and H(ob)=="ed7de6759a6870c357e7717a135609d9ac5da3962a47de7c9f3d57f232e4e72d"
cn=nlist(ob,1);assert "___isPlatformVersionAtLeast" in cn["defined"]
crtpath=W/"old-linux-availability-supplementary.o";crtpath.write_bytes(ob)
actual_reference("separate-old-linux-crt-supplemental-sdk-reference",[crtpath])
# Actual per-symbol reference fixture. No provider stubs invented. Use only present SDK public frameworks,
# and actual SDK/toolchain Swift/objc reference paths; any probe additions are explicit and not baseline.
sdkp=pathlib.Path(sdk)
present=[f for f in frameworks if (sdkp/"System/Library/Frameworks"/(f+".framework")).exists()]
missing_frameworks=[f for f in frameworks if f not in present]
probe_frameworks=present[:]
if (sdkp/"System/Library/Frameworks/Accessibility.framework").exists() and "Accessibility" not in probe_frameworks:probe_frameworks.append("Accessibility")
ref_flags=["-framework",] # rebuilt below
ref_flags=[x for f in probe_frameworks for x in ("-framework",f)]+["-lSystem"]
if (sdkp/"usr/lib/libobjc.tbd").exists():ref_flags.append("-lobjc")
elif (sdkp/"usr/lib/libobjc.A.tbd").exists():ref_flags.append("-lobjc.A")
actual_swift_core=any((pathlib.Path(d)/name).exists() for d in swift_dirs for name in ("libswiftCore.tbd","libswiftCore.dylib"))
def probe(index,weak=False):
 name=missing[index];tag=f"symbol-{index:02d}"+("-weak" if weak else "-strong")
 src=W/(tag+".s");obj=W/(tag+".o");dest=W/(tag+".dylib")
 # One actual reference and no fake definition of the named import.
 src.write_text(".section __DATA,__data\n.p2align 3\n.globl _lab_sdk_reference\n_lab_sdk_reference:\n"+(".weak_reference "+json.dumps(name)+"\n" if weak else "")+".quad "+json.dumps(name)+"\n")
 cc=cmd(tag+"-compile",[clang,"-target","arm64-apple-ios15.0","-isysroot",sdk,"-c",src,"-o",obj],30,save=False)
 row={"symbol":name,"requested_reference_weak":weak,"compile_exit":cc["exit"],"compile_stderr":cc["stderr"]}
 if cc["exit"]!=0:return row
 add_swift=any(q in name for q in ("_$s","_swift","__swift"))
 libflags=ref_flags+swift_search+(["-lswiftCore"] if add_swift and actual_swift_core else [])
 l=cmd(tag+"-real-sdk-link",[ld,"-dylib","-arch","arm64","-platform_version","ios","15.0",version,"-syslibroot",sdk,"-install_name","@rpath/LabSDKReference.dylib","-undefined","error",obj,*libflags,"-o",dest],45,save=False)
 row.update(link_exit=l["exit"],actual_link_stderr=l["stderr"],link_libraries=libflags)
 if l["exit"]==0 and dest.exists():
  n=nlist(dest.read_bytes(),6)
  row["actual_undefined_reference"]=n["undefined"].get(name)
  row["actual_local_definition"]=n["defined"].get(name)
  row["actual_provider_observed"]=row["actual_undefined_reference"] is not None and row["actual_undefined_reference"]["provider"] is not None
  row["actual_named_local_resolution"]=row["actual_local_definition"] is not None
 else:row["actual_provider_observed"]=False
 return row
def probe_pair(i):
 r={"symbol":missing[i],"native_consumers":refs[missing[i]],"strong_probe":probe(i)}
 if refs[missing[i]]["weak"]:r["weak_probe"]=probe(i,True)
 return r
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:symbols=list(ex.map(probe_pair,range(len(missing))))
# Distinguish actual Apple toolchain archive definitions (not SDK dynamic exports).
toolchain={}
crt_candidate=cmd("apple-clang-runtime-path",[clang,"-target","arm64-apple-ios15.0","-print-file-name=libclang_rt.ios.a"])
archives=[]
p=pathlib.Path(crt_candidate["stdout"].strip()); 
if p.is_file():archives.append((p,"___isPlatformVersionAtLeast"))
for d in swift_dirs:
 p=pathlib.Path(d)/"libswiftCompatibility56.a"
 if p.is_file():archives.append((p,"__swift_FORCE_LOAD_$_swiftCompatibility56"))
for i,(p,name) in enumerate(archives):
 q=cmd("actual-apple-toolchain-archive-symbol-"+str(i),["xcrun","nm","-gUj",p],60,save=False)
 toolchain[name]={"actual_archive_basename":p.name,"actual_archive_sha256":F(p),"nm_exit":q["exit"],"actual_defined_symbol_observed":name in q["stdout"].splitlines(),"not_dynamic_sdk_export":True}
# Actual availability and inline geometry public source: diagnostic only, no new Engine object.
cg=W/"geometry-reference.c";cg.write_text("""#include <CoreGraphics/CoreGraphics.h>
CGAffineTransform lab_make(CGFloat a,CGFloat b,CGFloat c,CGFloat d,CGFloat x,CGFloat y){return CGAffineTransformMake(a,b,c,d,x,y);}
bool lab_size(CGSize a,CGSize b){return CGSizeEqualToSize(a,b);}
bool lab_point(CGPoint a,CGPoint b){return CGPointEqualToPoint(a,b);}
CGPoint lab_apply(CGPoint p,CGAffineTransform x){return CGPointApplyAffineTransform(p,x);}
CGSize lab_apply_size(CGSize s,CGAffineTransform x){return CGSizeApplyAffineTransform(s,x);}
""")
# CoreGraphics C header may not import stdbool.h: use explicit standard header, no compatibility declarations.
cg.write_text("#include <stdbool.h>\n"+cg.read_text())
cgo=W/"geometry-reference.o";cgr=cmd("actual-official-geometry-source-compile",[clang,"-target","arm64-apple-ios15.0","-isysroot",sdk,"-O2","-c",cg,"-o",cgo],60)
geometry={"compile_exit":cgr["exit"]}
if cgr["exit"]==0:geometry["actual_undefined"]=nlist(cgo.read_bytes(),1)["undefined"]
availability={}
for name in ["UIEditMenuInteraction","UIEditMenuConfiguration","UIWindowSceneGeometryPreferencesIOS"]:
 src=W/(name+".m");obj=W/(name+".o")
 for guarded in [False,True]:
  body=("if (@available(iOS 16.0,*)) return ["+name+" class]; return 0;" if guarded else "return ["+name+" class];")
  src.write_text("#import <UIKit/UIKit.h>\nClass lab_reference(void){"+body+"}\n")
  tag=name+("-guarded" if guarded else "-unguarded")
  q=cmd(tag+"-actual-availability",[clang,"-target","arm64-apple-ios15.0","-isysroot",sdk,"-Werror=unguarded-availability","-fno-objc-arc","-c",src,"-o",obj],60)
  rec={"compile_exit":q["exit"],"actual_compiler_diagnostic":q["stderr"]}
  if q["exit"]==0:rec["actual_undefined"]=nlist(obj.read_bytes(),1)["undefined"]
  availability[tag]=rec
write("actual-sdk-63-symbol-provider-facts.json",{"sdk_version":version,"baseline_frameworks":frameworks,"baseline_frameworks_not_present":missing_frameworks,"probe_frameworks":probe_frameworks,"actual_swift_core_search_path_present":actual_swift_core,"toolchain_archive_definitions":toolchain,"symbols":symbols,"geometry_actual_public_compile":geometry,"actual_public_availability":availability,"runtime_availability_proven":False,"no_sdk_files_exported":True})
summary={"engine":ENGINE,"scope":"Official Apple SDK reference only on Mac, unchanged Linux objects; no Mac Engine build, no Linux success claim.","snapshot":snapmeta,"prior_linux_diagnostic":diagmeta,"linux_crt_supplement":crtmeta,"selected_production_slots":3069,"original_test_only_compute_omitted":True,"real_original_archives":6,"support_objects":4,"native_object_canonical_profile_count":2453,"full_links":full,"actual_63_unique_linux_undefined":len(symbols),"actual_strong_reference_probe_provider_count":sum(x["strong_probe"].get("actual_provider_observed",False) for x in symbols),"actual_sdk_used_on_mac":True,"sdk_version":version,"sdk_files_exported":False,"device_runtime_verified":False,"mac_linked_candidate_not_uploaded":True}
write("old3479-mac-reference-summary.json",summary)
print("OLD_MAC_OFFICIAL_REFERENCE",json.dumps({k:v for k,v in summary.items() if k!="full_links"}),flush=True)
