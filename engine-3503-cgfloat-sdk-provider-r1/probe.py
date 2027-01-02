#!/usr/bin/env python3
"""Actual old Linux-stage reference link with official Apple SDK on a standard Mac.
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

# Actual one unresolved strong import from prior genuine Xcode 27.1 SDK probe.
symbol="_$s12CoreGraphics7CGFloatVMn";provider="/usr/lib/swift/libswiftCoreGraphics.dylib"
z,meta=download(18449730809,14575970,"53a8f55bdfd01eace62fc76954a4db4a1db44480a93635cf3be14b5aa0a39d8c",53257517592,"1ab99cb9b3e2e995a479a40908e9402c268aa722")
b=z.read("native-PRODUCT-hybrid-diagnostic.dylib");n=nlist(b,6);assert n["sha256"]=="8ecca2ce00c7da4734078ae9dc56964042fcaf273402983a1d80c7687aff9025" and n["undefined"][symbol]["provider"]==provider and not n["undefined"][symbol]["weak_reference"]
write("exact-candidate-symbol-receipt.json",{"candidate_artifact":meta,"candidate_sha256":n["sha256"],"symbol":symbol,"actual_candidate_import":n["undefined"][symbol],"same_pin_official_normal_extension_independently_measured_by_binary_comparison":{"normal_sha256":"7edde2cb037cba41063dbcb0713b7c092b06d9e4c75341ac16c8d2e728e31619","extension_sha256":"bc621bba42eae12a9c1364b00f090799a934e31213bb33c2de011492074281e3","both_actual_strong_import":provider,"not_sdk_provider_proof":True}})
os.environ.pop("GH_TOKEN",None);os.environ.pop("GITHUB_TOKEN",None)
assert got("host-arch",["uname","-m"])=="arm64"
got("actual-xcode-version",["xcodebuild","-version"]);sdk=got("actual-sdk-path",["xcrun","--sdk","iphoneos","--show-sdk-path"]);v=got("actual-sdk-version",["xcrun","--sdk","iphoneos","--show-sdk-version"])
ld=got("actual-apple-ld",["xcrun","--sdk","iphoneos","--find","ld"]);cc=got("actual-apple-clang",["xcrun","--sdk","iphoneos","--find","clang"]);swift=got("actual-swiftc",["xcrun","--sdk","iphoneos","--find","swiftc"])
ti=json.loads(got("actual-swift-target-info",[swift,"-target","arm64-apple-ios15.0","-sdk",sdk,"-print-target-info"]))
dirs=[]
for p in [*ti["paths"].get("runtimeLibraryImportPaths",[]),*ti["paths"].get("runtimeLibraryPaths",[]),str(pathlib.Path(sdk)/"usr/lib/swift")]:
 if pathlib.Path(p).is_dir() and p not in dirs:dirs.append(p)
paths=[]
for d in dirs:
 for name in ("libswiftCoreGraphics.tbd","libswiftCoreGraphics.dylib","libswiftCoreGraphics.a","libswiftCore.tbd","libswiftFoundation.tbd"):
  p=pathlib.Path(d)/name
  if p.is_file() and p not in paths:paths.append(p)
for name in ("CoreGraphics","Foundation"):
 p=pathlib.Path(sdk)/"System/Library/Frameworks"/(name+".framework")/(name+".tbd")
 if p.is_file() and p not in paths:paths.append(p)
facts=[]
for p in paths:
 row={"path":str(p),"resolved_path":str(p.resolve()),"bytes":p.stat().st_size,"sha256":F(p),"suffix":p.suffix}
 if p.suffix==".tbd":
  text=p.read_text(errors="replace");row["exact_symbol_occurrences"]=text.count(symbol);row["related_CGFloat_metadata_spellings"]=sorted(set(re.findall(r"[_$][A-Za-z0-9_]*CGFloat[A-Za-z0-9_]*",text)))[:40]
  row["mentions_arm64_ios"]="arm64-ios" in text or "arm64e-ios" in text
 else:
  q=cmd("actual-library-nm-"+str(len(facts)),["xcrun","nm","-gUj",p],60,save=False)
  row["actual_nm_exit"]=q["exit"];row["exact_defined_symbol"]=symbol in q["stdout"].splitlines()
 facts.append(row)
write("actual-provider-catalog-facts.json",{"sdk_version":v,"sdk_search_dirs":dirs,"actual_catalog_files":facts,"no_sdk_or_binary_bytes_exported":True})
src=W/"exact-CGFloat-type-descriptor.s";obj=W/"exact-CGFloat-type-descriptor.o"
src.write_text(".section __DATA,__data\n.p2align 3\n.globl _lab_exact_reference\n_lab_exact_reference:\n.quad "+json.dumps(symbol)+"\n")
assert cmd("exact-strong-reference-compile",[cc,"-target","arm64-apple-ios15.0","-isysroot",sdk,"-c",src,"-o",obj])["exit"]==0
base=[ld,"-dylib","-arch","arm64","-platform_version","ios","15.0",v,"-syslibroot",sdk,"-install_name","@rpath/LabSDKReference.dylib","-undefined","error",obj]
probes=[]
def probe(label,flags):
 dest=W/(label+".dylib");r=cmd(label,[*base,*flags,"-o",dest],45)
 fact={"label":label,"flags":[str(x) for x in flags],"exit":r["exit"],"stderr":r["stderr"],"actual_reference":None}
 if r["exit"]==0:
  nn=nlist(dest.read_bytes(),6);fact["actual_reference"]=nn["undefined"].get(symbol);fact["local_definition"]=symbol in nn["defined"]
 probes.append(fact)
for i,d in enumerate(dirs):probe("exact-strong-search-"+str(i),["-L",d,"-lswiftCoreGraphics","-lSystem"])
for i,p in enumerate(paths):
 if p.name.startswith("libswiftCoreGraphics") and p.suffix in (".tbd",".dylib",".a"):probe("exact-strong-absolute-"+str(i),[p,"-lSystem"])
probe("exact-strong-all-actual-swift-foundation",[*[x for d in dirs for x in ("-L",d)],"-lswiftCoreGraphics","-lswiftCore","-lswiftFoundation","-framework","CoreGraphics","-framework","Foundation","-lSystem"])
write("actual-strong-reference-probes.json",probes)
# Source-backed genuine SDK/toolchain reference (no fake Swift metadata body).
src2=W/"CGFloatPublicProbe.swift";src2.write_text("""import CoreGraphics
public struct LabCGFloatHolder {
  public var value: CGFloat
  public init(_ value: CGFloat) { self.value = value }
}
@inline(never) public func labCGFloatType(_ x: CGFloat) -> Any.Type { type(of: x) }
public func labCGFloatMetatype() -> Any.Type { CGFloat.self }
""")
swobj=W/"CGFloatPublicProbe.o";swlib=W/"CGFloatPublicProbe.dylib"
swflags=[swift,"-target","arm64-apple-ios15.0","-sdk",sdk,"-parse-as-library","-module-name","LabCGFloatPublicProbe"]
r=cmd("actual-public-CGFloat-swift-object",swflags+["-emit-object",src2,"-o",swobj],120)
sw={"source_sha256":F(src2),"compile_exit":r["exit"],"link_exit":None}
if r["exit"]==0:
 nn=nlist(swobj.read_bytes(),1);sw["actual_object_CGFloat_undefs"]={k:v for k,v in nn["undefined"].items() if "CGFloat" in k};sw["exact_VM_descriptor_reference_emitted"]=symbol in nn["undefined"]
 l=cmd("actual-public-CGFloat-swift-link",swflags+["-emit-library",src2,"-o",swlib],120);sw["link_exit"]=l["exit"]
 if l["exit"]==0:
  nn=nlist(swlib.read_bytes(),6);sw["actual_linked_CGFloat_imports"]={k:v for k,v in nn["undefined"].items() if "CGFloat" in k};sw["exact_VM_descriptor_provider"]=nn["undefined"].get(symbol)
write("actual-public-CGFloat-source-proof.json",sw)
summary={"sdk_version":v,"symbol":symbol,"expected_provider":provider,"strong_reference_probes_with_actual_resolution":[x for x in probes if x["exit"]==0 and x["actual_reference"]],"actual_public_source_result":sw,"catalog_exact_symbol_count":sum(x.get("exact_symbol_occurrences",0) for x in facts),"candidate_and_official_same_measured_import":True,"no_sdk_or_binaries_uploaded":True,"full_candidate_SDK_966_of_967_result_unchanged_pending_proof":True}
write("CGFloat-provider-diagnostic-summary.json",summary)
print("ACTUAL_CGFLOAT_PROVIDER_DIAGNOSIS",json.dumps(summary),flush=True)
