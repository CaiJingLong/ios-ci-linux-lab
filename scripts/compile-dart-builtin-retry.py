#!/usr/bin/env python3
"""Replay only historical missing original dart_builtin TUs; retain partial native evidence."""
import concurrent.futures, csv, hashlib, json, os, pathlib, shlex, shutil, struct, subprocess, sys
build, tools, out, coverage, baseline = map(lambda p:pathlib.Path(p).resolve(),sys.argv[1:6])
selection=json.loads((out/"selected-missing-targets.json").read_text())
rows={r["target"]:r for r in selection["rows"]}
targets=sorted(rows)
assert len(targets)==14 and all(t.startswith("obj/flutter/third_party/dart/runtime/bin/"+selection["owner"]+".") for t in targets),targets
assert all(t.endswith(".o") and rows[t]["source"].endswith(".cc") for t in targets)
assert set(targets)==set((out/"dart-builtin-device-targets.txt").read_text().splitlines())
def commands(text):
    d={}
    for line in text.splitlines():
        try: a=shlex.split(line)
        except ValueError: continue
        if "-c" in a and "-o" in a and a[a.index("-o")+1] in rows:
            target=a[a.index("-o")+1]
            if target in d: assert d[target]==a,target
            d[target]=a
    return d
old=commands((baseline/"ninja-commands.txt").read_text())
new=commands((out/"dart-builtin-ninja-commands.txt").read_text())
assert set(old)==set(new)==set(targets),(len(old),len(new),len(targets))
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
compiler_sha=sha(tools/"clang")
def canonical(args):
    assert "/source/engine/src/" in args[0],args[0]
    prefix=args[0].split("/source/engine/src/",1)[0]
    return [v.replace(prefix,"<WORK>").replace("linux-x64/clang","linux-HOST/clang").replace("linux-arm64/clang","linux-HOST/clang") for v in args]
def effective(a):
    norm=canonical(a)
    if "--target=arm64-apple-darwin" in norm:
        assert all(i<norm.index("-target") for i,v in enumerate(norm) if v=="--target=arm64-apple-darwin")
        norm=[v for v in norm if v!="--target=arm64-apple-darwin"]
    return norm
def cc1(args):
    r=subprocess.run(args+["-###"],cwd=build,text=True,capture_output=True,check=True,timeout=30)
    c=[shlex.split(l) for l in (r.stdout+r.stderr).splitlines() if '"-cc1"' in l]
    assert len(c)==1,c
    return c[0]
def macho(native):
    with native.open("rb") as f:
        hdr=f.read(32);assert len(hdr)==32 and struct.unpack_from("<II",hdr)==(0xfeedfacf,0x0100000c)
        assert struct.unpack_from("<I",hdr,12)[0]==1
        ncmd,size=struct.unpack_from("<II",hdr,16);data=f.read(size)
    off=0;platforms=[]
    for _ in range(ncmd):
        c,s=struct.unpack_from("<II",data,off)
        assert s>=8 and off+s<=len(data)
        if c==0x32:platforms.append(struct.unpack_from("<II",data,off+8))
        off+=s
    assert off==len(data) and platforms==[(2,0xf0000)],platforms
    return {"cpu":"ARM64","filetype":"MH_OBJECT","platform":2,"minimum":"15.0.0"}
def execute(target):
    row=rows[target];a,b=old[target],new[target]
    work=out/"per-target"/target.removesuffix(".o")
    work.mkdir(parents=True,exist_ok=True)
    mf=work/"manifest.json"
    manifest={"target":target,"source":row["source"],"coverage":row,"engine_source_commit":"95122026668d749d712dbdb069255e7385e5029f","compiler_sha256":compiler_sha,"historical_command":a,"command":b,"status":"failed","dart_source_commit":"a1c36d80a694895d4174b7229251261d7d524d2d","profile":"Exact normalized historical GN driver and effective cc1. Prior exact Dart AOT byte-order header portability hunk only (ioctl and Mach trap remain blocked); unchanged original selected source files, no SDK link or runtime."}
    def save():mf.write_text(json.dumps(manifest,indent=2)+"\n")
    save()
    try:
        src=(build/b[b.index("-c")+1]).resolve()
        assert src==(build/row["source"]).resolve()
        assert src.is_file() and src.suffix==".cc" and (build.parent.parent/"flutter/third_party/dart/runtime/bin") in src.parents,src
        assert pathlib.Path(b[0]).resolve() in ((tools/"clang").resolve(),(tools/"clang++").resolve()),b[0]
        assert b[b.index("-target")+1]=="arm64-apple-ios15.0"
        assert "-nostdinc++" in b
        assert effective(a)==effective(b),(effective(a),effective(b))
        shadow=[v for v in b if v!="--target=arm64-apple-darwin"]
        for i,v in enumerate(a):
            if v=="--target=arm64-apple-darwin":shadow.insert(i,v)
        assert canonical(shadow)==canonical(a)
        ca,cb=cc1(shadow),cc1(b)
        assert ca==cb
        assert cb[cb.index("-triple")+1]=="arm64-apple-ios15.0.0"
        manifest.update(source_sha256=sha(src),historical_current_cc1_equal=True,target_triple="arm64-apple-ios15.0.0")
        (work/"driver-proof.json").write_text(json.dumps({"historical_rebased":shadow,"current":b,"cc1":cb,"equal":True},indent=2)+"\n")
        dest=build/target;dest.parent.mkdir(parents=True,exist_ok=True)
        r=subprocess.run(b,cwd=build,text=True,capture_output=True,timeout=220)
        (work/"compile.log").write_text(r.stdout+r.stderr)
        manifest["compile_exit"]=r.returncode
        save()
        if r.returncode:raise RuntimeError("compiler exit "+str(r.returncode)+" "+(r.stdout+r.stderr)[-1300:])
        assert dest.is_file()
        original=out/"original"/target
        native=out/"native"/target
        original.parent.mkdir(parents=True,exist_ok=True);native.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(dest,original)
        manifest.update(original_path=str(original.relative_to(out)),original_sha256=sha(original))
        if original.read_bytes()[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"):
            ir=work/"device.ll"
            subprocess.run([str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(original),"-o",str(ir)],check=True,timeout=90)
            assert 'target triple = "arm64-apple-ios15.0.0"' in ir.read_text()
            ir.unlink()
            lower=[str(tools/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(original),"-o",str(native)]
            manifest["lower_command"]=lower
            r=subprocess.run(lower,capture_output=True,text=True,timeout=180)
            (work/"lowering.log").write_text(r.stdout+r.stderr)
            manifest["lower_exit"]=r.returncode;save()
            if r.returncode:raise RuntimeError("native lowering exit "+str(r.returncode)+" "+(r.stdout+r.stderr)[-1300:])
        else:shutil.copyfile(original,native)
        manifest["mach_o"]=macho(native)
        manifest.update(native_path=str(native.relative_to(out)),native_sha256=sha(native))
        for label,flag in (("defined","--defined-only"),("undefined","--undefined-only")):
            syms=subprocess.check_output([str(tools/"llvm-nm"),"--extern-only",flag,"--format=posix",str(native)],text=True,timeout=40)
            (work/(label+".txt")).write_text(syms)
            manifest[label+"_count"]=len(syms.splitlines())
        manifest["status"]="verified-native"
    except (AssertionError,RuntimeError,subprocess.CalledProcessError,subprocess.TimeoutExpired,OSError,ValueError,struct.error) as e:
        manifest["error"]=str(e)[:8000]
    finally:save()
    print("DART_BUILTIN_TARGET",target,manifest["status"],manifest.get("native_sha256",""),manifest.get("error","")[:1300],flush=True)
    return manifest
prior=pathlib.Path(sys.argv[6]).resolve()
prior_manifest=json.loads((prior/"manifest.json").read_text())
assert prior_manifest["requested"]==35 and prior_manifest["native_verified"]==19 and prior_manifest["driver_equal"]==35
prior_rows={r["target"]:r for r in prior_manifest["objects"]}
retained=[r for r in prior_rows.values() if r["status"]=="verified-native"]
untouched=[r for r in prior_rows.values() if r["status"]!="verified-native" and r["target"] not in targets]
assert len(retained)==19 and len(untouched)==2 and {pathlib.PurePosixPath(r["target"]).name for r in untouched}=={"libdart_builtin.thread_macos.o","libdart_builtin.fdutils_macos.o"}
assert not (set(targets)&{r["target"] for r in retained})
for record in retained:
    assert record["historical_current_cc1_equal"]
    for k,h in (("original_path","original_sha256"),("native_path","native_sha256")):
        p=prior/record[k]; q=out/record[k]
        assert sha(p)==record[h],record["target"]
        q.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,q)
        assert sha(q)==record[h]
        if k=="native_path":macho(q)
for record in retained+untouched:
    base="per-target/"+record["target"].removesuffix(".o")
    p=prior/base; q=out/"retained-original-manifests"/record["target"].removesuffix(".o")
    shutil.copytree(p,q)
    for f in p.rglob("*"):
        if f.is_file():assert sha(f)==sha(q/f.relative_to(p))
shutil.copyfile(prior/"manifest.json",out/"prior-exact-manifest.json")
print("REUSED_EXACT_NATIVE_TARGETS",len(retained),"PRIOR_MANIFEST_SHA",sha(out/"prior-exact-manifest.json"),flush=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=min(4,os.cpu_count() or 1)) as pool:
    res=list(pool.map(execute,targets))
verified=[r for r in res if r["status"]=="verified-native"]
summary={"schema":"dart-builtin-native-mixed-profile-retry-v1","engine":"95122026668d749d712dbdb069255e7385e5029f","dart":"a1c36d80a694895d4174b7229251261d7d524d2d","historical_plan_artifact":18207972764,"coverage_index_artifact":18239566647,"prior_artifact":18242330967,"prior_retained_exact":len(retained),"retry_requested":len(res),"retry_driver_equal":sum(r.get("historical_current_cc1_equal",False) for r in res),"new_native_verified":len(verified),"requested":35,"total_native_verified":len(retained)+len(verified),"mixed_profiles":True,"objects":[dict(r,origin="previous-exact-retained") for r in retained]+[dict(r,origin="new-bounded-retry") for r in res]+[dict(r,origin="previous-blocked-not-retried") for r in untouched]}
(out/"manifest.json").write_text(json.dumps(summary,indent=2)+"\n")
print("DART_BUILTIN_RETRY_NATIVE_VERIFIED",len(verified),"/",len(targets),"REUSED",len(retained),"TOTAL",summary["total_native_verified"],"/",35,"RETRY_DRIVER_EQUAL",summary["retry_driver_equal"],flush=True)
sys.exit(0 if len(verified)==len(targets) else 1)
