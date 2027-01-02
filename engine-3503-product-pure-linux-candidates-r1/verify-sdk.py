#!/usr/bin/env python3
"""Actual pure-Linux stage reference link with official Apple SDK on a standard Mac.
No engine compilation, no SDK transfer, no published linked Mac binary."""
import base64,collections,concurrent.futures,hashlib,io,json,os,pathlib,re,shlex,shutil,struct,subprocess,sys,tarfile,zipfile,urllib.request
W,O=map(pathlib.Path,sys.argv[1:]);W.mkdir(parents=True,exist_ok=True);O.mkdir(parents=True,exist_ok=True)
REPO="CaiJingLong/ios-ci-linux-lab";ENGINE="95122026668d749d712dbdb069255e7385e5029f"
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

z,meta=download(18452412813,7569884,"30334f786adb6844c52fa5423c3bc291822f527749bc5f8dde8e8e5ebd320350",53265928285,"de6d84993e269b5079d1f3e46008ca6efc3d5081")
write("actual-final-native-artifact-receipt.json",meta)
native=z.read("native-PRODUCT-pure-linux-diagnostic.dylib");assert H(native)=="ac1655f69c661e9b468ef26912249a548aebacaeb98b6dcd535d2739eb6f0fe9" and len(native)==17586744
lp=json.loads(z.read("native-link-receipt.json"));fp=json.loads(z.read("native-feature-proof/result.json"));assert lp["static_product_gate"] and lp["exit"]==0 and lp["sha256"]==fp["candidate_sha256"]==H(native) and fp["exact_bytes_equal"]
def public(name,size,digest):
 u="https://github.com/"+REPO+"/releases/download/lab-engine-v3.50.3-hybrid-framework-r1/"+name
 p=W/name;subprocess.run(["curl","-fLsS","--retry","2","--max-time","180",u,"-o",p],check=True);b=p.read_bytes();assert len(b)==size and H(b)==digest;return b
tdata=public("hybrid-flutter-3.50.3-ios-arm64-typed-shader-ax-v3-diagnostic.tar.gz",6400615,"5ad3311f9555bca78375bdbbf6dddc2b87ae254dc599aca409c67cc99a6056fe")
prior=json.loads(public("diagnostic-static-gate.json",557874,"fe00149654835625bf400c224b285828e768bcb5ba5125bb78357b0438cc647e"))
root=W/"package";root.mkdir()
with tarfile.open(fileobj=io.BytesIO(tdata),mode="r:gz") as t:
 m=json.load(t.extractfile("diagnostic-package-manifest.json"));assert m["engine_revision"]==ENGINE
 restored=[]
 for x in t.getmembers():
  if not x.isfile() or not x.name.startswith("Flutter.framework/"):continue
  p=pathlib.PurePosixPath(x.name);assert not p.is_absolute() and ".." not in p.parts
  b=t.extractfile(x).read();r=m["files"][x.name];assert H(b)==r["sha256"] and len(b)==r["bytes"] and oct(x.mode)==r["mode"]
  dst=root/x.name;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(native if x.name=="Flutter.framework/Flutter" else b);dst.chmod(x.mode);restored.append(x.name)
 assert len(restored)==24 and set(restored)=={'Flutter.framework/'+k for k in prior['source_resource_sha256']}|{'Flutter.framework/Info.plist','Flutter.framework/Flutter'}
 assert all(F(root/'Flutter.framework'/k)==h for k,h in prior['source_resource_sha256'].items())
framework=root/"Flutter.framework"/"Flutter";assert F(framework)==H(native)
n=nlist(native,6);assert n["install_name"]==["@rpath/Flutter.framework/Flutter"] and len(n["undefined"])==924 and all(x["provider"] for x in n["undefined"].values())
original=json.loads(z.read("native-actual-macho.json"));assert {k:v["provider"] for k,v in n["undefined"].items()}==original["imports"]
write("actual-final-framework-restored.json",{"artifact":meta,"prior_package_sha256":H(tdata),"current_framework_sha256":H(native),"exact_source_resources_unchanged":22,"generated_Info_plist_unchanged":True,"actual_framework_imports":n["undefined"],"linux_candidate_not_rebuilt":True})
os.environ.pop("GH_TOKEN",None);os.environ.pop("GITHUB_TOKEN",None)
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
 if provider.startswith("/usr/lib/swift/libswift") and provider.endswith(".dylib"):return [*swift_flags,"-l"+pathlib.Path(provider).name[3:-6],"-lSystem"]
 if provider.startswith("/System/Library/Frameworks/"):
  return ["-framework",provider.split("/")[-1],"-lSystem"]
 raise RuntimeError(provider)
# Genuine previous public header consumer class/global ABI set, reconstructed
# from actual existing linked consumer's verified import names.
expected={k for k,v in prior["consumer_linked_binary"]["actual_imports"].items() if v["provider"]=="@rpath/Flutter.framework/Flutter"};assert len(expected)==30
expected_exports=expected|{k.replace("_OBJC_CLASS_$_","_OBJC_METACLASS_$_") for k in expected if k.startswith("_OBJC_CLASS_$_")};assert len(expected_exports)==57 and expected_exports<=set(original["exports"])
classes=sorted(k.split("$_",1)[1] for k in expected if k.startswith("_OBJC_CLASS_$_"));globals_=sorted(k[1:] for k in expected if not k.startswith("_OBJC_"))
src='#import <Flutter/Flutter.h>\n'+'const void *FlutterPureLinuxPublicProbe(unsigned i) { switch(i) {\n'
for i,k in enumerate(classes):src+=f' case {i}: return (const void *)[{k} class];\n'
for i,k in enumerate(globals_,len(classes)):src+=f' case {i}: return (const void *){k};\n'
src+=' default: return 0; }}\n'
src+='FlutterEngine *FlutterPureLinuxEngineProbe(NSString *name) { FlutterEngine *engine=[[FlutterEngine alloc] initWithName:name]; [engine run]; return engine; }\n'
src+='FlutterMethodChannel *FlutterPureLinuxChannelProbe(NSString *name, FlutterEngine *engine) { return [FlutterMethodChannel methodChannelWithName:name binaryMessenger:engine.binaryMessenger]; }\n'
csrc=W/"PublicConsumer.m";csrc.write_text(src);obj=W/"PublicConsumer.o";dest=W/"PublicConsumer.dylib"
cc=cmd("actual-official-public-consumer-compile",[clang,"-target","arm64-apple-ios15.0","-isysroot",sdk,"-F",root,"-fno-objc-arc","-fblocks","-Werror=unguarded-availability","-c",csrc,"-o",obj],120)
consumer={"exact_source_sha256":H(src.encode()),"compile_exit":cc["exit"],"strict_exit":None,"verified_all_57_public_framework_exports":True}
if cc["exit"]==0:
 cn=nlist(obj.read_bytes(),1);consumer["native_object"]=cn
 li=cmd("actual-official-public-consumer-link",base+[obj,"-F",root,"-framework","Flutter","-framework","UIKit","-framework","Foundation","-lobjc","-lSystem",*swift_flags,"-lswiftCore","-o",dest],120)
 consumer["strict_exit"]=li["exit"]
 if li["exit"]==0:
  cn=nlist(dest.read_bytes(),6);consumer["linked_binary"]=cn
  consumer["all_30_expected_flutter_imports"]=all(cn["undefined"].get(k,{}).get("provider")=="@rpath/Flutter.framework/Flutter" for k in expected)
  consumer["actual_flutter_import_count"]=sum(x["provider"]=="@rpath/Flutter.framework/Flutter" for x in cn["undefined"].values())
write("actual-public-consumer-proof.json",consumer)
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
assert len(rows)==924 and len({r["symbol"] for r in rows})==924
write("actual-924-import-provider-facts.json",rows)
assert F(framework)==H(native)
summary={"scope":"Actual Xcode official iPhoneOS SDK static verification of unchanged Linux-linked PRODUCT pure-Linux native Framework; no Mac Engine compilation, no SDK or binary export, no device runtime.","artifact":meta,"framework_sha256":H(native),"actual_apple_sdk_version":version,"public_consumer_compile_exit":consumer["compile_exit"],"public_consumer_strict_link_exit":consumer["strict_exit"],"actual_30_flutter_imports":consumer.get("actual_flutter_import_count"),"actual_30_all_verified":consumer.get("all_30_expected_flutter_imports"),"actual_import_count":len(rows),"actual_import_provider_matches":sum(x["exact_provider"] for x in rows),"actual_import_strength_matches":sum(x.get("actual_reference_weak")==x["requested_weak"] for x in rows),"actual_unmatched_imports":[x for x in rows if not x["exact_provider"] or x.get("actual_reference_weak")!=x["requested_weak"]],"actual_swift_core_found":bool(swift_core),"sdk_files_exported":False,"mac_engine_recompiled":False,"device_runtime_verified":False}
write("current-product-native-official-sdk-summary.json",summary)
print("CURRENT_PRODUCT_NATIVE_OFFICIAL_SDK",json.dumps({k:v for k,v in summary.items() if k!="actual_unmatched_imports"}),flush=True)
assert summary["public_consumer_compile_exit"]==summary["public_consumer_strict_link_exit"]==0 and summary["actual_30_all_verified"] and summary["actual_import_provider_matches"]==summary["actual_import_strength_matches"]==924
