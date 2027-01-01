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

z,meta=download(18417656616,5750784,"01ee9444770595d2318a76a1ce623ade7c9d84007c6a725a515d9762fff13f8c")
write("actual-original-package-zip-receipt.json",meta)
diag,dm=download(18416088333,354474,"ee9cf1d80fdadb9a1cbe5c6ab20aa241a40190e559c1b0c33210d943d3181921")
os.environ.pop("GH_TOKEN",None);os.environ.pop("GITHUB_TOKEN",None)
tdata=z.read("flutter-3.47.9-ios-arm64-linux-source-profile-diagnostic.tar.gz")
assert len(tdata)==5737747 and H(tdata)=="dee16d846278fbbebc9650dd6196309625279d46c7d5b2984af56845593a3121"
root=W/"package";root.mkdir()
with tarfile.open(fileobj=io.BytesIO(tdata),mode="r:gz") as t:
 ms=t.getmembers();assert len(ms)==29 and len({m.name for m in ms})==len(ms)
 mraw=t.extractfile("diagnostic-package-manifest.json").read()
 assert H(mraw)=="9a878ace5b794b35a86ddceada1a07783f4cf028f32801c49f92db1e167894ad"
 m=json.loads(mraw);assert m["engine_revision"]==ENGINE and not m["apple_sdk_used"] and not m["mac_build_used"]
 assert set(m["files"])|{"diagnostic-package-manifest.json"}=={x.name for x in ms}
 for x in ms:
  p=pathlib.PurePosixPath(x.name);assert x.isfile() and not p.is_absolute() and ".." not in p.parts
  b=t.extractfile(x).read()
  if x.name in m["files"]:
   r=m["files"][x.name];assert x.size==len(b)==r["bytes"] and H(b)==r["sha256"] and oct(x.mode)==r["mode"]
  dst=root/x.name;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(b);dst.chmod(x.mode)
framework=root/"Flutter.framework"/"Flutter"
assert F(framework)=="cd95f7da464d5a08b16739f5b9ed3ed0d536fce88cd68dd102aa2b05f837b53c" and framework.stat().st_size==17088168
n=nlist(framework.read_bytes(),6);assert n["install_name"]==["@rpath/Flutter.framework/Flutter"] and len(n["undefined"])==931 and sum(x["weak_reference"] for x in n["undefined"].values())==9
assert all(x["provider"] for x in n["undefined"].values())
r=json.loads(z.read("old-framework-package-receipt.json"));assert r["production_binary_sha256"]==n["sha256"] and r["public_exports_verified"]==57
write("actual-linux-framework-restored.json",{"artifact":meta,"package_tar_sha256":H(tdata),"manifest_sha256":H(mraw),"all_members_verified":len(ms),"framework":n,"source_resource_count":r["source_resource_count"],"linux_framework_unchanged":True})
assert got("host-arch",["uname","-m"])=="arm64"
got("actual-xcode-version",["xcodebuild","-version"])
sdk=got("actual-sdk-path",["xcrun","--sdk","iphoneos","--show-sdk-path"]);version=got("actual-sdk-version",["xcrun","--sdk","iphoneos","--show-sdk-version"])
ld=got("actual-apple-ld",["xcrun","--sdk","iphoneos","--find","ld"]);clang=got("actual-apple-clang",["xcrun","--sdk","iphoneos","--find","clang"]);cmd("actual-ld-version",[ld,"-v"])
cmd("actual-host-virtualization-capability",["sysctl","hw.optional.arm64","kern.hv_support"])
ti=json.loads(got("actual-swift-target-info",["xcrun","--sdk","iphoneos","swiftc","-target","arm64-apple-ios15.0","-sdk",sdk,"-print-target-info"]))
swift_dirs=[]
for d in [*ti["paths"].get("runtimeLibraryImportPaths",[]),*ti["paths"].get("runtimeLibraryPaths",[]),str(pathlib.Path(sdk)/"usr/lib/swift")]:
 if pathlib.Path(d).is_dir() and d not in swift_dirs:swift_dirs.append(d)
swift_core=[str(pathlib.Path(d)/name) for d in swift_dirs for name in ("libswiftCore.tbd","libswiftCore.dylib") if (pathlib.Path(d)/name).is_file()]
# Use only actual verified Swift directories; no SDK files exported.
swift_flags=[x for d in swift_dirs for x in ("-L",d)]
write("actual-swift-core-locations.json",{"swift_dirs":swift_dirs,"actual_swift_core_files_found":swift_core,"explicit_reference_link":True})
base=[ld,"-dylib","-arch","arm64","-platform_version","ios","15.0",version,"-syslibroot",sdk,"-install_name","@rpath/LabSDKReference.dylib","-undefined","error"]
def libs(provider):
 if provider=="/usr/lib/libSystem.B.dylib":return ["-lSystem"]
 if provider=="/usr/lib/libobjc.A.dylib":return ["-lobjc","-lSystem"]
 if provider=="/usr/lib/swift/libswiftCore.dylib":return [*swift_flags,"-lswiftCore","-lSystem"]
 if provider.startswith("/System/Library/Frameworks/"):
  return ["-framework",provider.split("/")[-1],"-lSystem"]
 raise RuntimeError(provider)
# Independently compile exact existing public consumer source on official SDK.
consumer_source=z.read("PublicConsumer.m");assert H(consumer_source)=="722cb4132edf88240b050905c9439c73a4b459a013dd3b56d9d0ea7fc3890db0"
csrc=W/"PublicConsumer.m";csrc.write_bytes(consumer_source);obj=W/"PublicConsumer.o";dest=W/"PublicConsumer.dylib"
cc=cmd("actual-official-public-consumer-compile",[clang,"-target","arm64-apple-ios15.0","-isysroot",sdk,"-F",root,"-fno-objc-arc","-Werror=unguarded-availability","-c",csrc,"-o",obj],120)
consumer={"exact_source_sha256":H(consumer_source),"compile_exit":cc["exit"],"strict_exit":None}
if cc["exit"]==0:
 cn=nlist(obj.read_bytes(),1);consumer["native_object"]=cn
 li=cmd("actual-official-public-consumer-link",base+[obj,"-F",root,"-framework","Flutter","-framework","UIKit","-framework","Foundation","-lobjc","-lSystem",*swift_flags,"-lswiftCore","-o",dest],120)
 consumer["strict_exit"]=li["exit"]
 if li["exit"]==0:
  cn=nlist(dest.read_bytes(),6);consumer["linked_binary"]=cn
  expected=set(z.read("PublicConsumer.undefined.txt").decode().split())
  consumer["all_30_expected_flutter_imports"]=all(cn["undefined"].get(k,{}).get("provider")=="@rpath/Flutter.framework/Flutter" for k in expected if k.startswith(("_Flutter","_OBJC_CLASS_$_Flutter")))
  consumer["actual_flutter_import_count"]=sum(x["provider"]=="@rpath/Flutter.framework/Flutter" for x in cn["undefined"].values())
expected_names=set(z.read("PublicConsumer.undefined.txt").decode().split())
expected_exports={k for k in expected_names if k.startswith(("_Flutter","_OBJC_CLASS_$_Flutter"))}
expected_exports|={k.replace("_OBJC_CLASS_$_","_OBJC_METACLASS_$_") for k in expected_exports if k.startswith("_OBJC_CLASS_$_")}
assert len(expected_exports)==57 and expected_exports<=set(n["defined"])
consumer["verified_all_57_public_framework_exports"]=True
write("actual-public-consumer-proof.json",consumer)
# 931 actual imports grouped by claimed provider. Each fixture emits references not provider implementations.
# Failed groups bisect to individual symbols, retaining exact failure and any weak unresolved ordinal.
from collections import defaultdict
groups=defaultdict(list)
for name,x in sorted(n["undefined"].items()):groups[x["provider"]].append((name,x["weak_reference"]))
def group_tree(provider,items,tag,flags=None):
 flags=libs(provider) if flags is None else flags
 src=W/(tag+".s");o=W/(tag+".o");d=W/(tag+".dylib")
 src.write_text(".section __DATA,__data\n.p2align 3\n.globl _lab_sdk_reference\n_lab_sdk_reference:\n"+"".join((".weak_reference "+json.dumps(name)+"\n" if weak else "")+".quad "+json.dumps(name)+"\n" for name,weak in items))
 cc=cmd(tag+"-compile",[clang,"-target","arm64-apple-ios15.0","-isysroot",sdk,"-c",src,"-o",o],45,save=False)
 if cc["exit"]==0:li=cmd(tag+"-link",base+[o,*flags,"-o",d],45,save=False)
 else:li={"exit":None,"stderr":""}
 if li["exit"]==0:
  nn=nlist(d.read_bytes(),6)
  return [{"symbol":name,"requested_provider":provider,"requested_weak":weak,"compile_exit":0,"link_exit":0,"actual_reference":nn["undefined"].get(name),"local_definition":name in nn["defined"],"exact_provider":nn["undefined"].get(name,{}).get("provider")==provider,"actual_reference_weak":nn["undefined"].get(name,{}).get("weak_reference"),"group_size":len(items)} for name,weak in items]
 if len(items)>1:
  a=len(items)//2
  return group_tree(provider,items[:a],tag+"a",flags)+group_tree(provider,items[a:],tag+"b",flags)
 name,weak=items[0]
 return [{"symbol":name,"requested_provider":provider,"requested_weak":weak,"compile_exit":cc["exit"],"compile_stderr":cc["stderr"],"link_exit":li["exit"],"link_stderr":li["stderr"],"actual_reference":None,"exact_provider":False,"group_size":1}]
def pergroup(pair):
 i,(p,items)=pair
 return group_tree(p,items,"actual-imports-"+str(i))
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:rows=[r for rr in ex.map(pergroup,enumerate(groups.items())) for r in rr]
assert len(rows)==931 and len({r["symbol"] for r in rows})==931
write("actual-931-import-provider-facts.json",rows)
# Prior exact 63 diagnostic probes: evidence after explicit actual SwiftCore search, even
# for names removed from selected final binary. All actual SDK references only.
oldstderr=diag.read("production-without-compute-test.stderr")
assert H(oldstderr)=="863c9f8a2d059e27ade6ac6e0a7ed267d5c6e2b70eb6d1d26ba690f14f73159d"
prior=re.findall(r"undefined symbol: (.+)",oldstderr.decode());assert len(prior)==63 and len(set(prior))==63
all_flags=["-lobjc","-lSystem",*swift_flags,"-lswiftCore"]+[x for p in groups if p.startswith("/System/Library/Frameworks/") for x in ("-framework",p.split("/")[-1])]
# Compile a strong reference for every name; weak checks separately for selected weak refs.
def old_probe(pair):
 i,name=pair
 selected=n["undefined"].get(name)
 assumed=selected["provider"] if selected else "any actual official SDK provider"
 a=group_tree(assumed,[(name,False)],"prior-"+str(i),all_flags)[0]
 a["selected_final_import"]=selected
 if selected and selected["weak_reference"]:a["weak_reference_probe"]=group_tree(assumed,[(name,True)],"prior-weak-"+str(i),all_flags)[0]
 return a
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:priorrows=list(ex.map(old_probe,enumerate(prior)))
write("actual-prior-63-sdk-reference-facts.json",priorrows)
assert F(framework)==n["sha256"]
summary={"scope":"Official Apple SDK static validation of unchanged Linux-built old framework; no Engine rebuild, runtime or signing.","artifact":meta,"framework_sha256":n["sha256"],"actual_apple_sdk_version":version,"public_consumer_compile_exit":consumer["compile_exit"],"public_consumer_strict_link_exit":consumer["strict_exit"],"actual_30_flutter_imports":consumer.get("actual_flutter_import_count"),"actual_expected_30_all_verified":consumer.get("all_30_expected_flutter_imports"),"actual_swift_core_found":bool(swift_core),"actual_import_count":len(rows),"actual_import_provider_matches":sum(x["exact_provider"] for x in rows),"actual_import_strength_matches":sum(x.get("actual_reference_weak")==x["requested_weak"] and x.get("actual_reference") is not None for x in rows),"group_link_success_count":sum(x["link_exit"]==0 for x in rows),"actual_prior_63_strong_provider_observed":sum(bool(x.get("actual_reference",None) and x["actual_reference"].get("provider")) for x in priorrows),"no_mac_engine_build":True,"no_sdk_files_exported":True,"no_runtime_claim":True}
write("old3479-final-framework-apple-sdk-validation-summary.json",summary)
print("FINAL_OLD_FRAMEWORK_APPLE_STATIC_VALIDATION",json.dumps(summary),flush=True)
