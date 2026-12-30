#!/usr/bin/env python3
"""Replay only historical missing original flow TUs; retain partial native evidence."""
import concurrent.futures, csv, hashlib, json, os, pathlib, shlex, shutil, struct, subprocess, sys
build, tools, out, coverage, baseline = map(lambda p:pathlib.Path(p).resolve(),sys.argv[1:6])
targets=sorted(["obj/third_party/abseil-cpp/absl/base/base.casts.o","obj/third_party/abseil-cpp/absl/base/log_severity.log_severity.o","obj/third_party/abseil-cpp/absl/debugging/internal/decode_rust_punycode.decode_rust_punycode.o","obj/third_party/abseil-cpp/absl/debugging/internal/demangle_internal.demangle.o","obj/third_party/abseil-cpp/absl/debugging/internal/demangle_rust.demangle_rust.o","obj/third_party/abseil-cpp/absl/debugging/internal/utf8_for_code_point.utf8_for_code_point.o","obj/third_party/abseil-cpp/absl/numeric/int128.int128.o","obj/third_party/abseil-cpp/absl/status/statusor.statusor.o","obj/third_party/abseil-cpp/absl/strings/internal/internal.ostringstream.o","obj/third_party/abseil-cpp/absl/strings/internal/str_format/str_format_internal.arg.o","obj/third_party/abseil-cpp/absl/strings/internal/str_format/str_format_internal.bind.o","obj/third_party/abseil-cpp/absl/strings/internal/str_format/str_format_internal.extension.o","obj/third_party/abseil-cpp/absl/strings/internal/str_format/str_format_internal.float_conversion.o","obj/third_party/abseil-cpp/absl/strings/internal/str_format/str_format_internal.output.o","obj/third_party/abseil-cpp/absl/strings/internal/str_format/str_format_internal.parser.o","obj/third_party/abseil-cpp/absl/strings/internal/strings.damerau_levenshtein_distance.o","obj/third_party/abseil-cpp/absl/strings/strings.str_replace.o","obj/third_party/abseil-cpp/absl/strings/strings.str_split.o","obj/third_party/abseil-cpp/absl/strings/strings.substitute.o","obj/third_party/abseil-cpp/absl/types/source_location.source_location.o"])
rows={r["target"]:r for r in csv.DictReader((coverage/"baseline-missing-valid-payload.csv").open()) if r["target"] in targets}
assert set(rows)==set(targets) and len(targets)==20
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
    print("ABSL_PURE_TARGET",target,manifest["status"],manifest.get("native_sha256",""),manifest.get("error","")[:1300],flush=True)
    return manifest
with concurrent.futures.ThreadPoolExecutor(max_workers=min(4,os.cpu_count() or 1)) as pool:
    res=list(pool.map(execute,targets))
verified=[r for r in res if r["status"]=="verified-native"]
summary={"schema":"absl-pure-original-gn-native-v1","engine":"95122026668d749d712dbdb069255e7385e5029f","historical_plan_artifact":18207972764,"coverage_index_artifact":18242549341,"requested":len(targets),"driver_equal":sum(r.get("historical_current_cc1_equal",False) for r in res),"native_verified":len(verified),"objects":res}
(out/"manifest.json").write_text(json.dumps(summary,indent=2)+"\n")
print("ABSL_PURE_NATIVE_VERIFIED",len(verified),"/",len(targets),"DRIVER_EQUAL",summary["driver_equal"],flush=True)
sys.exit(0 if len(verified)==len(targets) else 1)
