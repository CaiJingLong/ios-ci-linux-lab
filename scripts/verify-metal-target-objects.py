#!/usr/bin/env python3
"""Verify real upstream Impeller Metal native target objects, not rendering."""
import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile
build, clang, output = map(pathlib.Path, sys.argv[1:4])
build, clang, output = build.resolve(), clang.absolute(), output.resolve()
expected = int(sys.argv[4])
objects = sorted((build / "obj/flutter/impeller/renderer/backend/metal").rglob("*.o"))
print(f"METAL_BACKEND_TARGET_OBJECTS {len(objects)}")
assert objects, "No target Metal backend objects compiled"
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


# Verify all emitted native objects, keeping up to ten samples.
sample = objects
where = output / "metal-backend-verified-native-objects"
where.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as d:
    manifest = []
    for n, obj in enumerate(sample):
        k = device_kind(obj, pathlib.Path(d) / "tmp.ll")
        manifest.append(f"{k} {obj.relative_to(build)}")
        if n < 10:
            shutil.copyfile(obj, where / f"{n}-{obj.name}")
    (output / "metal-backend-verified-objects.txt").write_text("\n".join(manifest) + "\n")
print(f"METAL_BACKEND_VERIFIED_IOS_OBJECTS {len(sample)} / {expected}")

assert len(sample) == expected, "Not all upstream Metal backend native objects built"
