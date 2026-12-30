import concurrent.futures,hashlib,json,pathlib,re,shlex,shutil,struct,subprocess,sys
build,tools,out,coverage=map(pathlib.Path,sys.argv[1:5]);group=sys.argv[5];root,sdk=map(pathlib.Path,sys.argv[6:8])
build=build.resolve();tools=tools.resolve();out=out.resolve();src=build.parent.parent/"flutter/third_party/skia"
clang=tools/"clang";ar=tools/"llvm-ar";nm=tools/"llvm-nm";linker=tools/"ld64.lld"
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
assert group=="skia-noncore-batch"
# Use actual historical complete original device plan, selecting only exact GN object output.
import os
plan=pathlib.Path(os.environ["RUNNER_TEMP"])/"plan"/"ninja-commands.txt"
rows=[]
for line in plan.read_text().splitlines():
    try:args=shlex.split(line)
    except ValueError:
        assert "obj/flutter/third_party/skia/" not in line,line
        continue
    if not args or "-c" not in args or "-o" not in args:continue
    target=args[args.index("-o")+1]
    if not target.startswith("obj/flutter/third_party/skia/") or not target.endswith(".o"):continue
    triples=[]
    for i,a in enumerate(args):
        if a.startswith(("--target=","-target=")):triples.append(a.split("=",1)[1])
        elif a in ("--target","-target") and i+1<len(args):triples.append(args[i+1])
    if not triples or triples[-1]!="arm64-apple-ios15.0":continue
    rows.append({"target":target,"source":args[args.index("-c")+1],"command":args})
coverage_rows={r["target"]:r for r in json.loads((coverage/"coverage-targets.json").read_text())}
all_targets=sorted(r["target"] for r in rows)
assert len(set(all_targets))==len(all_targets)
import sqlite3,collections
db=next((pathlib.Path(os.environ["RUNNER_TEMP"])/"global-index").rglob("symbol-provider-index.sqlite"))
conn=sqlite3.connect(db.as_uri()+"?mode=ro",uri=True);conn.row_factory=sqlite3.Row
proofs={line.split(" ",1)[1] for line in (pathlib.Path(os.environ["RUNNER_TEMP"])/"skia-old"/"skia-verified-objects.txt").read_text().splitlines()}
assert len(proofs)==581
groups=collections.defaultdict(list)
for r in rows:
    t=r["target"];parts=pathlib.PurePosixPath(t).parts;owner=parts[5] if len(parts)>5 and parts[4]=="modules" else "wrapper-root";targetname=pathlib.Path(t).name.split(".",1)[0]
    groups[(owner,targetname)].append(t)
inventory={};eligible=[]
for key,ts in groups.items():
    candidate=[];retained={}
    for t in ts:
        cov=coverage_rows[t]
        mapped=[dict(m) for m in conn.execute("SELECT mappings.*,objects.kind,objects.platform,objects.minos,objects.triple,objects.status AS object_status FROM mappings JOIN objects USING(sha256) WHERE target=?",(t,))]
        present=[m for m in mapped if "ios-arm64" in m["kind"] or (m["platform"]==2 and m["minos"]==0xf0000)]
        if present or cov["native_occurrences"] or cov["bitcode_occurrences"]:retained[t]=present
        elif t in proofs and cov["status"]=="compiled-evidence-only-payload-not-retained":candidate.append(t)
    inventory["/".join(key)]={"plan_targets":sorted(ts),"proof_only_no_retained":sorted(candidate),"retained_targets":retained}
    if key[1]!="skia" and candidate:eligible.append(key)
(out/"skia-noncore-target-groups.json").write_text(json.dumps(inventory,indent=2)+"\n")
print("SKIA_NONCORE_GROUP_COUNTS",json.dumps({k:{"plan":len(v["plan_targets"]),"proof_only":len(v["proof_only_no_retained"]),"retained":len(v["retained_targets"])} for k,v in inventory.items()}),flush=True)
assert eligible,"No actual noncore proof-only targets"
prior=pathlib.Path(os.environ["RUNNER_TEMP"])/"skshaper-restored"
prior_rows=json.loads((prior/"native-object-manifest.json").read_text())
prior_summary=json.loads((prior/"summary.json").read_text())
prior_archive=prior/"libFlutterSkiaNoncoreRecoveredNative.a"
assert prior_summary["group"]=="//flutter/skia/modules/skshaper:skshaper" and prior_summary["native_targets_verified"]==6
assert digest(prior_archive)==prior_summary["partial_archive_sha256"]=="61e2a9ff03d4825b4afdeb570f207de3ad0f964e563241d55d0d99a87de96460"
excluded={}
for r in prior_rows:
    t=r["target"];name=pathlib.Path(t).name;np=prior/"native"/name
    assert digest(np)==r["native_sha256"]==hashlib.sha256(subprocess.check_output([str(ar),"p",str(prior_archive),name])).hexdigest()
    assert digest(prior/"original"/name)==r["original_sha256"]
    excluded[t]=r["native_sha256"]
assert len(excluded)==6
all_proofonly=sum(len(inventory["/".join(k)]["proof_only_no_retained"]) for k in eligible)
assert all_proofonly==44,all_proofonly
selection={}
target_groups={}
for key in eligible:
    inv=inventory["/".join(key)]
    ts=[t for t in inv["proof_only_no_retained"] if t not in excluded]
    if not ts:continue
    owner,targetname=key
    label="//flutter/skia/"+("modules/"+owner if owner!="wrapper-root" else "")+":"+targetname
    label=label.replace("skia/:","skia:")
    selection[label]={"complete_plan_targets":inv["plan_targets"],"selected_missing_targets":sorted(ts),"retained_before":inv["retained_targets"],"previously_restored":{t:excluded[t] for t in inv["proof_only_no_retained"] if t in excluded}}
    for t in ts:
        assert t not in target_groups
        target_groups[t]=label
targets=sorted(target_groups)
assert len(targets)==38 and set(targets).isdisjoint(excluded)
assert len({pathlib.Path(t).name for t in targets})==len(targets)
assert set(targets)<={t for t in (out/"all-generated-group-device-targets.txt").read_text().splitlines()}
base_rows={r["target"]:r for r in rows if r["target"] in targets}
all_rows={r["target"]:r for r in rows}
gn=pathlib.Path(sys.argv[8]);group_proof_errors={}
for label,rec in selection.items():
    try:
        desc=subprocess.check_output([str(gn),"desc",str(build),label,"sources","--script-executable="+sys.executable],text=True,stderr=subprocess.STDOUT)
        safe=label.rsplit(":",1)[1]
        (out/(safe+"-original-GN-sources.txt")).write_text(desc)
        actual_sources={line.strip().removeprefix("//") for line in desc.splitlines() if line.strip().startswith("//") and line.strip().endswith((".cc",".cpp",".c",".m",".mm",".S"))}
        plan_sources={all_rows[t]["source"].removeprefix("../../") for t in rec["complete_plan_targets"]}
        assert actual_sources==plan_sources,(label,actual_sources-plan_sources,plan_sources-actual_sources)
        rec["actual_GN_complete_source_set_equal"]=True
    except Exception as e:
        group_proof_errors[label]=str(e);rec["actual_GN_complete_source_set_equal"]=False
print("SKIA_NONCORE_BATCH_CHOSEN",json.dumps({k:len(v["selected_missing_targets"]) for k,v in selection.items()}),"EXCLUDED_EXACT_PRIOR_SKSHAPER",len(excluded),flush=True)
for t in targets:assert t in proofs
(out/"chosen-groups.json").write_text(json.dumps({"groups":selection,"targets":targets,"excluded_prior_recovered":excluded,"historical_proof_only":True,"retained_before":0,"gn_group_errors":group_proof_errors},indent=2)+"\n")
assert all(r["source"].startswith("../../flutter/third_party/skia/") for r in base_rows.values())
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
        assert target_groups[t] not in group_proof_errors,group_proof_errors.get(target_groups[t])
        commands[t]=get_command(t)
    except Exception:
        err=traceback.format_exc();preflight[t]=err
        (out/(pathlib.Path(t).name+".preflight-error.txt")).write_text(err)
        print("SKIA_PROOF_ONLY_PREFLIGHT_BLOCKED",t,err[:2000],flush=True)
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
    r.update(original_sha256=digest(orig),native_sha256=digest(native))
    print("SMALL_GROUP_NATIVE",group,t,r["native_sha256"],flush=True)
    return r
def compile(t):
    try:return compile_inner(t)
    except Exception:
        err=traceback.format_exc()
        (out/(pathlib.Path(t).name+".compile-exception.txt")).write_text(err)
        print("SKIA_PROOF_ONLY_COMPILE_OR_LOWER_BLOCKED",t,err[:2000],flush=True)
        return {"target":t,"phase":"compile-or-lower","error":err,"source_compiled":t in commands}
records=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    for r in pool.map(compile,targets):
        records.append(r)
        (out/"native-object-manifest.json").write_text(json.dumps(records,indent=2)+"\n")
assert len(records)==len(targets)
success=[r for r in records if "native_sha256" in r]
summary={"group":"batch-remaining-noncore-skia-proof-only","historical_compiled_proof_only":True,"restored_target_identities":len(success),"expected":len(targets),"excluded_previously_restored":excluded,"driver_preflight_passed":len(commands),"source_compiled":len(commands),"native_targets_verified":len(success),"successful_targets":[r["target"] for r in success],"blocked":[{k:r.get(k) for k in ("target","source","exit","phase","error")} for r in records if "native_sha256" not in r],"archives":{}}
for label,rec in selection.items():
    successes=[r for r in success if target_groups[r["target"]]==label]
    if not successes:continue
    members=[out/"native"/pathlib.Path(r["target"]).name for r in successes]
    safe=label.rsplit(":",1)[1]
    archive=out/("libFlutterSkiaRecovered_"+safe+".a")
    subprocess.run([str(ar),"--format=darwin","rcsD",str(archive),*map(str,members)],check=True)
    assert subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()==[p.name for p in members]
    for r,p in zip(successes,members):assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(archive),p.name])).hexdigest()==r["native_sha256"]
    defined=subprocess.check_output([str(nm),"--extern-only","--defined-only","--format=posix",str(archive)],text=True)
    undefined=subprocess.check_output([str(nm),"--undefined-only","--format=posix",str(archive)],text=True)
    (out/(safe+"-defined-symbols.txt")).write_text(defined);(out/(safe+"-undefined-symbols.txt")).write_text(undefined)
    summary["archives"][label]={"name":archive.name,"sha256":digest(archive),"restored_members":[r["target"] for r in successes],"expected_missing":len(rec["selected_missing_targets"]),"retained_before_count":len(rec["retained_before"]),"complete_missing_subset":len(successes)==len(rec["selected_missing_targets"])}
(out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
print("SKIA_NONCORE_BATCH_RESTORED_RESULT",json.dumps(summary),flush=True)
assert len(success)==len(targets),"Actual proof-only source targets blocked; partial artifacts and diagnostics preserved"
