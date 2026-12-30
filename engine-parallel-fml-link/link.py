#!/usr/bin/env python3
"""Link-only diagnostic of real Flutter runtime init, Tonic and Dart objects.

No existing source object is recompiled. Exact x64-produced historical Dart
native bytes are consumed on both Linux hosts. This is a mixed compatibility
profile diagnostic, never a coherent framework, iOS system link, or VM execution.
"""
import collections,hashlib,json,pathlib,re,shlex,shutil,struct,subprocess,sys,tarfile,tempfile
tools,out,runtime,tonic,dart,active,prior,corrected=map(pathlib.Path,sys.argv[1:]);out=out.resolve()
clang=tools/"clang";ar=tools/"llvm-ar";nm=tools/"llvm-nm";ld=tools/"ld64.lld"
eng="95122026668d749d712dbdb069255e7385e5029f"
dartrev="a1c36d80a694895d4174b7229251261d7d524d2d"
def hashp(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def verify(p,kind=1):
    with p.open("rb") as f:
        h=f.read(32)
        assert len(h)==32 and struct.unpack_from("<II",h)==(0xfeedfacf,0x0100000c)
        assert struct.unpack_from("<I",h,12)[0]==kind
        n,sz=struct.unpack_from("<II",h,16)
        data=f.read(sz)
    off=0;versions=[]
    for _ in range(n):
        c,s=struct.unpack_from("<II",data,off)
        assert s>=8 and off+s<=len(data)
        if c==0x32:versions.append(struct.unpack_from("<II",data,off+8))
        off+=s
    assert versions==[(2,0xf0000)],(p,versions)
def syms(p,defined):
    cmd=[str(nm),"--extern-only","--defined-only" if defined else "--undefined-only","--format=posix",str(p)]
    s=subprocess.check_output(cmd,text=True)
    return {l.split()[0] for l in s.splitlines() if l.strip()}
def strong(p):
    b=p.read_bytes();off=32;table=None
    for _ in range(struct.unpack_from("<I",b,16)[0]):
        cmd,n=struct.unpack_from("<II",b,off)
        assert n>=8 and off+n<=len(b)
        if cmd==2:table=struct.unpack_from("<IIII",b,off+8)
        off+=n
    if not table:return set()
    symoff,nsyms,stroff,strsize=table
    result=set()
    for i in range(nsyms):
        ix,typ,sect,desc,val=struct.unpack_from("<IBBHQ",b,symoff+i*16)
        if typ&0xe0 or not typ&1 or not ix or desc&0x80 or (typ&0x0e)==0:continue
        end=b.find(b"\0",stroff+ix,stroff+strsize);assert end>=0
        result.add(b[stroff+ix:end].decode("utf-8"))
    return result
def archive(p,files,root):
    assert len({f.name for f in files})==len(files)
    subprocess.run([str(ar),"--format=darwin","rcsD",str(p),*map(str,files)],check=True)
    assert subprocess.check_output([str(ar),"t",str(p)],text=True).splitlines()==[f.name for f in files]
    ex=root/(p.stem+"-extracted");ex.mkdir()
    subprocess.run([str(ar),"x",str(p)],cwd=ex,check=True)
    assert {f.name for f in ex.iterdir()}=={f.name for f in files}
    for f in files:assert hashp(ex/f.name)==hashp(f)
    return hashp(p)
def actual_command_check(r):
    args=r["command"]
    assert "-target" in args and args[args.index("-target")+1]=="arm64-apple-ios15.0",r["target"]
    assert "-DNDEBUG" in args,r["target"]
    mode=[v for v in args if v.startswith("-DFLUTTER_RUNTIME_MODE=")]
    assert mode in ([],["-DFLUTTER_RUNTIME_MODE=3"]),r["target"]
    if r["target"].startswith("obj/flutter/runtime/"):assert mode==["-DFLUTTER_RUNTIME_MODE=3"]
    assert "-stdlib=libc++" in args and "-nostdinc++" in args,r["target"]
rm=json.loads((runtime/"flutter-runtime-device-stage-manifest.json").read_text())
tm=json.loads((tonic/"tonic-device-stage-manifest.json").read_text())
assert rm["engine_source_commit"]==tm["engine_source_commit"]==eng
assert rm["dart_source_commit"]==tm["dart_source_commit"]==dartrev
assert rm["compiler_sha256"]==tm["compiler_sha256"]==hashp(clang)
assert rm["verified"]==18 and rm["expected"]==19 and rm["reused"]==18
assert tm["verified"]==tm["expected"]==22
producer=json.loads((dart/"PRODUCER_MANIFEST.json").read_text())
assert producer["engine"]==eng and producer["dart"]==dartrev and producer["clang"]=="07d67299a15ce03b053736e2d31a668ee0576987" and producer["target"]=="arm64-apple-ios15.0"
native=dart/"native/dart-aot-native-device-objects.tar.gz"
assert hashp(native)=="3111ac55a24a5107cd31e1f57610ce8c8dc8a2ddfbbc94ee726b959e3332ad62"
am=json.loads((active/"final-profile-manifest.json").read_text());aa=active/"libFlutterLibcxxCompatibleIOS70.a"
assert hashp(aa)==am["active_ios_archive_sha256"]
activehash={r["name"]:r["native_sha256"] for r in am["members"] if r["name"]!=am["inactive_alternate"]}
assert len(activehash)==70
f=out/"fixture.o";shutil.copyfile(corrected/"fixture.o",f);verify(f)
fixture_defs=syms(f,True);fixture_undef=syms(f,False)
assert {"_LabFlutterRuntimeInitialize","_LabFlutterRuntimeCleanup"}<=fixture_defs
entry={s for s in fixture_undef if "DartVMInitializer" in s and ("InitializeE" in s or "CleanupE" in s)}
assert len(entry)==2,(entry,fixture_undef)
print("REAL_FIXTURE_ENTRY_REFS",sorted(entry),flush=True)
with tempfile.TemporaryDirectory() as td:
    tmp=pathlib.Path(td);groups={};meta={}
    rfiles=[]
    for r in rm["objects"]:
        actual_command_check(r)
        if "native_sha256" not in r:
            assert r["target"]=="obj/flutter/runtime/runtime.dart_vm.o"
            continue
        p=runtime/"flutter-runtime-native"/r["target"]
        assert hashp(p)==r["native_sha256"];verify(p);rfiles.append(p)
    assert len(rfiles)==18
    assert entry<=set().union(*(syms(p,True) for p in rfiles))
    groups["runtime18"]=rfiles
    ra=tmp/"libFlutterRuntime18.a";meta[ra.name]=archive(ra,rfiles,tmp)
    tfiles=[]
    for r in tm["objects"]:
        actual_command_check(r)
        p=tonic/"tonic-native"/r["target"];assert hashp(p)==r["native_sha256"];verify(p);tfiles.append(p)
    assert len(tfiles)==22
    groups["tonic22"]=tfiles
    ta=tonic/"libFlutterTonicDeviceStage.a";assert hashp(ta)==tm["archive_sha256"]
    tx=tmp/"tonic-extract";tx.mkdir();subprocess.run([str(ar),"x",str(ta)],cwd=tx,check=True)
    assert {p.name for p in tx.iterdir()}=={p.name for p in tfiles}
    for p in tfiles:assert hashp(tx/p.name)==hashp(p)
    meta[ta.name]=hashp(ta)
    dx=tmp/"dart";dx.mkdir()
    with tarfile.open(native,"r:gz") as tar:
        members=tar.getmembers();lookup={m.name:m for m in members}
        assert len(lookup)==len(members)
        manifest=json.load(tar.extractfile(lookup["native-device-object-manifest.json"]))
        rows=manifest["objects"]
        assert len(rows)==534 and {r["path"] for r in rows}=={m.name for m in members if m.isfile() and m.name.startswith("obj/") and m.name.endswith(".o")}
        dfiles=[];dartpaths={}
        for i,r in enumerate(rows):
            rel=pathlib.PurePosixPath(r["path"]);assert not rel.is_absolute() and ".." not in rel.parts
            p=dx/(f"{i:03d}-"+rel.name)
            with tar.extractfile(lookup[r["path"]]) as inp,p.open("wb") as dst:shutil.copyfileobj(inp,dst)
            assert hashp(p)==r["sha256"];verify(p);dfiles.append(p)
            dartpaths[p.name]={"target":str(rel),"sha256":r["sha256"]}
    (out/"dart-member-paths.json").write_text(json.dumps(dartpaths,indent=2)+"\n")
    groups["dart534"]=dfiles
    da=tmp/"libDart534Historical.a";meta[da.name]=archive(da,dfiles,tmp)
    ax=tmp/"active-extract";ax.mkdir();subprocess.run([str(ar),"x",str(aa)],cwd=ax,check=True)
    assert {p.name for p in ax.iterdir()}==set(activehash)
    afiles=sorted(ax.iterdir())
    for p in afiles:assert hashp(p)==activehash[p.name];verify(p)
    groups["libcxx70"]=afiles;meta[aa.name]=hashp(aa)
    print("VERIFIED_EXISTING_NATIVE_INPUTS",[(k,len(v)) for k,v in groups.items()],flush=True)
    prior_report=json.loads((prior/"runtime-integration-audit.json").read_text())
    corrected_report=json.loads((corrected/"icu-cabi-closed-runtime-comparison.json").read_text())
    assert prior_report["archive_sha256"]==corrected_report["old_archive_sha256"]==meta
    assert hashp(f)==prior_report["fixture_sha256"]==corrected_report["fixture_sha256"]
    expected_base=set((corrected/"corrected-after.undefined.txt").read_text().splitlines())
    assert len(expected_base)==249
    baseline_loaded=(corrected/"corrected-after.why-load.txt").read_text().splitlines();assert len(baseline_loaded)==359
    repairs={g:json.loads((corrected/(g+"-repair-manifest.json")).read_text()) for g in ("tonic","dart","icu-putil","icu-umapfile")}
    assert all(r["defined_identical"] for r in repairs.values())
    actual_new={}
    # Reuse exact existing four corrected native bytes; verification includes
    # original replaced target hashes and unchanged real defined symbol sets.
    changed=tmp/"overlays";changed.mkdir()
    for group,r in repairs.items():
        if group=="tonic":
            old=next(p for p in tfiles if p.name==pathlib.Path(r["target"]).name)
        else:
            old=next(p for p in dfiles if dartpaths[p.name]["target"]==r["target"])
        cp=corrected/(group+"-corrected-native.o");verify(cp)
        assert hashp(old)==r["old_native_sha256"] and hashp(cp)==r["new_native_sha256"]
        assert syms(old,True)==syms(cp,True) and strong(old)==strong(cp),(group,r["target"])
        dst=changed/old.name;shutil.copyfile(cp,dst);assert hashp(dst)==hashp(cp)
        actual_new[group]={"target":r["target"],"old_sha256":hashp(old),"new_sha256":hashp(dst),"member":old.name}
    (out/"exact-four-corrected-overlays.json").write_text(json.dumps(actual_new,indent=2)+"\n")
    tp=next(p for p in tfiles if p.name==actual_new["tonic"]["member"])
    tmap={p.name:p for p in tfiles};tmap[tp.name]=changed/tp.name
    tn=subprocess.check_output([str(ar),"t",str(ta)],text=True).splitlines()
    new_tonic=tmp/"libFlutterTonicCABIRepaired.a"
    assert archive(new_tonic,[tmap[n] for n in tn],tmp)==corrected_report["new_tonic_archive_sha256"]==hashp(corrected/"libFlutterTonicCABIRepaired.a")
    dart_replacements={actual_new[g]["member"]:changed/actual_new[g]["member"] for g in ("dart","icu-putil","icu-umapfile")}
    assert len(dart_replacements)==3
    final_dart=tmp/"libDart534CABIClosed.a"
    final_df=[dart_replacements.get(p.name,p) for p in dfiles]
    assert archive(final_dart,final_df,tmp)==corrected_report["new_dart_archive_sha256"]
    # Use only the four genuine original target provider objects identified
    # by the completed 28-artifact batch audit. Three are retained native bytes;
    # the fourth is exact previously compiled bitcode, not a source rebuild.
    rt=pathlib.Path(__import__("os").environ["RUNNER_TEMP"])
    audited=json.loads((rt/"fml-audit"/"batch-provider-report.json").read_text())
    required=set(audited["exact_symbols"]);assert len(required)==7 and required<=expected_base
    fmlpath=out/"fml-providers";fmlpath.mkdir()
    selections=[
        ("fml.logging.o",rt/"fml-dep6"/"reused-fml-native/obj/flutter/fml/fml.logging.o","2d4a422f6c4521bc591d6b945bcac6d61f7d69983a80cef6dc39658e4f06b390","obj/flutter/fml/fml.logging.o"),
        ("fml.message_loop_task_queues.o",rt/"fml-mixed87"/"consumed-native/fml.message_loop_task_queues.o","cc684dca7192229c1217de92cbf56356db0c5b53fa4f442f5433ece98620cd56","obj/flutter/fml/fml.message_loop_task_queues.o"),
        ("fml.trace_event.o",rt/"fml-mixed87"/"consumed-native/fml.trace_event.o","b11ba5b2814b2a391d7ea9e173562299e4cf357af4871cc5ec9314fc72ef9d27","obj/flutter/fml/fml.trace_event.o")]
    fmlfiles=[];fml_manifest=[]
    for name,source,expected,target in selections:
        assert hashp(source)==expected;verify(source)
        dst=fmlpath/name;shutil.copyfile(source,dst);assert hashp(dst)==expected
        actual=syms(dst,True)&required
        verified={c["symbol"] for c in audited["all_candidate_definitions"] if c["sha256"]==expected and c["kind"]=="native-arm64-iphoneos15" and not c["loaded_final249"]}
        assert actual==verified and actual
        fmlfiles.append(dst)
        fml_manifest.append({"target":target,"kind":"retained-native","native_sha256":expected,"provided_exact_symbols":sorted(actual),"mixed_historical_profile":True})
    raw=rt/"fml-raw69"/"native-subset/objects/obj/flutter/fml/time/fml.time_point.o"
    rawsha="a030cf404850f1ac0d3752570bd707c28a796d8831cf4a78c01e04c9f0ba6a12"
    assert hashp(raw)==rawsha
    assert raw.read_bytes()[:4] in (bytes.fromhex("4243c0de"),bytes.fromhex("dec0170b"))
    ir=tmp/"time_point.ll"
    ircmd=[str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(raw),"-o",str(ir)]
    subprocess.run(ircmd,check=True,capture_output=True)
    assert 'target triple = "arm64-apple-ios15.0.0"' in ir.read_text()
    dst=fmlpath/"fml.time_point.o"
    lower=[str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(raw),"-o",str(dst)]
    subprocess.run(lower,check=True,capture_output=True);verify(dst)
    actual=syms(dst,True)&required
    verified={c["symbol"] for c in audited["all_candidate_definitions"] if c["sha256"]==rawsha and c["kind"]=="raw-llvm-bitcode"}
    assert actual==verified and len(actual)==1
    fmlfiles.append(dst)
    fml_manifest.append({"target":"obj/flutter/fml/time/fml.time_point.o","kind":"lowering-exact-retained-LTO-not-source-rebuild","original_sha256":rawsha,"native_sha256":hashp(dst),"lowering_command":lower,"provided_exact_symbols":sorted(actual),"mixed_historical_profile":True})
    assert set().union(*(set(x["provided_exact_symbols"]) for x in fml_manifest))==required
    fmlarchive=out/"libFlutterFMLFourProviderMixed.a"
    fmlhash=archive(fmlarchive,fmlfiles,tmp)
    (out/"fml-provider-manifest.json").write_text(json.dumps({"archive_sha256":fmlhash,"source_recompiled":0,"raw_lto_lowered":1,"native_provider_objects_reused":3,"sources":fml_manifest,"source_plan":audited["actual_planned_provider_source"]},indent=2)+"\n")
    # Mach-O nlist strong definition audit over exactly corrected archive members
    # plus new selected FML objects, not obsolete replaced bytes.
    strongdefs=collections.defaultdict(list)
    groups={"runtime18":rfiles,"tonic22corrected":[tmap[n] for n in tn],"dart534corrected":final_df,"libcxx70":afiles,"FML4":fmlfiles}
    for group,files in groups.items():
        for p in files:
            verify(p)
            for s in strong(p):strongdefs[s].append(group+":"+p.name)
    duplicates={s:loc for s,loc in strongdefs.items() if len(loc)>1}
    (out/"actual-strong-definition-candidates.json").write_text(json.dumps(duplicates,indent=2)+"\n")
    print("FML_BATCH_STRONG_DUPLICATE_CANDIDATES",len(duplicates),flush=True)
    def loaded_identity(rows):
        return {pathlib.Path(a.split("(",1)[0]).name+"("+a.split("(",1)[1] for a in rows}
    result=[]
    for label,archives in (("exact-corrected-before",[ra,new_tonic,final_dart,aa]),("with-fml-four-providers",[ra,new_tonic,final_dart,aa,fmlarchive])):
        cmd=[str(ld),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0","-why_load","-exported_symbol","_LabFlutterRuntimeInitialize","-exported_symbol","_LabFlutterRuntimeCleanup",str(f),*map(str,archives),"-o",str(out/(label+".dylib"))]
        q=subprocess.run(cmd,capture_output=True,text=True,timeout=120);log=q.stdout+q.stderr
        (out/(label+".log")).write_text(log);(out/(label+".command.json")).write_text(json.dumps(cmd,indent=2)+"\n")
        u=set(re.findall(r"undefined symbol: (.+)",log));dups=set(re.findall(r"duplicate symbol: (.+)",log))
        loaded=sorted(set(re.findall(r"([^\s()]+\.a\([^)]*\.o\))",log)))
        (out/(label+".undefined.txt")).write_text("\n".join(sorted(u))+"\n");(out/(label+".why-load.txt")).write_text("\n".join(loaded)+"\n")
        if q.returncode:assert u or dups
        else:verify(out/(label+".dylib"),6)
        if label=="exact-corrected-before":
            assert u==expected_base and loaded_identity(loaded)==loaded_identity(baseline_loaded) and not dups
        result.append({"stage":label,"exit":q.returncode,"undefined":len(u),"undefined_symbols":sorted(u),"loaded_count":len(loaded),"loaded":sorted(loaded_identity(loaded)),"removed_from_corrected":sorted(expected_base-u),"new_from_corrected":sorted(u-expected_base),"seven_required_remaining":sorted(required&u),"linker_duplicate_symbols":sorted(dups)})
    after=result[-1]
    summary={"base_exact_reproduced":True,"preserved_corrected_overlay_sha256":actual_new,"actual_corrected_tonic_sha256":hashp(new_tonic),"actual_corrected_dart_sha256":hashp(final_dart),"fml_archive_sha256":fmlhash,"strong_duplicate_candidates":len(duplicates),"comparison":result,"mixed_historical_profile":True,"source_recompiled":0,"raw_lto_lowered":1,"native_provider_objects_reused":3}
    (out/"batch-fml-corrected-link-comparison.json").write_text(json.dumps(summary,indent=2)+"\n")
    print("FML_CORRECTED_BATCH_RESULT",json.dumps({k:v for k,v in after.items() if k in ("exit","undefined","loaded_count","removed_from_corrected","new_from_corrected","seven_required_remaining","linker_duplicate_symbols")}),flush=True)
    assert not after["linker_duplicate_symbols"]
