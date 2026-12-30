#!/usr/bin/env python3
"""Verify exact GN BoringSSL source objects and package them on full target success."""
import hashlib, json, pathlib, struct, subprocess, sys, tarfile, tempfile

build,clang,out=map(pathlib.Path,sys.argv[1:4])
build,clang,out=build.resolve(),clang.absolute(),out.resolve()
success=sys.argv[4]=="0"
objects=sorted((build/"obj/flutter/third_party/boringssl").rglob("*.o"))
assert objects, "No device BoringSSL objects produced"
expected = set((out/"boringssl-device-targets.txt").read_text().splitlines())
assert expected
if success:
    assert {str(p.relative_to(build)) for p in objects} == expected, "Compiled object set differs from actual generated target list"
print(f"BORINGSSL_TARGET_OBJECTS {len(objects)}",flush=True)

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def kind(p,ll):
    with p.open("rb") as f:
        magic=f.read(4)
    if magic in (b"BC\xc0\xde", b"\xde\xc0\x17\x0b"):
        result=subprocess.run([str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(p),"-o",str(ll)],capture_output=True,text=True)
        if result.returncode:
            raise RuntimeError(f"{p}: {result.stderr[:1000]}")
        with ll.open() as f:
            assert any(l.strip()=='target triple = "arm64-apple-ios15.0.0"' for l in f),p
        ll.unlink()
        return "llvm-ir-ios-arm64"
    with p.open("rb") as f:
        h=f.read(32)
        assert len(h)==32 and struct.unpack_from("<II",h)==(0xfeedfacf,0x0100000c),p
        assert struct.unpack_from("<I",h,12)[0]==1,p
        ncmd,nbytes=struct.unpack_from("<II",h,16)
        b=f.read(nbytes)
    off,platforms=0,set()
    for _ in range(ncmd):
        cmd,size=struct.unpack_from("<II",b,off)
        assert size>=8 and off+size<=len(b),p
        if cmd==0x32:
            assert size>=24
            platforms.add(struct.unpack_from("<I",b,off+8)[0])
        off+=size
    assert platforms=={2},(p,platforms)
    return "macho-ios-arm64"
entries=[]
sample=objects if success else objects[:10]
with tempfile.TemporaryDirectory() as d:
    ll=pathlib.Path(d)/"object.ll"
    for p in sample:
        entries.append({"path":str(p.relative_to(build)),"kind":kind(p,ll),"sha256":sha(p)})
print(f"BORINGSSL_VERIFIED_IOS_OBJECTS {len(entries)} / {len(objects)}",flush=True)
manifest=out/"boringssl-source-stage-manifest.json"
manifest.write_text(json.dumps({"schema":1,"engine":"95122026668d749d712dbdb069255e7385e5029f","boringssl":"c7eb007fd10627f1abb41a3e368b85e24cd20af9","clang":"07d67299a15ce03b053736e2d31a668ee0576987","target":"arm64-apple-ios15.0","gn_label":"//flutter/third_party/boringssl:boringssl","complete_source_target":success,"note":"Actual source-set device objects only, not linked crypto runtime or security certification.","objects":entries},indent=2)+"\n")
if success:
    archive=out/"boringssl-device-source-objects.tar.gz"
    with tarfile.open(archive,"w:gz",compresslevel=1) as tar:
        for p in objects:
            tar.add(p,arcname=str(p.relative_to(build)),recursive=False)
        for name in (manifest.name,"boringssl-source-revision.txt","versions.txt","boringssl-gn-description.txt","boringssl-dependencies.txt","boringssl-ninja-target.txt","boringssl-device-targets.txt","ninja-commands.txt"):
            p=out/name
            if p.is_file():
                tar.add(p,arcname=p.name)
    print(f"BORINGSSL_STAGE_ARTIFACT {archive.stat().st_size} bytes sha256={sha(archive)}",flush=True)
