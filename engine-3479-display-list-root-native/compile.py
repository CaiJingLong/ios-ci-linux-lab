#!/usr/bin/env python3
"""Compile exact retained 3.47.9 GN driver rows; no GN regeneration or link."""
import pathlib,sys,hashlib,shlex,json,subprocess,struct,shutil,concurrent.futures,collections,re
checkout,build,tools,plan,out=map(pathlib.Path,sys.argv[1:])
src=checkout/"engine/src"
rows=json.loads((plan/"ordered-link-object-census.json").read_text())
groups={"obj/flutter/display_list":14,"obj/flutter/display_list/benchmarking":4,"obj/flutter/display_list/skia":4}
desired={r["target"]:r for r in rows if r["scope"]=="device-object" and str(pathlib.PurePosixPath(r["target"]).parent) in groups}
assert len(desired)==22 and collections.Counter(str(pathlib.PurePosixPath(t).parent) for t in desired)==groups
assert all(r["rule"]=="cxx" and not r["original_inputs"]["implicit"] and not r["original_inputs"]["validations"] and not r["original_inputs"]["order_only"] for r in desired.values())
actual_gn=(out/"original-display-list-BUILD.gn").read_text()
source_set=actual_gn.split('source_set("display_list") {',1)[1].split('test_fixtures("display_list_fixtures")',1)[0]
assert "testonly" not in source_set
gn_sources=set(re.findall(r'"([^"]+\.cc)"',source_set))
for r in desired.values():
    rel=r["original_inputs"]["explicit"][0].removeprefix("../../flutter/display_list/")
    assert rel in gn_sources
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
 assert a[0]==historical+"/source/engine/src/flutter/buildtools/linux-x64/clang/bin/clang++"
 mapped=[v.replace(historical,work) for v in a]
 assert [v.replace(work,historical) for v in mapped]==a
 assert mapped[0]==str(tools/"clang++")
 assert mapped[mapped.index("-target")+1]=="arm64-apple-ios15.0"
 assert "-stdlib=libc++" in mapped and "-nostdinc++" in mapped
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
 assert source.is_relative_to(src/"flutter/display_list") and str(source.relative_to(src/"flutter/display_list")) in gn_sources and source.is_file() and source.suffix==".cc"
 rel=source.relative_to(checkout)
 blob=subprocess.check_output(["git","-C",str(checkout),"rev-parse","HEAD:"+str(rel)],text=True).strip()
 actual=subprocess.check_output(["git","hash-object",str(source)],text=True).strip()
 assert blob==actual
 r.update(source=str(rel),source_blob_sha=blob,source_sha256=sha(source))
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
 r["status"]="verified-native-and-raw"
 save();print("VERIFIED_ORIGINAL_DISPLAY_LIST_ROOT_NATIVE",target,r["native_sha256"],flush=True)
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
# Failed or unverified targets remain recorded, but no ambiguous payload enters retention.
for r in results:
    if r["status"]!="verified-native-and-raw":
        for kind in ("raw","native"):
            path=out/kind/r["target"]
            if path.exists():path.unlink()
total=sum(f.stat().st_size for label in ("raw","native") for f in (out/label).rglob("*.o"))
# Emit summary even if a high-volume group exceeds its planned uncompressed threshold.
planned_payload_cap=150_000_000
summary={"engine":"89c39edfdfae2949f6806e4a315c0c08522238b7","source_changed":False,"target_count":len(desired),"original_groups":{"root":14,"benchmarking":4,"skia":4},"actual_upstream_gn_target":"//flutter/display_list:display_list","source_set_testonly":False,"all_22_in_production_source_set":True,"benchmarking_note":"4 complexity implementation source files are listed in regular source_set rather than testonly benchmark executable","source_gn_sha256":sha(out/"original-display-list-BUILD.gn"),"generated_inputs_required":False,"separate_impeller_display_list_excluded":True,"shared_pack_helper_commit":"f195f509190f09fc07affea6d035c5784da340b8","graph_artifact_id":18380045030,"graph_artifact_sha256":"5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e","compiler_revision":"80743bd43fd5b38fedc503308e7a652e23d3ec93","compiler_bin_sha256":sha(tools/"clang"),"counts":counts,"retained_payload_bytes":total,"planned_payload_cap":planned_payload_cap,"payload_cap_exceeded":total>planned_payload_cap,"gn_regenerated":False,"actual_system_framework_link":False,"device_runtime_verified":False,"imports_unresolved":True,"profile":"actual original complete TUs, retained raw/native where verified, public compatibility headers with source-backed openat C linkage; this is compile proof, not official SDK or framework"}
# Keep only exact individually attested payloads; no redundant re-archive of the
# original direct link objects in this high-volume stage.
verified={r["target"]:r for r in results if r.get("status")=="verified-native-and-raw"}
order=[r["target"] for r in rows if r["target"] in verified]
assert len(order)==len(verified) and len(set(order))==len(verified)
for t in order:
    r=verified[t]
    assert sha(out/"raw"/t)==r["raw_sha256"] and sha(out/"native"/t)==r["native_sha256"]
summary.update({"verified_original_order":order,"individual_payload_readback_count":len(order),"duplicate_retention_archive_created":False})
(out/"display-list-root-native-summary.json").write_text(json.dumps(summary,indent=2)+"\n")
(out/"display-list-root-native-provenance.json").write_text(json.dumps(results,indent=2)+"\n")
print("OLDER_DISPLAY_LIST_ROOT_NATIVE_REAL_BATCH",json.dumps(summary),flush=True)
assert total<=planned_payload_cap,total
assert counts.get("verified-native-and-raw",0)==len(desired)
