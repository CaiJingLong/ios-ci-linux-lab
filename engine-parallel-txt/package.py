import concurrent.futures,hashlib,json,pathlib,re,shlex,shutil,struct,subprocess,sys
build,tools,out,coverage=map(pathlib.Path,sys.argv[1:5]);group=sys.argv[5];root,sdk=map(pathlib.Path,sys.argv[6:8])
build=build.resolve();tools=tools.resolve();out=out.resolve();src=build.parent.parent/"flutter"/group
clang=tools/"clang";ar=tools/"llvm-ar";nm=tools/"llvm-nm";linker=tools/"ld64.lld"
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
assert group=="txt"
# Use actual historical complete original device plan, selecting only exact GN object output.
import os
plan=pathlib.Path(os.environ["RUNNER_TEMP"])/"plan"/"ninja-commands.txt"
rows=[]
for line in plan.read_text().splitlines():
    try:args=shlex.split(line)
    except ValueError:
        assert "obj/flutter/txt/" not in line,line
        continue
    if not args or "-c" not in args or "-o" not in args:continue
    target=args[args.index("-o")+1]
    if not target.startswith("obj/flutter/txt/") or not target.endswith(".o"):continue
    triples=[]
    for i,a in enumerate(args):
        if a.startswith(("--target=","-target=")):triples.append(a.split("=",1)[1])
        elif a in ("--target","-target") and i+1<len(args):triples.append(args[i+1])
    if not triples or triples[-1]!="arm64-apple-ios15.0":continue
    rows.append({"target":target,"source":args[args.index("-c")+1],"command":args})
coverage_rows={r["target"]:r for r in json.loads((coverage/"coverage-targets.json").read_text())}
all_targets=sorted(r["target"] for r in rows)
assert len(set(all_targets))==len(all_targets)
targets=[t for t in all_targets if coverage_rows[t]["native_occurrences"]==0 and coverage_rows[t]["bitcode_occurrences"]==0]
print("ORIGINAL_MISSING_TXT_TARGETS",len(targets),targets,flush=True)
assert len(targets)==15 and len({pathlib.Path(t).name for t in targets})==15
import sqlite3
db=next((pathlib.Path(os.environ["RUNNER_TEMP"])/"global-index").rglob("symbol-provider-index.sqlite"))
conn=sqlite3.connect(db.as_uri()+"?mode=ro",uri=True);conn.row_factory=sqlite3.Row
grows={}
for t in targets:
    row=conn.execute("SELECT target,source,status FROM targets WHERE target=?",(t,)).fetchone();assert row is not None
    mappings=[dict(m) for m in conn.execute("SELECT mappings.*,objects.kind,objects.platform,objects.minos,objects.triple,objects.status AS object_status FROM mappings JOIN objects USING(sha256) WHERE target=?",(t,))]
    retained=[m for m in mappings if "ios-arm64" in m["kind"] or (m["platform"]==2 and m["minos"]==0xf0000)]
    assert not retained,(t,retained)
    grows[t]={"target_row":dict(row),"mappings":mappings}
(out/"global-missing-target-verification.json").write_text(json.dumps(grows,indent=2)+"\n")
assert set(targets)<={t for t in (out/"all-generated-group-device-targets.txt").read_text().splitlines()}
base_rows={r["target"]:r for r in rows if r["target"] in targets}
assert sum(r["source"].endswith("platform_mac.mm") for r in base_rows.values())==1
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
    try:commands[t]=get_command(t)
    except Exception:
        err=traceback.format_exc();preflight[t]=err
        (out/(pathlib.Path(t).name+".preflight-error.txt")).write_text(err)
        print("TXT_MISSING_PREFLIGHT_BLOCKED",t,err[:2000],flush=True)
# Exact same-source/command proof and preprocessor token equality of the
# eleven already-successful original native objects. Do not recompile them.
prior=pathlib.Path(os.environ["RUNNER_TEMP"])/"previous-txt"
prior_rows=json.loads((prior/"native-object-manifest.json").read_text())
prior_summary=json.loads((prior/"summary.json").read_text())
prior_archive=prior/"libFlutterMissingTxtPartialNative.a"
assert len(prior_rows)==15 and prior_summary["native_targets_verified"]==11
assert digest(prior_archive)==prior_summary["partial_archive_sha256"]=="fe06dd7da32ac344e89bad8e7226fbd0329559232a73e12e16106fcc8216c91e"
assert (prior/"source-revision.txt").read_text()==(out/"source-revision.txt").read_text()
reused={r["target"]:r for r in prior_rows if "native_sha256" in r}
failed={r["target"] for r in prior_rows if "native_sha256" not in r}
assert len(reused)==11 and len(failed)==4 and set(reused)|failed==set(targets)
assert len(commands)==15
def preprocessed(t,stage):
    args,source=commands[t];name=pathlib.Path(t).name
    assert digest(source)==reused[t]["source_sha256"]
    priorproof=json.loads((prior/"driver-proofs"/(name+".json")).read_text())
    currentproof=json.loads((out/"driver-proofs"/(name+".json")).read_text())
    assert priorproof["cc1_equal"] and canonical(priorproof["current_cc1"])==canonical(currentproof["current_cc1"]),(t,"driver profile")
    pre=out/(name+"."+stage+".temporary.ii")
    cmd=[];i=0
    while i<len(args):
        a=args[i];i+=1
        if a in ("-MF","-MT","-MQ"):
            i+=1;continue
        if a in ("-MD","-MMD","-MP","-MG"):continue
        if a=="-o":
            cmd+=["-o",str(pre)];i+=1;continue
        if a=="-c":cmd+=["-E","-P"];continue
        cmd.append(a)
    result=subprocess.run(cmd,cwd=build,capture_output=True,text=True,timeout=180)
    assert result.returncode==0,(t,stage,result.stderr)
    h=digest(pre);pre.unlink();return h
before={t:preprocessed(t,"before-public-header-additions") for t in sorted(reused)}
# Exact actual public Flutter DEPS googletest header input, no gtest compile.
gtest=src.parent/"third_party/googletest"
pin="e9907112b47255d50b4d343e7e2160bce8dc85d1"
assert not (gtest/"googletest/include/gtest/gtest_prod.h").is_file()
if not (gtest/".git").is_dir():
    gtest.mkdir(parents=True,exist_ok=True)
    subprocess.run(["git","-C",str(gtest),"init","-q"],check=True)
    subprocess.run(["git","-C",str(gtest),"-c","protocol.version=2","fetch","--depth","1","https://chromium.googlesource.com/external/github.com/google/googletest",pin],check=True)
    subprocess.run(["git","-C",str(gtest),"checkout","--detach","FETCH_HEAD"],check=True)
assert subprocess.check_output(["git","-C",str(gtest),"rev-parse","HEAD"],text=True).strip()==pin
gt_header=gtest/"googletest/include/gtest/gtest_prod.h";assert gt_header.is_file()
(out/"gtest-header-provenance.json").write_text(json.dumps({"pin":pin,"path":str(gt_header.relative_to(gtest)),"sha256":digest(gt_header)},indent=2)+"\n")
# Publicly documented real symbol, no value or implementation.
# Apple official Objective-C declaration page:
# https://developer.apple.com/documentation/coretext/kctfontvariationattribute?language=objc
ct=sdk/"System/Library/Frameworks/CoreText.framework/Headers/CTFontDescriptor.h"
old=ct.read_text();anchor="CT_EXPORT const CFStringRef kCTFontTraitsAttribute;"
assert old.count(anchor)==1 and "kCTFontVariationAttribute" not in old
new=old.replace(anchor,anchor+"\nCT_EXPORT CFStringRef const kCTFontVariationAttribute;")
ct.write_text(new)
(out/"CTFontDescriptor-before.h").write_text(old)
(out/"CTFontDescriptor-after.h").write_text(new)
(out/"public-CoreText-declaration-provenance.json").write_text(json.dumps({"official_documentation":"https://developer.apple.com/documentation/coretext/kctfontvariationattribute?language=objc","documented_declaration":"extern CFStringRef const kCTFontVariationAttribute;","compatibility_declaration":"CT_EXPORT CFStringRef const kCTFontVariationAttribute;","implementation_supplied":False,"old_sha256":hashlib.sha256(old.encode()).hexdigest(),"new_sha256":digest(ct)},indent=2)+"\n")
after={t:preprocessed(t,"after-public-header-additions") for t in sorted(reused)}
(out/"reuse-preprocessor-token-proof.json").write_text(json.dumps({t:{"before_sha256":before[t],"after_sha256":after[t],"equal":before[t]==after[t]} for t in before},indent=2)+"\n")
assert before==after,"prior11 token changes: no mixed-profile reuse claimed"
print("TXT_PREVIOUS11_PREPROCESSED_TOKENS_IDENTICAL",len(before),flush=True)
def compile_inner(t):
    if t not in commands:return {"target":t,"phase":"driver-preflight","source_compiled":False,"error":preflight[t]}
    args,source=commands[t]
    if t in reused:
        r=reused[t];name=pathlib.Path(t).name
        assert digest(source)==r["source_sha256"] and effective_target_normalized(r["command"])==effective_target_normalized(args)
        for sub,key in (("original","original_sha256"),("native","native_sha256")):
            inp=prior/sub/name;dest=out/sub/name;dest.parent.mkdir(exist_ok=True)
            assert digest(inp)==r[key];shutil.copyfile(inp,dest)
        assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(prior_archive),name])).hexdigest()==r["native_sha256"]
        verify(out/"native"/name)
        print("TXT_EXACT_REUSED",t,r["native_sha256"],flush=True)
        return {**r,"reused_prior_native":True,"preprocessed_tokens_equal":True,"current_command":args}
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
    if t.endswith("platform_mac.o"):
        refs=subprocess.check_output([str(nm),"--undefined-only","--format=posix",str(native)],text=True)
        defs=subprocess.check_output([str(nm),"--defined-only","--format=posix",str(native)],text=True)
        symbol="_kCTFontVariationAttribute"
        assert any(l.split() and l.split()[0]==symbol for l in refs.splitlines())
        assert not any(l.split() and l.split()[0]==symbol for l in defs.splitlines())
        r["documented_CoreText_import_undefined"]=symbol
    print("SMALL_GROUP_NATIVE",group,t,r["native_sha256"],flush=True)
    return r
def compile(t):
    try:return compile_inner(t)
    except Exception:
        err=traceback.format_exc()
        (out/(pathlib.Path(t).name+".compile-exception.txt")).write_text(err)
        print("TXT_MISSING_COMPILE_OR_LOWER_BLOCKED",t,err[:2000],flush=True)
        return {"target":t,"phase":"compile-or-lower","error":err,"source_compiled":t in commands}
records=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    for r in pool.map(compile,targets):
        records.append(r)
        (out/"native-object-manifest.json").write_text(json.dumps(records,indent=2)+"\n")
assert len(records)==len(targets)
success=[r for r in records if "native_sha256" in r]
summary={"group":"fifteen-original-missing-txt-device-targets","expected":15,"driver_preflight_passed":len(commands),"source_compiled":len(failed),"reused_native_count":len(reused),"prior11_preprocessed_tokens_equal":True,"native_targets_verified":len(success),"successful_targets":[r["target"] for r in success],"blocked":[{k:r.get(k) for k in ("target","source","exit","phase","error")} for r in records if "native_sha256" not in r]}
if success:
    members=[out/"native"/pathlib.Path(r["target"]).name for r in success]
    archive=out/"libFlutterMissingTxtPartialNative.a"
    subprocess.run([str(ar),"--format=darwin","rcsD",str(archive),*map(str,members)],check=True)
    assert subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()==[p.name for p in members]
    for r,p in zip(success,members):assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(archive),p.name])).hexdigest()==r["native_sha256"]
    defined=subprocess.check_output([str(nm),"--extern-only","--defined-only","--format=posix",str(archive)],text=True)
    undefined=subprocess.check_output([str(nm),"--undefined-only","--format=posix",str(archive)],text=True)
    (out/"archive-defined-symbols.txt").write_text(defined);(out/"archive-undefined-symbols.txt").write_text(undefined)
    summary["partial_archive_sha256"]=digest(archive)
    summary["platform_mac_native_present"]=any(r["target"].endswith("platform_mac.o") for r in success)
(out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
print("TXT_MISSING_RESULT",json.dumps(summary),flush=True)
assert len(success)==len(targets),"Actual missing source targets blocked; partial artifacts and diagnostics preserved"
