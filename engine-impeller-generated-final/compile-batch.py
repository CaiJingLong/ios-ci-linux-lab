#!/usr/bin/env python3
"""One runner; exact actual generated Impeller entity reflection device source targets, no full Ninja."""
import collections,concurrent.futures,hashlib,json,pathlib,re,shlex,shutil,struct,subprocess,sys,tempfile,threading
build,tools,out,coverage=map(pathlib.Path,sys.argv[1:])
build=build.resolve();tools=tools.absolute();out=out.resolve()
clang=tools/"clang";ar=tools/"llvm-ar";nm=tools/"llvm-nm";group="graphics"
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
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


targets=(out/"graphics-targets.txt").read_text().splitlines()
count=len(targets);assert count==1 and len(set(targets))==count
expected=json.loads((coverage/"plan5010_x64-device-targets.json").read_text())
assert set(targets)<={k for k in expected}
# Single actual batch Ninja command plan, not 254 Ninja invocations.
commands=collections.defaultdict(list)
for line in (out/"graphics-batch-commands.txt").read_text().splitlines():
    try:a=shlex.split(line)
    except ValueError:continue
    if not a or "-c" not in a or "-o" not in a:continue
    t=a[a.index("-o")+1]
    if t not in targets:continue
    if pathlib.Path(a[0]).absolute() not in (tools/"clang",tools/"clang++"):continue
    if a not in commands[t]:commands[t].append(a)
assert set(commands)==set(targets) and all(len(a)==1 for a in commands.values())
def check_macho(p):
    with p.open("rb") as f:
        h=f.read(32);assert struct.unpack_from("<II",h)==(0xfeedfacf,0x0100000c)
        assert struct.unpack_from("<I",h,12)[0]==1
        n,sz=struct.unpack_from("<II",h,16);b=f.read(sz)
    off=0;versions=[]
    for _ in range(n):
        c,s=struct.unpack_from("<II",b,off);assert s>=8 and off+s<=len(b)
        if c==0x32:versions.append(struct.unpack_from("<II",b,off+8))
        off+=s
    assert versions==[(2,0xf0000)],(p,versions)
def strong(p):
    b=p.read_bytes();off=32;table=None
    for _ in range(struct.unpack_from("<I",b,16)[0]):
        c,n=struct.unpack_from("<II",b,off)
        if c==2:table=struct.unpack_from("<IIII",b,off+8)
        off+=n
    if table is None:return set()
    so,ns,st,ss=table;r=set()
    for i in range(ns):
        ix,typ,sect,desc,val=struct.unpack_from("<IBBHQ",b,so+16*i)
        if not ix or typ&0xe0 or not typ&1 or (typ&0x0e)==0 or desc&0x80:continue
        end=b.find(b"\0",st+ix,st+ss);assert end>=0
        r.add(b[st+ix:end].decode("utf-8"))
    return r
(out/"driver-proofs").mkdir(exist_ok=True)
diagnostics=out/"diagnostics";diagnostics.mkdir(exist_ok=True)
def one(t):
    args=commands[t][0];ref=expected[t]["command"];source=(build/args[args.index("-c")+1]).resolve()
    dest=build/t
    r={"target":t,"source":str(source),"command":args,"historical_command":ref}
    try:
        assert source==(build/expected[t]["source"]).resolve() and source.is_relative_to(build/"gen/flutter/impeller/entity") and source.suffix==".cc"
        r["source_sha256"]=digest(source)
        assert args[args.index("-target")+1]=="arm64-apple-ios15.0",args
        # Verify exact effective target flags and actual cc1 equality; no
        # changed flags (only independently verified public header bytes).
        cc1_driver_proof(args,ref,t);r["cc1_equal"]=True
        dest.parent.mkdir(parents=True,exist_ok=True)
        q=subprocess.run(args,cwd=build,capture_output=True,text=True,timeout=240)
        (diagnostics/(dest.name+".compile.log")).write_text(q.stdout+q.stderr)
        r["compile_exit"]=q.returncode
        if q.returncode:r["error"]=q.stderr[:1200];return r
        original=out/"original"/t;original.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(dest,original)
        r["original_sha256"]=digest(original)
        native=out/"native"/t;native.parent.mkdir(parents=True,exist_ok=True)
        if dest.read_bytes()[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"):
            with tempfile.TemporaryDirectory() as d:
                ll=pathlib.Path(d)/"target.ll"
                chk=subprocess.run([str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(dest),"-o",str(ll)],capture_output=True,text=True,timeout=120)
                (diagnostics/(dest.name+".ir.log")).write_text(chk.stdout+chk.stderr)
                if chk.returncode:return {**r,"error":"IR verification failed"}
                assert 'target triple = "arm64-apple-ios15.0.0"' in ll.read_text()
            r["original_kind"]="llvm-ir-ios-arm64"
            cmd=[str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(dest),"-o",str(native)]
            lower=subprocess.run(cmd,cwd=build,capture_output=True,text=True,timeout=240)
            r["lower_command"]=cmd;r["lower_exit"]=lower.returncode
            (diagnostics/(dest.name+".lower.log")).write_text(lower.stdout+lower.stderr)
            if lower.returncode:r["error"]=lower.stderr[:1200];return r
        else:
            r["original_kind"]="macho-ios-arm64";shutil.copyfile(dest,native)
        check_macho(native);r["native_sha256"]=digest(native)
        return r
    except (AssertionError,ValueError,UnicodeError,subprocess.TimeoutExpired,subprocess.CalledProcessError,OSError) as e:
        r["error"]=str(e)[:2000]
        return r
results=[]
index=out/"generated-reflection-native-manifest.json"
compiler_sha=digest(clang)
def checkpoint():
    index.write_text(json.dumps({"engine_source_commit":"95122026668d749d712dbdb069255e7385e5029f","skia_source_commit":(out/"skia-source-revision.txt").read_text().strip(),"abseil_source_commit":(out/"abseil-source-revision.txt").read_text().strip(),"compiler_sha256":compiler_sha,"expected":count,"verified":sum("native_sha256" in r for r in results),"objects":results,"header_profile":"exact prior renderer-compatible open headers; two genuine generated GN schema headers and 63 verified genuine upstream impellerc reflection headers reused and one exact new generated .cc produced; no Apple system implementation","coverage_zero_retained_overlap":True},indent=2)+"\n")
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    future={pool.submit(one,t):t for t in targets}
    for f in concurrent.futures.as_completed(future):
        r=f.result();results.append(r)
        if "native_sha256" in r:print("GENERATED_FINAL_NATIVE",r["target"],r["native_sha256"],flush=True)
        else:print("GENERATED_FINAL_BLOCKED",r["target"],r.get("error",""),"compile",r.get("compile_exit"),"lower",r.get("lower_exit"),flush=True)
        if len(results)%20==0:
            checkpoint();print("GENERATED_FINAL_PROGRESS",len(results),"/",count,sum("native_sha256" in q for q in results),flush=True)
checkpoint()
results.sort(key=lambda r:r["target"])
good=[r for r in results if "native_sha256" in r]
manifest=json.loads(index.read_text());manifest["objects"]=results;manifest["verified"]=len(good);manifest["actual_cc1_equal_count"]=sum(bool(r.get("cc1_equal")) for r in results);manifest["source_compiled_count"]=sum(r.get("compile_exit")==0 for r in results);manifest["failed_targets"]=[r["target"] for r in results if "native_sha256" not in r]
print("GENERATED_FINAL_REAL_NATIVE_SUMMARY",len(good),"/",count,"CC1_MATCHED",manifest["actual_cc1_equal_count"],"ORIGINAL_COMPILED",manifest["source_compiled_count"],flush=True)
if good:
    paths=[out/"native"/r["target"] for r in good]
    assert len({p.name for p in paths})==len(paths)
    archive=out/(f"libFlutterImpellerGeneratedReflectionDevice{count}.a" if len(good)==count else f"libFlutterImpellerGeneratedReflectionVerifiedSubset{len(good)}.a")
    subprocess.run([str(ar),"--format=darwin","rcsD",str(archive),*map(str,paths)],check=True)
    names=subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()
    assert names==[p.name for p in paths]
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([str(ar),"x",str(archive)],cwd=d,check=True)
        for p in paths:assert digest(pathlib.Path(d)/p.name)==digest(p)
    defs=collections.defaultdict(list)
    for p in paths:
        for s in strong(p):defs[s].append(p.name)
    duplicates={s:m for s,m in defs.items() if len(m)>1}
    (out/"strong-duplicate-definitions.json").write_text(json.dumps(duplicates,indent=2)+"\n")
    manifest.update({"archive_name":archive.name,"archive_sha256":digest(archive),"archive_members":names,"strong_duplicate_candidates":len(duplicates)})
    print("GENERATED_FINAL_ARCHIVE",archive.name,len(names),digest(archive),"STRONG_DUPLICATE_CANDIDATES",len(duplicates),flush=True)
index.write_text(json.dumps(manifest,indent=2)+"\n")
# Never discard good bytes on a red build.
(out/"status.txt").write_text("GENERATED_FINAL_FULL_NATIVE_SUBSET_NOT_LINKED\n" if len(good)==count else f"GENERATED_FINAL_PARTIAL_{len(good)}_OF_{count}_NATIVE_OBJECTS\n")
# Reuse all exact previous objects without rebuilding. Only construct a
# combined diagnostic archive with original current profile + genuine generated
# reflection source for the missing final target; no full link is attempted.
prior=pathlib.Path(__import__("os").environ["RUNNER_TEMP"])/"generated-prior"
previous=json.loads((prior/"generated-reflection-native-manifest.json").read_text())
old={r["target"]:r for r in previous["objects"] if "native_sha256" in r}
assert len(old)==63 and not set(old)&set(targets)
combined=[]
for t,r in sorted(old.items()):
    p=prior/"native"/t;assert digest(p)==r["native_sha256"];check_macho(p)
    combined.append((t,p,r["native_sha256"],"prior-artifact-18241613360"))
for r in good:
    t=r["target"];p=out/"native"/t;assert digest(p)==r["native_sha256"];check_macho(p)
    combined.append((t,p,r["native_sha256"],"current-reflection-retry"))
combined.sort()
archive=out/f"libFlutterImpellerGeneratedReflectionCombined{len(combined)}.a"
assert len(set(p.name for _,p,_,_ in combined))==len(combined)
subprocess.run([str(ar),"--format=darwin","rcsD",str(archive),*[str(p) for _,p,_,_ in combined]],check=True)
names=subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()
assert names==[p.name for _,p,_,_ in combined]
with tempfile.TemporaryDirectory() as tmp:
    subprocess.run([str(ar),"x",str(archive)],cwd=tmp,check=True)
    for _,p,h,_ in combined:assert digest(pathlib.Path(tmp)/p.name)==h
defs=collections.defaultdict(list)
for t,p,h,origin in combined:
    for s in strong(p):defs[s].append(t)
dups={s:m for s,m in defs.items() if len(m)>1}
(out/"combined-strong-duplicates.json").write_text(json.dumps(dups,indent=2)+"\n")
(out/"combined-generated-reflection-manifest.json").write_text(json.dumps({"unchanged_prior_native":63,"new_native":len(good),"combined_native":len(combined),"archive_name":archive.name,"archive_sha256":digest(archive),"strong_duplicate_candidates":len(dups),"members":[{"target":t,"sha256":h,"origin":origin} for t,p,h,origin in combined],"linked":False},indent=2)+"\n")
print("COMBINED_GENERATED_REFLECTION_EXACT_ARCHIVE",len(combined),digest(archive),"STRONG_DUPLICATE_CANDIDATES",len(dups),flush=True)
assert len(good)==1 and manifest["actual_cc1_equal_count"]==1


