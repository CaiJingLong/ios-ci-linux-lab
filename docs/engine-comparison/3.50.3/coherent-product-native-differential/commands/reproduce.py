#!/usr/bin/env python3
"""Rebuild the local comparison container from exact checked inputs, never upload."""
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
    for n in ("producer", "prior", "official", "out"):
        a.add_argument("--" + n, type=pathlib.Path, required=True)
    x = a.parse_args()
    x.out.mkdir(parents=True, exist_ok=True)
    checked(x.official, CFG["official"]["archive_sha256"], CFG["official"]["archive_bytes"])
    z = checked(x.producer, CFG["lab"]["producer_artifact_zip_sha256"], CFG["lab"]["producer_artifact_zip_bytes"])
    with zipfile.ZipFile(io.BytesIO(z)) as q:
        assert q.testzip() is None
        native = q.read(CFG["lab"]["producer_artifact_member"])
    assert hashlib.sha256(native).hexdigest() == CFG["lab"]["framework_sha256"]
    old = checked(x.prior, CFG["lab"]["previous_resources"]["sha256"], CFG["lab"]["previous_resources"]["bytes"])
    archive = x.out / "local-final-comparison.tar.gz"
    target = CFG["lab"]["members"]["framework"]
    seen = 0
    with tarfile.open(fileobj=io.BytesIO(old), mode="r:gz") as src, tarfile.open(archive, "w:gz") as dst:
        for m in src.getmembers():
            if m.isdir():
                dst.addfile(m)
                continue
            assert m.isfile(), "unexpected non-regular member"
            b = src.extractfile(m).read()
            if m.name == target:
                b = native
                m = copy.copy(m)
                m.size = len(b)
                seen += 1
            dst.addfile(m, io.BytesIO(b))
    assert seen == 1
    c = copy.deepcopy(CFG)
    b = archive.read_bytes()
    c["lab"]["archive_sha256"] = hashlib.sha256(b).hexdigest()
    c["lab"]["archive_bytes"] = len(b)
    temp = x.out / "reproduction-config.json"
    temp.write_text(json.dumps(c, indent=2) + "\n")
    subprocess.run([sys.executable, str(TOOLS / "compare.py"), str(temp), "--official-archive", str(x.official), "--lab-archive", str(archive), "--cache", str(x.out / "cache"), "--out", str(x.out / "methods"), "--full"], check=True)
    print("Local reproduction complete. Compare result method JSON name-set digests; do not upload binary cache.")

if __name__ == "__main__":
    main()
