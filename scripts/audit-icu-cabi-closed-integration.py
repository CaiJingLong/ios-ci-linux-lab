#!/usr/bin/env python3
"""Link-only diagnostic of real Flutter runtime init, Tonic and Dart objects.

No existing source object is recompiled. Exact x64-produced historical Dart
native bytes are consumed on both Linux hosts. This is a mixed compatibility
profile diagnostic, never a coherent framework, iOS system link, or VM execution.
"""
import collections,hashlib,json,pathlib,re,shlex,shutil,struct,subprocess,sys,tarfile,tempfile
tools,out,runtime,tonic,dart,active,prior,priorrepair=map(pathlib.Path,sys.argv[1:])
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
f=out/"fixture.o";verify(f)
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
    defs={};strongdefs=collections.defaultdict(list);undef={}
    for group,files in groups.items():
        d=set();u=set()
        for p in files:
            d.update(syms(p,True));u.update(syms(p,False))
            for s in strong(p):strongdefs[s].append(group+":"+p.name)
        defs[group]=d;undef[group]=u
        (out/(group+".defined.txt")).write_text("\n".join(sorted(d))+"\n")
        (out/(group+".undefined-candidates.txt")).write_text("\n".join(sorted(u-d))+"\n")
    assert {"_Dart_Initialize","_Dart_Cleanup"}<=defs["dart534"]
    duplicates={s:n for s,n in strongdefs.items() if len(n)>1}
    (out/"strong-definition-candidates.json").write_text(json.dumps(duplicates,indent=2)+"\n")
    print("STRONG_DUPLICATE_CANDIDATES",len(duplicates),flush=True)
    earlier=json.loads((prior/"runtime-integration-audit.json").read_text())
    assert earlier["fixture_sha256"]==hashp(f)
    assert earlier["archive_sha256"]==meta,(earlier["archive_sha256"],meta)
    assert len(duplicates)==0
    originals=[ra,ta,da,aa]
    repairs={g:json.loads((out/(g+"-repair-manifest.json")).read_text()) for g in ("tonic","dart","icu-putil","icu-umapfile") if (out/(g+"-repair-manifest.json")).is_file()}
    assert len(repairs)==4
    assert all(r["defined_identical"] for r in repairs.values())
    # Preserve exact original archive; make a separate repaired copy with
    # identical member identities/bytes except the single measured input.
    tp=next(p for p in tfiles if p.name==pathlib.Path(repairs["tonic"]["target"]).name)
    assert hashp(tp)==repairs["tonic"]["old_native_sha256"]
    new_tonic=tmp/"libFlutterTonicCABIRepaired.a"
    changed_tonic=tmp/"tonic-new";changed_tonic.mkdir()
    p=changed_tonic/tp.name;shutil.copyfile(out/"tonic-corrected-native.o",p)
    assert hashp(p)==repairs["tonic"]["new_native_sha256"]
    # Keep original member list order from the actual archive.
    tnames=subprocess.check_output([str(ar),"t",str(ta)],text=True).splitlines()
    tmap={q.name:q for q in tfiles};tmap[tp.name]=p
    repaired_tonic_hash=archive(new_tonic,[tmap[n] for n in tnames],tmp)
    # Replace exactly one Dart historical native member at its stable ordinal.
    if "dart" in repairs:
        dp=next(p for p in dfiles if dartpaths[p.name]["target"]==repairs["dart"]["target"])
        assert hashp(dp)==repairs["dart"]["old_native_sha256"]
        new_dart=tmp/"libDart534CABIRepaired.a"
        changed_dart=tmp/"dart-new";changed_dart.mkdir()
        p=changed_dart/dp.name;shutil.copyfile(out/"dart-corrected-native.o",p)
        assert hashp(p)==repairs["dart"]["new_native_sha256"]
        repaired_dart_hash=archive(new_dart,[p if q==dp else q for q in dfiles],tmp)
    else:
        new_dart=da;repaired_dart_hash=meta[da.name]
    # Preserve byte-identical previous corrected Tonic and Dart members.
    assert hashp(new_tonic)==hashp(priorrepair/"libFlutterTonicCABIRepaired.a")
    prior_dart_replaced=next(q for q in dfiles if dartpaths[q.name]["target"]==repairs["dart"]["target"])
    final_replacements={prior_dart_replaced.name:changed_dart/prior_dart_replaced.name}
    for group in ("icu-putil","icu-umapfile"):
        r=repairs[group]
        old=next(q for q in dfiles if dartpaths[q.name]["target"]==r["target"])
        assert hashp(old)==r["old_native_sha256"]
        new=changed_dart/old.name
        shutil.copyfile(out/(group+"-corrected-native.o"),new)
        assert hashp(new)==r["new_native_sha256"]
        final_replacements[old.name]=new
    assert len(final_replacements)==3
    final_dart=tmp/"libDart534CABIClosed.a"
    closed_dart_hash=archive(final_dart,[final_replacements.get(q.name,q) for q in dfiles],tmp)
    shutil.copyfile(new_tonic,out/new_tonic.name)
    result=[]
    previous=set()
    for label,archives in (("exact-before",[ra,new_tonic,new_dart,aa]),("corrected-after",[ra,new_tonic,final_dart,aa])):
        cmd=[str(ld),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0","-why_load","-exported_symbol","_LabFlutterRuntimeInitialize","-exported_symbol","_LabFlutterRuntimeCleanup",str(f),*map(str,archives),"-o",str(out/(label+".dylib"))]
        q=subprocess.run(cmd,capture_output=True,text=True,timeout=120);log=q.stdout+q.stderr
        (out/(label+".log")).write_text(log);(out/(label+".command.json")).write_text(json.dumps(cmd,indent=2)+"\n")
        u=set(re.findall(r"undefined symbol: (.+)",log));dups=set(re.findall(r"duplicate symbol: (.+)",log))
        loaded=sorted(set(re.findall(r"([^\s()]+\.a\([^)]*\.o\))",log)))
        (out/(label+".undefined.txt")).write_text("\n".join(sorted(u))+"\n");(out/(label+".why-load.txt")).write_text("\n".join(loaded)+"\n")
        assert not dups
        if q.returncode:assert u
        else:verify(out/(label+".dylib"),6)
        if label=="exact-before":
            assert u==set((priorrepair/"corrected-after.undefined.txt").read_text().splitlines())
            assert len(u)==251 and len(loaded)==359
        result.append({"stage":label,"exit":q.returncode,"undefined":len(u),"loaded":len(loaded),"removed":sorted(previous-u),"added":sorted(u-previous)})
        previous=u
    expected_remove={repairs[g]["old_symbol"] for g in ("icu-putil","icu-umapfile")}
    expected_add=set()
    assert {"_open","_gettimeofday"} <= previous
    assert set(result[1]["removed"])==expected_remove and set(result[1]["added"])==expected_add,result
    print("ICU_CABI_CLOSED_RUNTIME_STRICT_COMPARE",result[0]["undefined"],"->",result[1]["undefined"],"REMOVED",result[1]["removed"],"ADDED",result[1]["added"],"LOADED",result[0]["loaded"],result[1]["loaded"],"EXIT",result[1]["exit"],flush=True)
    report={"old_archive_sha256":meta,"new_tonic_archive_sha256":repaired_tonic_hash,"previous_two_repair_dart_archive_sha256":repaired_dart_hash,"new_dart_archive_sha256":closed_dart_hash,"repair_targets":repairs,"fixture_sha256":hashp(f),"link_comparison":result,"note":"Only measured verified corrected source objects replace prior declarations; originals immutable, linked actual OS C imports remain unresolved in Linux. Dart archive verified deterministically by exact old 534 plus three replacement objects, not duplicated into artifact."}
    (out/"icu-cabi-closed-runtime-comparison.json").write_text(json.dumps(report,indent=2)+"\n")
    (out/"strict-link.exit").write_text(str(result[-1]["exit"])+"\n")
