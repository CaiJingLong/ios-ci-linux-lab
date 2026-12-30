#!/usr/bin/env python3
"""Build only 19 audited missing Flutter flutter-runtime upstream device GN commands."""
import concurrent.futures,csv,hashlib,json,pathlib,re,shlex,shutil,struct,subprocess,sys,tempfile
build,tools,out,inventory,baseline,prior=map(pathlib.Path,sys.argv[1:])
build=build.resolve();tools=tools.absolute();out=out.resolve()
clang=tools/"clang";ar=tools/"llvm-ar"
srcroot=(build.parent.parent/"flutter/runtime").resolve()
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
            platforms.add(struct.unpack_from("<II", b, off + 8))
        off += size
    assert platforms == {(2,0xf0000)}, (p, platforms)
    return "macho-ios-arm64"



rows=list(csv.DictReader((inventory/"coverage-targets.csv").open()))
missing={r["target"]:r for r in rows if r["target"].startswith("obj/flutter/runtime/")}
expected=missing
targets=(out/"flutter-runtime-device-targets.txt").read_text().splitlines()
assert len(targets)==len(missing)==len(expected)==19
assert set(targets)==set(missing)==set(expected)
assert all(r["status"]=="missing-retained-target-evidence" and int(r["native_occurrences"])==int(r["bitcode_occurrences"])==0 for r in missing.values()),missing
print("AUDITED_MISSING_FLUTTER_RUNTIME_TARGETS",len(targets),"RETAINED_OVERLAP",0,flush=True)
(out/"flutter-runtime-coverage-input.json").write_text(json.dumps(list(missing.values()),indent=2)+"\n")
(out/"flutter-runtime-audit-planned-commands.json").write_text(json.dumps(list(expected.values()),indent=2)+"\n")

# Exact actual historical full Flutter.framework Ninja plan from x64 52670065509,
# not "same source" only. Match every current real driver invocation after
# normalizing workspace/host tool paths and proving the shadowed target flag.
group="flutter-runtime"
base_rows={}
for line in (baseline/"ninja-commands.txt").read_text().splitlines():
    try: args=shlex.split(line)
    except ValueError:continue
    if not args or "-o" not in args or "-c" not in args:continue
    t=args[args.index("-o")+1]
    if t not in targets:continue
    assert "-target" in args and args[args.index("-target")+1]=="arm64-apple-ios15.0"
    assert t not in base_rows or base_rows[t]==args
    base_rows[t]=args
assert set(base_rows)==set(targets),(set(targets)-set(base_rows))
(out/"historical-plan-selected-commands.json").write_text(json.dumps(base_rows,indent=2)+"\n")
def canonical(args):
    tool=args[0]
    if "/source/engine/src/" not in tool: return args
    prefix=tool.split("/source/engine/src/",1)[0]
    return [s.replace(prefix,"<WORK>").replace("linux-x64/clang","linux-HOST/clang").replace("linux-arm64/clang","linux-HOST/clang") for s in args]
def effective_target_normalized(args):
    norm=canonical(args)
    if "--target=arm64-apple-darwin" in norm:
        assert "-target" in norm and all(i<norm.index("-target") for i,v in enumerate(norm) if v=="--target=arm64-apple-darwin") and norm[norm.index("-target")+1]=="arm64-apple-ios15.0"
        norm=[v for v in norm if v!="--target=arm64-apple-darwin"]
    return norm
def cc1_driver_proof(args,reference,t):
    # Prove the historical extra target is shadowed, not a semantically
    # different Apple target. Same real compiler, cwd, include/profile flags.
    assert effective_target_normalized(args)==effective_target_normalized(reference)
    with_shadow=[v for v in args if v!="--target=arm64-apple-darwin"]
    for idx,v in enumerate(reference):
        if v=="--target=arm64-apple-darwin":with_shadow.insert(idx,v)
    assert canonical(with_shadow)==canonical(reference),(t,canonical(with_shadow),canonical(reference))
    def cc1(a):
        r=subprocess.run(a+["-###"],cwd=build,capture_output=True,text=True,check=True)
        commands=[]
        for line in (r.stdout+r.stderr).splitlines():
            if not any(v in line for v in ('"-cc1"', " -cc1 ", '"-cc1as"', " -cc1as ")):continue
            commands.append(shlex.split(line))
        assert len(commands) in (1,2),(t,r.stderr)
        return commands,r.stderr
    oldall,rawold=cc1(with_shadow);newall,rawnew=cc1(args)
    assert len(oldall)==len(newall)
    if len(oldall)==2:
        # For an actual .S compilation only, map the compiler-generated
        # ephemeral preprocessor output onto the exact matching assembler input.
        def paired(cmds):
            pp,assembler=cmds
            assert "-cc1" in pp and "-cc1as" in assembler and "-E" in pp
            assert pp[-1].endswith(".S") and "-o" in pp
            tmp=pp[pp.index("-o")+1]
            stem=re.escape(pathlib.Path(pp[-1]).stem)
            assert re.fullmatch(r"/tmp/"+stem+r"-[0-9a-f]+\.s",tmp),tmp
            assert pp.count(tmp)==1 and assembler.count(tmp)==1
            return [[("<driver-temp-assembly>" if v==tmp else v) for v in c] for c in cmds]
        assert paired(oldall)==paired(newall),(t,oldall,newall)
    else:assert oldall==newall,(t,oldall,newall)
    old,new=oldall[0],newall[0]
    assert "-triple" in new and new[new.index("-triple")+1]=="arm64-apple-ios15.0.0",(t,new)
    folder=out/"driver-proofs";folder.mkdir(exist_ok=True)
    (folder/(pathlib.Path(t).name+".json")).write_text(json.dumps({"cc1_equal":True,"effective_triple":new[new.index("-triple")+1],"historical_shadowed_target":True,"original_cc1":old,"current_cc1":new,"assembly_preprocessor_and_assembler":len(newall)==2,"raw_original_stages":oldall,"raw_current_stages":newall},indent=2)+"\n")
    print("CC1_EXACT_EQUAL_SHADOWED_TARGET",group,t,flush=True)

old_manifest=json.loads((prior/"flutter-runtime-device-stage-manifest.json").read_text())
assert old_manifest["verified"]==18 and old_manifest["expected"]==19 and old_manifest["compiler_sha256"]==digest(clang)
old_rows={r["target"]:r for r in old_manifest["objects"] if "native_sha256" in r}
assert len(old_rows)==18 and set(old_rows)<=set(targets)
def compile_one(target):
    dest=(build/target).resolve()
    assert dest.is_relative_to(build/"obj/flutter/runtime")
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
    assert source.name!="ptrace_check.cc", "Release graph must not compile debug-only private API"
    cc1_driver_proof(argv,base_rows[target],target)
    record={"target":target,"source":str(source.relative_to(srcroot)),"source_sha256":digest(source),"command":argv}
    if target in old_rows:
        old=old_rows[target]
        assert old["source_sha256"]==record["source_sha256"]
        assert effective_target_normalized(old["command"])==effective_target_normalized(argv)
        before=json.loads((prior/"driver-proofs"/(dest.name+".json")).read_text())
        after=json.loads((out/"driver-proofs"/(dest.name+".json")).read_text())
        assert canonical(before["current_cc1"])==canonical(after["current_cc1"])
        original=out/"flutter-runtime-original"/target;original.parent.mkdir(parents=True,exist_ok=True)
        native=out/"flutter-runtime-native"/target;native.parent.mkdir(parents=True,exist_ok=True)
        for p,k in ((original,"original_sha256"),(native,"native_sha256")):
            src=prior/p.relative_to(out)
            assert digest(src)==old[k]
            shutil.copyfile(src,p)
        with tempfile.TemporaryDirectory() as d:
            assert device_kind(original,pathlib.Path(d)/"tmp.ll")==old["kind"]
            assert device_kind(native,pathlib.Path(d)/"tmp.ll")=="macho-ios-arm64"
        record.update({"kind":old["kind"],"original_sha256":old["original_sha256"],"native_sha256":old["native_sha256"],"reused_verified_prior":True})
        print("FLUTTER_RUNTIME_REUSED",target,old["native_sha256"],flush=True)
        return record
    dest.parent.mkdir(parents=True,exist_ok=True)
    try:
        result=subprocess.run(argv,cwd=build,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
        record.update({"compile_exit":result.returncode,"diagnostic":result.stdout})
        if result.returncode or not dest.is_file():return record
        original=out/"flutter-runtime-original"/target;original.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(dest,original)
        native=out/"flutter-runtime-native"/target;native.parent.mkdir(parents=True,exist_ok=True)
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
    print("FLUTTER_RUNTIME_DEVICE_NATIVE",r["target"],"VERIFIED" if r in good else str(r),flush=True)
result={"engine_source_commit":"95122026668d749d712dbdb069255e7385e5029f","flutter-runtime_source_commit":(out/"flutter-runtime-source-revision.txt").read_text().strip(),"dart_source_commit":(out/"dart-source-revision.txt").read_text().strip(),"compiler_sha256":digest(clang),"llvm_ar_sha256":digest(ar),"coverage_audit_id":18232956282,"objects":compiled,"verified":len(good),"reused":sum(bool(r.get("reused_verified_prior")) for r in good),"expected":19,"profile":"historical full plan and current actual cc1 exact flags verified; 18 prior native objects plus one public generated availability-header compile; no SDK/system link/runtime test","header_provenance":{p.name:digest(p) for p in out.glob("*.patch")} }
manifest=out/"flutter-runtime-device-stage-manifest.json";manifest.write_text(json.dumps(result,indent=2)+"\n")
print("FLUTTER_RUNTIME_VERIFIED_NATIVE_OBJECTS",len(good),"/",len(targets),flush=True)
assert len(good)==19 and sum(bool(r.get("reused_verified_prior")) for r in good)==18,"Incomplete actual source compilation; diagnostics preserved"
archive=out/"libFlutterRuntimeDeviceStage.a"
files=[out/"flutter-runtime-native"/r["target"] for r in good]
subprocess.run([str(ar),"rcsD",str(archive),*map(str,files)],check=True)
names=subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()
assert len(names)==len(set(names))==19 and set(names)=={p.name for p in files}
for p in files:assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(archive),p.name])).hexdigest()==digest(p)
result["archive_sha256"]=digest(archive);result["archive_members"]=names
manifest.write_text(json.dumps(result,indent=2)+"\n")
print("FLUTTER_RUNTIME_DEVICE_ARCHIVE",len(names),digest(archive),flush=True)
