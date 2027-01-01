#!/usr/bin/env python3
"""Compile exact retained 3.47.9 GN driver rows; no GN regeneration or link."""
import pathlib,sys,hashlib,shlex,json,subprocess,struct,shutil,concurrent.futures,collections,re,tempfile,tarfile
checkout,build,tools,plan,out=map(pathlib.Path,sys.argv[1:])
src=checkout/"engine/src"
rows=json.loads((plan/"ordered-link-object-census.json").read_text())
prefix="obj/flutter/third_party/dart/runtime/vm/"
root=sorted((r for r in rows if r["scope"]=="device-object" and r["target"].startswith(prefix) and "/" not in r["target"][len(prefix):]),key=lambda r:r["target"])
assert len(root)==192
priority=["timeline"]
selected={prefix+"libdart_vm_aotruntime."+name+".o" for name in priority}
desired={r["target"]:r for r in root if r["target"] in selected}
assert desired.keys()==selected and len(desired)==1
assert all(r["rule"]=="cxx" and not r["original_inputs"]["implicit"] and r["original_inputs"]["order_only"]==["phony/flutter/third_party/dart/third_party/perfetto/src/gn/gen_buildflags"] for r in desired.values())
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
 args=actual_row(target,a);r={"target":target,"historical_driver":a,"actual_driver":args,"path_only_rebase":True,"header_ported":True,"canonical_eligible":False}
 source=(build/args[args.index("-c")+1]).resolve()
 dep_root=src/"flutter/third_party/dart"
 assert source.is_relative_to(dep_root/"runtime") and source.is_file()
 rel=source.relative_to(checkout)
 blob=subprocess.check_output(["git","-C",str(dep_root),"rev-parse","HEAD:"+str(source.relative_to(dep_root))],text=True).strip()
 actual=subprocess.check_output(["git","hash-object",str(source)],text=True).strip()
 assert blob==actual=="5d1c6379611972635a708a86438717ec0122e7e1" and source.name=="timeline.cc"
 r.update(source=str(rel),source_blob_sha=blob,source_sha256=sha(source),source_revision="416e33b0ffaef062a60ec966bb8c82ed2b83f128")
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
 assert "_os_log_create" in names and not any("signpost" in n for n in names),names
 definition_names={x.split()[0] for x in r["defined_symbols"] if x.split()}
 expected_provider="__ZN4dart8Timeline31recorder_discards_clock_values_E"
 assert expected_provider in definition_names,definition_names
 r["verified_public_log_import"]="_os_log_create"
 r["underscored_signpost_emission_absent"]=True
 r["verified_clock_provider"]=expected_provider
 # Re-run the exact historical driver with the same physical path.
 # Original raw is staged independently; ensure second output actually created.
 raw.unlink()
 regen_rc,_=run("deterministic_raw_regeneration",args,timeout=180)
 r["raw_regeneration_actual_driver"]=args
 r["raw_regeneration_match"]=False
 if regen_rc==0 and raw.is_file():
    r["raw_regenerated_sha256"]=sha(raw)
    r["raw_regenerated_bytes"]=raw.stat().st_size
    r["raw_regeneration_match"]=r["raw_regenerated_sha256"]==r["raw_sha256"] and r["raw_regenerated_bytes"]==r["raw_bytes"]
 r["raw_lto_link_verified"]=False
 if r["raw_regeneration_match"] and r["raw_kind"]=="llvm-bitcode-ios-arm64-min15":
    # Only this NEW staging raw can be omitted; raw metadata and real replay evidence remain.
    retained.unlink()
    r["raw_retained"]=False
    r["retention_profile"]="native-only-exact-same-environment-raw-regeneration"
    r["status"]="verified-native-only-raw-regeneration-match"
 else:
    # Preserve genuine raw+native if reconstitution did not prove exact.
    r["raw_retained"]=True
    r["retention_profile"]="dual-retention-raw-regeneration-not-proven"
    r["status"]="verified-native-and-raw"
 save();print("VERIFIED_OLDER_REAL_DART_VM_ROOT",target,r["native_sha256"],flush=True)
 return r
def safe_one(item):
 try:return one(item)
 except Exception as e:
    target=item[0];p=out/"logs"/(target+".verification-error.txt")
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(repr(e)+"\n")
    print("VERIFICATION_ERROR",target,repr(e),flush=True)
    return {"target":target,"status":"verification-error","error":repr(e)}
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(safe_one,sorted(commands.items())))
# Admission uses actual compressed paired payload sizes before shared lossless final pack.
# The current group only; all previous artifacts untouched. Preserve both kinds or neither.
budget=1_400_000
admitted=0
for r in sorted(results,key=lambda r:priority.index(r["target"].removeprefix(prefix+"libdart_vm_aotruntime.").removesuffix(".o"))):
    paths=[out/k/r["target"] for k in ("raw","native") if (out/k/r["target"]).is_file()]
    if r["status"] in ("verified-native-and-raw","verified-native-only-raw-regeneration-match"):
        with tempfile.TemporaryDirectory(prefix="provider-size-gate-") as temp:
            p=pathlib.Path(temp); archive=p/"candidate.tar"; compressed=p/"candidate.tar.zst"
            with tarfile.open(archive,"w",format=tarfile.PAX_FORMAT) as tf:
                for x in paths:
                    ti=tarfile.TarInfo(str(x.relative_to(out)));ti.size=x.stat().st_size;ti.mtime=0;ti.uid=ti.gid=0;ti.uname=ti.gname="";ti.mode=0o644
                    with x.open("rb") as data:tf.addfile(ti,data)
            subprocess.run(["zstd","-q","-19","-T2","--check","-f",str(archive),"-o",str(compressed)],check=True,timeout=180)
            n=compressed.stat().st_size
        r["actual_preflight_pair_zstd_bytes"]=n
        if admitted+n<=budget:admitted+=n;continue
        r["status"]="capacity-withheld-native-candidate";r["compressed_pair_admission_budget"]=budget;r["raw_retained"]=False
    for x in paths:
        if x.exists():x.unlink()
counts=dict(collections.Counter(r["status"] for r in results))
total=sum(f.stat().st_size for label in ("raw","native") for f in (out/label).rglob("*.o"))
summary={"engine":"89c39edfdfae2949f6806e4a315c0c08522238b7","source_changed":True,"original_TU_changed":False,"modified_header":"runtime/platform/utils_macos.h","canonical_eligible":False,"all_previous_platform_bin_and_lib_not_recompiled":True,"target_count":len(desired),"native_only_new_objects_policy":True,"prior_artifacts_unchanged":True,"raw_lto_link_verified":False,"priority":priority,"actual_preflight_admitted_pair_zstd_bytes":admitted,"preflight_zstd_budget":budget,"graph_artifact_id":18380045030,"graph_artifact_sha256":"5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e","compiler_revision":"80743bd43fd5b38fedc503308e7a652e23d3ec93","compiler_bin_sha256":sha(tools/"clang"),"counts":counts,"retained_payload_bytes":total,"gn_regenerated":False,"reused_exact_generated_perfetto_config_artifact":18380607173,"perfetto_generated_config_retained":True,"actual_system_framework_link":False,"device_runtime_verified":False,"imports_unresolved":True,"profile":"actual original timeline.cc TU with genuine public os_log_create only, no underscored signpost emission, exact public arithmetic-equivalent source header port; retained raw/native candidate profile, no canonical unchanged identity credit; this is compile proof, not official SDK or framework"}
(out/"dart-timeline-native-only-summary.json").write_text(json.dumps(summary,indent=2)+"\n")
(out/"dart-timeline-native-only-provenance.json").write_text(json.dumps(results,indent=2)+"\n")
print("OLDER_DART_TIMELINE_NATIVE_ONLY_REAL_BATCH",json.dumps(summary),flush=True)
assert admitted<=budget,admitted
assert counts.get("verified-native-and-raw",0)+counts.get("verified-native-only-raw-regeneration-match",0)==len(desired)
