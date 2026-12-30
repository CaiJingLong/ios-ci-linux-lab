#!/usr/bin/env python3
"""Retry native lowering directly from exact prior ARM64-iOS bitcode, no source build."""
import hashlib,json,pathlib,shutil,struct,subprocess,sys
stage,tool,output=map(pathlib.Path,sys.argv[1:4])
clang=tool/"clang"
output.mkdir(parents=True,exist_ok=True)
def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()
def macho(p):
    with p.open("rb") as f:
        h=f.read(32)
        assert len(h)==32 and struct.unpack_from("<II",h)==(0xfeedfacf,0x0100000c),p
        assert struct.unpack_from("<I",h,12)[0]==1,p
        ncmd,nbytes=struct.unpack_from("<II",h,16)
        b=f.read(nbytes)
    platforms=set()
    off=0
    for _ in range(ncmd):
        cmd,size=struct.unpack_from("<II",b,off)
        assert size>=8 and off+size<=len(b),p
        if cmd==0x32:
            assert size>=24,p
            platforms.add(struct.unpack_from("<I",b,off+8)[0])
        off+=size
    assert platforms=={2},(p,platforms)
m=json.loads((stage/"metal-stage-manifest.json").read_text())
assert m["engine_source_commit"]=="95122026668d749d712dbdb069255e7385e5029f"
assert m["target"]=="arm64-apple-ios15.0"
assert digest(clang)==m["compiler_sha256"]
assert len(m["objects"])==24
for f,h in m["provenance_sha256"].items():
    assert digest(stage/f)==h,f
shutil.copyfile(stage/"metal-stage-manifest.json",output/"input-stage-manifest.json")
manifest={"input_stage_manifest_sha256":digest(stage/"metal-stage-manifest.json"),"compiler_sha256":digest(clang),"compiler_version":m["compiler_version"],"engine_source_commit":m["engine_source_commit"],"objects":[]}
for item in m["objects"]:
    rel=pathlib.Path(item["path"])
    assert rel.parts[:6]==("obj","flutter","impeller","renderer","backend","metal") and len(rel.parts)==7 and rel.suffix==".o",rel
    src=stage/"metal-stage-original"/rel
    assert digest(src)==item["original_sha256"],rel
    dst=output/"native"/rel
    dst.parent.mkdir(parents=True,exist_ok=True)
    record={"path":str(rel),"original_sha256":item["original_sha256"],"previous":item["native_codegen"],"attempts":[]}
    previous=item["native_codegen"]
    if previous["status"] in ("already-native","verified-macho-ios-arm64"):
        old=stage/"metal-stage-native-codegen"/rel
        assert digest(old)==previous["sha256"],rel
        macho(old)
        shutil.copyfile(old,dst)
        record["status"]="reused-verified-macho-ios-arm64"
        record["sha256"]=digest(dst)
    else:
        print("PREVIOUS_LOWERING_DIAGNOSTIC",rel,previous.get("diagnostic",""),flush=True)
        # Optimizing IR invokes LLVM's standard optimization and ARC passes;
        # no rewriting of IR, substitution of symbols or source compilation.
        for flags in (["-O2"],["-O2","-fobjc-arc"],["-O2","-Xclang","-fobjc-arc"]):
            cmd=[str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module",*flags,"-c","-x","ir",str(src),"-o",str(dst)]
            attempt={"command":cmd}
            try:
                q=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
                attempt["returncode"]=q.returncode
                attempt["diagnostic"]=(q.stderr+q.stdout)[-8000:]
                if q.returncode==0:
                    macho(dst)
                    attempt["status"]="verified-macho-ios-arm64"
                    record["status"]="new-verified-macho-ios-arm64"
                    record["sha256"]=digest(dst)
                else:
                    attempt["status"]="failed"
            except (AssertionError,subprocess.TimeoutExpired) as exc:
                attempt["status"]="failed"
                attempt["diagnostic"]=str(exc)
            record["attempts"].append(attempt)
            print("LOWERING_ATTEMPT",rel,flags,attempt["status"],attempt.get("diagnostic",""),flush=True)
            if record.get("status")=="new-verified-macho-ios-arm64":
                break
            dst.unlink(missing_ok=True)
        record.setdefault("status","failed")
    manifest["objects"].append(record)
    (output/"lowering-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
n=sum(r["status"]!="failed" for r in manifest["objects"])
reused=sum(r["status"]=="reused-verified-macho-ios-arm64" for r in manifest["objects"])
print(f"METAL_REUSED_NATIVE {reused}; NEW_NATIVE {n-reused}; VERIFIED_MACHO_IOS_ARM64 {n} / 24",flush=True)
assert n==24, "Incomplete native-object lowering (original 24 bitcode inputs unchanged)"
