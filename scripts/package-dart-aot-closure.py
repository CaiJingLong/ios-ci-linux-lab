#!/usr/bin/env python3
"""Package the actual GN target's native compile outputs, not a linked runtime."""
import hashlib
import json
import pathlib
import struct
import subprocess
import sys
import tarfile
import tempfile

build, clang, output = map(pathlib.Path, sys.argv[1:4])
build = build.resolve()
clang = clang.absolute()  # Preserve the llvm multicall driver argv[0] (clang symlink).
output = output.resolve()
obj = build / "obj"
assert obj.is_dir()
objects = sorted(obj.rglob("*.o"))
archives = sorted(obj.rglob("*.a"))
assert objects and archives
assert build / "obj/flutter/third_party/dart/runtime/libdart_aotruntime.a" in archives

def sha256(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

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

manifest = {"note": "GN source-target outputs. Not one complete linked or standalone runtime. Host-tool objects excluded.",
            "objects": [], "archives": []}
with tempfile.TemporaryDirectory() as tmp:
    ll = pathlib.Path(tmp) / "check.ll"
    for p in objects:
        kind = device_kind(p, ll)
        manifest["objects"].append({"path": str(p.relative_to(build)), "kind": kind, "sha256": sha256(p)})
print(f"DART_CLOSURE_IOS_OBJECTS_VERIFIED {len(objects)} / {len(objects)}", flush=True)
ar = clang.parent / "llvm-ar"
for p in archives:
    with p.open("rb") as f:
        magic = f.read(8)
    assert magic in (b"!<arch>\n", b"!<thin>\n"), p
    members = subprocess.check_output([str(ar), "t", str(p)], text=True).splitlines()
    manifest["archives"].append({"path": str(p.relative_to(build)), "format": "thin" if magic == b"!<thin>\n" else "normal",
                                 "members": members, "sha256": sha256(p)})
print(f"DART_CLOSURE_ARCHIVES {len(archives)}", flush=True)
m = output / "dart-aot-closure-manifest.json"
m.write_text(json.dumps(manifest, indent=2) + "\n")
pack = output / "dart-aot-target-objects-and-archives.tar.gz"
with tarfile.open(pack, "w:gz", compresslevel=1) as tar:
    for p in objects + archives:
        tar.add(p, arcname=str(p.relative_to(build)), recursive=False)
    tar.add(m, arcname=m.name)
    for name in ("dart-aot-gn-description.txt", "dart-aot-dependencies.txt", "dart-aot-ninja-target.txt", "ninja-commands.txt"):
        p = output / name
        if p.is_file():
            tar.add(p, arcname=name)
print(f"DART_CLOSURE_PACKAGE {pack.stat().st_size} bytes sha256={sha256(pack)}", flush=True)
