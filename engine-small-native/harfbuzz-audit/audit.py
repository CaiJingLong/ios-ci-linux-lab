import collections,hashlib,json,pathlib,platform,struct,sys
inp,out=map(pathlib.Path,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
archive=inp/"libFlutterHarfbuzzNative.a"
assert sha(archive)=={"x86_64":"f5186e81c7651b6aefa02042b5567d685f144e7910cc82bea0c5a777fcc763e2","aarch64":"517cbc4c6a354f8e9271f537810d65f113a363671fc108cff1819550fee83e83"}[platform.machine()]
records=json.loads((inp/"native-object-manifest.json").read_text())
assert len(records)==55==len({r["target"] for r in records})
symbols=collections.defaultdict(list)
for r in records:
    path=inp/"native"/pathlib.Path(r["target"]).name
    assert sha(path)==r["native_sha256"]
    b=path.read_bytes();assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
    assert struct.unpack_from("<I",b,12)[0]==1
    n,sz=struct.unpack_from("<II",b,16);off=32;versions=[];tables=[]
    for _ in range(n):
        c,z=struct.unpack_from("<II",b,off);assert z>=8 and off+z<=32+sz
        if c==0x32:versions.append(struct.unpack_from("<II",b,off+8))
        if c==2:tables.append(struct.unpack_from("<IIII",b,off+8))
        off+=z
    assert versions==[(2,0xf0000)] and len(tables)==1
    symoff,nsyms,stroff,strsize=tables[0]
    assert symoff+nsyms*16<=len(b) and stroff+strsize<=len(b)
    for i in range(nsyms):
        strx,ntype,nsect,ndesc,nvalue=struct.unpack_from("<IBBHQ",b,symoff+i*16)
        if ntype&0xe0 or not ntype&1 or ntype&0xe not in (2,0xe):continue
        start=stroff+strx;end=b.find(b"\0",start,stroff+strsize)
        assert end>=start and start<stroff+strsize
        name=b[start:end].decode()
        symbols[name].append({"target":r["target"],"n_type":ntype,"n_desc":ndesc,"weak_definition":bool(ndesc&0x80),"private_extern":bool(ntype&0x10)})
dups={name:defs for name,defs in symbols.items() if len(defs)>1}
strong={name:defs for name,defs in dups.items() if sum(not d["weak_definition"] for d in defs)>1}
allweak={name:defs for name,defs in dups.items() if all(d["weak_definition"] for d in defs)}
mixed={name:defs for name,defs in dups.items() if not all(d["weak_definition"] for d in defs) and sum(not d["weak_definition"] for d in defs)<=1}
old=json.loads((inp/"strong-duplicate-symbols.json").read_text())
assert set(old)<=set(dups),(len(old),len(dups),set(old)-set(dups))
linklog=(inp/"strict-link.log").read_text()
assert "duplicate symbol" not in linklog.lower(),linklog
summary={"native_reused":55,"source_recompiled":0,"archive_sha256":sha(archive),"prior_posix_nm_candidate_count":len(old),"all_repeated_definitions":len(dups),"all_weak_repeated":len(allweak),"mixed_single_strong_and_weak":len(mixed),"true_repeated_strong_definitions":len(strong),"strict_prior_duplicate_diagnostic_present":False}
(out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
(out/"actual-repeated-definition-details.json").write_text(json.dumps(dups,indent=2)+"\n")
print("HARFBUZZ_RAW_NLIST_AUDIT",json.dumps(summary),flush=True)
assert not strong,strong
