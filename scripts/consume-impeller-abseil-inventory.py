#!/usr/bin/env python3
"""Inventory actual Abseil definitions in unchanged Dart/FML device artifacts."""
import functools,hashlib,json,pathlib,re,shutil,struct,subprocess,sys,tempfile,tarfile
mixed,fml,dart,tools,out=map(pathlib.Path,sys.argv[1:6])
clang=tools/"clang"; ar=tools/"llvm-ar"; linker=tools/"ld64.lld"
out.mkdir(parents=True,exist_ok=True)
def device_kind(p, ll):
    with p.open("rb") as f:
        magic = f.read(4)
    if magic in (b"BC\xc0\xde", b"\xde\xc0\x17\x0b"):
        q = subprocess.run([str(clang), "-target", "arm64-apple-ios15.0",
                            "-Werror=override-module", "-S", "-emit-llvm", "-x", "ir",
                            str(p), "-o", str(ll)], capture_output=True, text=True)
        if q.returncode:
            raise RuntimeError(f"IR parse failed at {p}: {(q.stderr + q.stdout)[:1000]}")
        try:
            with ll.open() as f:
                assert any(line.strip() == 'target triple = "arm64-apple-ios15.0.0"' for line in f), p
        finally:
            ll.unlink(missing_ok=True)
        return "llvm-ir-ios-arm64"
    with p.open("rb") as f:
        h = f.read(32)
        assert len(h) == 32 and struct.unpack_from("<II", h) == (0xfeedfacf, 0x0100000c), p
        assert struct.unpack_from("<I", h, 12)[0] == 1, p
        ncmd, nbytes = struct.unpack_from("<II", h, 16)
        b = f.read(nbytes)
    platforms = set()
    off = 0
    for _ in range(ncmd):
        cmd, size = struct.unpack_from("<II", b, off)
        assert size >= 8 and off + size <= len(b), p
        if cmd == 0x32:
            assert size >= 24, p
            platforms.add(struct.unpack_from("<I", b, off + 8)[0])
        off += size
    assert platforms == {2}, (p, platforms)
    return "macho-ios-arm64"



def digest(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def symbols(p):
    raw=subprocess.check_output([str(tools/"llvm-nm"),"--extern-only","--defined-only","--format=posix",str(p)],text=True)
    return {x.split()[0] for x in raw.splitlines() if x.strip()}
def is_absl(s): return bool(re.match(r"^__Z(?:N[KRV]*|TVN|TIN|TSN|GVN)4absl",s))
def strict(tag,a):
    cmd=[str(linker),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0","-force_load",str(a),"-o",str(out/(tag+".dylib"))]
    q=subprocess.run(cmd,text=True,capture_output=True,timeout=120)
    log=q.stdout+q.stderr
    (out/(tag+".log")).write_text(log)
    (out/(tag+".command.json")).write_text(json.dumps(cmd,indent=2)+"\n")
    unresolved=set(re.findall(r"undefined symbol: (.+)",log))
    (out/(tag+".undefined.txt")).write_text("\n".join(sorted(unresolved))+"\n")
    assert "duplicate symbol:" not in log,(tag,log)
    if q.returncode: assert unresolved,(tag,log)
    else:
        b=(out/(tag+".dylib")).read_bytes()
        assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
        assert struct.unpack_from("<I",b,12)[0]==6
        off=32;platforms=set()
        for _ in range(struct.unpack_from("<I",b,16)[0]):
            cmd,n=struct.unpack_from("<II",b,off)
            if cmd==0x32: platforms.add(struct.unpack_from("<I",b,off+8)[0])
            off+=n
        assert platforms=={2}
    return q.returncode,unresolved
def archive(dest,objects):
    assert len({p.name for p in objects})==len(objects)
    subprocess.run([str(ar),"rcsD",str(dest),*map(str,objects)],check=True)
    names=subprocess.check_output([str(ar),"t",str(dest)],text=True).splitlines()
    assert len(names)==len(objects) and set(names)=={p.name for p in objects}
    for p in objects:
        assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(dest),p.name])).hexdigest()==digest(p)
    return digest(dest)
old=json.loads((mixed/"strict-comparison.json").read_text())
old_a=mixed/"libimpeller_internal_closed_mixed_diagnostic.a"
assert digest(old_a)==old["mixed_profile_archive_sha256"]
prior=json.loads((mixed/"comparable-stage-manifest.json").read_text())
assert digest(clang)==prior["compiler_sha256"] and digest(linker)==prior["linker_sha256"]
oldset=set((mixed/"after.undefined.txt").read_text().splitlines())
assert len(oldset)==172
wanted={s for s in oldset if is_absl(s)}
assert len(wanted)==18,wanted
names=subprocess.check_output([str(ar),"t",str(old_a)],text=True).splitlines()
assert len(names)==88 and len(set(names))==88
oldfml=json.loads((fml/"native-subset/results.json").read_text())
assert len(oldfml)==69 and all(r["result"]=="verified-iphoneos-arm64-lto" for r in oldfml)
native=dart/"native/dart-aot-native-device-objects.tar.gz"
assert digest(native)=="3111ac55a24a5107cd31e1f57610ce8c8dc8a2ddfbbc94ee726b959e3332ad62"
producer=json.loads((dart/"PRODUCER_MANIFEST.json").read_text())
assert producer["engine"]=="95122026668d749d712dbdb069255e7385e5029f" and producer["clang"]=="07d67299a15ce03b053736e2d31a668ee0576987"
with tempfile.TemporaryDirectory() as d:
    tmp=pathlib.Path(d);old_objects=[]
    for name in names:
        assert pathlib.Path(name).name==name
        p=tmp/name;p.write_bytes(subprocess.check_output([str(ar),"p",str(old_a),name]))
        assert device_kind(p,tmp/"tmp.ll")=="macho-ios-arm64"
        old_objects.append(p)
    inventory=[]; pool={}
    for r in oldfml:
        rel=pathlib.Path(r["object"]);p=fml/"native-subset/objects"/rel
        assert digest(p)==r["sha256"]
        absl={s for s in symbols(p) if is_absl(s)}
        if absl: inventory.append({"origin":"FML/geometry legacy profile","path":str(rel),"sha256":digest(p),"actual_absl_source":False,"absl_definitions":sorted(absl),"original_matches":sorted(absl&wanted)})
    tarroot=tmp/"dart-objects";tarroot.mkdir()
    with tarfile.open(native,"r:gz") as tar:
        for m in tar:
            rel=pathlib.PurePosixPath(m.name)
            assert not rel.is_absolute() and ".." not in rel.parts
            if m.isfile() and (m.name=="native-device-object-manifest.json" or (m.name.startswith("obj/") and m.name.endswith(".o"))):
                p=tarroot/rel;p.parent.mkdir(parents=True,exist_ok=True)
                with tar.extractfile(m) as f,p.open("wb") as dst: shutil.copyfileobj(f,dst)
    dm=json.loads((tarroot/"native-device-object-manifest.json").read_text())
    assert len(dm["objects"])==534
    actual={str(p.relative_to(tarroot)) for p in tarroot.rglob("*.o")}
    assert actual=={r["path"] for r in dm["objects"]}
    for r in dm["objects"]:
        rel=pathlib.Path(r["path"]);p=tarroot/rel
        assert digest(p)==r["sha256"] and device_kind(p,tmp/"tmp.ll")=="macho-ios-arm64"
        absl={s for s in symbols(p) if is_absl(s)}
        genuine=bool(re.search(r"(?:^|/)(?:abseil-cpp|absl)(?:/|$)",str(rel)))
        if absl or genuine:
            inventory.append({"origin":"Dart534 x86-produced iPhoneOS native artifact","path":str(rel),"sha256":digest(p),"actual_absl_source":genuine,"absl_definitions":sorted(absl),"original_matches":sorted(absl&wanted)})
        if genuine and absl:
            assert p.name not in names and p.name not in pool
            pool[p.name]=(p,absl,str(rel))
    (out/"abseil-definition-inventory.json").write_text(json.dumps(inventory,indent=2)+"\n")
    matches={s for row in inventory for s in row["original_matches"]}
    genuine_matches={s for row in inventory if row["actual_absl_source"] for s in row["original_matches"]}
    print("EXISTING_FML_DART_OBJECTS_VERIFIED",69,534)
    print("ABSEIL_ACTUAL_DEFINITION_MATCHES_ANY",len(matches),"/ 18")
    print("ABSEIL_ACTUAL_DEFINITION_MATCHES_GENUINE_ABSL_SOURCE",len(genuine_matches),"/ 18")
    print("MATCHING_GENUINE_SOURCE_PATHS",[(r["path"],r["original_matches"]) for r in inventory if r["actual_absl_source"] and r["original_matches"]])
    print("MISSING_GENUINE_ABSL_SOURCE_DEFINITIONS",sorted(wanted-genuine_matches))
    br,before=strict("baseline",old_a);assert br!=0 and before==oldset
    current=before;rc=br;selected=[];manifest={"prior_archive_sha256":digest(old_a),"compiler_sha256":digest(clang),"linker_sha256":digest(linker),"dart_native_tar_sha256":digest(native),"old_fml_results_sha256":digest(fml/"native-subset/results.json"),"definition_inventory_sha256":digest(out/"abseil-definition-inventory.json"),"selected":[],"rounds":[],"initial_genuine_matches":sorted(genuine_matches)}
    for n in range(1,15):
        wanted_now={s for s in current if is_absl(s)}
        cover={k:sorted(v[1]&wanted_now) for k,v in pool.items() if v[1]&wanted_now}
        if not cover:break
        universe=sorted({s for hits in cover.values() for s in hits})
        index={s:i for i,s in enumerate(universe)}
        masks={k:sum(1<<index[s] for s in hits) for k,hits in cover.items()}
        bybit={i:[k for k,mask in masks.items() if mask&(1<<i)] for i in range(len(universe))}
        @functools.lru_cache(None)
        def minimum(rem):
            if not rem:return ()
            i=min((i for i in bybit if rem&(1<<i)),key=lambda j:len(bybit[j]))
            return min((tuple(sorted((k,*minimum(rem&~masks[k])))) for k in bybit[i]),key=lambda x:(len(x),x))
        chosen=minimum((1<<len(universe))-1)
        for name in chosen:
            src,defs,rel=pool.pop(name)
            dest=out/"consumed-native"/name;dest.parent.mkdir(exist_ok=True);shutil.copyfile(src,dest)
            selected.append(dest)
            manifest["selected"].append({"path":rel,"sha256":digest(dest),"matches":cover[name]})
        a=tmp/f"round-{n}.a";ah=archive(a,[*old_objects,*selected])
        rc,new=strict(f"round-{n}",a)
        assert set(universe)<=current-new
        manifest["rounds"].append({"round":n,"archive_sha256":ah,"removed":sorted(current-new),"new":sorted(new-current),"before_count":len(current),"after_count":len(new)})
        print("STRICT_ROUND",n,len(current),len(new),"REMOVED",len(current-new),"NEW",len(new-current))
        current=new
    final=out/"libimpeller_abseil_reused_mixed_diagnostic.a"
    if selected:sha=archive(final,[*old_objects,*selected])
    else:shutil.copyfile(old_a,final);sha=digest(final)
    rc,after=strict("after",final);assert after==current
    manifest.update({"final_archive_sha256":sha,"final_members":len(old_objects)+len(selected),"before_count":len(before),"after_count":len(after),"remaining_abseil":sorted(s for s in after if is_absl(s)),"link_exit":rc})
    (out/"abseil-reuse-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print("ABSEIL_REUSE_STRICT_BEFORE",len(before),"AFTER",len(after),"SELECTED",len(selected),"REMAINING_ABSEIL",manifest["remaining_abseil"],"EXIT",rc)
    sys.exit(rc)
