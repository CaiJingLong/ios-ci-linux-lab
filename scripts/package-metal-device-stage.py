#!/usr/bin/env python3
"""Package the complete exactly selected iOS Metal object stage and provenance.
Optional native codegen is independent from the original GN-produced objects.
No linking, shaders or runtime checks."""
import hashlib
import json
import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile
build, clang, output = map(pathlib.Path, sys.argv[1:4])
build, clang, output = build.resolve(), clang.absolute(), output.resolve()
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
    return hashlib.file_digest(p.open("rb"), "sha256").hexdigest()
targets = (output / "metal-device-targets.txt").read_text().splitlines()
assert len(targets) == len(set(targets)) == 24, targets
actual = {str(p.relative_to(build)) for p in (build / "obj/flutter/impeller/renderer/backend/metal").rglob("*.o")}
assert set(targets) == actual, (set(targets)-actual, actual-set(targets))
compile_results = json.loads((output / "metal-direct-compile-results.json").read_text())
assert {r["target"] for r in compile_results if r["status"] == "compiled"} == set(targets)
source_root = build.parent.parent / "flutter/impeller/renderer/backend/metal"
provenance_files = [
    "versions.txt", "clang-archive-sha.txt", "clang-binary-digests.txt", "TargetConditionals.original.h",
    "TargetConditionals.device.h", "public-headers.patch", "metal-public-headers.patch",
    "applied.patch", "metal-device-targets.txt", "metal-direct-compile-results.json"
]
manifest = {"engine_source_commit": subprocess.check_output(["git","-C",str(source_root),"rev-parse","HEAD"],text=True).strip(),
            "host": subprocess.check_output(["uname","-m"],text=True).strip(),
            "compiler_version": subprocess.check_output([str(clang),"--version"],text=True).strip(),
            "compiler_sha256": digest(clang),
            "target": "arm64-apple-ios15.0",
            "provenance_sha256": {f:digest(output/f) for f in provenance_files},
            "objects": []}
assert manifest["engine_source_commit"] == "95122026668d749d712dbdb069255e7385e5029f"
with tempfile.TemporaryDirectory() as tmp:
    for r in compile_results:
        relative = pathlib.Path(r["target"])
        src = build / relative
        kind = device_kind(src, pathlib.Path(tmp) / "tmp.ll")
        original = output / "metal-stage-original" / relative
        original.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, original)
        source = source_root / r["source"]
        item = {"path":str(relative), "source":r["source"],"source_sha256":digest(source),
                "kind":kind,"original_sha256":digest(original),"size":original.stat().st_size}
        lowered = output / "metal-stage-native-codegen" / relative
        lowered.parent.mkdir(parents=True, exist_ok=True)
        cmd = [str(clang), "-target", "arm64-apple-ios15.0", "-Werror=override-module", "-c", "-x", "ir", str(src), "-o", str(lowered)]
        if kind == "macho-ios-arm64":
            shutil.copyfile(src, lowered)
            item["native_codegen"]={"status":"already-native","sha256":digest(lowered)}
        else:
            try:
                q = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                if q.returncode:
                    raise RuntimeError((q.stderr+q.stdout)[-5000:])
                assert device_kind(lowered, pathlib.Path(tmp)/"tmp.ll") == "macho-ios-arm64"
                item["native_codegen"]={"status":"verified-macho-ios-arm64", "sha256":digest(lowered),"command":cmd}
            except (RuntimeError,AssertionError,subprocess.TimeoutExpired) as exc:
                lowered.unlink(missing_ok=True)
                item["native_codegen"]={"status":"failed","diagnostic":str(exc),"command":cmd}
        manifest["objects"].append(item)
        print("METAL_STAGE_OBJECT",item["path"],kind,item["original_sha256"],item["native_codegen"]["status"],flush=True)
        (output/"metal-stage-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
assert len(manifest["objects"]) == 24
count=sum(o["native_codegen"]["status"] in {"already-native","verified-macho-ios-arm64"} for o in manifest["objects"])
print(f"METAL_STAGE_ORIGINALS 24 / 24; NATIVE_CODEGEN {count} / 24; no linking, shaders or runtime")
