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
    import gzip,heapq,os
    rt=pathlib.Path(os.environ["RUNNER_TEMP"])
    prev=rt/"fml-prior-link"
    prev_report=json.loads((prev/"batch-fml-corrected-link-comparison.json").read_text())
    prev_manifest=json.loads((prev/"fml-provider-manifest.json").read_text())
    fmlarchive=prev/"libFlutterFMLFourProviderMixed.a";assert hashp(fmlarchive)==prev_report["fml_archive_sha256"]==prev_manifest["archive_sha256"]
    assert prev_report["preserved_corrected_overlay_sha256"]==actual_new
    assert prev_report["actual_corrected_tonic_sha256"]==hashp(new_tonic) and prev_report["actual_corrected_dart_sha256"]==hashp(final_dart)
    fmlfiles=[]
    for row in prev_manifest["sources"]:
        member=pathlib.Path(row["target"]).name
        q=prev/"fml-providers"/member;verify(q);assert hashp(q)==row["native_sha256"]
        assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(fmlarchive),member])).hexdigest()==row["native_sha256"]
        fmlfiles.append(q)
    assert len(fmlfiles)==4
    before=set((prev/"with-fml-four-providers.undefined.txt").read_text().splitlines());assert len(before)==261
    prev_loaded=(prev/"with-fml-four-providers.why-load.txt").read_text().splitlines();assert len(prev_loaded)==364
    current=rt/"fml-transitive"
    closure=json.loads((current/"fml-transitive-provider-closure.json").read_text())
    report=json.loads((current/"fml-transitive-link-comparison.json").read_text())
    extra=current/"libFlutterFMLTransitiveMixed.a"
    assert report["previous261_exact_reproduced"] and report["four_corrected_overlays"]==actual_new
    assert report["previous_four_fml_archive_sha256"]==hashp(fmlarchive)==closure["previous_four_archive_sha256"]
    assert hashp(extra)==report["new_fml_archive_sha256"]==closure["new_archive_sha256"]
    extra_files=[]
    for row in closure["selected"]:
        member=pathlib.Path(row["target"]).name
        p=current/"transitive-providers"/member;verify(p)
        assert hashp(p)==row["native_sha256"]==hashlib.sha256(subprocess.check_output([str(ar),"p",str(extra),member])).hexdigest()
        extra_files.append(p)
    assert len(extra_files)==4 and closure["native_reused"]==4 and closure["source_recompiled"]==0
    current_undefined=set((current/"transitive-batch.undefined.txt").read_text().splitlines());assert len(current_undefined)==244
    current_loaded=set((current/"transitive-batch.why-load.txt").read_text().splitlines());assert len(current_loaded)==368
    ui=rt/"ui"
    um=json.loads((ui/"ui-state-provider-manifest.json").read_text())
    assert um["engine_source_commit"]==eng and um["dart_source_commit"]==dartrev and um["compiler_sha256"]==hashp(clang)
    assert um["compile_exit"]==0 and um["target"].startswith("obj/flutter/lib/ui/") and um["target"].endswith("ui_dart_state.o")
    actual_command_check(um)
    up=ui/"ui_dart_state.native.o";verify(up)
    assert hashp(up)==um["native_sha256"]=="120a01a0ff2375de592dc668a558b602ad2dc18b4f48063df50075ae30d23047"
    proof=json.loads((ui/"driver-proof.json").read_text())
    assert proof["historical_current_cc1_equal"] and proof["target_triple"]=="arm64-apple-ios15.0.0"
    uidefs=syms(up,True);uirefs=syms(up,False)
    assert len(uidefs)==83 and len(uirefs)==61 and "__ZN7flutter11UIDartState7CurrentEv" in uidefs
    new=out/"libFlutterUIDartState.a";newsha=archive(new,[up],tmp)
    groups={"libFlutterRuntime18.a":rfiles,"libFlutterTonicCABIRepaired.a":[tmap[n] for n in tn],"libDart534CABIClosed.a":final_df,"libFlutterLibcxxCompatibleIOS70.a":afiles,"libFlutterFMLFourProviderMixed.a":fmlfiles,"libFlutterFMLTransitiveMixed.a":extra_files,new.name:[up]}
    strongdefs=collections.defaultdict(list)
    for group,files in groups.items():
        for p in files:
            for sym in strong(p):strongdefs[sym].append(group+"("+p.name+")")
    duplicates={sym:loc for sym,loc in strongdefs.items() if len(loc)>1}
    (out/"actual-strong-definition-candidates.json").write_text(json.dumps(duplicates,indent=2)+"\n")
    def loaded_identity(rows):
        return {(pathlib.Path(s.split("(",1)[0]).name,s.split("(",1)[1][:-1]) for s in rows}
    result=[]
    base=[ra,new_tonic,final_dart,aa,fmlarchive,extra]
    for label,archives in (("exact-fml244",base),("with-ui-provider",base+[new])):
        cmd=[str(ld),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0","-why_load","-exported_symbol","_LabFlutterRuntimeInitialize","-exported_symbol","_LabFlutterRuntimeCleanup",str(f),*map(str,archives),"-o",str(out/(label+".dylib"))]
        q=subprocess.run(cmd,capture_output=True,text=True,timeout=120);log=q.stdout+q.stderr
        (out/(label+".log")).write_text(log);(out/(label+".command.json")).write_text(json.dumps(cmd,indent=2)+"\n")
        u=set(re.findall(r"undefined symbol: (.+)",log));dups=set(re.findall(r"duplicate symbol: (.+)",log))
        loaded=sorted(set(re.findall(r"([^\s()]+\.a\([^)]*\.o\))",log)))
        (out/(label+".undefined.txt")).write_text("\n".join(sorted(u))+"\n");(out/(label+".why-load.txt")).write_text("\n".join(loaded)+"\n")
        if q.returncode:assert u or dups
        else:verify(out/(label+".dylib"),6)
        lk=loaded_identity(loaded)
        expected=loaded_identity(current_loaded)
        if label=="exact-fml244":assert u==current_undefined and lk==expected and not dups,(len(u),u-current_undefined,current_undefined-u,lk-expected,expected-lk)
        result.append({"stage":label,"exit":q.returncode,"undefined":len(u),"loaded_count":len(lk),"removed":sorted(current_undefined-u),"new":sorted(u-current_undefined),"linker_duplicate_symbols":sorted(dups),"new_archive_loaded":sorted(x[1] for x in lk if x[0]==new.name),"new_loaded_members":sorted(lk-expected),"unloaded_members":sorted(expected-lk),"ui_current_remains":"__ZN7flutter11UIDartState7CurrentEv" in u})
    summary={"previous244_exact_reproduced":True,"archive_sha256":{p.name:hashp(p) for p in base+[new]},"four_corrected_overlays":actual_new,"ui_native_sha256":hashp(up),"ui_archive_sha256":newsha,"strong_duplicate_candidates":len(duplicates),"comparison":result,"profile":"Mixed compatibility diagnostic, no full SDK or system link or VM execution; no source recompilation or lowering."}
    (out/"ui-provider-link-comparison.json").write_text(json.dumps(summary,indent=2)+"\n")
    print("UI_PROVIDER_STRICT_RESULT",json.dumps({"strong_duplicate_candidates":len(duplicates),**result[-1]}),flush=True)
    assert not result[-1]["linker_duplicate_symbols"]
    assert result[-1]["new_archive_loaded"]==[up.name]
    assert not result[-1]["ui_current_remains"]
