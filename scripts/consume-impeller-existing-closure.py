#!/usr/bin/env python3
"""Consume existing FML/geometry and compiler-rt artifacts by real symbol closure."""
import functools,hashlib,json,pathlib,re,shutil,struct,subprocess,sys,tempfile
mixed,fml,crt,tools,out,partial=map(pathlib.Path,sys.argv[1:7])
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
def eligible(s):
    return bool(re.match(r"^__Z(?:N[KRV]*|TVN|TIN|TSN|GVN)(?:3fml|8impeller)",s)) or s in {"___udivti3","___umodti3","___udivmodti4"}
old=json.loads((mixed/"strict-comparison.json").read_text())
old_a=mixed/"libimpeller_renderer_complete_mixed_diagnostic.a"
assert digest(old_a)==old["mixed_profile_archive_sha256"]
prior_manifest=json.loads((mixed/"renderer-rest-stage-manifest.json").read_text())
assert digest(clang)==prior_manifest["compiler_sha256"]
assert digest(linker)==prior_manifest["linker_sha256"]
oldset=set((mixed/"after.undefined.txt").read_text().splitlines())
assert len(oldset)==159
names=subprocess.check_output([str(ar),"t",str(old_a)],text=True).splitlines()
assert len(names)==72 and len(set(names))==72
oldfml=json.loads((fml/"native-subset/results.json").read_text())
assert len(oldfml)==69 and all(r["result"]=="verified-iphoneos-arm64-lto" for r in oldfml)
crt_a=crt/"libFlutterCompilerRTDivision.a"
assert digest(crt_a)=="b25e12b727d7d83a22121138c0a2aff28156986b5eac0e164ddb1a6691acf691"
crt_checks={x.split()[1].removeprefix("./"):x.split()[0] for x in (crt/"SHA256SUMS").read_text().splitlines()}
partial_manifest=json.loads((partial/"closure-manifest.json").read_text())
reusable={r["name"]:r for r in partial_manifest["selected"]}
assert len(reusable)==8
manifest={"partial_native_artifact_manifest_sha256":digest(partial/"closure-manifest.json"),"source_commit":"95122026668d749d712dbdb069255e7385e5029f","compiler_sha256":digest(clang),"linker_sha256":digest(linker),"old_archive_sha256":digest(old_a),"old_fml_results_sha256":digest(fml/"native-subset/results.json"),"crt_archive_sha256":digest(crt_a),"previous_profile":"mixed diagnostic; legacy FML/header profile not coherent","selected":[],"rounds":[]}
with tempfile.TemporaryDirectory() as d:
    tmp=pathlib.Path(d);old_objects=[]
    for name in names:
        assert pathlib.Path(name).name==name
        p=tmp/name
        p.write_bytes(subprocess.check_output([str(ar),"p",str(old_a),name]))
        assert device_kind(p,tmp/"tmp.ll")=="macho-ios-arm64"
        old_objects.append(p)
    pool={}
    inventory=[]
    for r in oldfml:
        rel=pathlib.Path(r["object"]);p=fml/"native-subset/objects"/rel
        assert digest(p)==r["sha256"]
        defs=symbols(p)
        inventory.append({"path":str(rel),"sha256":digest(p),"eligible_defs":sorted(s for s in defs if eligible(s))})
        if p.name not in names:
            pool[p.name]=(p,defs,"legacy FML/geometry same source revision, different header profile",str(rel))
    for name in ("udivti3.o","umodti3.o","udivmodti4.o"):
        p=crt/name
        assert digest(p)==crt_checks[name]
        assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(crt_a),name])).hexdigest()==digest(p)
        assert device_kind(p,tmp/"tmp.ll")=="macho-ios-arm64"
        pool[name]=(p,symbols(p),"separately verified compiler-rt source stage, exact compiler revision",name)
    (out/"existing-object-inventory.json").write_text(json.dumps(inventory,indent=2)+"\n")
    print("PRIOR_FML_GEOMETRY_INPUTS_SHA_VERIFIED",len(oldfml),flush=True)
    br,before=strict("baseline",old_a)
    assert br!=0 and before==oldset
    print("BASELINE_STRICT_UNDEFINED",len(before),flush=True)
    current=before;rc=br;selected=[]
    for n in range(1,21):
        # Exact minimum-cardinality cover of currently resolvable internal
        # symbols, ignoring irrelevant libc++ template and system definitions.
        eligible_now={s for s in current if eligible(s)}
        cover={k:sorted(v[1]&eligible_now) for k,v in pool.items() if v[1]&eligible_now}
        if not cover: break
        universe=sorted({s for hits in cover.values() for s in hits})
        index={s:i for i,s in enumerate(universe)}
        masks={k:sum(1<<index[s] for s in hits) for k,hits in cover.items()}
        bybit={i:[k for k,mask in masks.items() if mask&(1<<i)] for i in range(len(universe))}
        @functools.lru_cache(None)
        def minimum(remaining):
            if not remaining: return ()
            i=min((i for i in bybit if remaining&(1<<i)),key=lambda j:len(bybit[j]))
            options=[]
            for name in sorted(bybit[i]):
                rest=remaining&~masks[name]
                options.append(tuple(sorted((name,*minimum(rest)))))
            return min(options,key=lambda x:(len(x),x))
        chosen=minimum((1<<len(universe))-1)
        print("ROUND",n,"MINIMUM_OBJECT_COVER",len(chosen),"SYMBOLS",len(universe),chosen,flush=True)
        for name in chosen:
            src,defs,origin,rel=pool.pop(name)
            dest=out/"consumed-native"/name
            dest.parent.mkdir(exist_ok=True)
            kind=device_kind(src,tmp/"tmp.ll")
            if name in reusable:
                oldnative=partial/"consumed-native"/name
                assert reusable[name]["original_sha256"]==digest(src)
                assert reusable[name]["native_sha256"]==digest(oldnative)
                shutil.copyfile(oldnative,dest)
                print("REUSED_PRIOR_PARTIAL_NATIVE",name,flush=True)
            elif kind=="macho-ios-arm64": shutil.copyfile(src,dest)
            else: subprocess.run([str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(src),"-o",str(dest)],check=True)
            assert device_kind(dest,tmp/"tmp.ll")=="macho-ios-arm64"
            actual_defs=symbols(dest)
            assert set(cover[name])<=actual_defs,(name,cover[name]-actual_defs if isinstance(cover[name],set) else sorted(set(cover[name])-actual_defs))
            selected.append(dest)
            row={"name":name,"path":rel,"origin":origin,"original_sha256":digest(src),"native_sha256":digest(dest),"matched_before":cover[name],"native_eligible_defs":sorted(s for s in actual_defs if eligible(s))}
            manifest["selected"].append(row)
            print("CONSUMED_NATIVE",name,"MATCHES",len(cover[name]),origin,flush=True)
        a=tmp/f"round-{n}.a"
        ah=archive(a,[*old_objects,*selected])
        rc,new=strict(f"round-{n}",a)
        removed=current-new;added=new-current
        row={"round":n,"archive_sha256":ah,"before_count":len(current),"after_count":len(new),"removed":sorted(removed),"new":sorted(added),"exit":rc}
        manifest["rounds"].append(row)
        print("ROUND_STRICT",n,len(current),len(new),"REMOVED",len(removed),"NEW",len(added),"EXIT",rc,flush=True)
        assert set(universe)<=removed,"Selected object did not resolve expected names in real linker"
        current=new
        (out/"closure-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    final=out/"libimpeller_existing_object_closure_mixed.a"
    sha=archive(final,[*old_objects,*selected])
    final_rc,final_symbols=strict("after",final)
    assert final_symbols==current and final_rc==rc
    manifest.update({"final_archive_sha256":sha,"final_members":len(old_objects)+len(selected),"before_count":len(before),"after_count":len(current),"resolved":sorted(before-current),"new":sorted(current-before),"remaining_internal_or_crt":sorted(s for s in current if eligible(s)),"final_link_exit":final_rc})
    (out/"closure-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print("CLOSURE_ACTUAL_STRICT_BEFORE",len(before),"AFTER",len(current),"REMOVED",len(before-current),"NEW",len(current-before),"SELECTED",len(selected),"MEMBERS",manifest["final_members"],"EXIT",final_rc)
    print("REMAINING_INTERNAL_OR_CRT",manifest["remaining_internal_or_crt"])
    for sym in sorted(before-current): print("RESOLVED",sym)
    for sym in sorted(current-before): print("NEWLY_REPORTED",sym)
    sys.exit(final_rc)
