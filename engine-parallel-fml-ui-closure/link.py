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
    exact_new=ui_report["comparison"][-1]["new"]
    seeds=sorted(s for s in exact_new if "3fml" in s)
    assert len(seeds)==2 and set(seeds)<=before
    import sqlite3
    db=next((rt/"global-index").rglob("symbol-provider-index.sqlite"))
    global_conn=sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)
    global_conn.row_factory=sqlite3.Row
    def global_symbol(s):
        rows=[]
        for row in global_conn.execute("SELECT symbols.sha256,symbols.binding,symbols.visibility,objects.kind,objects.triple,objects.status FROM symbols JOIN objects USING(sha256) WHERE symbol=? AND direction='defined'",(s,)):
            d=dict(row);h=d["sha256"]
            d["mappings"]=[dict(x) for x in global_conn.execute("SELECT target,method,artifact_id,source FROM mappings WHERE sha256=?",(h,))]
            d["occurrences"]=[dict(x) for x in global_conn.execute("SELECT artifact_id,location,occurrence_policy FROM occurrences WHERE sha256=?",(h,))]
            d["dispositions"]=[x[0] for x in global_conn.execute("SELECT disposition FROM dispositions WHERE sha256=?",(h,))]
            rows.append(d)
        return rows
    seed_global={s:global_symbol(s) for s in seeds}
    assert all(seed_global.values())
    (out/"global-index-seed-providers.json").write_text(json.dumps(seed_global,indent=2)+"\n")
    print("UI_FML_GLOBAL_SEED_COUNTS",json.dumps({s:{"all_hashes":len(rows),"kinds":sorted(set(r["kind"] for r in rows))} for s,rows in seed_global.items()}),flush=True)
    # Actual retained raw FML source objects in the exact previous original plan.
    rawroot=rt/"fml-raw69"/"native-subset/objects"
    rawfiles=sorted((rawroot/"obj/flutter/fml").rglob("*.o"))
    assert len(rawfiles)==44 and len({q.name for q in rawfiles})==44
    audited=json.loads((rt/"fml-audit"/"batch-provider-report.json").read_text())
    with gzip.open(rt/"fml-audit"/"all-definitions-index.json.gz","rt") as stream:
        index=json.load(stream)
    raw_targets={}
    for q in rawfiles:
        target=str(q.relative_to(rawroot));h=hashp(q)
        assert h in index and index[h]["kind"]=="raw-llvm-bitcode"
        assert any(x["artifact"]=="plan5010_x64" and x["location"]=="native-subset/objects/"+target for x in index[h]["occurrences"])
        raw_targets[target]={"path":q,"sha":h}
    del index
    # Actual previous lowering provenance: verify the matching exact old FML
    # results manifest hash, raw source hash, and saved native payload hash.
    past=rt/"fml-mixed87"
    old_mix=json.loads((past/"closure-manifest.json").read_text())
    assert old_mix["old_fml_results_sha256"]==hashp(rt/"fml-raw69"/"native-subset/results.json")
    assert old_mix["source_commit"]==eng and old_mix["compiler_sha256"]==hashp(clang)
    reusable={}
    for row in old_mix["selected"]:
        matches=[t for t,x in raw_targets.items() if pathlib.Path(t).name==row["name"] and x["sha"]==row["original_sha256"]]
        if len(matches)==1:
            t=matches[0];nativepath=past/"consumed-native"/row["name"]
            if nativepath.is_file():
                assert hashp(nativepath)==row["native_sha256"];verify(nativepath)
                reusable[t]={"path":nativepath,"record":row}
    # Other early genuine reuse records: only accept an exact raw-to-native
    # hash pair together in the same explicit producer manifest record.
    dep=rt/"fml-dep6"
    def dictionaries(obj):
        if isinstance(obj,dict):
            yield obj
            for x in obj.values():yield from dictionaries(x)
        elif isinstance(obj,list):
            for x in obj:yield from dictionaries(x)
    for mf in dep.rglob("*.json"):
        try:tree=json.loads(mf.read_text())
        except (ValueError,UnicodeDecodeError):continue
        for record in dictionaries(tree):
            values={v for v in record.values() if isinstance(v,str)}
            for target,row in raw_targets.items():
                if target in reusable or row["sha"] not in values:continue
                q=dep/"reused-fml-native"/target
                if q.is_file() and hashp(q) in values:
                    verify(q);reusable[target]={"path":q,"record":record}
    print("FML_RAW_CANDIDATES",len(raw_targets),"RETAINED_EXACT_NATIVE_CANDIDATES",len(reusable),flush=True)
    def typeddefs(p):
        s=subprocess.check_output([str(nm),"--extern-only","--defined-only","--format=posix",str(p)],text=True)
        return {l.split()[0]:l.split()[1] for l in s.splitlines() if len(l.split())>=2}
    # Current input archive members map exact names/hash; no archives are force-loaded.
    groups={"libFlutterRuntime18.a":rfiles,"libFlutterTonicCABIRepaired.a":[tmap[n] for n in tn],"libDart534CABIClosed.a":final_df,"libFlutterLibcxxCompatibleIOS70.a":afiles,"libFlutterFMLFourProviderMixed.a":fmlfiles,"libFlutterFMLTransitiveMixed.a":extra_files,uia.name:[up]}
    base_lookup={(g,p.name):p for g,files in groups.items() for p in files}
    def loaded_identity(rows):
        return {(pathlib.Path(s.split("(",1)[0]).name,s.split("(",1)[1][:-1]) for s in rows}
    loaded0=loaded_identity(prev_loaded);assert loaded0<=set(base_lookup),(loaded0-set(base_lookup))
    base_defs={key:syms(q,True) for key,q in base_lookup.items()}
    base_undef={}
    base_strong={key:strong(q) for key,q in base_lookup.items()}
    loaded_defs=set().union(*(base_defs[k] for k in loaded0))
    base_avail=collections.defaultdict(list)
    for key,ds in base_defs.items():
        for s in ds:base_avail[s].append(key)
    # Index all original raw FML candidates, with actual raw defined/undefined
    # symbols and exact native-backed candidates where verified.
    choices=collections.defaultdict(list);candidate_meta={}
    existing_targets={x["target"] for x in prev_manifest["sources"]}|{x["target"] for x in previous_closure["selected"]}
    for target,row in raw_targets.items():
        q=row["path"]
        defs=typeddefs(q);undefined=syms(q,False)
        candidate_meta[target]={"original_sha256":row["sha"],"defined":defs,"undefined":sorted(undefined),"exact_retained_native_available":target in reusable}
        if target in existing_targets:continue
        for sym,ty in defs.items():choices[sym].append((target,ty))
    (out/"original-fml-symbol-table-inventory.json").write_text(json.dumps(candidate_meta,indent=2)+"\n")
    # Batch closure starts from actual exposed 17 FML symbols. A selected
    # provider's *native* undefined set expands the graph, not source guesses.
    # Already-available baseline objects are simulated lazily as appropriate.
    selected={};selected_defs=set();sim_loaded=set(loaded0);edges=[];boundary={}
    todo=[];seen=set()
    def enqueue(symbol,origin):
        if symbol not in seen:heapq.heappush(todo,(symbol,origin))
    for s in seeds:enqueue(s,"actual-currentUI251")
    stageout=out/"transitive-providers";stageout.mkdir()
    def pick(symbol,orig):
        # All known actual baseline archive definitions precede additions.
        opts=[k for k in base_avail.get(symbol,[]) if k not in sim_loaded]
        if opts:
            st=[k for k in opts if symbol in base_strong[k]]
            if len(st)==1 or (not st and len(opts)==1):
                k=(st or opts)[0];sim_loaded.add(k);loaded_defs.update(base_defs[k])
                if k not in base_undef:base_undef[k]=syms(base_lookup[k],False)
                edges.append({"symbol":symbol,"from":orig,"provider":"existing:"+k[0]+"("+k[1]+")","kind":"existing-archive-lazy-prediction"})
                for n in base_undef[k]-loaded_defs-selected_defs:enqueue(n,"existing:"+k[0]+"("+k[1]+")")
                return
            boundary[symbol]={"reason":"ambiguous-existing-archive-definition","candidates":opts};return
        opts=[(t,ty) for t,ty in choices.get(symbol,[]) if t not in selected]
        if not opts:
            boundary[symbol]={"reason":"no-retained-original-FML-provider-or-baseline-definition"};return
        # LLVM nm weak definitions are W/w/V/v; only unambiguous actual
        # original provider is eligible. Never pick among equal variants.
        st=[(t,ty) for t,ty in opts if ty not in ("W","w","V","v")]
        if len(st)==1 or (not st and len(opts)==1):t,ty=(st or opts)[0]
        else:
            boundary[symbol]={"reason":"ambiguous-retained-FML-definition","candidates":opts};return
        row=raw_targets[t];raw=row["path"];dst=stageout/raw.name
        global_providers=global_symbol(symbol)
        exact_global=[x for x in global_providers if x["sha256"]==row["sha"]]
        assert exact_global and any(any(m["target"]==t for m in x["mappings"]) or any(o["location"].endswith("/"+t) for o in x["occurrences"]) for x in exact_global),(t,symbol,global_providers)
        if t in reusable:
            q=reusable[t]["path"];shutil.copyfile(q,dst);assert hashp(dst)==hashp(q)
            kind="exact-retained-native"
            proof=reusable[t]["record"]
        else:
            assert hashp(raw)==row["sha"] and raw.read_bytes()[:4] in (bytes.fromhex("4243c0de"),bytes.fromhex("dec0170b"))
            ir=tmp/(raw.name+".ll")
            subprocess.run([str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(raw),"-o",str(ir)],check=True,capture_output=True)
            assert 'target triple = "arm64-apple-ios15.0.0"' in ir.read_text();ir.unlink()
            cmd=[str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(raw),"-o",str(dst)]
            subprocess.run(cmd,check=True,capture_output=True);kind="lowered-exact-retained-LTO"
            proof={"lowering_command":cmd}
        verify(dst)
        actual=syms(dst,True);undef=syms(dst,False)
        assert symbol in actual,(symbol,t)
        missing_raw_definitions=sorted(set(candidate_meta[t]["defined"])-actual)
        assert all(candidate_meta[t]["defined"][s] in ("W","w","V","v") for s in missing_raw_definitions),(t,"native missing original strong definitions",missing_raw_definitions)
        selected[t]={"target":t,"original_sha256":row["sha"],"native_sha256":hashp(dst),"kind":kind,"selected_for_symbol":symbol,"proof":proof,"actual_defined":sorted(actual),"actual_undefined":sorted(undef),"eliminated_raw_weak_defs":missing_raw_definitions,"global_symbols_and_provenance":global_providers}
        selected_defs.update(actual)
        edges.append({"symbol":symbol,"from":orig,"provider":t,"kind":kind})
        print("FML_TRANSITIVE_SELECTED",t,kind,hashp(dst),"FOR",symbol,flush=True)
        for n in undef-loaded_defs-selected_defs:enqueue(n,t)
    while todo:
        s,orig=heapq.heappop(todo)
        if s in seen:continue
        seen.add(s)
        if s in loaded_defs or s in selected_defs:continue
        pick(s,orig)
    boundary={s:{**v,"global_provider_candidates":global_symbol(s)} for s,v in boundary.items() if s not in loaded_defs and s not in selected_defs}
    assert selected
    fml_extra_files=[stageout/pathlib.Path(t).name for t in selected]
    fml_extra=out/"libFlutterFMLUIClosureMixed.a";extrasha=archive(fml_extra,fml_extra_files,tmp)
    closure={"initial_two":seeds,"selected":list(selected.values()),"edges":edges,"stopped":boundary,"simulated_existing_archive_members":sorted(sim_loaded-loaded0),"source_recompiled":0,"lowered_exacts":sum(r["kind"]=="lowered-exact-retained-LTO" for r in selected.values()),"native_reused":sum(r["kind"]=="exact-retained-native" for r in selected.values()),"previous_four_archive_sha256":hashp(fmlarchive),"previous_transitive_four_archive_sha256":hashp(extra),"previous_ui_archive_sha256":hashp(uia),"new_archive_sha256":extrasha,"mixed_compatibility_profile":True}
    (out/"fml-transitive-provider-closure.json").write_text(json.dumps(closure,indent=2)+"\n")
    print("FML_TRANSITIVE_GRAPH_RESULT",json.dumps({"seed_count":len(seeds),"selected_count":len(selected),"selected_targets":list(selected),"lowered_exacts":closure["lowered_exacts"],"native_reused":closure["native_reused"],"predicted_new_old_members":len(sim_loaded-loaded0),"stopped_count":len(boundary)}),flush=True)
    # Actual eligible archive strong universe, replacing none of prior bytes.
    sd=collections.defaultdict(list)
    for k,sy in base_strong.items():
        for s in sy:sd[s].append(k[0]+"("+k[1]+")")
    for q in fml_extra_files:
        for s in strong(q):sd[s].append(fml_extra.name+"("+q.name+")")
    duplicates={s:loc for s,loc in sd.items() if len(loc)>1}
    (out/"actual-strong-definition-candidates.json").write_text(json.dumps(duplicates,indent=2)+"\n")
    result=[]
    for label,archives in (("exact-previousUI251",actual_archives),("ui-fml-batch",actual_archives+[fml_extra])):
        cmd=[str(ld),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0","-why_load","-exported_symbol","_LabFlutterRuntimeInitialize","-exported_symbol","_LabFlutterRuntimeCleanup",str(f),*map(str,archives),"-o",str(out/(label+".dylib"))]
        q=subprocess.run(cmd,capture_output=True,text=True,timeout=120);log=q.stdout+q.stderr
        (out/(label+".log")).write_text(log);(out/(label+".command.json")).write_text(json.dumps(cmd,indent=2)+"\n")
        u=set(re.findall(r"undefined symbol: (.+)",log));dups=set(re.findall(r"duplicate symbol: (.+)",log))
        loaded=sorted(set(re.findall(r"([^\s()]+\.a\([^)]*\.o\))",log)))
        (out/(label+".undefined.txt")).write_text("\n".join(sorted(u))+"\n");(out/(label+".why-load.txt")).write_text("\n".join(loaded)+"\n")
        if q.returncode:assert u or dups
        else:verify(out/(label+".dylib"),6)
        lk=loaded_identity(loaded)
        if label=="exact-previousUI251":assert u==before and lk==loaded0 and not dups
        result.append({"stage":label,"exit":q.returncode,"undefined":len(u),"loaded_count":len(lk),"removed":sorted(before-u),"new":sorted(u-before),"remaining_initial_2":sorted(set(seeds)&u),"linker_duplicate_symbols":sorted(dups),"actual_new_archive_loaded":sorted(x[1] for x in lk if x[0]==fml_extra.name),"actual_new_archive_not_loaded":sorted(p.name for p in fml_extra_files if (fml_extra.name,p.name) not in lk)})
    summary={"previousUI251_exact_reproduced":True,"four_corrected_overlays":actual_new,"previous_four_fml_archive_sha256":hashp(fmlarchive),"previous_transitive_four_archive_sha256":hashp(extra),"previous_ui_archive_sha256":hashp(uia),"new_fml_archive_sha256":extrasha,"strong_duplicate_candidates":len(duplicates),"comparison":result,"closure":closure}
    (out/"fml-transitive-link-comparison.json").write_text(json.dumps(summary,indent=2)+"\n")
    print("FML_UI_TRANSITIVE_STRICT_RESULT",json.dumps({"strong_duplicate_candidates":len(duplicates),**result[-1]}),flush=True)
    assert not result[-1]["linker_duplicate_symbols"]
