#!/usr/bin/env python3
"""Build only 22 audited missing Flutter tonic upstream device GN commands."""
import concurrent.futures,csv,hashlib,json,pathlib,shlex,shutil,struct,subprocess,sys,tempfile
build,tools,out,inventory=map(pathlib.Path,sys.argv[1:])
build=build.resolve();tools=tools.absolute();out=out.resolve()
clang=tools/"clang";ar=tools/"llvm-ar"
srcroot=(build.parent.parent/"flutter/third_party/tonic").resolve()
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



rows=list(csv.DictReader((inventory/"coverage-targets.csv").open()))
missing={r["target"]:r for r in rows if r["target"].startswith("obj/flutter/third_party/tonic/")}
expected=missing
targets=(out/"tonic-device-targets.txt").read_text().splitlines()
assert len(targets)==len(missing)==len(expected)==22
assert set(targets)==set(missing)==set(expected)
assert all(r["status"]=="missing-retained-target-evidence" and int(r["native_occurrences"])==int(r["bitcode_occurrences"])==0 for r in missing.values()),missing
print("AUDITED_MISSING_TONIC_TARGETS",len(targets),"RETAINED_OVERLAP",0,flush=True)
(out/"tonic-coverage-input.json").write_text(json.dumps(list(missing.values()),indent=2)+"\n")
(out/"tonic-audit-planned-commands.json").write_text(json.dumps(list(expected.values()),indent=2)+"\n")
def compile_one(target):
    dest=(build/target).resolve()
    assert dest.is_relative_to(build/"obj/flutter/third_party/tonic")
    exact=[]
    for line in subprocess.check_output(["ninja","-C",str(build),"-t","commands",target],text=True).splitlines():
        try: argv=shlex.split(line)
        except ValueError:continue
        if not argv or "-c" not in argv or "-o" not in argv:continue
        if pathlib.Path(argv[0]).absolute() not in (tools/"clang",tools/"clang++"):continue
        if (build/argv[argv.index("-o")+1]).resolve()==dest:exact.append(argv)
    assert len(exact)==1,(target,len(exact))
    argv=exact[0];source=(build/argv[argv.index("-c")+1]).resolve()
    assert source.is_relative_to(srcroot) and source.suffix in (".cc",".cpp",".c"),(target,source)
    assert source==(build/expected[target]["source"]).resolve()
    assert argv[argv.index("-target")+1]=="arm64-apple-ios15.0",argv
    record={"target":target,"source":str(source.relative_to(srcroot)),"source_sha256":digest(source),"command":argv}
    dest.parent.mkdir(parents=True,exist_ok=True)
    try:
        result=subprocess.run(argv,cwd=build,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
        record.update({"compile_exit":result.returncode,"diagnostic":result.stdout})
        if result.returncode or not dest.is_file():return record
        original=out/"tonic-original"/target;original.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(dest,original)
        native=out/"tonic-native"/target;native.parent.mkdir(parents=True,exist_ok=True)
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
    print("TONIC_DEVICE_NATIVE",r["target"],"VERIFIED" if r in good else str(r),flush=True)
result={"engine_source_commit":"95122026668d749d712dbdb069255e7385e5029f","tonic_source_commit":(out/"tonic-source-revision.txt").read_text().strip(),"dart_source_commit":(out/"dart-source-revision.txt").read_text().strip(),"compiler_sha256":digest(clang),"llvm_ar_sha256":digest(ar),"coverage_audit_id":18232956282,"objects":compiled,"verified":len(good),"expected":22,"profile":"original GN device flags; narrow open-source header compatibility; no SDK/system link/runtime test","header_provenance":{p.name:digest(p) for p in out.glob("*.patch")} }
manifest=out/"tonic-device-stage-manifest.json";manifest.write_text(json.dumps(result,indent=2)+"\n")
print("TONIC_VERIFIED_NATIVE_OBJECTS",len(good),"/",len(targets),flush=True)
assert len(good)==22,"Incomplete actual source compilation; diagnostics preserved"
archive=out/"libFlutterTonicDeviceStage.a"
files=[out/"tonic-native"/r["target"] for r in good]
subprocess.run([str(ar),"rcsD",str(archive),*map(str,files)],check=True)
names=subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()
assert len(names)==len(set(names))==22 and set(names)=={p.name for p in files}
for p in files:assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(archive),p.name])).hexdigest()==digest(p)
result["archive_sha256"]=digest(archive);result["archive_members"]=names
manifest.write_text(json.dumps(result,indent=2)+"\n")
print("TONIC_DEVICE_ARCHIVE",len(names),digest(archive),flush=True)
