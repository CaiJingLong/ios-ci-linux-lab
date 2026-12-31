#!/usr/bin/env python3
"""Read-only public Flutter release import contract, no SDK / runtime / source link."""
import collections,hashlib,json,pathlib,struct,sys,zipfile,zlib
archive,residual,out=map(pathlib.Path,sys.argv[1:4]);out.mkdir(parents=True,exist_ok=True)
mode=sys.argv[4];assert mode in ("profile","debug")
release_ref=json.loads(pathlib.Path(sys.argv[5]).read_text())
assert release_ref["engine"]=="95122026668d749d712dbdb069255e7385e5029f"
release_normal=release_ref["records"][release_ref["default_variant"]]
release_minimum={b["minimum"] for b in release_normal["platform"]}
pin="95122026668d749d712dbdb069255e7385e5029f"
residuals={s.strip() for s in residual.read_text().splitlines() if s.strip()}
assert len(residuals)==10
def sha(b):return hashlib.sha256(b).hexdigest()
def file_sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def cstr(b,off,end=None):
    if end is None:end=len(b)
    assert 0<=off<end<=len(b),(off,end,len(b))
    p=b.find(b"\0",off,end);assert p>=0
    return b[off:p].decode("utf-8")
def mach(b):
    magic,cpu,sub,kind,ncmd,cmdsize,flags,res=struct.unpack_from("<8I",b)
    assert magic==0xfeedfacf and cpu==0x0100000c and kind==6
    assert flags&0x80, "expected two-level namespace"
    off=32;libs=[];builds=[];symbols=None;dys=None;fixup=None;dyld=None
    for i in range(ncmd):
        cmd,size=struct.unpack_from("<II",b,off);assert size>=8 and off+size<=32+cmdsize
        if cmd in (0xc,0x80000018,0x8000001f,0x20,0x80000023):
            pos,stamp,current,compat=struct.unpack_from("<IIII",b,off+8)
            assert 24<=pos<size
            libs.append({"ordinal":len(libs)+1,"install_name":cstr(b,off+pos,off+size),"load_command":hex(cmd),"current_version":current,"compatibility_version":compat})
        elif cmd==0x32:builds.append(dict(zip(("platform","minimum","sdk"),struct.unpack_from("<III",b,off+8))))
        elif cmd==2:symbols=struct.unpack_from("<IIII",b,off+8)
        elif cmd==0xb:dys=struct.unpack_from("<18I",b,off+8)
        elif cmd==0x80000034:fixup=struct.unpack_from("<II",b,off+8)
        elif cmd in (0x22,0x80000022):dyld=struct.unpack_from("<10I",b,off+8)
        off+=size
    assert off==32+cmdsize and builds and all(x["platform"]==2 for x in builds)
    assert symbols and dys
    symoff,ns,stroff,strsize=symbols;first,count=dys[4:6]
    assert symoff+ns*16<=len(b) and stroff+strsize<=len(b) and first+count<=ns
    p=collections.defaultdict(list)
    def add(name,ordinal,weak,source):
        lib=libs[ordinal-1] if 1<=ordinal<=len(libs) else None
        p[name].append({"ordinal":ordinal,"weak_reference":bool(weak),"install_name":lib["install_name"] if lib else None,"source":source})
    for i in range(first,first+count):
        ix,typ,sect,desc,value=struct.unpack_from("<IBBHQ",b,symoff+i*16)
        assert not typ&0xe0 and typ&1 and typ&0x0e==0 and ix and not sect and not value
        name=cstr(b,stroff+ix,stroff+strsize)
        add(name,desc>>8,desc&0x0040,"LC_DYSYMTAB.nlist")
    # Modern chained import records carry explicit dylib ordinal and weak bits.
    if fixup:
        foff,fsize=fixup;assert foff+fsize<=len(b)
        f=b[foff:foff+fsize]
        version,starts,imports,symstart,nimports,fmt,symfmt=struct.unpack_from("<7I",f)
        assert version==0 and fmt in (1,2,3) and symfmt in (0,1)
        stride={1:4,2:8,3:16}[fmt];assert imports+nimports*stride<=len(f) and symstart<len(f)
        pool=f[symstart:]
        if symfmt==1:pool=zlib.decompress(pool)
        for i in range(nimports):
            pos=imports+i*stride
            if fmt in (1,2):
                word=struct.unpack_from("<I",f,pos)[0]
                ordinal=word&0xff; weak=(word>>8)&1; nameoffset=word>>9
            else:
                word=struct.unpack_from("<Q",f,pos)[0]
                ordinal=word&0xffff;weak=(word>>16)&1;nameoffset=word>>32
            # Normal ordinals are positive. Special ordinals signed negative
            # (EXECUTABLE=-1, FLAT_LOOKUP=-2, WEAK_LOOKUP=-3) never mapped.
            if ordinal>({1:0xf0,2:0xf0,3:0xfff0}[fmt]):
                ordinal-=({1:0x100,2:0x100,3:0x10000}[fmt])
            add(cstr(pool,nameoffset),ordinal,weak,"LC_DYLD_CHAINED_FIXUPS.import")
    return {"binary_sha256":sha(b),"cpu":"ARM64","mach_type":"MH_DYLIB","platform":builds,"load_dylibs":libs,"flags":hex(flags),"observed_imports":dict(sorted(p.items())),"chained_fixups":bool(fixup),"dyld_info":bool(dyld)}
with zipfile.ZipFile(archive) as z:
    variants=[n for n in z.namelist() if n.endswith("Flutter.xcframework/ios-arm64/Flutter.framework/Flutter")]
    assert variants and len(variants)<=2,variants
    normal=[n for n in variants if "extension_safe/" not in n];assert len(normal)==1,variants
    records={}
    for n in variants:
        m=mach(z.read(n));m["archive_member"]=n
        records[n]=m
    # Mapped only when all observations for a symbol agree on one positive
    # install-name, no special ordinal, and no conflicting weak flags.
    # Distinguish weak import reference from a weak exported definition.
    for key,m in records.items():
        mapped={};unseen=[];ambiguous={}
        for sym in sorted(residuals):
            entries=m["observed_imports"].get(sym)
            if not entries:unseen.append(sym);continue
            providers={r["install_name"] for r in entries};weak={r["weak_reference"] for r in entries}
            if len(providers)!=1 or None in providers or len(weak)!=1:
                ambiguous[sym]=entries;continue
            provider=next(iter(providers))
            # Only actual absolute Apple system framework/dylib paths; never
            # infer a private framework, umbrella export, or local runtime.
            if not (provider.startswith("/usr/lib/") or provider.startswith("/System/Library/Frameworks/")):
                ambiguous[sym]=entries;continue
            mapped[sym]={"install_name":provider,"weak_reference":next(iter(weak)),"observations":entries}
        m["same_release_platform_minimum"]={b["minimum"] for b in m["platform"]}==release_minimum and all(b["platform"]==2 for b in m["platform"])
        m["exact_residual_contract"]={"matched":mapped,"unseen":unseen,"ambiguous":ambiguous}
        print("VARIANT_PLATFORM_MINIMUM",mode,key,m["platform"],"same_release",m["same_release_platform_minimum"],flush=True)
        print("VARIANT_TEN_SYMBOLS",mode,key,json.dumps({s:{"install_name":v["install_name"],"weak_reference":v["weak_reference"]} for s,v in mapped.items()}),flush=True)
        counts=collections.Counter(r["install_name"] for r in mapped.values())
        print("PUBLIC_IMPORT_INVENTORY",key,"all",len(m["observed_imports"]),"exact_residual",len(mapped),"unseen",len(unseen),"ambiguous",len(ambiguous),"providers",dict(counts),flush=True)
        assert len(mapped)+len(unseen)+len(ambiguous)==10
    chosen=records[normal[0]]
    others=[v for k,v in records.items() if k!=normal[0]]
    # Explicit cross-variant comparison; no merging of the observed contracts.
    cross=[]
    for v in others:
        a=chosen["exact_residual_contract"]["matched"];b=v["exact_residual_contract"]["matched"]
        cross.append({"variant":v["archive_member"],"normal_only":sorted(set(a)-set(b)),"variant_only":sorted(set(b)-set(a)),"provider_difference":sorted(s for s in set(a)&set(b) if a[s]["install_name"]!=b[s]["install_name"] or a[s]["weak_reference"]!=b[s]["weak_reference"])})
summary={"schema":"public-flutter-other-runtime-mode-import-contract-v1","engine":pin,"release":"3.50.3","archive_sha256":file_sha(archive),"archive_bytes":archive.stat().st_size,"residual_sha256":sha(residual.read_bytes()),"residual_count":len(residuals),"runtime_mode":mode,"release_minimum_packed":sorted(release_minimum),"default_variant":normal[0],"records":records,"cross_variant":cross,"claims":{"official_binary_used_for_inventory_only":True,"sdk_supplied":False,"system_implementation":False,"source_link_performed":False,"runtime_verified":False}}
(out/"public-import-contract.json").write_text(json.dumps(summary,indent=2)+"\n")
(out/"public-import-contract-summary.json").write_text(json.dumps({"engine":pin,"archive_sha256":summary["archive_sha256"],"variants":[{"member":n,"binary_sha256":m["binary_sha256"],"platform":m["platform"],"same_release_platform_minimum":m["same_release_platform_minimum"],"mapped_count":len(m["exact_residual_contract"]["matched"]),"unseen_count":len(m["exact_residual_contract"]["unseen"]),"ambiguous_count":len(m["exact_residual_contract"]["ambiguous"])} for n,m in records.items()],"cross_variant":cross},indent=2)+"\n")
