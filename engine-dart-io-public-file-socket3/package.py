import concurrent.futures,hashlib,json,pathlib,re,shlex,shutil,struct,subprocess,sys
build,tools,out,coverage=map(pathlib.Path,sys.argv[1:5]);group=sys.argv[5];root,sdk=map(pathlib.Path,sys.argv[6:8])
build=build.resolve();tools=tools.resolve();out=out.resolve();src=build.parent.parent/"flutter/third_party/dart"
clang=tools/"clang";ar=tools/"llvm-ar";nm=tools/"llvm-nm";linker=tools/"ld64.lld"
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
assert group=="dart-io-public-file-socket3"
# Use actual historical complete original device plan, selecting only exact GN object output.
import os
plan=pathlib.Path(os.environ["RUNNER_TEMP"])/"plan"/"ninja-commands.txt"
rows=[]
for line in plan.read_text().splitlines():
    try:args=shlex.split(line)
    except ValueError:
        assert "common_embedder_dart_io." not in line,line
        continue
    if not args or "-c" not in args or "-o" not in args:continue
    target=args[args.index("-o")+1]
    if not target.startswith("obj/flutter/third_party/dart/runtime/bin/") or not pathlib.Path(target).name.startswith(("common_embedder_dart_io.","libdart_builtin.")) or not target.endswith(".o"):continue
    triples=[]
    for i,a in enumerate(args):
        if a.startswith(("--target=","-target=")):triples.append(a.split("=",1)[1])
        elif a in ("--target","-target") and i+1<len(args):triples.append(args[i+1])
    if not triples or triples[-1]!="arm64-apple-ios15.0":continue
    rows.append({"target":target,"source":args[args.index("-c")+1],"command":args})
targets=sorted("obj/flutter/third_party/dart/runtime/bin/"+n for n in ("libdart_builtin.file_macos.o","libdart_builtin.fdutils_macos.o"))
assert len(targets)==2 and set(targets)<={r["target"] for r in rows}
print("DART_EXACT_PUBLIC_FILE_SOCKET_RETRY_TARGETS",targets,flush=True)
import sqlite3
db=next((pathlib.Path(os.environ["RUNNER_TEMP"])/"global-index").rglob("symbol-provider-index.sqlite"))
conn=sqlite3.connect(db.as_uri()+"?mode=ro",uri=True);conn.row_factory=sqlite3.Row
grows={}
old_root=pathlib.Path(os.environ["RUNNER_TEMP"])/"cabi-old"
old_hashes={
"libdart_builtin.file_macos.o":("d669ce27a2da3dc93df6f1a1e247a1ca4efa3b5dbd4298c3a7807ccd955470cb","09a10633d88baac792d55b7f98c28d76d148b80a9ea8f1037524a3d0ab957fcf"),
"libdart_builtin.fdutils_macos.o":("14f207045fc8939ac46751623407bf2570735cfbd2f2df1a9a20211f6154a3e1","fdf86cafb7d010fb91877cfe49fae8910af6c26cca0fa3050dae08c7caa7ec8d")}
def old_payload(kind,name):
    paths=list(old_root.rglob(kind+"/"+name))
    assert len(paths)==1,(kind,name,paths)
    return paths[0]
for t in targets:
    row=conn.execute("SELECT target,source,status FROM targets WHERE target=?",(t,)).fetchone();assert row is not None
    mappings=[dict(m) for m in conn.execute("SELECT mappings.*,objects.kind,objects.platform,objects.minos,objects.triple,objects.status AS object_status FROM mappings JOIN objects USING(sha256) WHERE target=?",(t,))]
    retained=[m for m in mappings if "ios-arm64" in m["kind"] or (m["platform"]==2 and m["minos"]==0xf0000)]
    name=pathlib.Path(t).name
    assert {m["sha256"] for m in retained}==set(old_hashes[name]),(t,retained)
    assert tuple(digest(old_payload(k,name)) for k in ("native","original"))==old_hashes[name]
    grows[t]={"target_row":dict(row),"mappings":mappings}
(out/"global-exact-overlay-target-verification.json").write_text(json.dumps(grows,indent=2)+"\n")
assert set(targets)<={t for t in (out/"all-generated-group-device-targets.txt").read_text().splitlines()}
base_rows={r["target"]:r for r in rows if r["target"] in targets}
assert all(r["source"].startswith("../../flutter/third_party/dart/runtime/bin/") for r in base_rows.values())
(out/"audited-device-targets.json").write_text(json.dumps(list(base_rows.values()),indent=2)+"\n")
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
def get_command(t):
    dest=build/t;cmds=[]
    for line in subprocess.check_output(["ninja","-C",str(build),"-t","commands",t],text=True).splitlines():
        args=shlex.split(line)
        if not args or "-o" not in args or "-c" not in args:continue
        if pathlib.Path(args[0]).absolute() not in (tools/"clang",tools/"clang++"):continue
        if (build/args[args.index("-o")+1]).resolve()!=dest.resolve():continue
        source=(build/args[args.index("-c")+1]).resolve()
        assert source.is_relative_to(src),source
        assert "-target" in args and args[args.index("-target")+1]=="arm64-apple-ios15.0"
        cmds.append((args,source))
    assert len(cmds)==1,(t,len(cmds))
    args,source=cmds[0]
    # Historical baseline x64 target graph is actual. Host-specific compiler
    # paths normalize; target flags/source path must stay exact.
    reference=base_rows[t]["command"]
    flags_match=effective_target_normalized(args)==effective_target_normalized(reference)
    assert flags_match,(t,canonical(args),canonical(reference))
    cc1_driver_proof(args,reference,t)
    return args,source
def verify(p):
    b=p.read_bytes()
    assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
    assert struct.unpack_from("<I",b,12)[0]==1
    n,sz=struct.unpack_from("<II",b,16);off=32;versions=[]
    for _ in range(n):
        c,z=struct.unpack_from("<II",b,off)
        assert z>=8 and off+z<=32+sz
        if c==0x32:versions.append(struct.unpack_from("<II",b,off+8))
        off+=z
    assert versions==[(2,0xf0000)],(p,versions)
commands={};preflight={}
import traceback
for t in targets:
    try:
        args,source=get_command(t)
        short=pathlib.Path(t).stem.split(".",1)[1]
        proof=out/"public-abi-proofs"/(short+".cpp")
        p=subprocess.run([str(tools/"clang++"),"-target","arm64-apple-ios15.0","-isysroot",str(sdk),"-nostdinc++","-Werror","-std=c++20","-fsyntax-only",str(proof)],capture_output=True,text=True)
        (out/"public-abi-proofs"/(short+".log")).write_text(p.stdout+p.stderr)
        assert p.returncode==0,(short,p.stderr)
        commands[t]=(args,source)
        print("PUBLIC_XNU_ABI_PROOF",short,"PASS",flush=True)
    except Exception:
        err=traceback.format_exc();preflight[t]=err
        (out/(pathlib.Path(t).name+".preflight-error.txt")).write_text(err)
        print("DART_IO_MISSING_PREFLIGHT_BLOCKED",t,err[:2000],flush=True)
def compile_inner(t):
    if t not in commands:return {"target":t,"phase":"driver-preflight","source_compiled":False,"error":preflight[t]}
    args,source=commands[t]
    dest=build/t;dest.parent.mkdir(parents=True,exist_ok=True)
    result=subprocess.run(args,cwd=build,capture_output=True,text=True,timeout=180)
    name=dest.name
    diag=out/"diagnostics"/(name+".log");diag.parent.mkdir(parents=True,exist_ok=True);diag.write_text(result.stdout+result.stderr)
    r={"target":t,"source":str(source.relative_to(src)),"source_sha256":digest(source),"command":args,"exit":result.returncode}
    if result.returncode:
        print("SMALL_GROUP_BLOCKED",group,t,result.stderr[:1600],flush=True);return r
    orig=out/"original"/name;orig.parent.mkdir(exist_ok=True);shutil.copyfile(dest,orig)
    native=out/"native"/name;native.parent.mkdir(exist_ok=True)
    if dest.read_bytes()[:4] in (bytes.fromhex("4243c0de"),bytes.fromhex("dec0170b")):
        ll=out/(name+".temporary.ll")
        subprocess.run([str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(dest),"-o",str(ll)],check=True,capture_output=True)
        assert 'target triple = "arm64-apple-ios15.0.0"' in ll.read_text()
        ll.unlink()
        subprocess.run([str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(dest),"-o",str(native)],check=True,capture_output=True)
    else:shutil.copyfile(dest,native)
    verify(native)
    imports=subprocess.check_output([str(nm),"--undefined-only","--format=posix",str(native)],text=True)
    (out/"diagnostics"/(name+".actual-imports.txt")).write_text(imports)
    actual={l.split()[0] for l in imports.splitlines() if l.split()}
    expected={"fdutils_macos":{"_ioctl"},"file_macos":{"_copyfile"},"socket_base_posix":{"_recvmsg","_sendmsg"}}[pathlib.Path(t).stem.split(".",1)[1]]
    assert expected<=actual,(t,expected-actual,actual)
    r["required_actual_unresolved_imports"]=sorted(expected)
    print("DART_PUBLIC_REAL_SYSTEM_IMPORTS",t,sorted(expected),flush=True)
    r.update(original_sha256=digest(orig),native_sha256=digest(native))
    print("SMALL_GROUP_NATIVE",group,t,r["native_sha256"],flush=True)
    return r
def compile(t):
    try:return compile_inner(t)
    except Exception:
        err=traceback.format_exc()
        (out/(pathlib.Path(t).name+".compile-exception.txt")).write_text(err)
        print("DART_IO_MISSING_COMPILE_OR_LOWER_BLOCKED",t,err[:2000],flush=True)
        return {"target":t,"phase":"compile-or-lower","error":err,"source_compiled":t in commands}
records=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    for r in pool.map(compile,targets):
        records.append(r)
        (out/"native-object-manifest.json").write_text(json.dumps(records,indent=2)+"\n")
assert len(records)==len(targets)
success=[r for r in records if "native_sha256" in r]
summary={"group":"dart-exact-open-fcntl-C-ABI-overlay","expected":2,"driver_preflight_passed":len(commands),"source_compiled":len(commands),"native_targets_verified":len(success),"successful_targets":[r["target"] for r in success],"blocked":[{k:r.get(k) for k in ("target","source","exit","phase","error")} for r in records if "native_sha256" not in r]}
if success:
    members=[out/"native"/pathlib.Path(r["target"]).name for r in success]
    archive=out/"libDartCommonEmbedderIOPartialNative.a"
    subprocess.run([str(ar),"--format=darwin","rcsD",str(archive),*map(str,members)],check=True)
    assert subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()==[p.name for p in members]
    for r,p in zip(success,members):assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(archive),p.name])).hexdigest()==r["native_sha256"]
    defined=subprocess.check_output([str(nm),"--extern-only","--defined-only","--format=posix",str(archive)],text=True)
    undefined=subprocess.check_output([str(nm),"--undefined-only","--format=posix",str(archive)],text=True)
    (out/"archive-defined-symbols.txt").write_text(defined);(out/"archive-undefined-symbols.txt").write_text(undefined)
    summary["partial_archive_sha256"]=digest(archive)
    summary["native_defined_symbol_count"]=len({l.split()[0] for l in defined.splitlines() if len(l.split())>=2})
(out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
print("DART_IO_MISSING_RESULT",json.dumps(summary),flush=True)
assert len(success)==len(targets),"Actual missing source targets blocked; partial artifacts and diagnostics preserved"

# True original source recompiles; independently compare exact old and new imports.
def symbols(path,option):
    raw=subprocess.check_output([str(nm),option,"--format=posix",str(path)],text=True)
    return {line.split()[0] for line in raw.splitlines() if line.split()}
assert len(success)==2
overlay=[]
for r in success:
    name=pathlib.Path(r["target"]).name
    old=old_payload("native",name);new=out/"native"/name
    before=symbols(old,"--undefined-only");after=symbols(new,"--undefined-only")
    wrong={"__Z5fcntliiz":"_fcntl"}
    if "file_macos" in name:wrong["__Z4openPKciz"]="_open"
    assert wrong.keys()<=before,(name,wrong,before)
    assert after==(before-wrong.keys())|set(wrong.values()),(name,sorted(before-after),sorted(after-before))
    before_defined=symbols(old,"--defined-only");after_defined=symbols(new,"--defined-only")
    assert before_defined==after_defined,(name,sorted(before_defined-after_defined),sorted(after_defined-before_defined))
    overlay.append(dict(target=r["target"],source_sha256=r["source_sha256"],old_native_sha256=digest(old),old_original_sha256=old_hashes[name][1],new_native_sha256=digest(new),new_original_sha256=r["original_sha256"],removed_imports=sorted(before-after),added_imports=sorted(after-before),defined_symbols_unchanged=len(before_defined),old_undefined=sorted(before),new_undefined=sorted(after)))
proof=out/"public-abi-proofs"/"open-fcntl-cabi.cpp"
proof.write_text("#include <fcntl.h>\nusing Open=int(*)(const char*,int,...);\nusing Fcntl=int(*)(int,int,...);\nstatic_assert(__is_same(decltype(&open),Open) && __is_same(decltype(&fcntl),Fcntl));\nint abi_call(const char* p,int fd){return open(p,0)+fcntl(fd,0,0);}\n")
fixture=proof.with_suffix(".o")
subprocess.run([str(tools/"clang++"),"-target","arm64-apple-ios15.0","-isysroot",str(sdk),"-nostdinc++","-Werror","-std=c++20","-c",str(proof),"-o",str(fixture)],check=True)
verify(fixture)
assert symbols(fixture,"--undefined-only")=={"_open","_fcntl"}
(out/"cabi-open-fcntl-overlay-manifest.json").write_text(json.dumps(dict(profile="same original source, actual same device CC1; ordinary XNU declaration-only C ABI",fixture_imports=sorted(symbols(fixture,"--undefined-only")),records=overlay),indent=2)+"\n")
print("DART_EXACT_OPEN_FCNTL_CABI_OVERLAY_VERIFIED",json.dumps(overlay),flush=True)
