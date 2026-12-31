"""Bounded read-only inventory of selected short-retention lab artifacts.
No archive extraction to disk or execution of artifact files.
"""
import hashlib, io, json, os, pathlib, subprocess, tarfile, zipfile
IDS=[18292611985,18293305167,18292458053,18292807459,18292275716,18291223536,18290279615,18292081518]
EXPECTED={
18291223536:(52870565229,60153,"b9c1815a720baa8e34611e0e62ac0e4907f8389a7551ed69c46b5c5bde8f62bf"),
18290279615:(52872852652,383746,"b90512bc36e29515c05f9850f2ccfd1f4e60b356838d3d38a7867e9a361e133b"),
18292081518:(52874006116,1081358,"3c67986e74ad28bb05a8c4fc194d11aee3508b7775987d81d4552d73f74ac24b"),
18292275716:(52873216244,50252,"0788a083da7f86e2801af3f5851742fa0911a669942c4e3f83384ffc0b95ce68")
}
BASE="https://api.github.com/repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/"
def sha(b): return hashlib.sha256(b).hexdigest()
def get(url,dest=None,limit=20_000_000):
    cmd=["curl","-fsSL","--retry","2","--max-time","120","--max-filesize",str(limit),"-H","Authorization: Bearer "+os.environ["GH_TOKEN"],"-H","Accept: application/vnd.github+json",url]
    if dest: cmd+=["-o",str(dest)]
    return subprocess.check_output(cmd)
def harmless_path(p):
    return not p.startswith("/") and not ".." in pathlib.PurePosixPath(p).parts and "\\" not in p
def info_zip(p):
    entries=[]; nested=[]; raw=0
    with zipfile.ZipFile(p) as z:
        for item in z.infolist():
            assert harmless_path(item.filename),item.filename
            typ=(item.external_attr>>16)&0o170000
            assert typ in (0,0o100000,0o040000),item.filename
            raw+=item.file_size
            assert raw<=850_000_000
            entries.append({"path":item.filename,"bytes":item.file_size,"crc":hex(item.CRC)})
            if item.filename.endswith((".tar.gz",".tgz",".tar",".tar.xz",".tar.bz2")):
                assert item.file_size<=100_000_000
                with tarfile.open(fileobj=io.BytesIO(z.read(item)),mode="r:*") as t:
                    sizes=0; members=[]
                    for mem in t:
                        assert harmless_path(mem.name),mem.name
                        assert mem.isfile() or mem.isdir(),mem.name
                        sizes+=mem.size
                        assert sizes<=850_000_000
                        members.append({"path":mem.name,"bytes":mem.size})
                    nested.append({"archive":item.filename,"members":members,"raw_bytes":sizes})
    return entries,nested,raw
out=pathlib.Path("short-inventory");out.mkdir()
temp=pathlib.Path("short-inputs");temp.mkdir()
records=[];total=0
for aid in IDS:
    meta=json.loads(get(BASE+str(aid)))
    assert meta["id"]==aid and not meta["expired"]
    sz=meta["size_in_bytes"]; total+=sz; assert total<=32_950_192
    digest=meta["digest"]
    assert digest.startswith("sha256:")
    if aid in EXPECTED:
        assert EXPECTED[aid]==(meta["workflow_run"]["id"],sz,digest[7:]),meta["name"]
    p=temp/(str(aid)+".zip")
    get(BASE+str(aid)+"/zip",p,limit=sz+100_000)
    b=p.read_bytes();assert len(b)==sz and sha(b)==digest[7:]
    entries,nested,raw=info_zip(p)
    rec={"id":aid,"name":meta["name"],"zip_bytes":sz,"sha256":digest[7:],"expires_at":meta["expires_at"],"run":meta["workflow_run"],"zip_members":entries,"nested_tar_members":nested,"raw_bytes":raw}
    records.append(rec)
    print(aid,meta["name"],sz,"zip members",len(entries),"tar members",sum(len(x["members"]) for x in nested),"raw",raw,flush=True)
    print("Top entries", [x["path"] for x in entries[:25]],flush=True)
    print("Tar examples", [(x["archive"],x["members"][:5]) for x in nested],flush=True)
    p.unlink()
(out/"inventory.json").write_text(json.dumps({"records":records,"total_zip_bytes":total},indent=2)+"\n")
