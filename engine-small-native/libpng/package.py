import concurrent.futures,hashlib,json,pathlib,re,shlex,shutil,struct,subprocess,sys
build,tools,out,coverage=map(pathlib.Path,sys.argv[1:5]);group=sys.argv[5];root,sdk=map(pathlib.Path,sys.argv[6:8])
build=build.resolve();tools=tools.resolve();out=out.resolve();src=build.parent.parent/"flutter/third_party"/group
clang=tools/"clang";ar=tools/"llvm-ar";nm=tools/"llvm-nm";linker=tools/"ld64.lld"
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
rows=json.loads((coverage/("next-"+group+"-targets.json")).read_text())
targets=sorted(x["target"] for x in rows)
assert group=="libpng" and len(targets)==19
coverage_rows={r["target"]:r for r in json.loads((coverage/"coverage-targets.json").read_text())}
for t in targets:
    assert coverage_rows[t]["native_occurrences"]==0 and coverage_rows[t]["bitcode_occurrences"]==0,(t,coverage_rows[t])
assert len(set(targets))==len(targets)
assert set(targets)<={t for t in (out/"all-generated-group-device-targets.txt").read_text().splitlines()}
base_rows={r["target"]:r for r in rows}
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
prior=pathlib.Path(__import__("os").environ["RUNNER_TEMP"])/"libpng-prior"
prior_manifest={r["target"]:r for r in json.loads((prior/"native-object-manifest.json").read_text()) if "native_sha256" in r}
import platform
logged={"aarch64":{"obj/flutter/third_party/libpng/arm/libpng.arm_init.o":"d59d0715652f8bfe454565eaf14f43a69e262c951bac9a92574f3b677dcd2472","obj/flutter/third_party/libpng/arm/libpng.palette_neon_intrinsics.o":"e91aaf92ac7fc08c663f8c2cfddda0640ff7d7112039e1e9355bee771f4a53bb","obj/flutter/third_party/libpng/arm/libpng.filter_neon_intrinsics.o":"92a05db8ac8bfbede2e94b99c0e6fd9aa85bb9850defaaf61a48544dd3a04e06","obj/flutter/third_party/libpng/libpng.pngerror.o":"e3e54e9368a49d4c24bf71fb126bfd6c526f69f4f1c65af3222cd8ff60108315","obj/flutter/third_party/libpng/libpng.png.o":"3bfbdfe8e4edbdb8e7242ce25087d1b4f54dcb66853af92a5f73ccd4a5bcaa2a","obj/flutter/third_party/libpng/libpng.pngmem.o":"c31e1a3cb3c00df0af891ce40f476c900177014cdc886f2455882c3c1c60119c","obj/flutter/third_party/libpng/libpng.pngget.o":"e1cbf7af189d887311e8ab3e767f42b93bfc4a6dd5d9aa495be7f3cce8ca05eb"},"x86_64":{"obj/flutter/third_party/libpng/arm/libpng.arm_init.o":"1a9e3aaf8b328f4c39ad721e366ad057409f017b1875b7b4234b33019de7359e","obj/flutter/third_party/libpng/arm/libpng.palette_neon_intrinsics.o":"76873b7a3822cd093facf367dfafb1de3dcd61a8623306c672d2a36c1d906808","obj/flutter/third_party/libpng/arm/libpng.filter_neon_intrinsics.o":"5a225f740fc728d02cf6bf61e5cae2299353feea30b1711dbd7fc9ed8c6609f4","obj/flutter/third_party/libpng/libpng.pngerror.o":"8946c8ade004d66143d66b260368c331544a1ab11d1974774d17d3351ef406df","obj/flutter/third_party/libpng/libpng.png.o":"16ce472c70b613e358844755870b19b65cce35d2a0d28cbab62047dfbb7b7e7e","obj/flutter/third_party/libpng/libpng.pngget.o":"b2d42c0a22d7db18241dedb0a4624bc6f8e3300c0c1051548a163b98156f6c13"}}[platform.machine()]
assert len(logged) in (6,7) and set(logged)<=set(targets)
assert set(prior_manifest)<=set(logged)
assert (prior/"source-revision.txt").read_text()==(out/"source-revision.txt").read_text()
commands={t:get_command(t) for t in targets}
def compile(t):
    args,source=commands[t]
    if t in logged:
        name=pathlib.Path(t).name
        proof=json.loads((prior/"driver-proofs"/(name+".json")).read_text())
        fresh=json.loads((out/"driver-proofs"/(name+".json")).read_text())
        assert proof["cc1_equal"] and proof["effective_triple"]=="arm64-apple-ios15.0.0"
        assert canonical(proof["current_cc1"])==canonical(fresh["current_cc1"]),(t,proof,fresh)
        r=prior_manifest.get(t)
        nativehash=logged[t]
        assert digest(prior/"native"/name)==nativehash
        origsha=digest(prior/"original"/name)
        if r:
            assert r["source_sha256"]==digest(source)
            assert effective_target_normalized(r["command"])==effective_target_normalized(args)
            assert r["native_sha256"]==nativehash and r["original_sha256"]==origsha
        else:
            # Interrupted map: source revision, exact pre-existing driver proof,
            # original ZIP SHA, and logged native SHA are independently retained.
            r={"target":t,"source":str(source.relative_to(src)),"source_sha256":digest(source),"source_sha_from_current_pinned_source":True,"command":args,"exit":0,"original_sha256":origsha,"native_sha256":nativehash,"prior_manifest_entry_missing":True}
        for sub,key in (("original","original_sha256"),("native","native_sha256")):
            inp=prior/sub/name;dest=out/sub/name;dest.parent.mkdir(exist_ok=True)
            assert digest(inp)==r[key],(t,sub)
            shutil.copyfile(inp,dest)
        verify(out/"native"/name)
        r={**r,"reused_verified_prior":True,"current_command":args}
        print("SMALL_GROUP_REUSED",group,t,r["native_sha256"],flush=True)
        return r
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
    r.update(original_sha256=digest(orig),native_sha256=digest(native))
    print("SMALL_GROUP_NATIVE",group,t,r["native_sha256"],flush=True)
    return r
records=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    for r in pool.map(compile,targets):
        records.append(r)
        (out/"native-object-manifest.json").write_text(json.dumps(records,indent=2)+"\n")
assert len(records)==len(targets)
success=[r for r in records if "native_sha256" in r]
assert len(success)==len(targets),f"{group} {len(success)}/{len(targets)} real native units; diagnostics retained"
members=[out/"native"/pathlib.Path(r["target"]).name for r in success]
archive=out/("libFlutter"+group.capitalize()+"Native.a")
subprocess.run([str(ar),"--format=darwin","rcsD",str(archive),*map(str,members)],check=True)
assert subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()==[p.name for p in members]
for r,p in zip(success,members):assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(archive),p.name])).hexdigest()==r["native_sha256"]
defined=subprocess.check_output([str(nm),"--extern-only","--defined-only","--format=posix",str(archive)],text=True)
undefined=subprocess.check_output([str(nm),"--undefined-only","--format=posix",str(archive)],text=True)
(out/"archive-defined-symbols.txt").write_text(defined)
(out/"archive-undefined-symbols.txt").write_text(undefined)
for sym in ("_png_create_read_struct","_png_read_info","_png_read_image","_png_create_write_struct","_png_write_info","_png_destroy_read_struct"):
    assert any(line.split() and line.split()[0]==sym for line in defined.splitlines()),sym
cmd=[str(linker),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0","-force_load",str(archive),"-o",str(out/"isolated-system-runtime-probe.dylib")]
r=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
log=r.stdout+r.stderr
(out/"strict-link.log").write_text(log)
(out/"strict-link.exit").write_text(str(r.returncode)+"\n")
syms=sorted(set(re.findall(r"undefined symbol: (.+)",log)))
(out/"strict-link.undefined.txt").write_text("\n".join(syms)+"\n")
if r.returncode:assert syms,log
summary={"group":group,"native_targets_verified":len(success),"reused_native_targets":sum(bool(r.get("reused_verified_prior")) for r in success),"archive_sha256":digest(archive),"strict_isolated_exit":r.returncode,"strict_isolated_undefined_count":len(syms),"system_or_other_dependencies":syms}
(out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
print("SMALL_GROUP_RESULT",json.dumps(summary),flush=True)
