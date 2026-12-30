#!/usr/bin/env python3
"""Convert exact BoringSSL device source-stage objects to native relocatable Mach-O.

This consumes a verified existing object archive without recompiling source; no linkage or crypto runtime validation.
"""
import concurrent.futures
import hashlib
import json
import pathlib
import shutil
import struct
import subprocess
import sys
import tarfile

archive, compiler, work, output = map(pathlib.Path, sys.argv[1:5])
compiler = compiler.absolute()  # Keep exact Clang driver basename.
work = work.resolve()
output = output.resolve()
inputs = work / "inputs"
native = work / "native"
inputs.mkdir(parents=True, exist_ok=True)
native.mkdir(parents=True, exist_ok=True)
with tarfile.open(archive, "r:gz") as tar:
    tar.extractall(inputs, filter="data")
manifest = json.loads((inputs / "boringssl-source-stage-manifest.json").read_text())
entries = manifest["objects"]
assert manifest["complete_source_target"] is True
assert manifest["target"] == "arm64-apple-ios15.0"
assert manifest["boringssl"] == "c7eb007fd10627f1abb41a3e368b85e24cd20af9"
assert len(entries) == 442, len(entries)
assert len({e["path"] for e in entries}) == 442

def sha256(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def verify_macho(p):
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

def convert(e):
    rel = pathlib.Path(e["path"])
    assert not rel.is_absolute() and rel.parts[:4] == ("obj", "flutter", "third_party", "boringssl") and ".." not in rel.parts
    src, dest = (inputs / rel).resolve(), (native / rel).resolve()
    assert src.is_relative_to(inputs) and dest.is_relative_to(native)
    assert sha256(src) == e["sha256"], src
    dest.parent.mkdir(parents=True, exist_ok=True)
    if e["kind"] == "llvm-ir-ios-arm64":
        q = subprocess.run([str(compiler), "-target", "arm64-apple-ios15.0", "-Werror=override-module",
                            "-fno-lto", "-c", "-x", "ir", str(src), "-o", str(dest)],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=180)
        if q.returncode:
            raise RuntimeError(f"Native code generation failed {rel}: {q.stdout[:2000]}")
    elif e["kind"] == "macho-ios-arm64":
        shutil.copyfile(src, dest)
    else:
        raise RuntimeError(e)
    verify_macho(dest)
    return {"path": str(rel), "sha256": sha256(dest), "source_sha256": e["sha256"]}

with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    results = []
    for e in pool.map(convert, entries):
        results.append(e)
        if len(results) % 50 == 0:
            print("NATIVE_IOS_OBJECTS", len(results), "/", len(entries), flush=True)
m = output / "native-device-object-manifest.json"
m.write_text(json.dumps({"note": "All genuine BoringSSL native ARM64 iPhoneOS relocatable objects; no final link or runtime.", "producer": {k:v for k,v in manifest.items() if k!="objects"}, "source_archive_sha256": sha256(archive), "objects": results}, indent=2) + "\n")
pack = output / "boringssl-native-device-objects.tar.gz"
with tarfile.open(pack, "w:gz", compresslevel=1) as tar:
    for entry in results:
        rel = pathlib.Path(entry["path"])
        tar.add(native / rel, arcname=str(rel), recursive=False)
    tar.add(m, arcname=m.name)
print(f"NATIVE_IOS_OBJECTS_VERIFIED {len(results)} / {len(entries)}", flush=True)
print(f"PACKAGE {pack.stat().st_size} bytes sha256={sha256(pack)}", flush=True)
