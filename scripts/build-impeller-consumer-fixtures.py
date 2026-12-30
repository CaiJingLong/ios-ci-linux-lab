#!/usr/bin/env python3
"""Only compile three original fixtures with genuine GN target flags; no engine rebuild."""
import hashlib,json,pathlib,shlex,struct,subprocess,sys,tempfile
build,tools,out,fixtures=map(pathlib.Path,sys.argv[1:5])
build=build.resolve();tools=tools.absolute();out=out.resolve();fixtures=fixtures.resolve()
clang=tools/"clang"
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
cases={
 "identity":("obj/flutter/impeller/base/base.comparable.o",{"__ZN8impeller8UniqueIDC1Ev"}),
 "geometry":("obj/flutter/impeller/geometry/geometry.matrix.o",{"__ZNK8impeller6Matrix6InvertEv"}),
 "renderer":("obj/flutter/impeller/renderer/renderer.capabilities.o",{"__ZN8impeller19CapabilitiesBuilder5BuildEv","__ZNK8impeller17TextureDescriptor8ValidateEv"}),
}
manifest={"source_commit":"95122026668d749d712dbdb069255e7385e5029f","compiler_sha256":digest(clang),"fixtures":[]}
with tempfile.TemporaryDirectory() as d:
    tmp=pathlib.Path(d)
    for name,(target,expected) in cases.items():
        lines=subprocess.check_output(["ninja","-C",str(build),"-t","commands",target],text=True).splitlines()
        exact=[]
        for line in lines:
            argv=shlex.split(line)
            if not argv or "-c" not in argv or "-o" not in argv:continue
            if pathlib.Path(argv[0]).absolute() not in (tools/"clang",tools/"clang++"):continue
            if (build/argv[argv.index("-o")+1]).resolve()==(build/target).resolve():exact.append(argv)
        assert len(exact)==1,(name,len(exact))
        reference=exact[0]
        assert reference[reference.index("-target")+1]=="arm64-apple-ios15.0"
        cmd=reference.copy()
        src=fixtures/(name+".cc")
        original=out/"fixture-original"/(name+".o");original.parent.mkdir(exist_ok=True)
        native=out/"fixture-native"/(name+".o");native.parent.mkdir(exist_ok=True)
        cmd[cmd.index("-c")+1]=str(src)
        cmd[cmd.index("-o")+1]=str(original)
        if "-MF" in cmd:cmd[cmd.index("-MF")+1]=str(original.with_suffix(".d"))
        subprocess.run(cmd,cwd=build,check=True)
        kind=device_kind(original,tmp/"tmp.ll")
        if kind=="macho-ios-arm64":native.write_bytes(original.read_bytes())
        else:subprocess.run([str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(original),"-o",str(native)],check=True)
        assert device_kind(native,tmp/"tmp.ll")=="macho-ios-arm64"
        raw=subprocess.check_output([str(tools/"llvm-nm"),"--undefined-only","--format=posix",str(native)],text=True)
        undefined={x.split()[0] for x in raw.splitlines() if x.strip()}
        assert expected<=undefined,(name,expected-undefined)
        row={"name":name,"source_sha256":digest(src),"reference_target":target,"reference_command":reference,"fixture_command":cmd,"original_sha256":digest(original),"native_sha256":digest(native),"actual_imports":sorted(undefined),"required_real_upstream_imports":sorted(expected)}
        manifest["fixtures"].append(row)
        print("REAL_CONSUMER_FIXTURE",name,"MACHO_IPHONEOS",len(undefined),"IMPORTS",sorted(expected),flush=True)
        (out/"consumer-fixture-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
