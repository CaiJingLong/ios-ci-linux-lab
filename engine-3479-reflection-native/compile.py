#!/usr/bin/env python3
"""Compile exact 68 generated reflection C++ rows from the 3.47.9 GN graph; no shader library, GN regeneration or system link."""
import pathlib,sys,hashlib,shlex,json,subprocess,struct,shutil,concurrent.futures,collections,re
checkout,build,tools,plan,out=map(pathlib.Path,sys.argv[1:])
src=checkout/"engine/src"
rows=json.loads((plan/"ordered-link-object-census.json").read_text())
desired={r["target"]:r for r in rows if r["scope"]=="device-object" and r["rule"]=="cxx" and r["target"].startswith("obj/BUILD_DIR/gen/flutter/impeller/") and "/reflect_mtl_" in r["target"] and len(r["original_inputs"]["explicit"])==1 and re.search(r"\.(vert|frag|comp)\.cc$",r["original_inputs"]["explicit"][0])}
assert len(desired)==68
generated=json.loads((out/"generated-reflection-inputs.json").read_text())
assert generated["engine"]=="89c39edfdfae2949f6806e4a315c0c08522238b7"
by_source={r["source_path"]:r for r in generated["rows"]}
assert len(by_source)==68
assert set(by_source)=={r["original_inputs"]["explicit"][0] for r in desired.values()}
assert collections.Counter(x["group"] for x in by_source.values())=={"shaders/entity.metallib":59,"shaders/modern.metallib":4,"shaders/framebuffer_blend.metallib":2,"shaders/compute.metallib":3}
assert all(not r["original_inputs"]["implicit"] and len(r["original_inputs"]["order_only"])==1 and not r["original_inputs"]["validations"] for r in desired.values())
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
 source_rel=args[args.index("-c")+1]
 assert source_rel==desired[target]["original_inputs"]["explicit"][0] and source.is_relative_to(build/"gen/flutter/impeller") and source.is_file()
 record=by_source[source_rel]
 assert sha(source)==record["source_sha256"]
 header=build/record["header_path"];assert header.is_file() and sha(header)==record["header_sha256"]
 cc=source.read_text()
 cls=re.search(r"using Shader = (\w+);",cc);assert cls
 names=re.findall(r"ShaderMetadata Shader::(kMetadata\w+)\s*=",cc)
 assert len(set(names))==len(names)
 expected={"__ZN8impeller"+str(len(cls.group(1)))+cls.group(1)+str(len(n))+n+"E" for n in names}
 r.update(source=source_rel,source_sha256=sha(source),header=record["header_path"],header_sha256=record["header_sha256"],group=record["group"],production=record["group"]!="shaders/compute.metallib",generator_artifact_id=18379513942,source_shader_entrypoint=record["entrypoint"],source_shader_sha256=record["source_shader_sha256"],generated_spirv_sha256=record["spirv_sha256"],generated_msl_sha256=record["msl_sha256"],generated_reflection_sha256=record["reflection_sha256"],expected_metadata_symbols=sorted(expected),source_static_assert_count=cc.count("static_assert("),intentionally_empty_metadata=not expected)
 assert bool(expected) or source_rel.endswith("/clip.frag.cc")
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
 defined={x.split()[0] for x in r["defined_symbols"] if x.split()}
 assert expected<=defined,(target,sorted(expected-defined))
 actual_meta={n for n in defined if "kMetadata" in n and ("8impeller"+str(len(cls.group(1)))+cls.group(1)) in n}
 assert actual_meta==expected,(target,actual_meta,expected)
 r["actual_metadata_symbols"]=sorted(actual_meta)
 names={x.split()[0] for x in r["undefined_symbols"] if x.split()}
 # Do not credit a known incorrect language-linkage object as a verified native provider.
 if target.endswith("fml.file_posix.o"):
    assert "_openat" in names and "__Z6openatiPKciz" not in names,names
 suspicious=[]
 for name in names:
    m=re.match(r"__Z([0-9]+)(.*)",name)
    if m and m.group(2)[:int(m.group(1))] in {"openat","open","close","gettimeofday","fstat","faccessat","mkdirat","renameat"}:suspicious.append(name)
 if suspicious:
    r["status"]="cabi-suspicious";r["suspicious_names"]=suspicious;retained.unlink(missing_ok=True);native.unlink(missing_ok=True);save();return r
 r["status"]="verified-native-and-raw"
 save();print("VERIFIED_ORIGINAL_REFLECTION",target,r["native_sha256"],flush=True)
 return r
def safe_one(item):
 try:return one(item)
 except Exception as e:
    target=item[0];p=out/"logs"/(target+".verification-error.txt")
    for label in ("raw","native"):(out/label/target).unlink(missing_ok=True)
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(repr(e)+"\n")
    print("VERIFICATION_ERROR",target,repr(e),flush=True)
    return {"target":target,"status":"verification-error","error":repr(e)}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(safe_one,sorted(commands.items())))
counts=dict(collections.Counter(r["status"] for r in results))
total=sum(f.stat().st_size for label in ("raw","native") for f in (out/label).rglob("*.o"))
assert total<=85_000_000,total
verified={r["target"]:r for r in results if r.get("status")=="verified-native-and-raw"}
order=[r["target"] for r in rows if r["target"] in verified]
assert len(order)==len(verified)==len(set(order))
production=[t for t in order if verified[t]["production"]];tests=[t for t in order if not verified[t]["production"]]
summary={"engine":"89c39edfdfae2949f6806e4a315c0c08522238b7","source_changed":False,"target_count":len(desired),"original_group_counts":{"entity":59,"modern":4,"framebuffer":2,"compute_test":3},"graph_artifact_id":18380045030,"graph_artifact_sha256":"5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e","generator_artifact_id":18379513942,"generator_artifact_sha256":"095f8916b6df9979df5f238c8402573daa7557f642fb0edaf6654643c1d85aba","compiler_revision":"80743bd43fd5b38fedc503308e7a652e23d3ec93","compiler_bin_sha256":sha(tools/"clang"),"counts":counts,"retained_payload_bytes":total,"production_verified_count":len(production),"compute_test_verified_count":len(tests),"verified_production_targets_in_original_order":production,"verified_compute_test_targets_in_original_order":tests,"verified_native_and_raw_targets_in_original_order":order,"actual_metadata_symbol_count":sum(len(verified[t]["actual_metadata_symbols"]) for t in order),"source_static_assert_count":sum(verified[t]["source_static_assert_count"] for t in order),"intentionally_empty_metadata_targets":[t for t in order if verified[t]["intentionally_empty_metadata"]],"gn_regenerated":False,"actual_mtlb_generated":False,"metal_embed_object_generated":False,"actual_system_framework_link":False,"device_runtime_verified":False,"gpu_runtime_verified":False,"imports_unresolved":True,"retention_archive_generated":False,"profile":"Exact generated old reflection source+header real C++ compilation, old pinned public compatibility profile, not official SDK, no new MTLB/embed or old unrelated auxiliary archive. Compute test targets retained independently, not production."}
(out/"reflection-native-summary.json").write_text(json.dumps(summary,indent=2)+"\n")
(out/"reflection-native-provenance.json").write_text(json.dumps(results,indent=2)+"\n")
print("OLDER_REFLECTION_NATIVE_ACTUAL",json.dumps(summary),flush=True)
assert len(production)==65 and len(tests)==3 and counts.get("verified-native-and-raw",0)==len(desired)
