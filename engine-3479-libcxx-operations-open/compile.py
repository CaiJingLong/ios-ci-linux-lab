#!/usr/bin/env python3
"""Compile exact retained 3.47.9 GN driver rows; no GN regeneration or link."""
import pathlib,sys,hashlib,shlex,json,subprocess,struct,shutil,concurrent.futures,collections,re
checkout,build,tools,plan,out=map(pathlib.Path,sys.argv[1:6])
group="libcxx-operations-open-retry"
src=checkout/"engine/src"
rows=json.loads((plan/"ordered-link-object-census.json").read_text())
selected=sorted([r for r in rows if r["target"].startswith("obj/flutter/third_party/libcxx/") and r["scope"]=="device-object"],key=lambda r:r["target"])
desired={r["target"]:r for r in selected}
assert len(desired)==54 and all(r["rule"]=="cxx" for r in selected)
prior=json.loads((plan/"prior-libcxx-filesystem3-provenance.json").read_text())
assert len(prior)==3 and {r["target"] for r in prior}<=set(desired)
failed={r["target"] for r in prior if r["status"]=="cabi-suspicious"}
old=next(r for r in prior if r["target"] in failed)
assert old["suspicious_names"]==["__Z4openPKciz"] and old["raw_sha256"]=="51e4a7cac66db036f76ad11ba267215e73370472c1162689ec78810b487e6598" and old["native_sha256"]=="9796b996a5cecc13ae626aea1b559d5a7430c1e4f400ccce397814d34c2ecce8"
assert failed=={"obj/flutter/third_party/libcxx/src/filesystem/libcxx.operations.o"} and sum(r["status"]=="verified-native-and-raw" for r in prior)==2
selected=[r for r in selected if r["target"] in failed]
desired={r["target"]:r for r in selected}
assert all(len(r["original_inputs"]["explicit"])==1 and r["original_inputs"]["explicit"][0].endswith(".cpp") and not r["original_inputs"]["order_only"] for r in selected)
selection="only sole previously incorrect C-linkage open symbol in original filesystem operations, exact original drivers and source bodies"
(out/"selection.json").write_text(json.dumps({"group":group,"selection":selection,"targets":list(desired)},indent=2)+"\n")
commands={}
for line in (plan/"ninja-commands.txt").read_text().splitlines():
 try:a=shlex.split(line)
 except ValueError:continue
 if "-c" not in a or "-o" not in a:continue
 target=a[a.index("-o")+1]
 if target not in desired:continue
 assert target not in commands or commands[target]==a
 commands[target]=a
assert commands.keys()==desired.keys()
historical="/home/runner/work/_temp/engine-3479-pure-linux"
work=str(src.parents[2])
assert (src.parents[2]/"source/engine/src")==src
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def actual_row(target,a):
 driver="clang++"
 assert a[0]==historical+"/source/engine/src/flutter/buildtools/linux-x64/clang/bin/"+driver
 mapped=[v.replace(historical,work) for v in a]
 assert [v.replace(work,historical) for v in mapped]==a
 assert mapped[0]==str(tools/driver)
 assert mapped[mapped.index("-target")+1]=="arm64-apple-ios15.0"
 assert "-stdlib=libc++" in mapped and "-nostdinc++" in mapped and "-D_LIBCPP_BUILDING_LIBRARY" in mapped
 return mapped
def native_meta(p):
 b=p.read_bytes()
 assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==1
 off=32;platforms=[]
 for _ in range(struct.unpack_from("<I",b,16)[0]):
    c,n=struct.unpack_from("<II",b,off);assert n>=8 and off+n<=len(b)
    if c==0x32:platforms.append(struct.unpack_from("<II",b,off+8))
    off+=n
 assert platforms==[(2,0xf0000)],platforms
 return platforms
def one(item):
 target,a=item
 args=actual_row(target,a);r={"target":target,"historical_driver":a,"actual_driver":args,"path_only_rebase":True}
 source=(build/args[args.index("-c")+1]).resolve()
 libcxx=src/"flutter/third_party/libcxx"
 assert source.is_relative_to(libcxx) and source.is_file()
 assert desired[target]["original_inputs"]["explicit"]==[args[args.index("-c")+1]]
 rel=source.relative_to(libcxx)
 blob=subprocess.check_output(["git","-C",str(libcxx),"rev-parse","HEAD:"+str(rel)],text=True).strip()
 actual=subprocess.check_output(["git","hash-object",str(source)],text=True).strip()
 assert blob==actual
 r.update(source=str(rel),source_repository="https://llvm.googlesource.com/llvm-project/libcxx",source_revision="bd557f6f764d1e40b62528a13b124ce740624f8f",source_blob_sha=blob,source_sha256=sha(source))
 logs=out/"logs"/(target+".json")
 logs.parent.mkdir(parents=True,exist_ok=True)
 def save():logs.write_text(json.dumps(r,indent=2)+"\n")
 def run(label,argv,cwd=build,timeout=180):
    try:q=subprocess.run(argv,cwd=cwd,text=True,capture_output=True,timeout=timeout)
    except subprocess.TimeoutExpired as e:
        data=(e.stderr or b"").decode(errors="replace") if isinstance(e.stderr,bytes) else (e.stderr or "")
        r[label+"_exit"]=124;r[label+"_log"]=data+"\nTIMEOUT";return 124,""
    data=q.stdout+q.stderr;r[label+"_exit"]=q.returncode;r[label+"_log"]=data
    return q.returncode,data
 rc,driver=run("cc1-proof",args+["-###"],timeout=30)
 if rc:r["status"]="driver-failed";save();return r
 cc=[shlex.split(l) for l in driver.splitlines() if '"-cc1"' in l or '"-cc1as"' in l]
 assert cc and all(x[x.index("-triple")+1]=="arm64-apple-ios15.0.0" for x in cc),cc
 assert len(cc)==1 and "-cc1" in cc[0]
 r["effective_cc1"]=cc[0]
 raw=build/target;raw.parent.mkdir(parents=True,exist_ok=True)
 rc,_=run("compile",args)
 if rc or not raw.is_file():
    r["status"]="source-compile-failed";save();print("FAILED_SOURCE",target,flush=True);return r
 retained=out/"raw"/target;retained.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(raw,retained)
 r["raw_sha256"]=sha(retained);r["raw_bytes"]=retained.stat().st_size
 native=out/"native"/target;native.parent.mkdir(parents=True,exist_ok=True)
 if raw.read_bytes()[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"):
    ir=raw.with_suffix(".ll")
    rc,_=run("ir-attestation",[str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(raw),"-o",str(ir)])
    if rc or not ir.is_file() or 'target triple = "arm64-apple-ios15.0.0"' not in ir.open().read(8192):
      r["status"]="raw-target-check-failed";retained.unlink();save();return r
    ir.unlink();r["raw_kind"]="llvm-bitcode-ios-arm64-min15"
    lower=[str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(retained),"-o",str(native)]
    r["native_lower_command"]=lower
    rc,_=run("native-lower",lower)
    if rc:r["status"]="verified-ir-only";save();print("VERIFIED_IR_ONLY",target,flush=True);return r
 else:
    native_meta(retained);r["raw_kind"]="macho-ios-arm64-min15";shutil.copyfile(retained,native)
    r["native_is_original_driver_output"]=True;r["raw_native_same_bytes"]=True
 r["native_platform"]=native_meta(native);r["native_sha256"]=sha(native);r["native_bytes"]=native.stat().st_size
 for name,flag in (("defined","--defined-only"),("undefined","--undefined-only")):
    data=subprocess.check_output([str(tools/"llvm-nm"),"--extern-only",flag,"--format=posix",str(native)],text=True)
    r[name+"_symbols"]=data.splitlines()
 names={x.split()[0] for x in r["undefined_symbols"] if x.split()}
 # Do not credit a known incorrect language-linkage object as a verified native provider.
 if target.endswith("fml.file_posix.o"):
    assert "_openat" in names and "__Z6openatiPKciz" not in names,names
 suspicious=[]
 for name in names:
    m=re.match(r"__Z([0-9]+)(.*)",name)
    if m and m.group(2)[:int(m.group(1))] in {"openat","open","close","gettimeofday","fstat","faccessat","mkdirat","renameat"}:suspicious.append(name)
 if suspicious:
    r["status"]="cabi-suspicious";r["suspicious_names"]=suspicious;save();return r
 assert r["source_blob_sha"]==old["source_blob_sha"] and r["source_sha256"]==old["source_sha256"]
 assert r["historical_driver"]==old["historical_driver"] and r["effective_cc1"]==old["effective_cc1"]
 assert set(r["defined_symbols"])==set(old["defined_symbols"])
 old_names={x.split()[0] for x in old["undefined_symbols"] if x.split()}
 assert old_names-names=={"__Z4openPKciz"} and names-old_names=={"_open"},(old_names-names,names-old_names)
 r["undefined_before_after"]={"removed":list(old_names-names),"added":list(names-old_names)}
 r["previous_native_sha256"]=old["native_sha256"];r["previous_raw_sha256"]=old["raw_sha256"]
 r["status"]="verified-native-and-raw"
 save();print("VERIFIED_ORIGINAL_LIBCXX",target,r["native_sha256"],flush=True)
 return r
def safe_one(item):
 try:return one(item)
 except Exception as e:
    target=item[0];p=out/"logs"/(target+".verification-error.txt")
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(repr(e)+"\n")
    print("VERIFICATION_ERROR",target,repr(e),flush=True)
    return {"target":target,"status":"verification-error","error":repr(e)}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(safe_one,sorted(commands.items())))
# Keep the physical retained payload under the requested 180 MB hard ceiling.
# The exact SHA/driver verification record remains for any payload not retained.
cap=180_000_000
total=0
for r in results:
 files=[p for label in ("raw","native") if (p:=out/label/r["target"]).exists()]
 size=sum(p.stat().st_size for p in files)
 if total + size > cap:
    for p in files:p.unlink()
    r["payload_retained"]=False
    r["status_before_retention_cap"]=r["status"]
    r["status"]="verified-but-not-retained-cap" if r["status"].startswith("verified-") else r["status"]
 else:
    total+=size
    r["payload_retained"]=bool(files)
counts=dict(collections.Counter(r["status"] for r in results))
assert total==sum(f.stat().st_size for label in ("raw","native") for f in (out/label).rglob("*.o"))<=cap
summary={"engine":"89c39edfdfae2949f6806e4a315c0c08522238b7","source_changed":False,"libcxx_source_revision":"bd557f6f764d1e40b62528a13b124ce740624f8f","group":group,"selection":selection,"total_original_libcxx_targets":54,"target_count":len(desired),"graph_artifact_id":18380045030,"graph_artifact_sha256":"5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e","compiler_revision":"80743bd43fd5b38fedc503308e7a652e23d3ec93","compiler_bin_sha256":sha(tools/"clang"),"counts":counts,"retained_payload_bytes":total,"gn_regenerated":False,"actual_system_framework_link":False,"device_runtime_verified":False,"imports_unresolved":True,"profile":"historical original source commands, exact old DEPS, public XNU open C linkage exact symbol delta plus prior source-backed Darwin stat mode macros fchmod/fchmodat and public copyfile opaque ABI, exact statvfs fields and types, prior wide locale declarations, exact previous ARM64 LP64 rwlock and gettimeofday C declarations tested against public ABI; base compatibility headers and openat C linkage; no Apple SDK, no link/runtime"}
(out/"libcxx-summary.json").write_text(json.dumps(summary,indent=2)+"\n")
(out/"libcxx-provenance.json").write_text(json.dumps(results,indent=2)+"\n")
print("OLDER_LIBCXX_DISJOINT_REAL_BATCH",json.dumps(summary),flush=True)
assert counts.get("verified-native-and-raw",0)==len(desired)
