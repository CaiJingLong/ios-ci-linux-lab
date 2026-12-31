#!/usr/bin/env python3
"""Replay only historical missing original flow TUs; retain partial native evidence."""
import concurrent.futures, csv, hashlib, json, os, pathlib, re, shlex, shutil, struct, subprocess, sys
build, tools, out, coverage, baseline = map(lambda p:pathlib.Path(p).resolve(),sys.argv[1:6])
targets=(out/"absl-device-targets.txt").read_text().splitlines()
rows={r["target"]:r for r in csv.DictReader((coverage/"baseline-missing-valid-payload.csv").open()) if r["target"] in targets}
assert set(rows)==set(targets) and len(targets)==3 and len(set(targets))==len(targets)
assert all(t.endswith(".o") and rows[t]["source"].endswith(".cc") for t in targets)
actual=set((out/"absl-device-targets.txt").read_text().splitlines())
assert set(targets)==actual
(out/"selected-missing-targets.json").write_text(json.dumps([rows[t] for t in targets],indent=2)+"\n")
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
new=commands((out/"absl-ninja-commands.txt").read_text())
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
    manifest={"target":target,"source":row["source"],"coverage":row,"engine_source_commit":"95122026668d749d712dbdb069255e7385e5029f","compiler_sha256":compiler_sha,"historical_command":a,"command":b,"status":"failed","profile":"Exact normalized historical GN driver and effective cc1. Public source headers only, no SDK or link."}
    def save():mf.write_text(json.dumps(manifest,indent=2)+"\n")
    save()
    try:
        src=(build/b[b.index("-c")+1]).resolve()
        assert src==(build/row["source"]).resolve()
        assert src.is_file() and src.suffix==".cc" and (build.parent.parent/"third_party/abseil-cpp/absl") in src.parents,src
        assert pathlib.Path(b[0]).resolve() in ((tools/"clang").resolve(),(tools/"clang++").resolve()),b[0]
        assert b[b.index("-target")+1]=="arm64-apple-ios15.0"
        assert "-DNDEBUG" in b and "-stdlib=libc++" in b and "-nostdinc++" in b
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

        # Original platform selection and real public API evidence.
        repo=build.parent.parent/"third_party/abseil-cpp"
        source_text=src.read_text()
        pp=[];i=0
        while i<len(b):
            x=b[i]
            if x in ("-o","-MF","-MT","-MQ"):i+=2;continue
            if x in ("-c","-MMD","-MD","-MP","-MG"):i+=1;continue
            pp.append(x);i+=1
        pp+=["-E","-dM"]
        r=subprocess.run(pp,cwd=build,text=True,capture_output=True,timeout=90)
        (work/"preprocessor.log").write_text(r.stderr)
        assert r.returncode==0,r.stderr[-3000:]
        (work/"device-macros.txt").write_text(r.stdout)
        macros=dict(re.findall(r"(?m)^#define ([A-Za-z_]\w*)[ \t]*(.*)$",r.stdout))
        assert macros.get("__APPLE__")=="1" and macros.get("__aarch64__")=="1"
        assert not any(x in macros for x in ("__ELF__","__linux__","_WIN32"))
        shutil.copyfile(src,work/src.name)
        evidence={src.name:sha(src)}
        if src.name=="address_is_readable.cc":
            # Do not implement or replace anything: the exact pinned upstream
            # source explicitly selects its non-Linux behavior on Darwin.
            assert re.search(r"(?m)^#if\s+!defined\(__linux__\)",source_text)
            assert re.search(r"bool AddressIsReadable\([^)]*\)\s*\{\s*return true;\s*\}",source_text)
            required=set()
            symbol="AddressIsReadable"
            manifest["original_non_linux_source_path"]=True
        elif src.name=="stacktrace.cc":
            assert (out/"public-execinfo-audit.exit").read_text().strip()=="0", "genuine public execinfo ABI gate failed"
            cfg=repo/"absl/debugging/internal/stacktrace_config.h";ct=cfg.read_text()
            assert "__APPLE__" in ct and "stacktrace_generic" in ct
            active=macros.get("ABSL_STACKTRACE_INL_HEADER","")
            assert "stacktrace_generic" in active,(active, "actual target did not select generic upstream backtrace implementation")
            helper=repo/active.strip('"')
            assert helper.is_file() and re.search(r"\bbacktrace\s*\(",helper.read_text())
            for p in (cfg,helper):shutil.copyfile(p,work/p.name);evidence[p.name]=sha(p)
            required={"_backtrace"};symbol="GetStackTrace"
            manifest["selected_stacktrace_inl"]=active
        elif src.name=="symbolize.cc":
            assert (out/"public-execinfo-audit.exit").read_text().strip()=="0", "genuine public execinfo ABI gate failed"
            assert re.search(r"(?m)^#elif defined\(__APPLE__\)",source_text)
            path=re.search(r'#include "(absl/debugging/symbolize_darwin\.[^"]+)"',source_text).group(1)
            helper=repo/path
            assert re.search(r"\bbacktrace_symbols\s*\(",helper.read_text())
            shutil.copyfile(helper,work/helper.name);evidence[helper.name]=sha(helper)
            required={"_backtrace_symbols"};symbol="Symbolize"
            manifest["selected_darwin_source_path"]=path
        else:raise AssertionError(src.name)
        manifest.update(source_header_sha256=evidence,preprocessor_sha256=sha(work/"device-macros.txt"),preprocessor_command=pp,device_macro_proof={x:macros.get(x) for x in ("__APPLE__","__aarch64__","__ELF__","__linux__","_WIN32","ABSL_STACKTRACE_INL_HEADER")},abseil_source_commit="ff6e8ce3e932c16cebd1611c8fc42c45080a0e55",required_real_c_imports=sorted(required))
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
        undefined=(work/"undefined.txt").read_text()
        undefined_names={line.split()[0] for line in undefined.splitlines() if line.split()}

        defined=(work/"defined.txt").read_text()
        assert any(symbol in line for line in defined.splitlines()),(symbol,defined)
        assert required<=undefined_names,(required,undefined_names)
        assert not any(s.startswith("__Z") and ("backtrace" in s) for s in undefined_names)
        if src.name=="address_is_readable.cc":assert not undefined_names,undefined_names
        manifest.update(status="verified-native",ordinary_original_identity=True,active_provider=True,expected_inactive=False,observed_undefined_C_imports=sorted(s for s in undefined_names if not s.startswith("__Z")))
    except (AssertionError,RuntimeError,subprocess.CalledProcessError,subprocess.TimeoutExpired,OSError,ValueError,struct.error) as e:
        manifest["error"]=str(e)[:8000]
    finally:save()
    print("ABSL_PUBLIC_EXECINFO_TARGET",target,manifest["status"],manifest.get("native_sha256",""),manifest.get("error","")[:1300],flush=True)
    return manifest
with concurrent.futures.ThreadPoolExecutor(max_workers=min(4,os.cpu_count() or 1)) as pool:
    res=list(pool.map(execute,targets))
verified=[r for r in res if r["status"]=="verified-native"]
summary={"schema":"absl-public-execinfo-original-v1","engine":"95122026668d749d712dbdb069255e7385e5029f","historical_plan_artifact":18207972764,"coverage_index_artifact":18291879376,"requested":len(targets),"driver_equal":sum(r.get("historical_current_cc1_equal",False) for r in res),"native_verified":len(verified),"objects":res}
if verified:
    archive=out/f"libFlutterAbslPublicExecinfoOriginalNative{len(verified)}.a"
    members=[out/r["native_path"] for r in verified]
    assert len(set(p.name for p in members))==len(members)
    ar=tools/"llvm-ar"
    subprocess.run([str(ar),"--format=darwin","rcsD",str(archive),*map(str,members)],check=True)
    assert subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()==[p.name for p in members]
    for r,p in zip(verified,members):assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(archive),p.name])).hexdigest()==r["native_sha256"]
    summary["archive"]={"name":archive.name,"sha256":sha(archive),"members":[r["target"] for r in verified]}
    print("ABSL_REMAINDER_ARCHIVE",archive.name,len(members),sha(archive),flush=True)
(out/"manifest.json").write_text(json.dumps(summary,indent=2)+"\n")
print("ABSL_PUBLIC_EXECINFO_NATIVE_VERIFIED",len(verified),"/",len(targets),"DRIVER_EQUAL",summary["driver_equal"],flush=True)
sys.exit(0 if len(verified)==len(targets) else 1)
