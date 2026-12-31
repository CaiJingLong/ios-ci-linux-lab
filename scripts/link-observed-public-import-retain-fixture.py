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
    previous=rt/"response275"
    prev275=json.loads((previous/"response-focus-mapping-link-comparison.json").read_text())
    baseline_archives=actual_archives+[ma,ua]
    assert prev275["previous268_exact_reproduced"] and prev275["four_corrected_overlays"]==actual_new
    assert {p.name:hashp(p) for p in baseline_archives}==prev275["archive_sha256"]
    assert hashp(ua)==hashp(previous/"libFlutterUIResponseFocusBatch.a")==prev275["response_focus_archive_sha256"]
    current=set((previous/"with-response-focus-mapping.undefined.txt").read_text().splitlines());assert len(current)==275
    load0=set((previous/"with-response-focus-mapping.why-load.txt").read_text().splitlines());assert len(load0)==390
    assert prev275["comparison"][-1]["undefined"]==len(current) and prev275["comparison"][-1]["loaded_count"]==len(load0)
    # A complete original previously absent response base TU, from Window8.
    windows=rt/"window8";wdir=windows/"ui.platform_message_response"
    wm=json.loads((wdir/"provider-manifest.json").read_text())
    assert wm["engine_source_commit"]==eng and wm["dart_source_commit"]==dartrev and wm["compiler_sha256"]==hashp(clang)
    assert wm["target"]=="obj/flutter/lib/ui/window/ui.platform_message_response.o" and wm["compile_exit"]==0
    actual_command_check(wm)
    wp=wdir/"ui.platform_message_response.native.o";verify(wp)
    assert hashp(wp)==wm["native_sha256"]=="0fe27910989afebc90030f8761ae4147f5984f6923f9e0e0f2cdf6ba9c2583f2"
    proof=json.loads((wdir/"driver-proof.json").read_text())
    assert proof["historical_current_cc1_equal"] and proof["target_triple"]=="arm64-apple-ios15.0.0"
    required={"__ZN7flutter23PlatformMessageResponseC2Ev","__ZN7flutter23PlatformMessageResponseD2Ev"}
    assert required<=strong(wp) and required<=current
    windowbase=out/"libFlutterUIResponseBase.a";wsha=archive(windowbase,[wp],tmp)
    # Replace only the original actually loaded file_posix object, keeping every
    # other member byte identical and in the same archive order.
    correction=rt/"openat"
    cm=json.loads((correction/"openat-cabi-provider-manifest.json").read_text())
    assert cm["engine_source_commit"]==eng and cm["dart_source_commit"]==dartrev and cm["compiler_sha256"]==hashp(clang)
    assert cm["target"]=="obj/flutter/fml/platform/posix/fml.file_posix.o" and cm["compile_exit"]==0
    actual_command_check(cm)
    proof=json.loads((correction/"driver-proof.json").read_text())
    assert proof["historical_current_cc1_equal"] and proof["target_triple"]=="arm64-apple-ios15.0.0"
    cr=cm["comparison"]
    old=next(p for p in mapfiles if p.name=="fml.file_posix.o")
    cp=correction/"file_posix.native.o";verify(cp)
    assert hashp(old)==cr["old_native_sha256"]=="54717f3675e99b9590a98fd6974a0545acb2c576fa1ac295131107cead1e069b"
    assert hashp(cp)==cm["native_sha256"]==cr["corrected_native_sha256"]=="87ee52c490c2ca14680560995753257c00fc79f696e0dcad7f03764a6a40636e"
    assert syms(old,True)==syms(cp,True) and strong(old)==strong(cp)
    assert len(strong(old))==17 and len(syms(old,False))==len(syms(cp,False))==45
    removed=syms(old,False)-syms(cp,False);added=syms(cp,False)-syms(old,False)
    assert removed=={"__Z6openatiPKciz"} and added=={"_openat"}
    assert cr["undefined_removed"]==sorted(removed) and cr["undefined_added"]==sorted(added)
    assert not cr["strong_removed"] and not cr["strong_added"] and not cr["all_extern_defined_removed"] and not cr["all_extern_defined_added"]
    assert cr["old_native_untouched"] and not cr["strict_link_performed"]
    assert "__Z6openatiPKciz" in current
    oldnames=subprocess.check_output([str(ar),"t",str(ma)],text=True).splitlines()
    assert set(oldnames)=={p.name for p in mapfiles} and len(oldnames)==len(mapfiles)==6
    replacement_dir=tmp/"openat-cabi";replacement_dir.mkdir()
    corrected_member=replacement_dir/old.name;shutil.copyfile(cp,corrected_member)
    assert hashp(corrected_member)==hashp(cp)
    byname={p.name:p for p in mapfiles};byname[old.name]=corrected_member
    corrected_mapfiles=[byname[n] for n in oldnames]
    corrected_map=out/"libFlutterFMLMappingClosureCABI.a";csha=archive(corrected_map,corrected_mapfiles,tmp)
    assert subprocess.check_output([str(ar),"t",str(corrected_map)],text=True).splitlines()==oldnames
    member_delta={}
    for n in oldnames:
        h1=hashlib.sha256(subprocess.check_output([str(ar),"p",str(ma),n])).hexdigest()
        h2=hashlib.sha256(subprocess.check_output([str(ar),"p",str(corrected_map),n])).hexdigest()
        member_delta[n]={"old_sha256":h1,"new_sha256":h2}
        assert (h1!=h2)==(n==old.name)
    (out/"exact-openat-replacement-manifest.json").write_text(json.dumps({"target":cm["target"],"comparison":cr,"archive_members":member_delta,"old_archive_sha256":hashp(ma),"new_archive_sha256":csha,"response_base_native_sha256":hashp(wp)},indent=2)+"\n")
    candidate_archives=actual_archives+[corrected_map,ua,windowbase]
    candidate_groups={k:v for k,v in groups.items() if k!=ma.name}
    candidate_groups[corrected_map.name]=corrected_mapfiles
    candidate_groups[windowbase.name]=[wp]
    strongdefs=collections.defaultdict(list)
    for group,files in candidate_groups.items():
        for p in files:
            for sym in strong(p):strongdefs[sym].append(group+"("+p.name+")")
    duplicates={sym:loc for sym,loc in strongdefs.items() if len(loc)>1}
    (out/"actual-strong-definition-candidates.json").write_text(json.dumps(duplicates,indent=2)+"\n")
    def loaded_identity(rows,normalize=False):
        pairs={(pathlib.Path(s.split("(",1)[0]).name,s.split("(",1)[1][:-1]) for s in rows}
        return {(ma.name if a==corrected_map.name else a,b) for a,b in pairs} if normalize else pairs
    baseline_loaded=loaded_identity(load0)
    results=[]
    for label,archives in (("exact-response275",baseline_archives),("with-openat-cabi-and-response-base",candidate_archives)):
        cmd=[str(ld),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0","-why_load","-exported_symbol","_LabFlutterRuntimeInitialize","-exported_symbol","_LabFlutterRuntimeCleanup",str(f),*map(str,archives),"-o",str(out/(label+".dylib"))]
        q=subprocess.run(cmd,capture_output=True,text=True,timeout=120);log=q.stdout+q.stderr
        (out/(label+".log")).write_text(log);(out/(label+".command.json")).write_text(json.dumps(cmd,indent=2)+"\n")
        u=set(re.findall(r"undefined symbol: (.+)",log));dups=set(re.findall(r"duplicate symbol: (.+)",log))
        loaded=sorted(set(re.findall(r"([^\s()]+\.a\([^)]*\.o\))",log)))
        (out/(label+".undefined.txt")).write_text("\n".join(sorted(u))+"\n");(out/(label+".why-load.txt")).write_text("\n".join(loaded)+"\n")
        if q.returncode:assert u or dups
        else:verify(out/(label+".dylib"),6)
        lk=loaded_identity(loaded)
        norm=loaded_identity(loaded,True)
        if label=="exact-response275":assert u==current and lk==baseline_loaded and not dups,(len(u),u-current,current-u,lk-baseline_loaded,baseline_loaded-lk)
        results.append({"stage":label,"exit":q.returncode,"undefined":len(u),"loaded_count":len(lk),"removed":sorted(current-u),"new":sorted(u-current),"linker_duplicate_symbols":sorted(dups),"corrected_archive_loaded":sorted(x[1] for x in lk if x[0]==corrected_map.name),"response_base_loaded":sorted(x[1] for x in lk if x[0]==windowbase.name),"new_loaded_members_normalized":sorted(norm-baseline_loaded),"unloaded_members_normalized":sorted(baseline_loaded-norm),"mangled_openat_remaining":"__Z6openatiPKciz" in u,"real_c_openat_remaining":"_openat" in u})
    summary={"previous275_exact_reproduced":True,"archive_sha256":{p.name:hashp(p) for p in candidate_archives},"baseline_archive_sha256":{p.name:hashp(p) for p in baseline_archives},"four_corrected_overlays":actual_new,"old_mapping_archive_sha256":hashp(ma),"new_mapping_archive_sha256":hashp(corrected_map),"window_base_archive_sha256":wsha,"openat_correction":member_delta,"strong_duplicate_candidates":len(duplicates),"comparison":results,"profile":"Mixed compatibility diagnostic, actual source C declaration corrected; no fake system or SDK, no compile/lower or device execution."}
    (out/"openat-base-link-comparison.json").write_text(json.dumps(summary,indent=2)+"\n")
    print("OPENAT_BASE_STRICT_RESULT",json.dumps({"strong_duplicate_candidates":len(duplicates),**results[-1]}),flush=True)
    import sqlite3
    db=next((rt/"global-index").rglob("symbol-provider-index.sqlite"))
    con=sqlite3.connect(db.as_uri()+"?mode=ro",uri=True);con.row_factory=sqlite3.Row
    rows={}
    for sym in results[-1]["new"]:
        records=[]
        for rec in con.execute("SELECT symbols.sha256,symbols.binding,symbols.visibility,objects.kind,objects.platform,objects.minos,objects.triple,objects.status FROM symbols JOIN objects USING(sha256) WHERE symbol=? AND direction='defined'",(sym,)):
            d=dict(rec);h=d["sha256"]
            d["mappings"]=[dict(x) for x in con.execute("SELECT target,method,artifact_id,source FROM mappings WHERE sha256=?",(h,))]
            d["occurrences"]=[dict(x) for x in con.execute("SELECT artifact_id,location,occurrence_policy FROM occurrences WHERE sha256=?",(h,))]
            d["dispositions"]=[v[0] for v in con.execute("SELECT disposition FROM dispositions WHERE sha256=?",(h,))]
            records.append(d)
        rows[sym]=records
    (out/"fresh-global-providers.json").write_text(json.dumps(rows,indent=2)+"\n")
    counts={s:{"definitions":len(rs),"kinds":sorted(set(r["kind"] for r in rs)),"targets":sorted(set(m["target"] for r in rs for m in r["mappings"]))} for s,rs in rows.items()}
    (out/"fresh-global-counts.json").write_text(json.dumps(counts,indent=2)+"\n")
    print("GLOBAL_FRESH_COUNTS",json.dumps(counts),flush=True)
    assert not results[-1]["linker_duplicate_symbols"]
    assert required|{"__Z6openatiPKciz"}<=set(results[-1]["removed"])
    assert old.name in results[-1]["corrected_archive_loaded"] and results[-1]["response_base_loaded"]==[wp.name]
    assert not results[-1]["mangled_openat_remaining"] and results[-1]["real_c_openat_remaining"]

    # Independent link-only reference contract, not system SDK definitions or
    # runtime implementation. Use only positive unambiguous strong imports
    # observed at the identical install name in both publication variants.
    contract=rt/"public-import-contract"/"public-import-contract.json"
    ref=json.loads(contract.read_text())
    assert ref["engine"]==eng and ref["release"]=="3.50.3" and ref["residual_count"]==273
    assert ref["claims"]=={"official_binary_used_for_inventory_only":True,"sdk_supplied":False,"system_implementation":False,"source_link_performed":False,"runtime_verified":False}
    assert len(ref["records"])==2
    residualfile=rt/"residual273"/"with-openat-cabi-and-response-base.undefined.txt"
    expected273=set(residualfile.read_text().splitlines())
    assert hashp(residualfile)==ref["residual_sha256"]
    assert (out/"with-openat-cabi-and-response-base.undefined.txt").read_bytes()==residualfile.read_bytes()
    assert len(expected273)==273 and results[-1]["undefined"]==273 and results[-1]["loaded_count"]==391 and results[-1]["exit"]==1
    normal=ref["records"][ref["default_variant"]]
    other=next(v for k,v in ref["records"].items() if k!=ref["default_variant"])
    n=normal["exact_residual_contract"]["matched"];o=other["exact_residual_contract"]["matched"]
    assert len(n)==len(o)==211
    assert set(n)|set(normal["exact_residual_contract"]["unseen"])|set(normal["exact_residual_contract"]["ambiguous"])==expected273
    providers={}
    rejected={}
    for sym,r in sorted(n.items()):
        rr=o.get(sym)
        if not rr or rr["install_name"]!=r["install_name"] or rr["weak_reference"]!=r["weak_reference"]:
            rejected[sym]="reference variants differ";continue
        if r["weak_reference"]:
            rejected[sym]="reference weak import, cannot assert strong provider";continue
        path=r["install_name"]
        l1=[l for l in normal["load_dylibs"] if l["install_name"]==path]
        l2=[l for l in other["load_dylibs"] if l["install_name"]==path]
        if len(l1)!=1 or len(l2)!=1 or l1[0]["load_command"]!="0xc" or l2[0]["load_command"]!="0xc":
            rejected[sym]="not observed ordinary LC_LOAD_DYLIB in both variants";continue
        if any(l1[0][k]!=l2[0][k] for k in ("current_version","compatibility_version")):
            rejected[sym]="version contract differs";continue
        assert all(x["ordinal"]==l1[0]["ordinal"] and x["install_name"]==path and not x["weak_reference"] for x in r["observations"])
        assert all(x["ordinal"]==l2[0]["ordinal"] and x["install_name"]==path and not x["weak_reference"] for x in rr["observations"])
        q=providers.setdefault(path,{"symbols":[],"library":l1[0]})
        q["symbols"].append(sym)
    mapped=set(s for q in providers.values() for s in q["symbols"])
    assert mapped and mapped<=expected273 and set(rejected)|mapped==set(n)
    def ver(v):return str(v>>16)+"."+str((v>>8)&255)+"."+str(v&255)
    interfaces=out/"observed-link-only-interfaces";interfaces.mkdir()
    tbd=[]
    for i,(install,q) in enumerate(sorted(providers.items())):
        path=interfaces/("observed-"+str(i)+".tbd")
        # TAPI interface from observed import identities exclusively; "symbols"
        # records the imported global names, including exact Mach-O spelling.
        # Never infer objc counterpart, missing symbols, weak definition, or
        # umbrella exports beyond observed names. These are diagnostic files.
        symbols=", ".join(json.dumps(s) for s in sorted(q["symbols"]))
        text="--- !tapi-tbd\n"+"tbd-version: 4\ntargets: [ arm64-ios ]\n"+"install-name: "+json.dumps(install)+"\ncurrent-version: "+ver(q["library"]["current_version"])+"\ncompatibility-version: "+ver(q["library"]["compatibility_version"])+"\nexports:\n  - targets: [ arm64-ios ]\n    symbols: [ "+symbols+" ]\n...\n"
        path.write_text(text);tbd.append(path)
        q["interface_sha256"]=hashp(path)
    (out/"observed-link-only-providers.json").write_text(json.dumps({"reference_zip_sha256":ref["archive_sha256"],"reference_binary_sha256":[normal["binary_sha256"],other["binary_sha256"]],"providers":providers,"excluded_weak_or_ambiguous":rejected,"unobserved":sorted(expected273-set(n))},indent=2)+"\n")
    # Same exact archive order and entry exports as the actual 273 baseline.
    # Keep strict undefined-error, no dynamic_lookup, no fake source object.
    dest=tmp/"evidence-interface-link-only.dylib"
    cmd=[str(ld),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0","-why_load","-exported_symbol","_LabFlutterRuntimeInitialize","-exported_symbol","_LabFlutterRuntimeCleanup",str(f),*map(str,candidate_archives),*map(str,tbd),"-o",str(dest)]
    q=subprocess.run(cmd,capture_output=True,text=True,timeout=120);log=q.stdout+q.stderr
    (out/"observed-interface-strict.log").write_text(log)
    (out/"observed-interface-strict.command.json").write_text(json.dumps(cmd,indent=2)+"\n")
    left=set(re.findall(r"undefined symbol: (.+)",log));dups=set(re.findall(r"duplicate symbol: (.+)",log))
    loaded=set(re.findall(r"([^\s()]+\.a\([^)]*\.o\))",log))
    expected_loaded=(out/"with-openat-cabi-and-response-base.why-load.txt").read_text().splitlines()
    (out/"observed-interface-strict.undefined.txt").write_text("\n".join(sorted(left))+"\n")
    (out/"observed-interface-strict.why-load.txt").write_text("\n".join(sorted(loaded))+"\n")
    report={"baseline_unresolved":273,"reference_positive_observed":211,"interface_symbols":len(mapped),"weak_or_uncertain_excluded":len(rejected),"strict_exit":q.returncode,"actual_undefined_count":len(left),"resolved":sorted(expected273-left),"missing_expected":sorted(expected273-mapped),"unexpected_unresolved":sorted(left-(expected273-mapped)),"unexpected_resolved":sorted((expected273-mapped)-left),"loaded_original_members":len(loaded_identity(loaded)),"loaded_member_change":sorted(loaded_identity(loaded)^loaded_identity(expected_loaded)),"duplicate_symbol_diagnostics":sorted(dups),"full_engine":False,"real_sdk":False,"runtime_proven":False}
    (out/"observed-interface-result.json").write_text(json.dumps(report,indent=2)+"\n")
    print("OBSERVED_INTERFACE_STRICT_RESULT",json.dumps(report),flush=True)
    assert q.returncode!=0 and not dups
    assert left==expected273-mapped, "strict link did not leave precisely unsupported references; inspect log"
    assert loaded_identity(loaded)==loaded_identity(expected_loaded), "archive selection changed"

    # New experimental narrow diagnostic uses genuine original GN -dead_strip
    # instead of inventing system providers for unreachable references.
    # Baselines above remain unchanged and independently reproduced.
    fixture_roots={"_LabFlutterRuntimeInitialize","_LabFlutterRuntimeCleanup"}
    assert fixture_roots<=syms(f,True)
    dead=[]
    expected_no_strip={"without-interface":expected273,"with-observed-interface":left}
    for label,interfaces0 in (("without-interface",[]),("with-observed-interface",tbd)):
        dest=tmp/("dead-strip-"+label+".dylib")
        mapfile=out/("dead-strip-"+label+".map.txt")
        args=[str(ld),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-dead_strip","-undefined","error","--error-limit=0","-why_load","-exported_symbol","_LabFlutterRuntimeInitialize","-exported_symbol","_LabFlutterRuntimeCleanup",str(f),*map(str,candidate_archives),*map(str,interfaces0),"-map",str(mapfile),"-o",str(dest)]
        rr=subprocess.run(args,capture_output=True,text=True,timeout=120);ll=rr.stdout+rr.stderr
        (out/("dead-strip-"+label+".log")).write_text(ll)
        (out/("dead-strip-"+label+".command.json")).write_text(json.dumps(args,indent=2)+"\n")
        uu=set(re.findall(r"undefined symbol: (.+)",ll));dd=set(re.findall(r"duplicate symbol: (.+)",ll))
        members=set(re.findall(r"([^\s()]+\.a\([^)]*\.o\))",ll))
        (out/("dead-strip-"+label+".undefined.txt")).write_text("\n".join(sorted(uu))+"\n")
        (out/("dead-strip-"+label+".why-load.txt")).write_text("\n".join(sorted(members))+"\n")
        item={"stage":label,"exit":rr.returncode,"undefined_count":len(uu),"undefined":sorted(uu),"without_dead_strip_undefined_count":len(expected_no_strip[label]),"removed_vs_without_dead_strip":sorted(expected_no_strip[label]-uu),"new_vs_without_dead_strip":sorted(uu-expected_no_strip[label]),"loaded_members":len(loaded_identity(members)),"archive_members_removed":sorted(loaded_identity(expected_loaded)-loaded_identity(members)),"archive_members_added":sorted(loaded_identity(members)-loaded_identity(expected_loaded)),"duplicate_symbol_diagnostics":sorted(dd),"fixture_roots":sorted(fixture_roots),"map_exists":mapfile.exists(),"linked_binary_retained":False}
        if rr.returncode==0:
            verify(dest,6);assert fixture_roots<=syms(dest,True)
            item["actual_exports_contain_both_fixture_roots"]=True
            item["test_binary_sha256"]=hashp(dest)
            item["actual_linked_undefined_imports"]=sorted(syms(dest,False))
            assert set(item["actual_linked_undefined_imports"])<=mapped, "linked output imports beyond observed contract"
            dest.unlink()
        else:
            item["fixture_roots_retained_in_input_and_export_contract"]=True
            item["link_map_scope"]="Failed link cannot prove actual live-section graph; why-load is loaded members only"
            assert uu or dd, "failed link without undefined/duplicate diagnostics"
        dead.append(item)
        print("DEAD_STRIP_STRICT_DIAGNOSTIC",json.dumps(item),flush=True)
    (out/"dead-strip-comparison.json").write_text(json.dumps({"profile":"same exact mixed native closure, genuine -dead_strip, strict undefined error; not full engine/runtime","baseline_without_dead_strip":273,"baseline_observed_without_dead_strip":62,"results":dead},indent=2)+"\n")
    assert not any(r["duplicate_symbol_diagnostics"] for r in dead)

    # Add exact strong ordinary provider observations in both public mode variants.
    syslib="/usr/lib/libSystem.B.dylib"
    six={"_mach_absolute_time","_mach_timebase_info","_thread_get_state","_thread_resume","_thread_suspend","_vm_read_overwrite"}
    four={"_tolower","_toupper","_isdigit_l","_isxdigit_l"}
    assert set(dead[-1]["undefined"])==six|four
    evidence={}
    for mode in ("profile","debug"):
        refmode=json.loads((rt/("mode-"+mode)/"public-import-contract.json").read_text())
        assert refmode["engine"]==eng and len(refmode["records"])==2 and refmode["residual_count"]==10
        for member,r in refmode["records"].items():
            assert [(x["platform"],x["minimum"]) for x in r["platform"]]==[(2,0xf0000)]
            m=r["exact_residual_contract"]
            assert set(m["matched"])==six and set(m["unseen"])==four and not m["ambiguous"]
            lib=[x for x in r["load_dylibs"] if x["install_name"]==syslib]
            assert len(lib)==1 and lib[0]["load_command"]=="0xc"
            for k in ("current_version","compatibility_version"):assert lib[0][k]==providers[syslib]["library"][k]
            for s,v in m["matched"].items():
                assert v["install_name"]==syslib and not v["weak_reference"]
                assert all(x["ordinal"]==lib[0]["ordinal"] and x["install_name"]==syslib and not x["weak_reference"] for x in v["observations"])
            evidence[mode+"/"+member]={"binary_sha256":r["binary_sha256"],"archive_sha256":refmode["archive_sha256"],"platform":r["platform"],"library":lib[0],"observed":m["matched"]}
    (out/"mode-observed-evidence.json").write_text(json.dumps(evidence,indent=2)+"\n")
    # Independently verify public Apple source definitions and target build/reexport chain.
    # This NOT an observed current iOS binary and NOT a system SDK.
    import urllib.request
    libc="71bbe350ab79eef58113991d817ccc6165061a64"
    system="c23b51183e46e613375dc7639fb4bf11fbf59ba8"
    sourcechecks=[
        ("Libc",libc,"locale/isctype.c","08dbab4ee5e6c1d189349c59b9b065f69cb7d890",[r"#define\s+_EXTERNALIZE_CTYPE_INLINES_TOP_",r"#include\s*<ctype.h>"]),
        ("Libc",libc,"include/_ctype.h","a92e1589026233f1b4fa45ab92fab8a71e4b6845",[r"#if(?:def)?[^\n]*_EXTERNALIZE_CTYPE_INLINES_TOP_",r"#define\s+__DARWIN_CTYPE_TOP_inline\s*\n",r"int\s+tolower\s*\(int\s+_c\)\s*\{[^}]*__tolower",r"int\s+toupper\s*\(int\s+_c\)\s*\{[^}]*__toupper"]),
        ("Libc",libc,"include/xlocale/_ctype.h","6cc1c6d2c07fab7f18b69a1b86bb747ecaf9d98d",[r"#include\s*<_ctype.h>",r"int\s+isdigit_l\s*\([^)]*\)\s*\{[^}]*_CTYPE_D",r"int\s+isxdigit_l\s*\([^)]*\)\s*\{[^}]*_CTYPE_X"]),
        ("Libc",libc,"include/ctype.h","d55301330988187d4daf715283dc89df3333bcb9",[r"#include\s*<_ctype.h>",r"#include\s*<xlocale/_ctype.h>"]),
        ("Libc",libc,"Libc.xcodeproj/project.pbxproj","605df4949bd5e140617480f55ef35f22ad09de0f",[r"C9C2A94C138DFFD900287F00 /\* Base \*/ = \{[^}]*?C9C2A949138DFFD900287F00 /\* Sources \*/",r"C9C2A949138DFFD900287F00 /\* Sources \*/ = \{[^}]*?isctype.c in Sources"]),
        ("Libc",libc,"xcodescripts/libc.xcconfig","0e8cff8c957b035b585a965a05a998b8daa5525a",[r"SUPPORTED_PLATFORMS\s*=.*\biphoneos\b",r"GCC_SYMBOLS_PRIVATE_EXTERN\s*=\s*NO",r"BUILD_ARCHIVES\s*=.*\bBase\b",r"LD_DYLIB_INSTALL_NAME\s*=.*usr/lib/system/",r"LIBSYSTEM_C_LDFLAGS\s*=.*-all_load.*-unexported_symbols_list"]),
        ("Libc",libc,"xcodescripts/build_linklists.sh","59bf260ccde2064b7d455bdd761065e538e7b7f2",[r"awk '/\\\$VARIANT/ \{ print \$NF \}' >> \"\$UNEXPORT_LIST\"",r"for x in \$\{BUILD_ARCHIVES\[@\]\}"]),
        ("Libc",libc,"xcodescripts/alias.list","c162edc4ef355614a234c96a6a1e006b834e67ec",[]),
        ("Libsystem",system,"requiredlibs","9737e70ff2b55f5b73968970fb605e8c8242ffad",[r"(?m)^\s*system_c\s*$"]),
        ("Libsystem",system,"xcodescripts/linker_arguments.sh","ceb43cf07346241c598230dd78834cdd3269bd94",[r"cat \$\{FROMUSRLIBSYSTEM\} \| while read lib; do\s*echo \"-Wl,-reexport-l\$\{lib\}\""]),
        ("Libsystem",system,"Libsystem.xcconfig","83d9afdf466770d679f186b037f01199a8f136da",[r"SUPPORTED_PLATFORMS\s*=.*\biphoneos\b",r"INSTALL_PATH\s*=\s*.*?/usr/lib"]),
        ("Libsystem",system,"Libsystem.xcodeproj/project.pbxproj","da0d43940a056afabeba6fbb27379f75f8ab5026",[r"libSystem.B.dylib"])
    ]
    src_evidence={}
    for repo,rev,path,gitblob,patterns in sourcechecks:
        url=f"https://raw.githubusercontent.com/apple-oss-distributions/{repo}/{rev}/{path}"
        data=urllib.request.urlopen(url,timeout=25).read()
        assert hashlib.sha1(("blob "+str(len(data))+"\0").encode()+data).hexdigest()==gitblob,(path,gitblob)
        txt=data.decode()
        matches=[]
        for pattern in patterns:
            match=re.search(pattern,txt)
            assert match,(path,pattern)
            matches.append(match.group(0)[:400])
        if path=="xcodescripts/libc.xcconfig":
            assert all("isctype.c" not in l for l in txt.splitlines() if l.startswith("BASE_EXCLUDED_SOURCE_FILE_NAMES_iphoneos") or l.startswith("BASE_EXCLUDED_SOURCE_FILE_NAMES_arm64"))
        if path=="xcodescripts/alias.list":
            assert not any(re.search(r"\b"+s[1:]+r"\b",txt) for s in four)
        src_evidence[repo+"/"+path]={"url":url,"git_blob":gitblob,"sha256":hashlib.sha256(data).hexdigest(),"matched_source":matches}
    docs={}
    for man,names in (("ctype_l",["_isdigit_l","_isxdigit_l"]),("tolower",["_tolower"]),("toupper",["_toupper"])):
        url=f"https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/{man}.3.html"
        data=urllib.request.urlopen(url,timeout=25).read()
        assert b"Standard C Library" in data and all(s[1:].encode() in data for s in names)
        docs[man]={"url":url,"sha256":hashlib.sha256(data).hexdigest(),"symbols":names,"documented_for_iphoneos":True}
    (out/"public-source-provider-evidence.json").write_text(json.dumps({"source_chain":src_evidence,"iphoneos_public_docs":docs,"source_backed_symbols":sorted(four),"umbrella":syslib,"current_iphoneos_binary_observed":False,"current_device_runtime_verified":False},indent=2)+"\n")
    # Test only exact root fixture. Separate observation-only negative from source-backed diagnostic.
    def extra_interfaces(label,additional):
        paths=[]
        for i,(install,p) in enumerate(sorted(providers.items())):
            fn=out/(label+"-observed-"+str(i)+".tbd")
            symbols=set(p["symbols"])|(additional if install==syslib else set())
            fn.write_text("--- !tapi-tbd\n"+"tbd-version: 4\ntargets: [ arm64-ios ]\ninstall-name: "+json.dumps(install)+"\ncurrent-version: "+ver(p["library"]["current_version"])+"\ncompatibility-version: "+ver(p["library"]["compatibility_version"])+"\nexports:\n  - targets: [ arm64-ios ]\n    symbols: [ "+", ".join(json.dumps(s) for s in sorted(symbols))+" ]\n...\n")
            paths.append(fn)
        return paths
    for label,additional,expected in [("mode-only",six,four),("mode-and-source",six|four,set())]:
        dest=tmp/(label+".dylib");mp=out/(label+".map.txt")
        args=[str(ld),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-dead_strip","-undefined","error","--error-limit=0","-why_load","-exported_symbol","_LabFlutterRuntimeInitialize","-exported_symbol","_LabFlutterRuntimeCleanup",str(f),*map(str,candidate_archives),*map(str,extra_interfaces(label,additional)),"-install_name","@rpath/LabFlutterRuntimeDiagnostic.dylib","-map",str(mp),"-o",str(dest)]
        rr=subprocess.run(args,capture_output=True,text=True,timeout=120);ll=rr.stdout+rr.stderr
        (out/(label+".log")).write_text(ll);(out/(label+".command.json")).write_text(json.dumps(args,indent=2)+"\n")
        uu=set(re.findall(r"undefined symbol: (.+)",ll));dd=set(re.findall(r"duplicate symbol: (.+)",ll))
        members=set(re.findall(r"([^\s()]+\.a\([^)]*\.o\))",ll))
        report={"stage":label,"exit":rr.returncode,"undefined":sorted(uu),"expected_undefined":sorted(expected),"loaded_members":len(loaded_identity(members)),"duplicate_diagnostics":sorted(dd),"archive_member_delta":sorted(loaded_identity(expected_loaded)^loaded_identity(members)),"fixture_roots":sorted(fixture_roots),"full_engine":False,"real_sdk":False,"device_runtime":False}
        if rr.returncode==0:
            verify(dest,6);assert fixture_roots<=syms(dest,True)
            imports=syms(dest,False)
            report["binary_sha256"]=hashp(dest);report["linked_imports"]=sorted(imports);report["fixture_exports_present"]=True
            # Inspect actual two-level imports and bound providers (no unexpected).
            b=dest.read_bytes();a=32;libs=[];symtab=None;dystab=None
            for i in range(struct.unpack_from("<I",b,16)[0]):
                c,n=struct.unpack_from("<II",b,a)
                if c in (0xc,0x80000018,0x8000001f,0x20,0x80000023):
                    ix=struct.unpack_from("<I",b,a+8)[0];e=b.index(b"\0",a+ix,a+n);libs.append((b[a+ix:e].decode(),c))
                elif c==2:symtab=struct.unpack_from("<IIII",b,a+8)
                elif c==0xb:dystab=struct.unpack_from("<18I",b,a+8)
                a+=n
            assert symtab and dystab and struct.unpack_from("<I",b,24)[0]&0x80
            symoff,ns,stroff,sz=symtab
            recorded={}
            for i in range(dystab[4],dystab[4]+dystab[5]):
                ix,typ,sect,desc,val=struct.unpack_from("<IBBHQ",b,symoff+i*16)
                name=b[stroff+ix:b.index(b"\0",stroff+ix,stroff+sz)].decode();ordinal=desc>>8
                assert 1<=ordinal<=len(libs) and not desc&0x40 and libs[ordinal-1][1]==0xc
                recorded[name]=libs[ordinal-1][0]
                allowed={install for install,p in providers.items() if name in p["symbols"] or (install==syslib and name in additional)}
                assert allowed=={recorded[name]},(name,allowed,recorded[name])
            assert imports==set(recorded)
            report["actual_bound_import_contract"]=recorded;report["map_exists"]=mp.is_file();assert mp.is_file()
            # Confirm independent prior proof exact provider/loaded identity,
            # then retain only byte-repeatable lab output with stable install-name.
            previous=json.loads((rt/"prior-mode-source-proof"/"mode-and-source.result.json").read_text())
            assert all(report[k]==previous[k] for k in ("actual_bound_import_contract","loaded_members","fixture_roots","linked_imports","fixture_exports_present"))
            assert previous["binary_sha256"]=="17304db1267c5e27abfd46906823fbe7d13a1c951ad4cdac445d83166ad6eb7b"
            second=tmp/"independent-repeat.dylib"
            args2=args.copy();args2[args2.index("-map")+1]=str(tmp/"repeat.map");args2[args2.index("-o")+1]=str(second)
            check=subprocess.run(args2,capture_output=True,text=True,timeout=120)
            assert check.returncode==0,check.stdout+check.stderr
            verify(second,6)
            assert hashp(second)==hashp(dest), "same strict link input and stable install-name did not produce byte-identical output"
            report["diagnostic_install_name"]="@rpath/LabFlutterRuntimeDiagnostic.dylib"
            report["repeated_binary_sha256"]=hashp(second)
            report["byte_repeated"]=True
            report["previous_diagnostic_binary_sha256"]=previous["binary_sha256"]
            report["previous_diagnostic_contract_identical"]=True
            report["previous_proof_artifact_id"]=18292077932
            report["previous_proof_sha256"]="384738229d8b10b8c883b14c068d7dc22fca752c1ec4e09dc2cc919d7f6cb5ff"
            report["retained_binary"]="LabFlutterRuntimeDiagnostic.dylib"
            shutil.copyfile(dest,out/"LabFlutterRuntimeDiagnostic.dylib")
            dest.unlink()
        (out/(label+".result.json")).write_text(json.dumps(report,indent=2)+"\n")
        print("MODE_SOURCE_LINK_DIAGNOSTIC",json.dumps(report),flush=True)
        assert uu==expected and bool(rr.returncode)==bool(expected) and not dd and not report["archive_member_delta"]
