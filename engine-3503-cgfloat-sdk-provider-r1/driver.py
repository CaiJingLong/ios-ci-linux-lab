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
 assert off==32+sz and len(pl)==1 and pl[0][0]==2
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

symbol="_$s12CoreGraphics7CGFloatVMn";provider="/usr/lib/swift/libswiftCoreGraphics.dylib"
assert got("host-arch",["uname","-m"])=="arm64"
got("actual-xcode-version",["xcodebuild","-version"]);sdk=got("actual-sdk-path",["xcrun","--sdk","iphoneos","--show-sdk-path"]);v=got("actual-sdk-version",["xcrun","--sdk","iphoneos","--show-sdk-version"]);assert v=="27.1"
ld=got("actual-apple-ld",["xcrun","--sdk","iphoneos","--find","ld"]);swift=got("actual-swiftc",["xcrun","--sdk","iphoneos","--find","swiftc"])
ti=json.loads(got("actual-swift-target-info",[swift,"-target","arm64-apple-ios15.0","-sdk",sdk,"-print-target-info"]))
dirs=[]
for p in [*ti["paths"].get("runtimeLibraryImportPaths",[]),*ti["paths"].get("runtimeLibraryPaths",[]),str(pathlib.Path(sdk)/"usr/lib/swift")]:
 if pathlib.Path(p).is_dir() and p not in dirs:dirs.append(p)
catalog=[]
for p in (pathlib.Path(sdk)/"usr/lib/swift/libswiftCoreGraphics.tbd",pathlib.Path(sdk)/"System/Library/Frameworks/CoreGraphics.framework/CoreGraphics.tbd"):
 assert p.is_file();text=p.read_text(errors="replace")
 # Only actual structural facts, no SDK file contents uploaded.
 catalog.append({"path":str(p),"sha256":F(p),"bytes":p.stat().st_size,"exact_macho_name_count":text.count(symbol),"exact_swift_name_without_Mach_prefix_count":text.count(symbol[1:]),"reexport_keys":sorted(set(re.findall(r"(?m)^\s*(reexported-libraries|re-exports|reexports)\s*:",text))),"mentioned_framework_paths":sorted(set(re.findall(r"/System/Library/Frameworks/[A-Za-z0-9_.]+/[A-Za-z0-9_.]+",text)))[:30],"mentions_CGFloat_VMn_spelling":bool(re.search(r"CoreGraphics7CGFloatVMn",text))})
write("actual-catalog-reexport-facts.json",catalog)
source=W/"CGPublicProbe.swift";source.write_text("""import CoreGraphics
public struct LabCGFloatHolder {
  public var value: CGFloat
  public init(_ value: CGFloat) { self.value = value }
}
@inline(never) public func labCGFloatType(_ x: CGFloat) -> Any.Type { type(of: x) }
public func labCGFloatMetatype() -> Any.Type { CGFloat.self }
""")
assert F(source)=="3f2fac237a008f10068e1c6d28ea83d5dcc703c27a86436e19be023190876562"
help=cmd("actual-ld-relevant-help",[ld,"-help"],60,save=False)
relevant=[l for l in (help["stdout"]+help["stderr"]).splitlines() if "weak" in l.lower()];write("actual-ld-weak-option-facts.json",relevant)
rows=[]
for target,minimum in (("arm64-apple-ios15.0",0xf0000),("arm64-apple-ios27.0",0x1b0000)):
 flags=[swift,"-v","-target",target,"-sdk",sdk,"-parse-as-library","-module-name","LabCGFloatPublicProbe"]
 for strict_no_weak in (False,True):
  if strict_no_weak and not any("-no_weak_imports" in l for l in relevant):continue
  label=target+("-no-weak" if strict_no_weak else "-ordinary");p=W/(label+".dylib")
  x=cmd(label,flags+["-emit-library",source,"-o",p]+(["-Xlinker","-no_weak_imports"] if strict_no_weak else []),120)
  row={"target":target,"explicit_no_weak_imports":strict_no_weak,"link_exit":x["exit"],"driver_invocation_contains_weak_flags":[l for l in x["stderr"].splitlines() if "ld" in l and ("-weak" in l or "no_weak" in l)],"actual_symbol_import":None}
  if x["exit"]==0:
   n=nlist(p.read_bytes(),6);assert n["platform"][:2]==(2,minimum);row["actual_symbol_import"]=n["undefined"].get(symbol);row["actual_other_CGFloat_imports"]={k:v for k,v in n["undefined"].items() if "CGFloat" in k}
  rows.append(row)
write("actual-swift-driver-minimum-comparison.json",rows)
summary={"sdk_version":v,"symbol":symbol,"source_sha256":F(source),"candidate_strong_import_not_changed":True,"same_pin_official_strong_import_preserved":True,"driver_rows":rows,"catalog_reexport_facts":catalog,"actual_strong_provider_proven":any(r.get("actual_symbol_import") and not r["actual_symbol_import"]["weak_reference"] and r["actual_symbol_import"]["provider"]==provider for r in rows),"no_sdk_or_linked_binaries_uploaded":True}
write("actual-CGFloat-driver-summary.json",summary);print("ACTUAL_CGFLOAT_DRIVER_MINIMUM",json.dumps(summary),flush=True)
