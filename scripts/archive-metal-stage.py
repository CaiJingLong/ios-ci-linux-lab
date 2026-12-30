#!/usr/bin/env python3
"""Pure downstream native object audit; archive verification and dependency inventory."""
import hashlib,json,pathlib,struct,subprocess,sys
stage,tools,out=map(pathlib.Path,sys.argv[1:4])
out.mkdir(parents=True,exist_ok=True)
def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()
def run(args):
    return subprocess.check_output([str(x) for x in args],text=True)
def validate(p):
    with p.open("rb") as f:
        h=f.read(32)
        assert len(h)==32 and struct.unpack_from("<II",h)==(0xfeedfacf,0x0100000c),p
        assert struct.unpack_from("<I",h,12)[0]==1,p
        ncmd,nbytes=struct.unpack_from("<II",h,16)
        b=f.read(nbytes)
    platforms=set()
    off=32-32
    for _ in range(ncmd):
        cmd,size=struct.unpack_from("<II",b,off)
        assert size>=8 and off+size<=len(b),p
        if cmd==0x32:
            assert size>=24,p
            platforms.add(struct.unpack_from("<I",b,off+8)[0])
        off+=size
    assert platforms=={2},(p,platforms)
def symbols(raw):
    lines=[x.split() for x in raw.splitlines() if x.strip()]
    assert all(len(x)>=2 for x in lines),lines
    return {x[0] for x in lines}
m=json.loads((stage/"lowering-manifest.json").read_text())
assert m["engine_source_commit"]=="95122026668d749d712dbdb069255e7385e5029f"
assert m["compiler_sha256"]==digest(tools/"clang")
assert len(m["objects"])==24
seen=set()
all_defined=set()
all_undefined=set()
objects=[]
summary={"source_commit":m["engine_source_commit"],"input_manifest_sha256":digest(stage/"lowering-manifest.json"),"compiler_sha256":digest(tools/"clang"),"members":[]}
(out/"symbols").mkdir(exist_ok=True)
(out/"relocations").mkdir(exist_ok=True)
for record in m["objects"]:
    rel=pathlib.Path(record["path"])
    assert len(rel.parts)==7 and rel.parts[:6]==("obj","flutter","impeller","renderer","backend","metal") and rel.suffix==".o"
    assert record["status"] in ("reused-verified-macho-ios-arm64","new-verified-macho-ios-arm64")
    assert rel.name not in seen,rel
    seen.add(rel.name)
    p=stage/"native"/rel
    assert digest(p)==record["sha256"],rel
    validate(p)
    objects.append(p)
    defs=run([tools/"llvm-nm","--format=posix","--extern-only","--defined-only",p])
    undef=run([tools/"llvm-nm","--format=posix","--undefined-only",p])
    reloc=run([tools/"llvm-objdump","--macho","--reloc",p])
    (out/"symbols"/(rel.name+".defined.txt")).write_text(defs)
    (out/"symbols"/(rel.name+".undefined.txt")).write_text(undef)
    (out/"relocations"/(rel.name+".txt")).write_text(reloc)
    d,u=symbols(defs),symbols(undef)
    all_defined.update(d);all_undefined.update(u)
    summary["members"].append({"path":str(rel),"sha256":record["sha256"],"defined_count":len(d),"undefined_count":len(u),"relocations_sha256":digest(out/"relocations"/(rel.name+".txt"))})
assert len(seen)==24
archive=out/"libimpeller_metal_native_stage.a"
subprocess.run([str(tools/"llvm-ar"),"rcsD",str(archive),*map(str,objects)],check=True)
members=run([tools/"llvm-ar","t",archive]).splitlines()
assert len(members)==24 and set(members)==seen,members
for p in objects:
    raw=subprocess.check_output([str(tools/"llvm-ar"),"p",str(archive),p.name])
    assert hashlib.sha256(raw).hexdigest()==digest(p),p
external=all_undefined-all_defined
(out/"external-unresolved.txt").write_text("\n".join(sorted(external))+"\n")
(out/"all-defined.txt").write_text("\n".join(sorted(all_defined))+"\n")
(out/"all-undefined.txt").write_text("\n".join(sorted(all_undefined))+"\n")
(out/"inter-member-symbol-candidates.txt").write_text("\n".join(sorted(all_defined&all_undefined))+"\n")
(out/"archive-members.txt").write_text("\n".join(members)+"\n")
# This inventory is symbol name based, not a full linker resolution model.
# Linker decides weak, visibility, ABI, and dynamic framework semantics.
summary.update({"archive_sha256":digest(archive),"archive_size":archive.stat().st_size,
                "defined_unique":len(all_defined),"undefined_unique":len(all_undefined),
                "inter_member_candidates":len(all_defined&all_undefined),"external_symbol_candidates":len(external)})
(out/"archive-manifest.json").write_text(json.dumps(summary,indent=2)+"\n")
print(f"VERIFIED_ARCHIVE_MEMBERS 24 / 24 SHA256 {summary['archive_sha256']}")
print(f"SYMBOLS_DEFINED {len(all_defined)}; UNDEFINED {len(all_undefined)}; INTER_MEMBER_CANDIDATES {len(all_defined&all_undefined)}; EXTERNAL_CANDIDATES {len(external)}")
