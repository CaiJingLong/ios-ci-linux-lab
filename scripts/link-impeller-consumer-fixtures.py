#!/usr/bin/env python3
"""Strict normal lazy archive selection vs forced loading for real fixture callers."""
import collections,hashlib,json,pathlib,re,struct,subprocess,sys,tempfile
mixed,r49,r19,tools,out=map(pathlib.Path,sys.argv[1:6])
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
old=json.loads((mixed/"strict-comparison.json").read_text())
a=mixed/"libimpeller_abseil_transitive_mixed_diagnostic.a"
assert digest(a)==old["mixed_profile_archive_sha256"] and old["after_count"]==214
prior=json.loads((mixed/"abseil-transitive-stage-manifest.json").read_text())
assert digest(clang)==prior["compiler_sha256"] and digest(linker)==prior["linker_sha256"]
def runtime(root,name,n):
    m=json.loads((root/"runtime-strict-comparison.json").read_text())
    p=root/name
    assert digest(p)==m["archive_sha256"]
    rows=[r for r in json.loads((root/"runtime-object-manifest.json").read_text()) if "native_sha256" in r]
    assert len(rows)==n
    shas={pathlib.Path(r["target"]).name:r["native_sha256"] for r in rows}
    assert len(shas)==n
    return p,shas
b,h49=runtime(r49,"libFlutterLibcxxRuntimeSubset.a",49)
c,h19=runtime(r19,"libFlutterLibcxxRuntimeRetry.a",19)
assert not set(h49)&set(h19)
archives=[a,b,c]
defs=collections.defaultdict(list)
members=[]
with tempfile.TemporaryDirectory() as d:
    tmp=pathlib.Path(d)
    for label,archive,n,hashes in [("mixed",a,107,None),("libcxx49",b,49,h49),("libcxx19",c,19,h19)]:
        names=subprocess.check_output([str(ar),"t",str(archive)],text=True).splitlines()
        assert len(names)==n and len(set(names))==n
        for name in names:
            assert pathlib.Path(name).name==name
            p=tmp/(label+"-"+name)
            p.write_bytes(subprocess.check_output([str(ar),"p",str(archive),name]))
            assert device_kind(p,tmp/"tmp.ll")=="macho-ios-arm64"
            if hashes:assert digest(p)==hashes[name]
            members.append({"origin":label,"name":name,"sha256":digest(p)})
            for sym in strong(p):defs[sym].append(label+":"+name)
    duplicate={k:v for k,v in defs.items() if len(v)>1}
    (out/"strong-symbol-duplicates.json").write_text(json.dumps(duplicate,indent=2)+"\n")
    print("VERIFIED_MEMBERS",107,49,19,"STRONG_DUPLICATE_DEFINITIONS",len(duplicate),flush=True)
    for sym,where in sorted(duplicate.items()):print("STRONG_DUPLICATE",sym,where)
    fixtures=json.loads((out/"consumer-fixture-manifest.json").read_text())
    assert fixtures["compiler_sha256"]==digest(clang)
    summary={"archive_sha256":{str(p.name):digest(p) for p in archives},"compiler_sha256":digest(clang),"linker_sha256":digest(linker),"profile":"mixed compatibility profiles, partial runtime68, not a full engine/renderer/GPU runtime","members":members,"strong_duplicates":duplicate,"results":[]}
    for row in fixtures["fixtures"]:
        name=row["name"];f=out/"fixture-native"/(name+".o");assert digest(f)==row["native_sha256"]
        for mode in ("normal","force"):
            dylib=out/(name+"-"+mode+".dylib")
            cmd=[str(linker),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0","-why_load",str(f)]
            for a in archives:
                if mode=="force":cmd+=["-force_load",str(a)]
                else:cmd.append(str(a))
            cmd+=["-o",str(dylib)]
            q=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
            log=q.stdout+q.stderr
            (out/(name+"-"+mode+".log")).write_text(log)
            (out/(name+"-"+mode+".command.json")).write_text(json.dumps(cmd,indent=2)+"\n")
            unresolved=set(re.findall(r"undefined symbol: (.+)",log))
            dups=set(re.findall(r"duplicate symbol: (.+)",log))
            (out/(name+"-"+mode+".undefined.txt")).write_text("\n".join(sorted(unresolved))+"\n")
            # Preserve the exact why_load log; the member set is a diagnostic
            # extraction of archive(member) sightings, not proof of runtime.
            why=[line for line in log.splitlines() if re.search(r"\.a\([^)]*\.o\)",line)]
            (out/(name+"-"+mode+".why-load.txt")).write_text("\n".join(why)+"\n")
            loaded=sorted(set(re.findall(r"([^\s()]+\.a\([^)]*\.o\))", "\n".join(why))))
            rr={"fixture":name,"mode":mode,"exit":q.returncode,"undefined":sorted(unresolved),"duplicates":sorted(dups),"archive_member_mentions":loaded}
            if q.returncode==0:
                bts=dylib.read_bytes();assert struct.unpack_from("<II",bts)==(0xfeedfacf,0x0100000c)
                assert struct.unpack_from("<I",bts,12)[0]==6
                off=32;platforms=set()
                for _ in range(struct.unpack_from("<I",bts,16)[0]):
                    command,n=struct.unpack_from("<II",bts,off)
                    if command==0x32:platforms.add(struct.unpack_from("<I",bts,off+8)[0])
                    off+=n
                assert platforms=={2}
                exports=subprocess.check_output([str(tools/"llvm-nm"),"--extern-only","--defined-only","--format=posix",str(dylib)],text=True)
                expected_export={"identity":"_impeller_identity_probe","geometry":"_impeller_geometry_probe","renderer":"_impeller_renderer_metadata_probe"}[name]
                assert any(x.split()[0]==expected_export for x in exports.splitlines() if x.strip())
                rr.update(dylib_sha256=digest(dylib),export=expected_export)
            else:assert unresolved or dups,(name,mode,log)
            summary["results"].append(rr)
            (out/"normal-vs-force-consumer-manifest.json").write_text(json.dumps(summary,indent=2)+"\n")
            print("CONSUMER_STRICT",name,mode,"EXIT",q.returncode,"UNDEFINED",len(unresolved),"DUPLICATES",len(dups),"ARCHIVE_MEMBER_MENTIONS",len(loaded),flush=True)
            if mode=="normal":
                print("NORMAL_UNDEFINED",name,sorted(unresolved),flush=True)
    assert len(summary["results"])==6
    # Keep a failing strict probe red rather than implying full linker success.
    sys.exit(1 if any(r["exit"] for r in summary["results"]) else 0)
