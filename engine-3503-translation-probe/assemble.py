#!/usr/bin/env python3
"""Reuse the exact published Runner/Flutter runtime, replacing only app AOT/assets and app metadata."""
import hashlib
import json
import pathlib
import plistlib
import stat
import struct
import sys
import uuid
import zipfile

base, aot, assets, output = map(pathlib.Path, sys.argv[1:])
output.mkdir(parents=True, exist_ok=True)
prefix = "Payload/HybridFlutter.app/"
app_root = prefix + "Frameworks/App.framework/"
asset_root = app_root + "flutter_assets/"
def sha(b): return hashlib.sha256(b).hexdigest()
def macho(data, kind):
    magic, cpu, sub, ft, n, sz, flags, reserved = struct.unpack_from("<8I", data)
    assert (magic, cpu, ft) == (0xfeedfacf, 0x100000c, kind)
    assert 32 + sz <= len(data)
    pos = 32
    versions, ids, uuids = [], [], []
    for _ in range(n):
        cmd, size = struct.unpack_from("<II", data, pos)
        assert size >= 8 and pos + size <= 32 + sz
        if cmd == 0x32:
            versions.append(struct.unpack_from("<III", data, pos + 8))
        if cmd == 0xd:
            start = pos + struct.unpack_from("<I", data, pos + 8)[0]
            assert pos < start < pos + size
            ids.append(data[start:data.index(b"\0",start,pos+size)].decode())
        if cmd == 0x1b:
            assert size == 24
            uuids.append(str(uuid.UUID(bytes=data[pos+8:pos+24])))
        pos += size
    assert pos == 32 + sz and len(versions) == 1 and versions[0][0] == 2
    assert len(uuids) == 1
    return {"sha256": sha(data), "bytes": len(data), "uuid": uuids[0], "platform": versions[0], "install_names": ids}
assert sha(base.read_bytes()) == "229e6b7a3eb1cf5cb7b62e2f8e1e247a03016248d71a1ff6b19ed8956255d346"
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None
    files = {}
    modes = {}
    for info in z.infolist():
        if info.is_dir(): continue
        p = pathlib.PurePosixPath(info.filename)
        mode = info.external_attr >> 16
        assert info.filename.startswith(prefix) and not p.is_absolute() and ".." not in p.parts
        assert not stat.S_ISLNK(mode) and info.filename not in files
        files[info.filename] = z.read(info)
        modes[info.filename] = mode or 0o644
original = dict(files)
runner = prefix + "Runner"
engine = prefix + "Frameworks/Flutter.framework/Flutter"
app = app_root + "App"
assert sha(files[runner]) == "25c11f00ef93ad964e3d9a74cf514649fa4e1fa727e22ccc931559cba0f3998d"
assert sha(files[engine]) == "607ae7e4f16e2b14c48b788c1127b8cd6617fe2784d612383170d0a65ca3168e"
assert sha(files[app]) == "f69e82684bd9f9fbddae55b86f3cda1f1e7d480a4043ea83b873770cc424f4b2"
new = aot.read_bytes()
new_info = macho(new, 6)
assert new_info["install_names"] == ["@rpath/App.framework/App"]
assert new_info["platform"][:2] == (2, 0xf0000) and new != files[app]
assert new_info["uuid"] != macho(files[app], 6)["uuid"]
files[app] = new
for name in list(files):
    if name.startswith(asset_root):
        del files[name]
        del modes[name]
for p in assets.rglob("*"):
    assert not p.is_symlink()
    if not p.is_file(): continue
    name = p.relative_to(assets).as_posix()
    assert name != "kernel_blob.bin"
    files[asset_root + name] = p.read_bytes()
    modes[asset_root + name] = 0o100644
for required in ("AssetManifest.bin","assets/lab.txt","NOTICES.Z"):
    assert files[asset_root+required]
assert files[asset_root+"assets/lab.txt"] == original[asset_root+"assets/lab.txt"]
assert set(n for n in files if not n.startswith(asset_root)) == set(n for n in original if not n.startswith(asset_root))
pl = prefix + "Info.plist"
info = plistlib.loads(files[pl])
info.update(CFBundleIdentifier="com.example.ioscilinuxlab.translationprobe", CFBundleDisplayName="Translation Probe", CFBundleName="Translation Probe")
files[pl] = plistlib.dumps(info)
allowed = lambda n: n in (app, pl) or n.startswith(asset_root)
changes = sorted(n for n in set(original)|set(files) if original.get(n)!=files.get(n))
assert all(allowed(n) for n in changes) and app in changes and pl in changes
assert all(files[n]==v for n,v in original.items() if not allowed(n))
assert not any("_CodeSignature/" in name or name.endswith("embedded.mobileprovision") for name in files)
dst=output/"HybridTranslationProbe-unsigned.ipa"
with zipfile.ZipFile(dst, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for name, data in sorted(files.items()):
        info=zipfile.ZipInfo(name, date_time=(2027,1,2,0,0,0))
        info.create_system=3
        mode = modes[name] | stat.S_IFREG
        if name in (runner,engine,app): mode = stat.S_IFREG | 0o755
        info.external_attr=mode<<16
        info.compress_type=zipfile.ZIP_DEFLATED
        z.writestr(info,data)
with zipfile.ZipFile(dst) as z:
    assert z.testzip() is None and set(z.namelist())==set(files)
    assert all(z.read(n)==data for n,data in files.items())
print("EXACT_RUNNER_AND_FLUTTER_REUSE_PASS",sha(files[runner]),sha(files[engine]))
proof = {"base_ipa_sha256":sha(base.read_bytes()),"new_ipa_sha256":sha(dst.read_bytes()),"new_ipa_bytes":dst.stat().st_size,"engine_revision":"95122026668d749d712dbdb069255e7385e5029f","runner":macho(files[runner],2),"flutter":macho(files[engine],6),"old_aot":macho(original[app],6),"new_aot":new_info,"changed_files":changes,"source_engine_recompiled":False,"mac_runner_used":False,"physical_translation_verified":False,"physical_gpu_verified":False,"unsigned":True}
(output/"proof.json").write_text(json.dumps(proof,indent=2,sort_keys=True)+"\n")
(output/"SHA256SUMS").write_text(proof["new_ipa_sha256"]+"  "+dst.name+"\n")
print("TRANSLATION_PROBE_UNSIGNED_IPA",dst.stat().st_size,proof["new_ipa_sha256"])
