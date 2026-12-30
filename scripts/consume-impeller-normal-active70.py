#!/usr/bin/env python3
"""Normal renderer comparison: replace old 68-member runtime with active70."""
import collections,hashlib,json,pathlib,re,struct,subprocess,sys,tempfile
mixed,r49,r19,active,numeric,cord,tail,fixture,tools,out=map(pathlib.Path,sys.argv[1:11])
clang=tools/"clang";ar=tools/"llvm-ar";linker=tools/"ld64.lld"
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
hmixed=dict(prior["prior_member_sha256"])
hmixed.update({pathlib.Path(r["path"]).name:r["native_sha256"] for r in prior["objects"]});assert len(hmixed)==107
def runtime(root,name,n):
    m=json.loads((root/"runtime-strict-comparison.json").read_text());p=root/name
    assert digest(p)==m["archive_sha256"]
    rows=[r for r in json.loads((root/"runtime-object-manifest.json").read_text()) if "native_sha256" in r]
    assert len(rows)==n
    return p,{pathlib.Path(r["target"]).name:r["native_sha256"] for r in rows}
b,h49=runtime(r49,"libFlutterLibcxxRuntimeSubset.a",49);c,h19=runtime(r19,"libFlutterLibcxxRuntimeRetry.a",19)
assert not set(h49)&set(h19)
final=json.loads((active/"final-profile-manifest.json").read_text())
assert len(final["members"])==71 and final["recompiled"]==13 and final["reused"]==58
assert final["instruction_sections_equal_count"]==13 and final["defined_symbols_equal_count"]==13 and final["undefined_symbols_equal_count"]==13
assert final["inactive_alternate"]=="libcxx_nolto.new.o"
active_a=active/"libFlutterLibcxxCompatibleIOS70.a"
assert digest(active_a)==final["active_ios_archive_sha256"]
hactive={r["name"]:r["native_sha256"] for r in final["members"] if r["name"]!=final["inactive_alternate"]};assert len(hactive)==70
def extra(root,name,mname,n):
    m=json.loads((root/mname).read_text());p=root/name
    assert digest(p)==m["new_archive_sha256"]
    h={pathlib.Path(r["path"]).name:r["native_sha256"] for r in m["objects"]};assert len(h)==n
    return p,h,m
na,hn,nm=extra(numeric,"libImpellerAbseilNumericStage.a","numeric-normal-consumer-manifest.json",6)
ca,hc,cm=extra(cord,"libImpellerAbseilCordStage.a","cord-normal-consumer-manifest.json",4)
ta,ht,tm=extra(tail,"libImpellerAbseilCordTailStage.a","cord-tail-normal-consumer-manifest.json",4)
assert nm["before_count"]==170 and nm["after_count"]==159 and cm["after_count"]==143 and tm["after_count"]==140
old_archives=[("mixed",a,hmixed),("runtime49",b,h49),("runtime19",c,h19),("numeric",na,hn),("cord",ca,hc),("tail",ta,ht)]
new_archives=[("mixed",a,hmixed),("active70",active_a,hactive),("numeric",na,hn),("cord",ca,hc),("tail",ta,ht)]
fm=json.loads((fixture/"consumer-fixture-manifest.json").read_text())
assert fm["compiler_sha256"]==digest(clang)
f=fixture/"fixture-native/renderer.o";assert digest(f)==next(r["native_sha256"] for r in fm["fixtures"] if r["name"]=="renderer")
expected=set((tail/"after.undefined.txt").read_text().splitlines());assert len(expected)==140
def strict(tag,archives):
    cmd=[str(linker),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-undefined","error","--error-limit=0","-why_load",str(f),*[str(a) for _,a,_ in archives],"-o",str(out/(tag+".dylib"))]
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
    tmp=pathlib.Path(d);cache={}
    for tag,archives in [("old",old_archives),("active",new_archives)]:
        defs=collections.defaultdict(list);count=0
        for label,p,hashes in archives:
            if label not in cache:
                names=subprocess.check_output([str(ar),"t",str(p)],text=True).splitlines()
                assert len(names)==len(hashes) and set(names)==set(hashes)
                local=[]
                for name in names:
                    q=tmp/(label+"-"+name);q.write_bytes(subprocess.check_output([str(ar),"p",str(p),name]))
                    assert digest(q)==hashes[name] and device_kind(q,tmp/"tmp.ll")=="macho-ios-arm64"
                    local.append((name,strong(q)))
                cache[label]=local
            for name,syms in cache[label]:
                count+=1
                for sym in syms:defs[sym].append(label+":"+name)
        duplicates={s:v for s,v in defs.items() if len(v)>1}
        (out/(tag+"-strong-duplicates.json")).write_text(json.dumps(duplicates,indent=2)+"\n")
        print("PROFILE_VERIFIED_MEMBERS",tag,count,"STRONG_DUPLICATES",len(duplicates),flush=True)
        assert not duplicates,duplicates
        assert count==(189 if tag=="old" else 191)
    assert device_kind(f,tmp/"tmp.ll")=="macho-ios-arm64"
br,before,loaded1=strict("before",old_archives);assert br!=0 and before==expected
rc,after,loaded2=strict("after",new_archives)
removed=before-after;added=after-before
manifest={"old_archive_sha256":{p.name:digest(p) for _,p,_ in old_archives},"new_archive_sha256":{p.name:digest(p) for _,p,_ in new_archives},"active_manifest_sha256":digest(active/"final-profile-manifest.json"),"old_member_count":189,"new_member_count":191,"fixture_sha256":digest(f),"compiler_sha256":digest(clang),"linker_sha256":digest(linker),"before_count":len(before),"after_count":len(after),"before_exit":br,"after_exit":rc,"removed":sorted(removed),"new":sorted(added),"before_member_mentions":loaded1,"after_member_mentions":loaded2,"profile":"replace old runtime49+19 by canonical active70; original mixed FML/geometry profile remains; normal lazy only"}
(out/"runtime-active70-normal-comparison.json").write_text(json.dumps(manifest,indent=2)+"\n")
print("NORMAL_ACTIVE70_STRICT_BEFORE",len(before),"AFTER",len(after),"REMOVED",len(removed),"NEW",len(added),"LOADED",len(loaded1),len(loaded2),"EXIT",rc,flush=True)
for sym in sorted(removed):print("RESOLVED",sym)
for sym in sorted(added):print("NEWLY_REPORTED",sym)
print("NORMAL_UNDEFINED_SETS_EQUAL",before==after)
sys.exit(rc)
