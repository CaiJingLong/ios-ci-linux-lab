#!/usr/bin/env python3
"""Verify and archive the exact independently produced BoringSSL iPhoneOS objects."""
import hashlib
import json
import pathlib
import shutil
import struct
import subprocess
import sys
import tarfile

archive, tools, work, output = map(pathlib.Path, sys.argv[1:5])
tools, work, output = tools.resolve(), work.resolve(), output.resolve()
work.mkdir(parents=True, exist_ok=True)
output.mkdir(parents=True, exist_ok=True)
inputs = work / "inputs"
inputs.mkdir()
with tarfile.open(archive, "r:gz") as tar:
    tar.extractall(inputs, filter="data")

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def verify(path):
    with path.open("rb") as f:
        h = f.read(32)
        assert len(h) == 32 and struct.unpack_from("<II", h) == (0xfeedfacf, 0x0100000c)
        assert struct.unpack_from("<I", h, 12)[0] == 1
        count, length = struct.unpack_from("<II", h, 16)
        commands = f.read(length)
    off, platforms = 0, set()
    for _ in range(count):
        cmd, size = struct.unpack_from("<II", commands, off)
        assert size >= 8 and off + size <= len(commands)
        if cmd == 0x32:
            assert size >= 24
            platforms.add(struct.unpack_from("<I", commands, off + 8)[0])
        off += size
    assert off == length and platforms == {2}, (path, platforms)

manifest = json.loads((inputs / "native-device-object-manifest.json").read_text())
entries = manifest["objects"]
assert len(entries) == 442 and len({e["path"] for e in entries}) == 442
assert manifest["producer"]["target"] == "arm64-apple-ios15.0"
assert manifest["producer"]["boringssl"] == "c7eb007fd10627f1abb41a3e368b85e24cd20af9"
members = work / "members"
members.mkdir()
records = []
for idx, e in enumerate(entries):
    rel = pathlib.Path(e["path"])
    assert not rel.is_absolute() and rel.parts[:4] == ("obj", "flutter", "third_party", "boringssl") and ".." not in rel.parts
    src = inputs / rel
    assert digest(src) == e["sha256"], src
    verify(src)
    # Unique deterministic member names preserve each distinct source object's identity.
    dest = members / f"{idx:03d}-{rel.name}"
    shutil.copyfile(src, dest)
    records.append({**e, "archive_member": dest.name})

def command(name, args, *, check=True):
    result = subprocess.run([str(tools / name), *map(str, args)], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, timeout=300, check=check)
    return result

lib = output / "libboringssl-device.a"
command("llvm-ar", ["--format=darwin", "rcsD", lib, *sorted(members.iterdir())])
listing = command("llvm-ar", ["t", lib]).stdout.splitlines()
assert listing == [x.name for x in sorted(members.iterdir())], listing
replay = work / "archive-replay"
replay.mkdir()
subprocess.run([str(tools / "llvm-ar"), "x", str(lib)], cwd=replay, check=True, timeout=300)
for e in records:
    p = replay / e["archive_member"]
    verify(p)
    assert digest(p) == e["sha256"]
assert len(list(replay.glob("*.o"))) == 442

defined = command("llvm-nm", ["--defined-only", "--extern-only", "--just-symbol-name", lib]).stdout
undefined = command("llvm-nm", ["--undefined-only", "--just-symbol-name", lib]).stdout
(output / "defined-symbols.txt").write_text(defined)
(output / "undefined-symbols.txt").write_text(undefined)
def symbols(text):
    return {s.strip() for s in text.splitlines() if s.strip().startswith("_")}
defs, undefs = symbols(defined), symbols(undefined)
assert {"_SSL_new", "_EVP_sha256"} <= defs, "Expected genuine BoringSSL API definitions missing"
external = sorted(undefs - defs)
(output / "external-symbols.txt").write_text("\n".join(external) + "\n")
link = command("ld64.lld", ["-dylib", "-arch", "arm64", "-platform_version", "ios", "15.0", "15.0",
                          "-undefined", "error", "-force_load", lib, "-o", output / "libboringssl-device.dylib"], check=False)
(output / "strict-link.log").write_text(link.stdout)
(output / "archive-manifest.json").write_text(json.dumps({
    "producer": manifest["producer"], "source_tar_sha256": digest(archive),
    "archive_sha256": digest(lib), "members": records, "defined_symbols": len(defs),
    "external_symbols": len(external), "strict_link_exit": link.returncode,
    "note": "Verified iPhoneOS native static archive, no runtime or full engine claim."
}, indent=2) + "\n")
print(f"ARCHIVE_MEMBERS_VERIFIED {len(records)} / 442")
print(f"DEFINED_SYMBOLS {len(defs)} EXTERNAL_SYMBOLS {len(external)}")
print(f"STRICT_LINK_EXIT {link.returncode}")
print(link.stdout[:14000])
print(f"STATIC_ARCHIVE_SHA256 {digest(lib)}")
sys.exit(link.returncode)
