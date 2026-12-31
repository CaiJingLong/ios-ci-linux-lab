"""Preserve explicitly selected native, shader and unsigned verifier payloads.
Read-only GitHub fetches; never executes archive content. Paths and original byte hashes
are recorded for exact restore; no SDK/headers, original archives, or unrelated files.
"""
import hashlib, io, json, os, pathlib, subprocess, tarfile, zipfile, re
BASE="https://api.github.com/repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/"
INV_ID=18293182648
INV_SHA="b3e81ee30e377c0dc29921bde8ab4acc58f385b1eaad740b8c75804f96cfbf5e"
BASELINE=567049808
CAP=600000000
NATIVE={18292611985,18293305167,18292458053,18292807459}
SHADERS={18291223536,18290279615,18292081518}
VERIFIER=18292275716
def sha(b):return hashlib.sha256(b).hexdigest()
def get(url,maxlen=20000000):
    return subprocess.check_output(["curl","-fsSL","--retry","2","--max-time","120","--max-filesize",str(maxlen),"-H","Authorization: Bearer "+os.environ["GH_TOKEN"],"-H","Accept: application/vnd.github+json",url])
def safe(p):
    return not p.startswith("/") and "\\" not in p and ".." not in pathlib.PurePosixPath(p).parts
def kind(aid,path,b):
    name=pathlib.PurePosixPath(path).name
    low=name.lower()
    if aid in NATIVE:
        if name.endswith(".o") or name.endswith(".bc"):
            assert b[:4] in (b"\xcf\xfa\xed\xfe",b"BC\xc0\xde",b"\xde\xc0\x17\x0b"),path
            return "native-or-IR"
        if name.endswith(".a"):
            assert b.startswith(b"!<arch>\n"),path
            # The native original target objects take precedence; no redundant archive.
        if name=="coverage-evidence.json" or path.startswith(("driver-proofs/","target-proof/","object-proofs/")) and low.endswith((".json",".txt")):
            return "native-proof"
        if name.endswith(("-revision.txt","-sha.txt","-shas.txt")) or name in ("actual-args.gn","all-portable-shell-device-targets.txt","applied.patch","input-artifacts.txt","SHA256SUMS"):
            return "native-provenance"
        if name.endswith((".json",".txt")) and re.search(r"manifest|summary|target|object|command|coverage|symbols|imports|link|evidence",name,re.I):
            return "native-proof"
    elif aid in SHADERS:
        if name.endswith((".air",".metallib",".spv",".metal",".glsl",".ll",".spvasm",".json",".patch",".sha256")):
            return "shader"
        if name in ("converter-LICENSE.txt","converter-revision.txt","input-artifacts.txt","SHA256SUMS","README.md"):
            return "shader-provenance"
        if name.endswith((".replay.log",".translate.log",".spirv-val.log",".llvm-dis.log",".normalized-validate.log",".spirv-dis.log")):
            return "shader-proof"
        if re.search("spirv2air|compiler",name,re.I) and b[:4]==b"\x7fELF":
            return "actual-linux-compiler"
    elif aid==VERIFIER:
        if name in ("AIRRuntimeVerifier-unsigned.ipa","AIRRuntimeVerifier.app.tar.gz"):
            if name.endswith(".ipa"):
                with zipfile.ZipFile(io.BytesIO(b)) as z:
                    assert all(safe(i.filename) and (i.filename.startswith("Payload/AIRRuntimeVerifier.app/") or i.filename=="Payload/") and not any(x in i.filename.lower() for x in (".framework/","libswift","mobileprovision","_codesignature","sdk/")) for i in z.infolist())
            else:
                with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz") as t:
                    assert all(safe(i.name) and i.name.startswith("AIRRuntimeVerifier.app") and (i.isfile() or i.isdir()) and not any(x in i.name.lower() for x in (".framework/","libswift","mobileprovision","_codesignature","sdk/")) for i in t)
            return "unsigned-device-verifier"
        if name in ("README.md","SHA256SUMS","abi-port-summary.json","input-artifacts.txt","runner-dylibs.txt","runner-undefined-imports.txt","shader-manifest.json","sign-air-verifier.sh"):
            return "verifier-provenance"
    return None
inv=get(BASE+str(INV_ID)+"/zip",50000);assert sha(inv)==INV_SHA
with zipfile.ZipFile(io.BytesIO(inv)) as z:
    info=json.loads(z.read("inventory.json"))
assert {r["id"] for r in info["records"]}==NATIVE|SHADERS|{VERIFIER}
out=pathlib.Path("short-preserved");out.mkdir()
manifest={"engine":"95122026668d749d712dbdb069255e7385e5029f","inventory":{"id":INV_ID,"sha256":INV_SHA},"previous_verified_bytes":BASELINE,"aggregate_cap_bytes":CAP,"sources":[],"deduplicated_paths":{}}
blob_data={}
for rec in info["records"]:
    aid=rec["id"]
    p=get(BASE+str(aid)+"/zip",rec["zip_bytes"]+100000)
    assert sha(p)==rec["sha256"] and len(p)==rec["zip_bytes"]
    m={k:rec[k] for k in ("id","name","zip_bytes","sha256","expires_at","run")}
    m["members"]=[];m["omitted"]=[]
    with zipfile.ZipFile(io.BytesIO(p)) as z:
        assert len(z.infolist())==len(rec["zip_members"])
        for i,prior in zip(z.infolist(),rec["zip_members"]):
            assert i.filename==prior["path"] and i.file_size==prior["bytes"] and hex(i.CRC)==prior["crc"] and safe(i.filename)
            if i.is_dir(): continue
            b=z.read(i); k=kind(aid,i.filename,b)
            if not k:
                m["omitted"].append({"path":i.filename,"bytes":len(b)}); continue
            h=sha(b)
            if h not in blob_data: blob_data[h]=b
            m["members"].append({"path":i.filename,"kind":k,"sha256":h,"bytes":len(b),"stored":"blobs/"+h})
    assert m["members"],aid
    if aid in NATIVE: assert any(x["kind"]=="native-or-IR" for x in m["members"]),aid
    elif aid in SHADERS: assert any(x["kind"]=="shader" for x in m["members"]),aid
    else: assert sum(x["kind"]=="unsigned-device-verifier" for x in m["members"])==2
    manifest["sources"].append(m)
    print("SOURCE",aid,rec["run"]["id"],rec["sha256"],rec["zip_bytes"],rec["expires_at"],"selected",len(m["members"]),"bytes",sum(x["bytes"] for x in m["members"]),"omitted",len(m["omitted"]),flush=True)
    print("PAYLOADS",[(x["path"],x["bytes"],x["kind"]) for x in m["members"] if x["kind"] in ("native-or-IR","actual-linux-compiler","unsigned-device-verifier")],flush=True)
    print("OMITTED PATHS",[x["path"] for x in m["omitted"]],flush=True)
manifest["unique_blobs"]=len(blob_data);manifest["raw_bytes"]=sum(len(v) for v in blob_data.values())
bundle=out/"exact-short-inputs.zip"
with zipfile.ZipFile(bundle,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for h,b in sorted(blob_data.items()):
        z.writestr("blobs/"+h,b)
    z.writestr("manifest.json",json.dumps(manifest,indent=2)+"\n")
buf=bundle.read_bytes();assert len(buf)+BASELINE+1000000<=CAP
with zipfile.ZipFile(bundle) as z:
    assert len(z.infolist())==len(blob_data)+1
    for h in blob_data:assert sha(z.read("blobs/"+h))==h
    assert json.loads(z.read("manifest.json"))==manifest
receipt={"bundle_sha256":sha(buf),"bundle_bytes":len(buf),"sources":[{"id":m["id"],"members":len(m["members"]),"original_sha256":m["sha256"],"run":m["run"]["id"],"omitted":len(m["omitted"]),"original_expiry":m["expires_at"]} for m in manifest["sources"]],"raw_bytes":manifest["raw_bytes"],"unique_blobs":manifest["unique_blobs"],"previous_verified_bytes":BASELINE}
(out/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
print("RECEIPT",json.dumps(receipt),flush=True)
