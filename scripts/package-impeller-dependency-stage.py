#!/usr/bin/env python3
"""Two newly built upstream Impeller dependencies and reuse of old verified FML."""
import hashlib,json,pathlib,shutil,struct,subprocess,sys,tempfile
build,tools,out,fml,metal=map(pathlib.Path,sys.argv[1:6])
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
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def defined(p):
    raw=subprocess.check_output([str(tools/"llvm-nm"),"--extern-only","--defined-only","--format=posix",str(p)],text=True)
    return sorted({l.split()[0] for l in raw.splitlines() if l.strip()})
def lower(p,d):
    k=device_kind(p,pathlib.Path(tmp)/"tmp.ll")
    d.parent.mkdir(parents=True,exist_ok=True)
    if k=="macho-ios-arm64":
        shutil.copyfile(p,d)
    else:
        subprocess.run([str(clang),"-target","arm64-apple-ios15.0","-Werror=override-module","-O2","-c","-x","ir",str(p),"-o",str(d)],check=True)
    assert device_kind(d,pathlib.Path(tmp)/"tmp.ll")=="macho-ios-arm64"
    return k
old=json.loads((fml/"native-subset/results.json").read_text())
assert len(old)==69 and all(x["result"]=="verified-iphoneos-arm64-lto" for x in old)
for r in old:
    p=fml/"native-subset/objects"/r["object"]
    assert digest(p)==r["sha256"],p
print("PRIOR_FML_GEOMETRY_OBJECT_FILE_SHA_VERIFIED",len(old))
fml_records=[r for r in old if "/fml/" in r["object"]]
print("PRIOR_FML_OBJECT_FILES",len(fml_records),flush=True)
wanted={"fml.logging.o","fml.log_settings.o","fml.log_settings_state.o","fml.process_posix.o"}
chosen=[r for r in fml_records if pathlib.Path(r["object"]).name in wanted]
assert {pathlib.Path(r["object"]).name for r in chosen}==wanted,chosen
original_ext=set((metal/"external-unresolved.txt").read_text().splitlines())
assert len(original_ext)==249
manifest={"engine_source_commit":"95122026668d749d712dbdb069255e7385e5029f","compiler_sha256":digest(clang),"old_fml_result_sha256":digest(fml/"native-subset/results.json"),"old_fml_verified_file_count":len(old),"old_fml_object_count":len(fml_records),"metal_external_symbols_sha256":digest(metal/"external-unresolved.txt"),"objects":[]}
new_compiled=json.loads((out/"metal-direct-compile-results.json").read_text())
assert len(new_compiled)==2
with tempfile.TemporaryDirectory() as tmp:
    for r in new_compiled:
        if r["status"]!="compiled":
            print("NEW_IMPELLER_COMPILE_FAILED",r["target"],r.get("diagnostic",""))
            continue
        rel=pathlib.Path(r["target"]);p=build/rel
        original=out/"new-original"/rel
        original.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,original)
        native=out/"new-native"/rel
        k=lower(p,native)
        syms=defined(native)
        source=build.parent.parent/"flutter/impeller"/r["source"]
        manifest["objects"].append({"source":r["source"],"source_sha256":digest(source),"path":str(rel),"kind":k,"origin":"new upstream GN device compile","original_sha256":digest(original),"native_sha256":digest(native),"defined_symbols":syms,"metal_external_symbol_matches":sorted(set(syms)&original_ext)})
        print("NEW_IMPELLER",rel,"METAL_EXTERNAL_MATCHES",len(set(syms)&original_ext),flush=True)
    for r in chosen:
        rel=pathlib.Path(r["object"])
        p=fml/"native-subset/objects"/rel
        native=out/"reused-fml-native"/rel
        k=lower(p,native)
        syms=defined(native)
        manifest["objects"].append({"path":str(rel),"kind":k,"origin":"prior FML/geometry artifact, distinct compatibility header profile","original_sha256":digest(p),"native_sha256":digest(native),"defined_symbols":syms,"metal_external_symbol_matches":sorted(set(syms)&original_ext)})
        print("REUSED_FML",rel,"METAL_EXTERNAL_MATCHES",len(set(syms)&original_ext),flush=True)
matches={x for r in manifest["objects"] for x in r["metal_external_symbol_matches"]}
manifest["metal_external_symbol_matches"]=sorted(matches)
(out/"impeller-dependency-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
print("METAL_EXTERNAL_MATCHES",len(matches),"OF",len(original_ext))
print("\n".join(sorted(matches)))
assert len([r for r in manifest["objects"] if r["origin"].startswith("new")])==2,manifest
print("NEW_IMPELLER_NATIVE_OBJECTS 2 / 2; REUSED_FML_NATIVE_OBJECTS 4 / 4; NO LINK OR RUNTIME")
