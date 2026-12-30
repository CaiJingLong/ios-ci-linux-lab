#!/usr/bin/env python3
"""Join independently produced, exact iPhoneOS artifacts without recompiling."""
import hashlib
import json
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import zipfile

root = pathlib.Path(__file__).resolve().parents[1]
manifest_path = root / "stage-artifacts/dart-source-vm.json"
manifest = json.loads(manifest_path.read_text())
repo = manifest["repository"]
if os.environ.get("GITHUB_REPOSITORY") != repo:
    raise SystemExit("This workflow must run in the original producer repository")
out = pathlib.Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=False)

def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def demand_hash(p, expected):
    if digest(p) != expected:
        raise ValueError(f"SHA256 mismatch: {p.name}")

def member_path(name):
    p = pathlib.PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or not p.parts:
        raise ValueError(f"Unsafe artifact member {name!r}")
    return p

def copy_zip(z, name, target):
    member_path(name)
    matches = [i for i in z.infolist() if i.filename == name and not i.is_dir()]
    if len(matches) != 1:
        raise ValueError(f"Expected one exact member: {name!r}, got {len(matches)}")
    with z.open(matches[0]) as src, target.open("wb") as dst:
        shutil.copyfileobj(src, dst)

def inspect_macho(data, kind):
    assert len(data) >= 32
    assert struct.unpack_from("<II", data) == (0xfeedfacf, 0x0100000c)
    assert struct.unpack_from("<I", data, 12)[0] == kind
    ncmd, nbytes = struct.unpack_from("<II", data, 16)
    assert 32+nbytes <= len(data)
    off, platforms, symtab = 32, set(), None
    for _ in range(ncmd):
        cmd, size = struct.unpack_from("<II", data, off)
        assert size >= 8 and off+size <= 32+nbytes
        if cmd == 0x32:
            assert size >= 24
            platforms.add(struct.unpack_from("<I", data, off+8)[0])
        if cmd == 2:
            assert size >= 24
            symtab = struct.unpack_from("<IIII", data, off+8)
        off += size
    assert platforms == {2}, platforms
    defined, undefined = set(), set()
    if symtab:
        symoff, nsyms, stroff, strsize = symtab
        assert symoff+16*nsyms <= len(data) and stroff+strsize <= len(data)
        for i in range(nsyms):
            idx, typ, sect, desc, val = struct.unpack_from("<IBBHQ", data, symoff+16*i)
            if typ & 0xe0 or not typ & 1 or not idx:
                continue
            assert idx < strsize
            end = data.find(b"\0", stroff+idx, stroff+strsize)
            assert end >= 0
            name = data[stroff+idx:end].decode("utf-8", errors="replace")
            (undefined if (typ & 0xe) == 0 and val == 0 else defined).add(name)
    return defined, undefined

def download(stage, tmp):
    if os.environ.get("LOCAL_STAGE_ZIPS"):
        p = pathlib.Path(os.environ["LOCAL_STAGE_ZIPS"]) / f"{stage['id']}.zip"
        demand_hash(p, stage["zip_sha256"])
        print(f"STAGE LOCAL ZIP VERIFIED {stage['stage']} artifact={stage['id']}", flush=True)
        return p
    p = tmp / (stage["stage"] + ".zip")
    # A header read from stdin avoids putting the token in the process arguments.
    # curl does not forward Authorization across origins on a normal redirect.
    subprocess.run(["curl", "-fL", "--retry", "2", "--connect-timeout", "15",
                    "--max-time", "240", "-H", "@-", "-o", str(p),
                    f"https://api.github.com/repos/{repo}/actions/artifacts/{stage['id']}/zip"],
                   input=f"Authorization: Bearer {os.environ['GH_TOKEN']}\nAccept: application/vnd.github+json\n",
                   text=True, check=True)
    demand_hash(p, stage["zip_sha256"])
    print(f"STAGE ZIP VERIFIED {stage['stage']} run={stage['run']} artifact={stage['id']}", flush=True)
    return p

symbols = set()
imports = set()
with tempfile.TemporaryDirectory() as d:
    tmp = pathlib.Path(d)
    for stage in manifest["stages"]:
        dest = out / stage["stage"]
        dest.mkdir()
        with zipfile.ZipFile(download(stage, tmp)) as z:
            if stage["stage"] in ("native", "snapshot"):
                name = stage["inner_file"]
                copy_zip(z, stage.get("zip_member", name), dest/name)
                demand_hash(dest/name, stage["inner_sha256"])
            elif stage["stage"] == "shell":
                for name in ("Runner.o", "runtime_consumer.o", "SHA256SUMS",
                             "link-dart-probe-on-mac.sh", "sign-dart-probe.sh"):
                    copy_zip(z, name, dest/name)
                sums = {}
                for line in (dest/"SHA256SUMS").read_text().splitlines():
                    match = re.fullmatch(r"([0-9a-f]{64})  (Runner\.o|runtime_consumer\.o)", line)
                    assert match, line
                    sums[match[2]] = match[1]
                assert set(sums) == {"Runner.o","runtime_consumer.o"}
                for name, expected in sums.items():
                    demand_hash(dest/name, expected)
                    inspect_macho((dest/name).read_bytes(), 1)
            else:
                raise ValueError(stage["stage"])

native = out/"native"/manifest["stages"][0]["inner_file"]
with tarfile.open(native, "r:gz") as tar:
    members = {}
    for m in tar.getmembers():
        member_path(m.name)
        assert m.isfile() or m.isdir(), m.name
        assert m.name not in members, m.name
        members[m.name] = m
    with tar.extractfile(members["native-device-object-manifest.json"]) as f:
        objects = json.load(f)["objects"]
    assert len(objects) == 534
    paths = {e["path"] for e in objects}
    assert len(paths) == 534
    assert paths == {name for name,m in members.items() if m.isfile() and name.startswith("obj/") and name.endswith(".o")}
    for e in objects:
        with tar.extractfile(members[e["path"]]) as f:
            data = f.read()
        assert hashlib.sha256(data).hexdigest() == e["sha256"], e["path"]
        defs, undefs = inspect_macho(data, 1)
        symbols.update(defs)
        imports.update(undefs)
    print("STAGE_NATIVE_OBJECTS_VERIFIED 534/534", flush=True)
inspect_macho((out/"snapshot"/"PureDartSnapshot").read_bytes(), 6)
required = {"_Dart_Initialize", "_Dart_CreateIsolateGroup", "_Dart_Invoke", "_Dart_Cleanup"}
assert required <= symbols, required-symbols
(out/"native-external-definitions.txt").write_text("\n".join(sorted(symbols))+"\n")
(out/"native-external-import-candidates.txt").write_text("\n".join(sorted(imports-symbols))+"\n")
shutil.copyfile(manifest_path,out/"PRODUCER_MANIFEST.json")
(out/"README.md").write_text("""# Reusable Dart source VM inputs

This bundle was assembled from three independently completed Linux workflows,
without running a compiler. The 534 exact device-native relocatable objects,
the standalone Dart snapshot and two UIKit/consumer objects are verified. No
final executable or Flutter.framework is claimed. The symbol inventory is
diagnostic only; it does not establish linkability.

For the optional Mac final-link-only test (the real local Xcode SDK is required):
```bash
bash shell/link-dart-probe-on-mac.sh native/dart-aot-native-device-objects.tar.gz shell snapshot/PureDartSnapshot NativeDartProbe.app
```
Sign and launch only if this strict link succeeds, using the ordinary development
steps in the lab's dart-native-app-probe/README.md. No SDK or credentials belong
in this public artifact. A pure Linux final link remains a separate experiment.
""")
lines = [f"{digest(p)}  {p.relative_to(out)}" for p in sorted(out.rglob("*")) if p.is_file()]
(out/"SHA256SUMS").write_text("\n".join(lines)+"\n")
print("REUSABLE_DART_STAGE_INPUTS_VERIFIED_NO_COMPILATION_NO_LINK", flush=True)
