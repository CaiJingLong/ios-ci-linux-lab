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
    current=rt/"fml-transitive"
    previous_closure=json.loads((current/"fml-transitive-provider-closure.json").read_text())
    previous_link=json.loads((current/"fml-transitive-link-comparison.json").read_text())
    extra=current/"libFlutterFMLTransitiveMixed.a"
    assert previous_link["previous261_exact_reproduced"] and previous_link["four_corrected_overlays"]==actual_new
    assert previous_link["previous_four_fml_archive_sha256"]==hashp(fmlarchive)==previous_closure["previous_four_archive_sha256"]
    assert hashp(extra)==previous_link["new_fml_archive_sha256"]==previous_closure["new_archive_sha256"]
    extra_files=[]
    for row in previous_closure["selected"]:
        member=pathlib.Path(row["target"]).name
        ep=current/"transitive-providers"/member;verify(ep)
        assert hashp(ep)==row["native_sha256"]==hashlib.sha256(subprocess.check_output([str(ar),"p",str(extra),member])).hexdigest()
        extra_files.append(ep)
    assert len(extra_files)==4
    ui=rt/"ui";ui251=rt/"ui251"
    ui_report=json.loads((ui251/"ui-provider-link-comparison.json").read_text())
    um=json.loads((ui/"ui-state-provider-manifest.json").read_text())
    assert um["engine_source_commit"]==eng and um["dart_source_commit"]==dartrev and um["compiler_sha256"]==hashp(clang)
    actual_command_check(um)
    up=ui/"ui_dart_state.native.o";verify(up)
    assert hashp(up)==um["native_sha256"]==ui_report["ui_native_sha256"]=="120a01a0ff2375de592dc668a558b602ad2dc18b4f48063df50075ae30d23047"
    uia=ui251/"libFlutterUIDartState.a"
    assert hashp(uia)==ui_report["ui_archive_sha256"]==ui_report["archive_sha256"][uia.name]
    assert subprocess.check_output([str(ar),"t",str(uia)],text=True).splitlines()==[up.name]
    assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(uia),up.name])).hexdigest()==hashp(up)
    actual_archives=[ra,new_tonic,final_dart,aa,fmlarchive,extra,uia]
    assert {x.name:hashp(x) for x in actual_archives}==ui_report["archive_sha256"],(ui_report["archive_sha256"],{x.name:hashp(x) for x in actual_archives})
    before=set((ui251/"with-ui-provider.undefined.txt").read_text().splitlines());assert len(before)==251
    prev_loaded=(ui251/"with-ui-provider.why-load.txt").read_text().splitlines();assert len(prev_loaded)==370
    latest=rt/"fml-ui-closure"
    five=json.loads((latest/"fml-transitive-provider-closure.json").read_text())
    five_link=json.loads((latest/"fml-transitive-link-comparison.json").read_text())
    fivela=latest/"libFlutterFMLUIClosureMixed.a"
    assert five_link["previousUI251_exact_reproduced"] and five_link["four_corrected_overlays"]==actual_new
    assert five_link["previous_four_fml_archive_sha256"]==hashp(fmlarchive)
    assert five_link["previous_transitive_four_archive_sha256"]==hashp(extra)
    assert five_link["previous_ui_archive_sha256"]==hashp(uia)
    assert hashp(fivela)==five_link["new_fml_archive_sha256"]==five["new_archive_sha256"]
    assert len(five["selected"])==5 and five["lowered_exacts"]==5 and five["source_recompiled"]==0
    five_files=[]
    for row in five["selected"]:
        p=latest/"transitive-providers"/pathlib.Path(row["target"]).name;verify(p)
        assert hashp(p)==row["native_sha256"]==hashlib.sha256(subprocess.check_output([str(ar),"p",str(fivela),p.name])).hexdigest()
        five_files.append(p)
    expected=set((latest/"ui-fml-batch.undefined.txt").read_text().splitlines());assert len(expected)==250
    expected_loaded=set((latest/"ui-fml-batch.why-load.txt").read_text().splitlines());assert len(expected_loaded)==375
    assert "__ZN3fml17MessageLoopDarwinC1Ev" in expected
    assert five_link["comparison"][-1]["undefined"]==250 and five_link["comparison"][-1]["loaded_count"]==375
    # Three independently verified complete original Flutter source TUs.
    taskmsg=rt/"task-message"
    pcdir=rt/"platform-config"
    selected=[]
    inputs=[
        (taskmsg/"common.task_runners","provider-manifest.json","common.task_runners.native.o","e49db20c3209266835ea851b1f577edeadb089091e667cdd0b099d7868912d92","obj/flutter/common/common.task_runners.o",{"__ZN7flutter11TaskRunnersC1ERKS0_","__ZN7flutter11TaskRunnersD1Ev","__ZNK7flutter11TaskRunners15GetUITaskRunnerEv"}),
        (taskmsg/"ui.platform_message","provider-manifest.json","ui.platform_message.native.o","9aed9b1291b78a7fe1669b907f19308886853470e6c62e88c2fed67687a879cd","obj/flutter/lib/ui/window/ui.platform_message.o",{"__ZN7flutter15PlatformMessageD1Ev"}),
        (pcdir,"platform-config-provider-manifest.json","platform_configuration.native.o","a3cf3d28750e138178accbfcf57b5169883feeec50b99fc8cd18cea9908ef140","obj/flutter/lib/ui/window/ui.platform_configuration.o",{"__ZN7flutter21PlatformConfigurationD1Ev"})
    ]
    provider_manifest=[]
    for directory,manifest,name,digest,target,required in inputs:
        r=json.loads((directory/manifest).read_text())
        assert r["engine_source_commit"]==eng and r["dart_source_commit"]==dartrev and r["compiler_sha256"]==hashp(clang)
        assert r["compile_exit"]==0 and r["target"]==target
        actual_command_check(r)
        proof=json.loads((directory/"driver-proof.json").read_text())
        assert proof["historical_current_cc1_equal"] and proof["target_triple"]=="arm64-apple-ios15.0.0"
        p=directory/name;verify(p)
        assert hashp(p)==digest==r["native_sha256"]
        assert required<=strong(p),(target,required-strong(p))
        assert required<=expected,(target,required-expected)
        selected.append(p)
        provider_manifest.append({"target":target,"native_sha256":digest,"profile":"complete original release iOS15 GN TU and exact historical cc1 proof","required":sorted(required),"defined":len(syms(p,True)),"undefined":len(syms(p,False))})
    # Independently compiled Darwin MessageLoop original TU; exactly one member
    # from the genuine six-object evidence archive, with original driver proof.
    fml6=rt/"fml6"
    sixrows=json.loads((fml6/"native-object-manifest.json").read_text())
    sixsum=json.loads((fml6/"summary.json").read_text())
    sixarchive=fml6/"libFlutterMissingFMLPartialNative.a"
    assert sixsum["native_targets_verified"]==sixsum["source_compiled"]==sixsum["driver_preflight_passed"]==6
    assert sixsum["message_loop_darwin_ctor_present"] and hashp(sixarchive)==sixsum["partial_archive_sha256"]=="6914aa90a0777d5aa0b408c49094cbfb16aff917171017960058a66b02511100"
    target="obj/flutter/fml/platform/darwin/fml.message_loop_darwin.o"
    r=next(r for r in sixrows if r["target"]==target);name=pathlib.Path(target).name
    assert r["exit"]==0
    actual_command_check(r)
    assert eng in (fml6/"versions.txt").read_text() and dartrev in (fml6/"versions.txt").read_text()
    proof=json.loads((fml6/"driver-proofs"/(name+".json")).read_text())
    assert proof["cc1_equal"] and proof["effective_triple"]=="arm64-apple-ios15.0.0"
    p=fml6/"native"/name;verify(p)
    assert hashp(p)==r["native_sha256"]=="81d7cbd6a105de6e520c2d603de81058765fdf62a702966d60367f211edbf463"
    assert hashp(p)==hashlib.sha256(subprocess.check_output([str(ar),"p",str(sixarchive),p.name])).hexdigest()
    assert "__ZN3fml17MessageLoopDarwinC1Ev" in strong(p)
    selected.append(p)
    provider_manifest.append({"target":target,"native_sha256":hashp(p),"profile":"complete original release iOS15 GN TU and exact historical cc1 proof; selected exact member from FML6 archive","required":["__ZN3fml17MessageLoopDarwinC1Ev"],"defined":len(syms(p,True)),"undefined":len(syms(p,False))})
    (out/"batch-provider-manifest.json").write_text(json.dumps(provider_manifest,indent=2)+"\n")
    new=tmp/"libFlutterUICommonDarwinBatch.a";newsha=archive(new,selected,tmp)
    groups={"libFlutterRuntime18.a":rfiles,"libFlutterTonicCABIRepaired.a":[tmap[n] for n in tn],"libDart534CABIClosed.a":final_df,"libFlutterLibcxxCompatibleIOS70.a":afiles,"libFlutterFMLFourProviderMixed.a":fmlfiles,"libFlutterFMLTransitiveMixed.a":extra_files,"libFlutterUIDartState.a":[up],fivela.name:five_files,new.name:selected}
    combined=rt/"combined268"
    combined_report=json.loads((combined/"combined-link-comparison.json").read_text())
    actual_archives=actual_archives+[fivela,new]
    assert {a.name:hashp(a) for a in actual_archives}==combined_report["archive_sha256"]
    assert combined_report["four_corrected_overlays"]==actual_new
    before=set((combined/"with-ui-common-darwin-batch.undefined.txt").read_text().splitlines());assert len(before)==268
    prev_loaded=(combined/"with-ui-common-darwin-batch.why-load.txt").read_text().splitlines();assert len(prev_loaded)==381
    mapping=rt/"mapping-providers"
    mm=json.loads((mapping/"fml-mapping-provider-manifest.json").read_text())
    ma=mapping/"libFlutterFMLMappingClosureMixed.a"
    assert mm["baseline_archive_sha256"]==combined_report["archive_sha256"] and mm["previous_four_corrected_overlays"]==actual_new
    assert mm["actual_previous_undefined"]==268 and mm["actual_previous_loaded"]==381
    assert mm["source_recompiled"]==0 and mm["selected_native_count"]==6 and mm["lowered_exact_retained_LTO_count"]==0
    assert hashp(ma)==mm["new_archive_sha256"]=="30235ea683a41e1d07a22843130edf006d253c4b1c7fb16931bcde4b75ce6d6b"
    assert len(mm["six_actual_imports_provided"])==6 and set(mm["six_actual_imports_provided"])<=before and not mm["six_remaining_without_prepared_provider"]
    mapfiles=[]
    for r in mm["members"]:
        p=mapping/"transitive-providers"/pathlib.Path(r["target"]).name;verify(p)
        assert r["kind"] in ("exact-retained-native","exact-indexed-retained-native")
        assert hashp(p)==r["native_sha256"]==hashlib.sha256(subprocess.check_output([str(ar),"p",str(ma),p.name])).hexdigest()
        assert syms(p,True)==set(r["actual_defined"]) and syms(p,False)==set(r["actual_undefined"])
        mapfiles.append(p)
    assert len(mapfiles)==6
    groups[ma.name]=mapfiles
    # Verify three complete original UI source TUs from x64 52750345508.
    response=rt/"response-focus"
    newfiles=[]
    providers=[]
    inputs=[
        ("ui.platform_message_response_dart","d6c60078d2946c539bf5f11f5e250e10108e3c065bb83275893fb4ec29a2e9e9","__ZN7flutter27PlatformMessageResponseDartC1EN5tonic19DartPersistentValueEN3fml6RefPtrINS3_10TaskRunnerEEERKNSt4__fl12basic_stringIcNS7_11char_traitsIcEENS7_9allocatorIcEEEE"),
        ("ui.platform_message_response_dart_port","871f0a6fbc76b3ba020ea7036a7480d57c28199ac23b743c4f561f1081a91cf8","__ZN7flutter31PlatformMessageResponseDartPortC1ExxRKNSt4__fl12basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE"),
        ("ui.view_focus","f31a48c6e947b649eb3351c2cefede8eca5f754951433a92b4c4d18c2e815ee4","__ZN7flutter22ViewFocusChangeRequestC1ExNS_14ViewFocusStateENS_18ViewFocusDirectionE")
    ]
    for name,digest,required in inputs:
        directory=response/name
        r=json.loads((directory/"provider-manifest.json").read_text())
        assert r["engine_source_commit"]==eng and r["dart_source_commit"]==dartrev and r["compiler_sha256"]==hashp(clang)
        assert r["compile_exit"]==0 and r["target"]=="obj/flutter/lib/ui/window/"+name+".o"
        actual_command_check(r)
        proof=json.loads((directory/"driver-proof.json").read_text())
        assert proof["historical_current_cc1_equal"] and proof["target_triple"]=="arm64-apple-ios15.0.0"
        p=directory/(name+".native.o");verify(p)
        assert hashp(p)==digest==r["native_sha256"]
        assert required in strong(p) and required in before
        newfiles.append(p)
        providers.append({"target":r["target"],"native_sha256":digest,"required":required,"defined":len(syms(p,True)),"undefined":len(syms(p,False))})
    ua=out/"libFlutterUIResponseFocusBatch.a"
    usha=archive(ua,newfiles,tmp)
    groups[ua.name]=newfiles
    (out/"response-focus-provider-manifest.json").write_text(json.dumps(providers,indent=2)+"\n")
    exact=rt/"strict275"
    current_report=json.loads((exact/"response-focus-mapping-link-comparison.json").read_text())
    final=current_report["comparison"][-1]
    assert final["undefined"]==275 and final["loaded_count"]==390 and final["exit"]==1
    assert current_report["archive_sha256"]=={q.name:hashp(q) for q in actual_archives+[ma,ua]}
    assert current_report["four_corrected_overlays"]==actual_new
    assert final["linker_duplicate_symbols"]==[]
    unresolved=set((exact/"with-response-focus-mapping.undefined.txt").read_text().splitlines())
    loaded_rows=(exact/"with-response-focus-mapping.why-load.txt").read_text().splitlines()
    loaded={(pathlib.Path(x.split("(",1)[0]).name,x.split("(",1)[1][:-1]) for x in loaded_rows}
    assert len(loaded)==390 and len(unresolved)==275
    group_objects={(group,p.name):p for group,files in groups.items() for p in files}
    assert loaded<=set(group_objects),loaded-set(group_objects)
    direct=tmp/"direct";direct.mkdir();fixture=direct/f.name;shutil.copyfile(f,fixture)
    scanned=[(group,name,group_objects[group,name]) for group,name in sorted(loaded)]
    scanned.append(("direct-fixture",fixture.name,fixture))
    # All real 275 unresolved spellings; classify global mangled functions
    # without declaring standard C++ constructors/methods to be C ABI errors.
    mangle=sorted(x for x in unresolved if x.startswith("__Z"))
    cxxfilt=tools/"llvm-cxxfilt"
    demangled=subprocess.check_output([str(cxxfilt),"--strip-underscore"],input="\n".join(mangle)+"\n",text=True).splitlines()
    assert len(demangled)==len(mangle)
    dm=dict(zip(mangle,demangled))
    assert dm["__Z6openatiPKciz"].startswith("openat("),dm["__Z6openatiPKciz"]
    global_functions={s:v for s,v in dm.items() if re.match(r"^[A-Za-z_][A-Za-z_0-9]*\(",v)}
    # Public C ABI header evidence, not an implementation or private SDK.
    evidence=rt/"cabi-public-headers"
    flutter_source=evidence/"file_posix.cc"
    xnu=evidence/"xnu-fcntl.h"
    compat=evidence/"isim-fcntl.h"
    fs=flutter_source.read_text();xs=xnu.read_text();cs=compat.read_text()
    assert "openat" in fs and "openat" in xs
    (out/"header-source-notes.json").write_text(json.dumps({"flutter_source_sha256":hashp(flutter_source),"xnu_public_sha256":hashp(xnu),"isim_unmodified_header_sha256":hashp(compat),"isim_has_openat":bool(re.search(r"\bopenat\b",cs)),"boundary":"Original isim release header; actual producing-stage header policy and any declarations added in that stage must be checked separately."},indent=2)+"\n")
    def context(text,name):
        lines=text.splitlines()
        return [{"line":i+1,"context":lines[max(0,i-3):i+4]} for i,l in enumerate(lines) if re.search(r"\b"+re.escape(name)+r"\b",l)]
    header_candidates={}
    for sym,pretty in global_functions.items():
        name=pretty.split("(",1)[0]
        header_candidates[sym]={"demangled":pretty,"root_name":name,"upstream_flutter_source_occurrences":context(fs,name),"xnu_public_source_header_occurrences":context(xs,name),"isim_public_header_occurrences":context(cs,name)}
    (out/"all-mangled-unresolved.json").write_text(json.dumps({"mangled_count":len(mangle),"all":dm,"global_functions":global_functions,"header_evidence":header_candidates},indent=2)+"\n")
    # Map every raw nlist from actually loaded object bytes, including direct
    # fixture. n_type 0x01 is external undefined; preserve descriptor and value.
    def undefined_nlist(p):
        b=p.read_bytes();off=32;table=None
        for _ in range(struct.unpack_from("<I",b,16)[0]):
            c,n=struct.unpack_from("<II",b,off);assert n>=8 and off+n<=len(b)
            if c==2:table=struct.unpack_from("<IIII",b,off+8)
            off+=n
        assert table,p
        symoff,nsyms,stroff,strsize=table
        found=[]
        for i in range(nsyms):
            ix,typ,sect,desc,val=struct.unpack_from("<IBBHQ",b,symoff+i*16)
            if typ&0xe0 or not typ&1 or typ&0x0e or not ix:continue
            end=b.find(b"\0",stroff+ix,stroff+strsize);assert end>=0
            name=b[stroff+ix:end].decode("utf-8")
            if name in unresolved:found.append({"symbol":name,"nlist_index":i,"n_type":f"0x{typ:02x}","n_sect":sect,"n_desc":f"0x{desc:04x}","n_value":val,"weak_reference":bool(desc&0x40)})
        return found
    # Per-target provenance from verified existing manifests. Any unmapped
    # member remains identified by exact group/name/SHA, never guessed.
    targets={}
    def register(group,records,field="target"):
        for row in records:
            if field not in row:continue
            target=row[field];name=pathlib.Path(target).name
            targets[(group,name)]=row
    register("libFlutterRuntime18.a",rm["objects"])
    register("libFlutterTonicCABIRepaired.a",tm["objects"])
    for name,record in dartpaths.items():targets[("libDart534CABIClosed.a",name)]=record
    for rec in am["members"]:targets[(aa.name,rec["name"])]=rec
    register(fmlarchive.name,prev_manifest["sources"])
    register(extra.name,previous_closure["selected"])
    targets[(uia.name,up.name)]=um
    register(fivela.name,five["selected"])
    for p,row in zip(selected,provider_manifest):targets[(new.name,p.name)]=row
    register(ma.name,mm["members"])
    for p,row in zip(newfiles,providers):targets[(ua.name,p.name)]=row
    for g,row in actual_new.items():
        grp="libFlutterTonicCABIRepaired.a" if g=="tonic" else "libDart534CABIClosed.a"
        targets[(grp,row["member"])]={**targets.get((grp,row["member"]),{}),"corrected_overlay":row,"repair_manifest":repairs[g]}
    import sqlite3
    db=next((rt/"global-index").rglob("symbol-provider-index.sqlite"))
    con=sqlite3.connect(db.as_uri()+"?mode=ro",uri=True);con.row_factory=sqlite3.Row
    refs=collections.defaultdict(list)
    for group,name,p in scanned:
        rows=undefined_nlist(p)
        if not rows:continue
        digest=hashp(p)
        for r in rows:
            sym=r.pop("symbol")
            entry={"archive":group,"member":name,"object_sha256":digest,**r}
            if sym in global_functions:
                entry["verified_manifest_record"]=targets.get((group,name),{})
                entry["index_mappings"]=[dict(v) for v in con.execute("SELECT target,source,method,artifact_id FROM mappings WHERE sha256=?",(digest,))]
                entry["index_occurrences"]=[dict(v) for v in con.execute("SELECT artifact_id,location,occurrence_policy FROM occurrences WHERE sha256=?",(digest,))]
                t=entry["verified_manifest_record"].get("target")
                entry["historical_target_row"]=[dict(v) for v in con.execute("SELECT target,source,status,command_json FROM targets WHERE target=?",(t,))] if t else []
            refs[sym].append(entry)
    primary=refs["__Z6openatiPKciz"];assert primary
    assert all(a["n_type"]=="0x01" and a["n_value"]==0 for a in primary),primary
    report={"strict_275_actual":{"artifact_id":18239799698,"unresolved":275,"loaded_archive_members":390,"direct_fixture_scanned":True,"original_archive_sha256":current_report["archive_sha256"]},"mangled_count":len(mangle),"global_functions":global_functions,"global_function_references":{s:refs[s] for s in global_functions},"all_275_referrer_counts":{s:len(refs[s]) for s in sorted(unresolved)},"unresolved_with_no_direct_nlist_entry":sorted(unresolved-set(refs)),"boundary":"Exact native nlist undefined records from actual loaded members. Header text and symbol spelling review only; no source compile, no linker or fabricated C implementation. A name match is evidence of declaration compatibility, not device runtime."}
    (out/"actual-275-nlist-referrers.json").write_text(json.dumps(refs,indent=2)+"\n")
    (out/"cabi-batch-audit.json").write_text(json.dumps(report,indent=2)+"\n")
    print("CABI_BATCH_SUMMARY",json.dumps({"scanned":len(scanned),"unresolved":len(unresolved),"mangled":len(mangle),"global_functions":global_functions,"referrer_counts":{s:len(refs[s]) for s in global_functions}}),flush=True)
    for sym in global_functions:
        print("CABI_GLOBAL",sym,json.dumps(refs[sym]),flush=True)
    for sym,info in header_candidates.items():print("CABI_HEADER",sym,json.dumps(info),flush=True)
