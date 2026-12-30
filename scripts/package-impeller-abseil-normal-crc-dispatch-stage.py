#!/usr/bin/env python3
"""Targeted normal-link numeric/strings Abseil closure; reuse all old members."""
import collections,hashlib,json,pathlib,re,shutil,struct,subprocess,sys,tempfile
build,tools,out,mixed,active,fixture,numeric,cord,tail,profile,crc=map(pathlib.Path,sys.argv[1:12])
clang=tools/"clang";ar=tools/"llvm-ar";linker=tools/"ld64.lld"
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
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def strong(p):
    b=p.read_bytes();off=32;table=None
    for _ in range(struct.unpack_from("<I",b,16)[0]):
        cmd,n=struct.unpack_from("<II",b,off)
        assert n>=8 and off+n<=len(b)
        if cmd==2:table=struct.unpack_from("<IIII",b,off+8)
        off+=n
    if not table:return set()
    symoff,nsyms,stroff,strsize=table
    assert symoff+16*nsyms<=len(b) and stroff+strsize<=len(b)
    defs=set()
    for i in range(nsyms):
        idx,typ,sect,desc,val=struct.unpack_from("<IBBHQ",b,symoff+16*i)
        if typ&0xe0 or not typ&1 or not idx or desc&0x80 or (typ&0x0e)==0:continue
        end=b.find(b"\0",stroff+idx,stroff+strsize);assert end>=0
        defs.add(b[stroff+idx:end].decode("utf-8"))
    return defs

old=json.loads((mixed/"strict-comparison.json").read_text());a=mixed/"libimpeller_abseil_transitive_mixed_diagnostic.a"
assert digest(a)==old["mixed_profile_archive_sha256"]
prior=json.loads((mixed/"abseil-transitive-stage-manifest.json").read_text())
assert digest(clang)==prior["compiler_sha256"] and digest(linker)==prior["linker_sha256"]
assert prior["abseil_revision"]==(out/"abseil-source-revision.txt").read_text().strip()
active_m=json.loads((active/"final-profile-manifest.json").read_text());active_a=active/"libFlutterLibcxxCompatibleIOS70.a"
assert digest(active_a)==active_m["active_ios_archive_sha256"]
hactive={r["name"]:r["native_sha256"] for r in active_m["members"] if r["name"]!=active_m["inactive_alternate"]};assert len(hactive)==70
num=json.loads((numeric/"numeric-normal-consumer-manifest.json").read_text())
num_a=numeric/"libImpellerAbseilNumericStage.a"
assert digest(num_a)==num["new_archive_sha256"] and num["before_count"]==170 and num["after_count"]==159
assert len(num["objects"])==6
hnum={pathlib.Path(r["path"]).name:r["native_sha256"] for r in num["objects"]}
cord_m=json.loads((cord/"cord-normal-consumer-manifest.json").read_text())
cord_a=cord/"libImpellerAbseilCordStage.a"
assert digest(cord_a)==cord_m["new_archive_sha256"] and cord_m["before_count"]==159 and cord_m["after_count"]==143
hcord={pathlib.Path(r["path"]).name:r["native_sha256"] for r in cord_m["objects"]};assert len(hcord)==4
tail_m=json.loads((tail/"cord-tail-normal-consumer-manifest.json").read_text())
tail_a=tail/"libImpellerAbseilCordTailStage.a"
assert digest(tail_a)==tail_m["new_archive_sha256"] and tail_m["after_count"]==140
htail={pathlib.Path(r["path"]).name:r["native_sha256"] for r in tail_m["objects"]};assert len(htail)==4
pr=json.loads((profile/"runtime-active70-normal-comparison.json").read_text())
assert pr["after_count"]==140 and pr["before_count"]==140 and pr["new_archive_sha256"][active_a.name]==digest(active_a)
crc_m=json.loads((crc/"crc-normal-consumer-manifest.json").read_text())
crc_a=crc/"libImpellerAbseilCrcStage.a"
assert digest(crc_a)==crc_m["new_archive_sha256"] and crc_m["after_count"]==139
hcrc={pathlib.Path(r["path"]).name:r["native_sha256"] for r in crc_m["objects"]};assert len(hcrc)==2
archives=[a,active_a,num_a,cord_a,tail_a,crc_a]
fm=json.loads((fixture/"consumer-fixture-manifest.json").read_text())
assert fm["compiler_sha256"]==digest(clang)
f=fixture/"fixture-native/renderer.o"
assert digest(f)==next(r["native_sha256"] for r in fm["fixtures"] if r["name"]=="renderer")
expected=set((crc/"after.undefined.txt").read_text().splitlines());assert len(expected)==139
wanted={s for s in expected if re.search(r"__ZN4absl12crc_internal36TryNewCRC32AcceleratedX86ARMCombinedEv",s)}
assert len(wanted)==1,wanted
def strict(tag,archives):
    cmd=[str(linker),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0","-why_load",str(f),*map(str,archives),"-o",str(out/(tag+".dylib"))]
    q=subprocess.run(cmd,text=True,capture_output=True,timeout=120);log=q.stdout+q.stderr
    (out/(tag+".log")).write_text(log);(out/(tag+".command.json")).write_text(json.dumps(cmd,indent=2)+"\n")
    und=set(re.findall(r"undefined symbol: (.+)",log));dups=set(re.findall(r"duplicate symbol: (.+)",log))
    (out/(tag+".undefined.txt")).write_text("\n".join(sorted(und))+"\n")
    why=[line for line in log.splitlines() if re.search(r"\.a\([^)]*\.o\)",line)]
    (out/(tag+".why-load.txt")).write_text("\n".join(why)+"\n")
    loaded=sorted(set(re.findall(r"([^\s()]+\.a\([^)]*\.o\))","\n".join(why))))
    assert not dups,(tag,dups)
    if q.returncode:assert und,(tag,log)
    else:
        bb=(out/(tag+".dylib")).read_bytes();assert struct.unpack_from("<II",bb)==(0xfeedfacf,0x0100000c)
        assert struct.unpack_from("<I",bb,12)[0]==6
        off=32;platforms=set()
        for _ in range(struct.unpack_from("<I",bb,16)[0]):
            cc,n=struct.unpack_from("<II",bb,off)
            if cc==0x32:platforms.add(struct.unpack_from("<I",bb,off+8)[0])
            off+=n
        assert platforms=={2}
    return q.returncode,und,loaded
with tempfile.TemporaryDirectory() as d:
    tmp=pathlib.Path(d);defs=collections.defaultdict(list)
    for label,archive,n,hashes in [("mixed",a,107,None),("active70",active_a,70,hactive),("numeric",num_a,6,hnum),("cord",cord_a,4,hcord),("tail",tail_a,4,htail),("crc",crc_a,2,hcrc)]:
        names=subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines();assert len(names)==n and len(set(names))==n
        for name in names:
            q=tmp/(label+"-"+name);q.write_bytes(subprocess.check_output([str(ar),"p",str(archive),name]))
            assert device_kind(q,tmp/"tmp.ll")=="macho-ios-arm64"
            if hashes:assert digest(q)==hashes[name]
            for sym in strong(q):defs[sym].append(label+":"+name)
    assert not any(len(v)>1 for v in defs.values())
    assert device_kind(f,tmp/"tmp.ll")=="macho-ios-arm64"
    rows=json.loads((out/"metal-direct-compile-results.json").read_text());assert len(rows)==1
    manifest={"abseil_revision":prior["abseil_revision"],"engine_source_commit":"95122026668d749d712dbdb069255e7385e5029f","compiler_sha256":digest(clang),"linker_sha256":digest(linker),"prior_archive_sha256":{p.name:digest(p) for p in archives},"fixture_sha256":digest(f),"objects":[]}
    new=[]
    for r in rows:
        if r["status"]!="compiled":print("NEW_COMPILE_FAILED",r["target"],r.get("diagnostic",""));continue
        rel=pathlib.Path(r["target"]);src=build/rel
        orig=out/"crc-dispatch-original"/rel;orig.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,orig)
        dest=out/"crc-dispatch-native"/rel;dest.parent.mkdir(parents=True,exist_ok=True)
        kind=device_kind(src,tmp/"tmp.ll")
        if kind=="macho-ios-arm64":shutil.copyfile(src,dest)
        else:subprocess.run([str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(src),"-o",str(dest)],check=True)
        assert device_kind(dest,tmp/"tmp.ll")=="macho-ios-arm64"
        syms={x.split()[0] for x in subprocess.check_output([str(tools/"llvm-nm"),"--extern-only","--defined-only","--format=posix",str(dest)],text=True).splitlines() if x.strip()}
        for sym in strong(dest):defs[sym].append("numeric:"+dest.name)
        source=build.parent.parent/"third_party/abseil-cpp/absl"/r["source"]
        manifest["objects"].append({"path":str(rel),"source":r["source"],"source_sha256":digest(source),"original_sha256":digest(orig),"native_sha256":digest(dest),"matches":sorted(syms&wanted)})
        print("CRC_DISPATCH_ABSEIL_NATIVE",rel,"MATCHES",len(syms&wanted),flush=True)
        new.append(dest)
    print("NEW_CRC_DISPATCH_ABSEIL_NATIVE_VERIFIED",len(new),"/ 1")
    assert len(new)==1
    duplicates={s:v for s,v in defs.items() if len(v)>1}
    (out/"strong-symbol-duplicates.json").write_text(json.dumps(duplicates,indent=2)+"\n")
    print("STRONG_DUPLICATE_DEFINITIONS",len(duplicates))
    assert not duplicates,duplicates
    archive=out/"libImpellerAbseilCrcDispatchStage.a"
    subprocess.run([str(ar),"rcsD",str(archive),*map(str,new)],check=True)
    names=subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()
    assert len(names)==1 and set(names)=={p.name for p in new}
    for p in new:assert hashlib.sha256(subprocess.check_output([str(ar),"p",str(archive),p.name])).hexdigest()==digest(p)
    br,before,loaded1=strict("before",archives);assert br!=0 and before==expected
    rc,after,loaded2=strict("after",[*archives,archive])
    removed=before-after;added=after-before
    manifest.update({"new_archive_sha256":digest(archive),"before_count":len(before),"after_count":len(after),"before_exit":br,"after_exit":rc,"removed":sorted(removed),"new":sorted(added),"wanted_original_resolved":sorted(wanted&removed),"before_member_mentions":loaded1,"after_member_mentions":loaded2,"profile":"mixed exact previous native objects; normal lazy selection; metadata API only"})
    (out/"crc-dispatch-normal-consumer-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print("NORMAL_CRC_DISPATCH_STRICT_BEFORE",len(before),"AFTER",len(after),"REMOVED",len(removed),"NEW",len(added),"TARGET_RESOLVED",len(wanted&removed),"/ 1","LOADED",len(loaded1),len(loaded2),"EXIT",rc)
    print("REMAINING_TARGET",sorted(wanted-removed))
    for sym in sorted(removed):print("RESOLVED",sym)
    for sym in sorted(added):print("NEWLY_REPORTED",sym)
    (out/"strict-link.exit").write_text(str(rc)+"\n")
