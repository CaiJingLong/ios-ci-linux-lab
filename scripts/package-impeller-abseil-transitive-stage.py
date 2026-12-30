#!/usr/bin/env python3
"""Compile only new GN core units, reuse allocator, archive and strict mixed-profile probe."""
import hashlib,json,pathlib,re,shutil,struct,subprocess,sys,tempfile
build,tools,out,mixed=map(pathlib.Path,sys.argv[1:5])
clang=tools/"clang"
ar=tools/"llvm-ar"
linker=tools/"ld64.lld"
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
def lower(p,d,tmp):
    k=device_kind(p,tmp/"tmp.ll")
    d.parent.mkdir(parents=True,exist_ok=True)
    if k=="macho-ios-arm64": shutil.copyfile(p,d)
    else: subprocess.run([str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(p),"-o",str(d)],check=True)
    assert device_kind(d,tmp/"tmp.ll")=="macho-ios-arm64"
    return k
def archive(path,objects):
    assert len({p.name for p in objects})==len(objects)
    subprocess.run([str(ar),"rcsD",str(path),*map(str,objects)],check=True)
    names=subprocess.check_output([str(ar),"t",str(path)],text=True).splitlines()
    assert len(names)==len(objects) and set(names)=={p.name for p in objects}
    for p in objects:
        assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(path),p.name])).hexdigest()==digest(p)
    print("VERIFIED_ARCHIVE",path.name,len(objects),digest(path),flush=True)
def strict(tag,archive):
    cmd=[str(linker),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0","-force_load",str(archive),"-o",str(out/(tag+".dylib"))]
    q=subprocess.run(cmd,text=True,capture_output=True,timeout=120)
    log=q.stdout+q.stderr
    (out/(tag+".log")).write_text(log)
    (out/(tag+".command.json")).write_text(json.dumps(cmd,indent=2)+"\n")
    symbols=set(re.findall(r"undefined symbol: (.+)",log))
    (out/(tag+".undefined.txt")).write_text("\n".join(sorted(symbols))+"\n")
    if q.returncode: assert symbols,(tag,log)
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
    return q.returncode,symbols
old=json.loads((mixed/"strict-comparison.json").read_text())
assert len(old["remaining_abseil"])==17
old_archive=mixed/"libimpeller_abseil_initial_mixed_diagnostic.a"
assert digest(old_archive)==old["mixed_profile_archive_sha256"]
prior=json.loads((mixed/"abseil-stage-manifest.json").read_text())
assert digest(linker)==prior["linker_sha256"] and digest(clang)==prior["compiler_sha256"]
assert prior["abseil_revision"]==(out/"abseil-source-revision.txt").read_text().strip()
old_expected=set((mixed/"after.undefined.txt").read_text().splitlines())
assert len(old_expected)==180
members=subprocess.check_output([str(ar),"t",str(old_archive)],text=True).splitlines()
assert len(members)==94 and len(set(members))==94
old_objects=[]
with tempfile.TemporaryDirectory() as work:
    tmp=pathlib.Path(work)
    for member in members:
        assert pathlib.Path(member).name==member
        p=tmp/member
        p.write_bytes(subprocess.check_output([str(ar),"p",str(old_archive),member]))
        assert device_kind(p,tmp/"tmp.ll")=="macho-ios-arm64"
        old_objects.append(p)
    assert not any(re.search(r"\.(escaping|charconv|leak_check|strerror|cord_internal|cordz_info|hash|ascii|status_payload_printer|match|hashtablez_sampler|throw_delegate|cord)\.o$",p.name) for p in old_objects)
    records=json.loads((out/"metal-direct-compile-results.json").read_text())
    assert len(records)==13
    manifest={"source_commit":"95122026668d749d712dbdb069255e7385e5029f","abseil_revision":(out/"abseil-source-revision.txt").read_text().strip(),"compiler_sha256":digest(clang),"prior_diagnostic_archive_sha256":digest(old_archive),"linker_sha256":digest(linker),"prior_member_sha256":{p.name:digest(p) for p in old_objects},"objects":[]}
    new=[]
    for r in records:
        if r["status"]!="compiled":
            print("NEW_ABSEIL_TRANSITIVE_COMPILE_FAILED",r["target"],r.get("diagnostic",""),flush=True)
            continue
        rel=pathlib.Path(r["target"]);p=build/rel
        original=out/"abseil-transitive-original"/rel
        original.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,original)
        native=out/"abseil-transitive-native"/rel
        source=build.parent.parent/"third_party/abseil-cpp/absl"/r["source"]
        try:
            k=lower(p,native,tmp)
            raw=subprocess.check_output([str(tools/"llvm-nm"),"--extern-only","--defined-only","--format=posix",str(native)],text=True)
            syms={x.split()[0] for x in raw.splitlines() if x.strip()}
            manifest["objects"].append({"source":r["source"],"source_sha256":digest(source),"path":str(rel),"kind":k,"original_sha256":digest(original),"native_sha256":digest(native),"prior_symbol_candidates":sorted(syms&old_expected)})
            new.append(native)
            print("NEW_ABSEIL_TRANSITIVE_NATIVE",rel,len(syms&old_expected),flush=True)
        except (RuntimeError,AssertionError,subprocess.CalledProcessError) as exc:
            manifest["objects"].append({"source":r["source"],"path":str(rel),"original_sha256":digest(original),"lowering_failed":str(exc)})
        (out/"abseil-transitive-stage-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print("NEW_ABSEIL_TRANSITIVE_NATIVE_VERIFIED",len(new),"/ 13")
    assert len(new)==13
    core_archive=out/"libimpeller_abseil_transitive_stage.a"
    archive(core_archive,new)
    combined=out/"libimpeller_abseil_transitive_mixed_diagnostic.a"
    archive(combined,[*old_objects,*new])
    br,before=strict("before",old_archive)
    ar_rc,after=strict("after",combined)
    assert br!=0 and before==old_expected
    resolved=before-after
    added=after-before
    old_absl=set(old["remaining_abseil"])
    print("ABSEIL_ORIGINAL_MATCHES_ACTUALLY_RESOLVED",len(old_absl&resolved),"/",len(old_absl),flush=True)
    remaining_absl=sorted(s for s in after if re.match(r"^__Z(?:N[KRV]*|TVN|TIN|TSN|GVN)4absl",s))
    print("REMAINING_ABSEIL",remaining_absl,flush=True)
    remaining_internal=sorted(s for s in after if re.match(r"^__Z(?:N[KRV]*|TVN|TIN|TSN|GVN)(?:3fml|8impeller)",s) or s in {"___udivti3","___umodti3","___udivmodti4"})
    print("REMAINING_INTERNAL_OR_CRT",remaining_internal,flush=True)
    result={"abseil_archive_sha256":digest(core_archive),"mixed_profile_archive_sha256":digest(combined),"before_exit":br,"after_exit":ar_rc,"before_count":len(before),"after_count":len(after),"removed":sorted(resolved),"new":sorted(added),"remaining_abseil":remaining_absl,"remaining_internal_or_crt":remaining_internal,"profile":"diagnostic mixed old FML and compiler-rt profiles; no coherent engine claim"}
    (out/"strict-comparison.json").write_text(json.dumps(result,indent=2)+"\n")
    print("ABSEIL_TRANSITIVE_STRICT_UNDEFINED_BEFORE",len(before),"AFTER",len(after),"REMOVED",len(resolved),"NEW",len(added),"EXIT",ar_rc)
    for sym in sorted(resolved): print("RESOLVED",sym)
    for sym in sorted(added): print("NEWLY_REPORTED",sym)
    (out/"strict-link.exit").write_text(str(ar_rc)+"\n")
    # The producer stage is successful if the one original and native outputs
    # were verified. Separate workflow step honestly returns strict link status.
