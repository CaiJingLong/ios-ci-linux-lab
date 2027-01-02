#!/usr/bin/env python3
"""Recreate only local comparison tar containers from independently pinned inputs."""
import argparse, copy, hashlib, io, json, pathlib, subprocess, sys, tarfile, zipfile

HERE = pathlib.Path(__file__).resolve().parent
CFG = json.loads((HERE.parent / "config.json").read_text())
TOOLS = HERE.parents[2] / "tools"

def checked(p, expected_hash, expected_size=None):
    b = p.read_bytes()
    assert hashlib.sha256(b).hexdigest() == expected_hash, f"SHA mismatch: {p}"
    if expected_size is not None:
        assert len(b) == expected_size, f"Size mismatch: {p}"
    return b

def main():
    a = argparse.ArgumentParser()
    for n in ("pure", "hybrid", "prior", "official", "out"):
        a.add_argument("--" + n, type=pathlib.Path, required=True)
    x = a.parse_args();x.out.mkdir(parents=True, exist_ok=True)
    checked(x.official, CFG["official"]["archive_sha256"], CFG["official"]["archive_bytes"])
    old = checked(x.prior, CFG["lab"]["previous_resources"]["sha256"], CFG["lab"]["previous_resources"]["bytes"])
    for profile, path, spec in (("pure",x.pure,CFG["lab"]),("hybrid",x.hybrid,CFG["hybrid_control"])):
        z = checked(path,spec["producer_artifact_zip_sha256"],spec["producer_artifact_zip_bytes"])
        with zipfile.ZipFile(io.BytesIO(z)) as q:
            assert q.testzip() is None
            native=q.read(spec["producer_artifact_member"])
        assert hashlib.sha256(native).hexdigest()==spec["framework_sha256"]
        archive=x.out/(profile+".tar.gz"); target=spec["members"]["framework"]
        seen=0
        with tarfile.open(fileobj=io.BytesIO(old),mode="r:gz") as src,tarfile.open(archive,"w:gz") as dst:
            for m in src.getmembers():
                if m.isdir():dst.addfile(m);continue
                assert m.isfile(),"unexpected non-regular member"
                b=src.extractfile(m).read()
                if m.name==target:b=native;m=copy.copy(m);m.size=len(b);seen+=1
                dst.addfile(m,io.BytesIO(b))
        assert seen==1
        c=copy.deepcopy(CFG);c["lab"]=copy.deepcopy(spec)
        b=archive.read_bytes();c["lab"].update(archive_name=archive.name,archive_sha256=hashlib.sha256(b).hexdigest(),archive_bytes=len(b))
        temp=x.out/(profile+"-comparison-config.json");temp.write_text(json.dumps(c,indent=2)+"\n")
        subprocess.run([sys.executable,str(TOOLS/"compare.py"),str(temp),"--official-archive",str(x.official),"--lab-archive",str(archive),"--cache",str(x.out/(profile+"-cache")),"--out",str(x.out/(profile+"-methods")),"--full"],check=True)
    subprocess.run([sys.executable,str(HERE/"direct.py"),"--official",str(x.out/"pure-cache/3.50.3-official.macho"),"--hybrid",str(x.out/"hybrid-cache/3.50.3-lab.macho"),"--pure",str(x.out/"pure-cache/3.50.3-lab.macho"),"--out",str(x.out/"direct-methods")],env={**__import__("os").environ,"PYTHONPATH":str(TOOLS)},check=True)
    print("Local comparison reproduction complete; do not commit binary caches.")

if __name__=="__main__":main()
