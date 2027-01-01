#!/usr/bin/env python3
"""Compile exact retained 3.47.9 GN driver rows; no GN regeneration or link."""
import pathlib,sys,hashlib,shlex,json,subprocess,struct,shutil,concurrent.futures,collections,re
checkout,build,tools,plan,out=map(pathlib.Path,sys.argv[1:])
src=checkout/"engine/src"
rows=json.loads((plan/"ordered-link-object-census.json").read_text())
version_target="obj/BUILD_DIR/gen/flutter/third_party/dart/runtime/libdart_aotruntime.version.o"
desired={r["target"]:r for r in rows if r["scope"]=="device-object" and (r["target"].startswith("obj/flutter/third_party/expat/expat/lib/") or r["target"].startswith("obj/flutter/third_party/wuffs/release/c/") or r["target"]=="obj/flutter/third_party/dart/runtime/include/dart_api.dart_api_dl.o" or r["target"]==version_target)}
assert len(desired)==6
ledger=json.loads((plan/"prior-v7-ledger.json").read_text());missing={r["target"] for r in ledger if r["status"]=="missing"}
assert set(desired)<=missing and len(ledger)==3070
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
 assert a[0] in (historical+"/source/engine/src/flutter/buildtools/linux-x64/clang/bin/clang++",historical+"/source/engine/src/flutter/buildtools/linux-x64/clang/bin/clang")
 mapped=[v.replace(historical,work) for v in a]
 assert [v.replace(work,historical) for v in mapped]==a
 assert mapped[0] in (str(tools/"clang++"),str(tools/"clang"))
 assert mapped[mapped.index("-target")+1]=="arm64-apple-ios15.0"
 if mapped[0].endswith("clang++"):assert "-stdlib=libc++" in mapped and "-nostdinc++" in mapped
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
 if target==version_target:
    assert source==build/"gen/flutter/third_party/dart/runtime/version.cc"
    receipt=json.loads((out/"dart-version-generation-receipt.json").read_text())
    assert sha(source)==receipt["generated_source_sha256"] and receipt["independent_snapshot_hash_match"]
    r.update(source=str(source.relative_to(build)),source_sha256=sha(source),generated_source=True,generator_receipt_sha256=sha(out/"dart-version-generation-receipt.json"),source_template_git_blob=receipt["source_template_git_blob"],canonical_eligible_generated=True)
 else:
    dep_root=next(src/("flutter/third_party/"+n) for n in ("dart","expat","wuffs") if source.is_relative_to(src/("flutter/third_party/"+n)))
    assert source.is_file()
    blob=subprocess.check_output(["git","-C",str(dep_root),"rev-parse","HEAD:"+str(source.relative_to(dep_root))],text=True).strip()
    actual=subprocess.check_output(["git","hash-object",str(source)],text=True).strip()
    assert blob==actual
    r.update(source=str(source.relative_to(checkout)),source_blob_sha=blob,source_sha256=sha(source),source_repo_revision=subprocess.check_output(["git","-C",str(dep_root),"rev-parse","HEAD"],text=True).strip(),canonical_eligible=True)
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
 cc=[shlex.split(l) for l in driver.splitlines() if '"-cc1"' in l]
 assert len(cc)==1 and cc[0][cc[0].index("-triple")+1]=="arm64-apple-ios15.0.0",cc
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
    if rc or not ir.is_file() or 'target triple = "arm64-apple-ios15.0.0"' not in ir.read_text():
      r["status"]="raw-target-check-failed";retained.unlink();save();return r
    ir.unlink();r["raw_kind"]="llvm-bitcode-ios-arm64-min15"
    lower=[str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(retained),"-o",str(native)]
    r["native_lower_command"]=lower
    rc,_=run("native-lower",lower)
    if rc:r["status"]="verified-ir-only";save();print("VERIFIED_IR_ONLY",target,flush=True);return r
 else:
    native_meta(retained);r["raw_kind"]="macho-ios-arm64-min15";shutil.copyfile(retained,native)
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
 r["status"]="verified-native-and-raw" if target!=version_target else "verified-generated-version-native-and-raw"
 save();print("VERIFIED_ORIGINAL_DART_PLATFORM_BIN",target,r["native_sha256"],flush=True)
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
counts=dict(collections.Counter(r["status"] for r in results))
total=sum(f.stat().st_size for label in ("raw","native") for f in (out/label).rglob("*.o"))
assert total<=120_000_000,total
summary={"engine":"89c39edfdfae2949f6806e4a315c0c08522238b7","source_changed":False,"generated_version_credit_separate":True,"target_count":len(desired),"graph_artifact_id":18380045030,"graph_artifact_sha256":"5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e","compiler_revision":"80743bd43fd5b38fedc503308e7a652e23d3ec93","compiler_bin_sha256":sha(tools/"clang"),"counts":counts,"retained_payload_bytes":total,"gn_regenerated":False,"actual_system_framework_link":False,"device_runtime_verified":False,"imports_unresolved":True,"profile":"five original C TUs and independently generated exact older Dart version source separately; retained raw/native, no final link or device"}
(out/"small-runtime-closure6-summary.json").write_text(json.dumps(summary,indent=2)+"\n")
(out/"small-runtime-closure6-provenance.json").write_text(json.dumps(results,indent=2)+"\n")
print("OLDER_SMALL_RUNTIME_CLOSURE6",json.dumps(summary),flush=True)
assert counts.get("verified-native-and-raw",0)+counts.get("verified-generated-version-native-and-raw",0)==len(desired)
