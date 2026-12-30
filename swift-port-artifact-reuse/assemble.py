#!/usr/bin/env python3
"""Verify immutable input archives; use only existing device object bytes."""
from pathlib import Path, PurePosixPath
import hashlib, json, os, re, shutil, struct, subprocess, zipfile
from collections import defaultdict

ROOT = Path.cwd()
OUT = ROOT / "lab-output/swift-port-artifact-reuse"
OUT.mkdir(parents=True, exist_ok=False)
stages = json.loads((ROOT / "swift-port-artifact-reuse/manifest.json").read_text())
def sha(data):
    return hashlib.sha256(data).hexdigest()
def command(*args):
    return subprocess.check_output(args)
def verify_macho(path):
    b = path.read_bytes()
    magic,cpu,subtype,kind,ncmds,cmdsize,flags,res = struct.unpack_from("<8I", b)
    assert (magic,cpu,kind)==(0xfeedfacf,0x0100000c,1), (path, magic,cpu,kind)
    assert 32+cmdsize <= len(b)
    offset=32; builds=[]; symtab=None
    for _ in range(ncmds):
        cmd,size=struct.unpack_from("<2I",b,offset)
        assert size>=8 and offset+size <= 32+cmdsize
        if cmd==0x32:
            builds.append(struct.unpack_from("<II",b,offset+8))
        if cmd==2:
            symtab=struct.unpack_from("<4I",b,offset+8)
        offset+=size
    assert offset==32+cmdsize and builds==[(2,0x000f0000)], (path,builds)
    assert symtab, path
    symoff,nsyms,stroff,strsize=symtab
    assert symoff+16*nsyms<=len(b) and stroff+strsize<=len(b)
    defs={}; undef=set()
    for i in range(nsyms):
        strx,typ,sect,desc,value=struct.unpack_from("<IBBHQ", b, symoff+i*16)
        if typ&0xe0 or not typ&1 or not strx: continue
        assert strx<strsize
        end=b.index(0,stroff+strx,stroff+strsize)
        name=b[stroff+strx:end].decode()
        if typ&0x0e==0 and value==0: undef.add(name)
        else: defs[name]="weak" if desc&0x80 else "strong"
    result={"file":path.name,"sha256":sha(b),"platform":"iPhoneOS","arch":"arm64","minos":"15.0","definitions":defs,"undefined":sorted(undef)}
    print(f"VERIFIED {path.name} {result['sha256']} {len(defs)} definitions {len(undef)} undefined")
    return result

members=[]; reports=[]; source_headers=[]
for stage in stages:
    prefix=OUT/stage["name"]; prefix.mkdir()
    extracted={}
    assert len(stage["artifacts"])==2
    for a in stage["artifacts"]:
        zip_path=prefix/(a["host"]+".zip")
        # Curl does not forward Authorization across hosts on redirects; never use --location-trusted.
        # No credentials appear in diagnostic output or artifacts.
        url=f"https://api.github.com/repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/{a['id']}/zip"
        subprocess.run(["curl","--fail","--silent","--show-error","--location","--retry","2","--max-time","90","-H","Authorization: Bearer "+os.environ["GH_TOKEN"],"-H","Accept: application/vnd.github+json",url,"-o",str(zip_path)],check=True)
        raw=zip_path.read_bytes()
        assert sha(raw)==a["digest"].removeprefix("sha256:"),a
        print("VERIFIED INPUT ZIP",a["id"],a["digest"],len(raw))
        target=prefix/a["host"]; target.mkdir()
        with zipfile.ZipFile(zip_path) as z:
            for info in z.infolist():
                p=PurePosixPath(info.filename)
                assert not p.is_absolute() and ".." not in p.parts and len(p.parts)==1, p
                assert not info.is_dir() and info.file_size<=2_000_000
                dest=target/p.name
                assert not dest.exists(),dest
                dest.write_bytes(z.read(info))
        sums=target/"SHA256SUMS"
        if sums.exists():
            subprocess.run(["sha256sum","-c","SHA256SUMS"],cwd=target,check=True)
        extracted[a["host"]]=target
    for name in stage["objects"]:
        a=extracted["x64"]/name; b=extracted["arm64"]/name
        assert a.read_bytes()==b.read_bytes(), name
        report=verify_macho(a); assert report==verify_macho(b)
        reports.append(report); members.append(a)
    producer=stage["artifacts"][0]["head_sha"]
    assert all(a["head_sha"]==producer for a in stage["artifacts"])
    header=prefix/Path(stage["header"]).name
    header.write_bytes(command("git","show",producer+":"+stage["header"]))
    blob=command("git","rev-parse",producer+":"+stage["header"]).decode().strip()
    assert command("git","hash-object",str(header)).decode().strip()==blob
    source_headers.append({"producer":producer,"path":stage["header"],"git_blob":blob,"sha256":sha(header.read_bytes())})
    for name in stage["abi"]:
        p=extracted["x64"]/name
        assert p.exists(),p
        if p.suffix==".o":
            verify_macho(p)
    if stage["abi"]:
        assert (extracted["x64"]/"generated-header-abi.o").read_bytes()==(extracted["x64"]/"port-header-abi.o").read_bytes()

definitions=defaultdict(list)
for r in reports:
    for symbol,strength in r["definitions"].items(): definitions[symbol].append((r["file"],strength))
duplicates={k:v for k,v in definitions.items() if len(v)>1}
strong_duplicates={k:v for k,v in duplicates.items() if sum(s=="strong" for _,s in v)>1}
assert not strong_duplicates, strong_duplicates
internal={r["file"]:{s:definitions[s] for s in r["undefined"] if s in definitions} for r in reports}
external={r["file"]:[s for s in r["undefined"] if s not in definitions] for r in reports}
assert "_OBJC_CLASS_$_FlutterLogger" in internal["FlutterBinaryMessengerRelay.o"]
archive=OUT/"libFlutterSwiftBridgePrototypes.a"
ar=shutil.which("llvm-ar") or shutil.which("llvm-ar-18")
assert ar,"Darwin-capable llvm-ar unavailable"
print("ARCHIVER",command(ar,"--version").decode().splitlines()[0])
subprocess.run([ar,"--format=darwin","rcsD",str(archive),*map(str,members)],check=True)
assert command(ar,"t",str(archive)).decode().splitlines()==[p.name for p in members]
for p in members:
    assert command(ar,"p",str(archive),p.name)==p.read_bytes(),p
result={"objects":reports,"source_headers":source_headers,"duplicate_definitions":duplicates,"strong_duplicate_definitions":strong_duplicates,"internal_resolutions":internal,"unresolved_external_symbols":external,"archive_sha256":sha(archive.read_bytes()),"archive_members":[p.name for p in members]}
(OUT/"native-link-inventory.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print(json.dumps({"duplicate_definitions":duplicates,"internal_resolutions":internal,"unresolved_external_symbols":external,"archive_sha256":result["archive_sha256"]},indent=2))
(OUT/"input-manifest.json").write_text(json.dumps(stages,indent=2)+"\n")
shutil.copyfile(ROOT/"swift-port-artifact-reuse/README.md",OUT/"README.md")
(OUT/"SHA256SUMS").write_text("".join(f"{sha(p.read_bytes())}  {p.relative_to(OUT)}\n" for p in sorted(OUT.rglob("*")) if p.is_file()))
print("NATIVE_BRIDGE_ARTIFACT_REUSE_PASS",result["archive_sha256"])
