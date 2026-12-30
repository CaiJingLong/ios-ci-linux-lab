#!/usr/bin/env python3
"""Build only 21 audited missing FreeType upstream device GN commands."""
import concurrent.futures,csv,hashlib,json,pathlib,shlex,shutil,struct,subprocess,sys,tempfile
build,tools,out,inventory,retained_dir=map(pathlib.Path,sys.argv[1:])
build=build.resolve();tools=tools.absolute();out=out.resolve()
clang=tools/"clang";ar=tools/"llvm-ar"
srcroot=(build.parent.parent/"flutter/third_party/freetype2").resolve()
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def device_kind(p, ll):
    with p.open("rb") as f:
        magic = f.read(4)
    if magic in (b"BC\xc0\xde", b"\xde\xc0\x17\x0b"):
        q = subprocess.run([str(clang), "-target", "arm64-apple-ios15.0",
                            "-Werror=override-module", "-S", "-emit-llvm", "-x", "ir",
                            str(p), "-o", str(ll)], capture_output=True, text=True)
        if q.returncode:
            raise RuntimeError(f"IR parse failed at {p}: {(q.stderr + q.stdout)[:1000]}")
        try:
            with ll.open() as f:
                assert any(line.strip() == 'target triple = "arm64-apple-ios15.0.0"' for line in f), p
        finally:
            ll.unlink(missing_ok=True)
        return "llvm-ir-ios-arm64"
    with p.open("rb") as f:
        h = f.read(32)
        assert len(h) == 32 and struct.unpack_from("<II", h) == (0xfeedfacf, 0x0100000c), p
        assert struct.unpack_from("<I", h, 12)[0] == 1, p
        ncmd, nbytes = struct.unpack_from("<II", h, 16)
        b = f.read(nbytes)
    platforms = set()
    off = 0
    for _ in range(ncmd):
        cmd, size = struct.unpack_from("<II", b, off)
        assert size >= 8 and off + size <= len(b), p
        if cmd == 0x32:
            assert size >= 24, p
            platforms.add(struct.unpack_from("<I", b, off + 8)[0])
        off += size
    assert platforms == {2}, (p, platforms)
    return "macho-ios-arm64"



rows=json.loads((out/"freetype-coverage-input.json").read_text())
all_rows={r["target"]:r for r in rows}
missing={r["target"]:r for r in rows if r["status"]=="missing-retained-target-evidence"}
retained={r["target"]:r for r in rows if r["target"] not in missing}
expected=all_rows
targets=(out/"freetype-device-targets.txt").read_text().splitlines()
assert len(targets)==len(missing)==21 and len(retained)==3 and set(targets)==set(missing)
assert all(int(r["native_occurrences"])==int(r["bitcode_occurrences"])==0 for r in missing.values()),missing
assert {pathlib.Path(t).name for t in retained}=={"libfreetype2.ftbase.o","libfreetype2.ftglyph.o","libfreetype2.ftbbox.o"},retained
print("AUDITED_MISSING_FREETYPE_TARGETS",len(targets),"RETAINED_OVERLAP",0,flush=True)
def compile_one(target):
    dest=(build/target).resolve()
    assert dest.is_relative_to(build/"obj/flutter/third_party/freetype2")
    exact=[]
    for line in subprocess.check_output(["ninja","-C",str(build),"-t","commands",target],text=True).splitlines():
        try: argv=shlex.split(line)
        except ValueError:continue
        if not argv or "-c" not in argv or "-o" not in argv:continue
        if pathlib.Path(argv[0]).absolute() not in (tools/"clang",tools/"clang++"):continue
        if (build/argv[argv.index("-o")+1]).resolve()==dest:exact.append(argv)
    assert len(exact)==1,(target,len(exact))
    argv=exact[0];source=(build/argv[argv.index("-c")+1]).resolve()
    assert source.is_relative_to(srcroot) and source.suffix in (".c",".cc",".cpp",".S"),(target,source)
    assert source==(build/expected[target]["source"]).resolve()
    assert argv[argv.index("-target")+1]=="arm64-apple-ios15.0",argv
    record={"target":target,"source":str(source.relative_to(srcroot)),"source_sha256":digest(source),"command":argv}
    dest.parent.mkdir(parents=True,exist_ok=True)
    try:
        result=subprocess.run(argv,cwd=build,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
        record.update({"compile_exit":result.returncode,"diagnostic":result.stdout})
        if result.returncode or not dest.is_file():return record
        original=out/"freetype-original"/target;original.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(dest,original)
        native=out/"freetype-native"/target;native.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory() as d:
            scratch=pathlib.Path(d)/"tmp.ll"
            kind=device_kind(original,scratch)
            if kind=="macho-ios-arm64":shutil.copyfile(original,native)
            else:
                lowering=[str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(original),"-o",str(native)]
                lower=subprocess.run(lowering,capture_output=True,text=True,timeout=120)
                record.update({"lower_command":lowering,"lower_exit":lower.returncode,"lower_diagnostic":lower.stdout+lower.stderr})
                if lower.returncode:return record
            assert device_kind(native,scratch)=="macho-ios-arm64"
        record.update({"kind":kind,"original_sha256":digest(original),"native_sha256":digest(native)})
        return record
    except (AssertionError,RuntimeError,subprocess.TimeoutExpired) as e:
        record["error"]=str(e);return record
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    compiled=list(pool.map(compile_one,targets))
good=[r for r in compiled if "native_sha256" in r]
for r in compiled:
    print("FREETYPE_DEVICE_NATIVE",r["target"],"VERIFIED" if r in good else str(r),flush=True)
reused=[]
for target,r in sorted(retained.items()):
    old=retained_dir/"header-fixes"/pathlib.Path(target).name
    assert old.is_file(),old
    assert (build/r["source"]).resolve().is_relative_to(srcroot)
    original=out/"freetype-retained-original"/target;original.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(old,original)
    native=out/"freetype-retained-native"/target;native.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        scratch=pathlib.Path(d)/"tmp.ll"
        kind=device_kind(original,scratch)
        if kind=="macho-ios-arm64":shutil.copyfile(original,native)
        else:
            lowering=[str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(original),"-o",str(native)]
            subprocess.run(lowering,check=True,timeout=120)
        assert device_kind(native,scratch)=="macho-ios-arm64"
    reused.append({"target":target,"source":r["source"],"original_sha256":digest(original),"native_sha256":digest(native),"kind":kind,"profile":"historical actual artifact 52670065509; no source recompilation"})
    print("FREETYPE_RETAINED_NATIVE",target,digest(original),digest(native),flush=True)
result={"engine_source_commit":"95122026668d749d712dbdb069255e7385e5029f","freetype_source_commit":(out/"freetype-source-revision.txt").read_text().strip(),"compiler_sha256":digest(clang),"llvm_ar_sha256":digest(ar),"coverage_audit_id":18232956282,"objects":compiled,"retained_objects":reused,"verified":len(good),"expected":21,"profile":"original GN device flags; separate historical 3-object profile; no SDK/system link/runtime test","header_provenance":{p.name:digest(p) for p in out.glob("*.patch")} }
manifest=out/"freetype-device-stage-manifest.json";manifest.write_text(json.dumps(result,indent=2)+"\n")
print("FREETYPE_VERIFIED_NATIVE_OBJECTS",len(good),"/",len(targets),"REUSED",len(reused),flush=True)
assert len(good)==21 and len(reused)==3,"Incomplete actual source compilation; diagnostics preserved"
def archive(name,files,n):
    p=out/name
    subprocess.run([str(ar),"rcsD",str(p),*map(str,files)],check=True)
    names=subprocess.check_output([str(ar),"t",str(p)],text=True).splitlines()
    assert len(names)==len(set(names))==n and set(names)=={f.name for f in files}
    for f in files:assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(p),f.name])).hexdigest()==digest(f)
    print("FREETYPE_DEVICE_ARCHIVE",name,len(names),digest(p),flush=True)
    return {"sha256":digest(p),"members":names}
result["archives"]={
 "libFlutterFreeTypeNew21.a":archive("libFlutterFreeTypeNew21.a",[out/"freetype-native"/r["target"] for r in good],21),
 "libFlutterFreeTypeRetained3.a":archive("libFlutterFreeTypeRetained3.a",[out/"freetype-retained-native"/r["target"] for r in reused],3)}
manifest.write_text(json.dumps(result,indent=2)+"\n")
