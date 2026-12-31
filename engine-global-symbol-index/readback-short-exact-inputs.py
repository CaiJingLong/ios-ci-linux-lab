"""Independently rehydrate and validate the short retention bundle.
Also preserve only omitted exact open-source licenses and original generated/diagnostic
metadata; no SDK, no archive extraction, compilation, or running any retained code.
"""
import hashlib, io, json, os, pathlib, subprocess, struct, zipfile
BASE="https://api.github.com/repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/"
ART=18294315239
ZIP_SHA="42968d8a470ffc084f27ea5b1c968c9a5e22a2656cc108e8c5f4ec4c3a4cf1cd"
BUNDLE_SHA="493fc66be513555a759e93ce623dbdffafd0a1b4d2beca007fbe7627a01d8444"
def sha(b):return hashlib.sha256(b).hexdigest()
def get(url, limit):
    return subprocess.check_output(["curl","-fsSL","--retry","2","--max-time","120","--max-filesize",str(limit),"-H","Authorization: Bearer "+os.environ["GH_TOKEN"],"-H","Accept: application/vnd.github+json",url])
meta=json.loads(get(BASE+str(ART),50000))
assert meta["size_in_bytes"]==11038221 and meta["digest"]=="sha256:"+ZIP_SHA and not meta["expired"]
b=get(BASE+str(ART)+"/zip",11100000);assert len(b)==meta["size_in_bytes"] and sha(b)==ZIP_SHA
with zipfile.ZipFile(io.BytesIO(b)) as z:
    r=json.loads(z.read("receipt.json"))
    bundle=z.read("exact-short-inputs.zip")
assert sha(bundle)==BUNDLE_SHA and r["bundle_sha256"]==BUNDLE_SHA
native=[];ir=[];compiler=[];mtlb=[];air=[];verifier=[]
with zipfile.ZipFile(io.BytesIO(bundle)) as z:
    m=json.loads(z.read("manifest.json"))
    seen=set()
    for rec in m["sources"]:
        for obj in rec["members"]:
            h=obj["sha256"]; data=z.read(obj["stored"])
            assert len(data)==obj["bytes"] and sha(data)==h
            seen.add(h)
            p=obj["path"]; k=obj["kind"]; d={"input":rec["id"],"path":p,"bytes":len(data),"sha256":h}
            if k=="native-or-IR":
                if data[:4]==b"\xcf\xfa\xed\xfe":
                    hdr=struct.unpack_from("<8I",data)
                    assert hdr[1]==0x100000c and hdr[3]==1
                    off=32; platforms=[]
                    for _ in range(hdr[4]):
                        cmd,size=struct.unpack_from("<II",data,off);assert size>=8 and off+size<=len(data)
                        if cmd==0x32: platforms.append(struct.unpack_from("<I",data,off+8)[0])
                        off+=size
                    assert platforms==[2],(p,platforms)
                    native.append(d)
                    tmp=pathlib.Path("rehydrated")/str(rec["id"])/p
                    tmp.parent.mkdir(parents=True,exist_ok=True);tmp.write_bytes(data)
                    assert sha(tmp.read_bytes())==h
                else:
                    assert data[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b")
                    ir.append(d)
            elif k=="actual-linux-compiler":
                assert data[:4]==b"\x7fELF";compiler.append(d)
            elif k=="unsigned-device-verifier": verifier.append(d)
            elif p.endswith(".metallib"):
                assert data.startswith(b"MTLB"),p
                mtlb.append(d)
            elif p.endswith(".air"):air.append(d)
    assert len(seen)==m["unique_blobs"]==411
    assert set(z.namelist())=={"manifest.json"}|{"blobs/"+h for h in seen}
    assert len(native)==len(ir)==8 and len(compiler)==1 and len(verifier)==2
assert len({x["path"] for x in native})==8
# Add only explicit supplementary original provenance files, never arbitrary SDKs.
native_proofs={"generated-source-provenance.json","provider-selection.json","shell-final-remaining-platform-boundaries.json","strong-duplicate-definitions.json","framework-dependencies.txt","header-only-deps.txt","gclient_args.gni","versions.txt","status.txt","apple-metal-cpp-evidence/LICENSE.txt","generated-schema-headers/runtime_stage_flatbuffers.h","generated-schema-headers/runtime_stage_types_flatbuffers.h"}
shader_proofs={"spirv-headers-LICENSE.txt","spirv-headers-revision.txt"}
out=pathlib.Path("short-readback");out.mkdir()
supp=[];suppbytes={}
for rec in m["sources"]:
    aid=rec["id"]
    candidates=[]
    for obj in rec["omitted"]:
        p=obj["path"]
        if aid in (18292611985,18293305167,18292458053,18292807459):
            accept=p in native_proofs or p.startswith("diagnostics/") and p.endswith((".compile.log",".ir.log",".lower.log"))
        elif aid in (18291223536,18290279615,18292081518):
            accept=p in shader_proofs or p.endswith(".adapted-translate.log")
        else: accept=False
        if accept:candidates.append(p)
    if not candidates:continue
    original=get(BASE+str(aid)+"/zip",rec["zip_bytes"]+100000)
    assert sha(original)==rec["sha256"] and len(original)==rec["zip_bytes"]
    with zipfile.ZipFile(io.BytesIO(original)) as z:
        for p in candidates:
            data=z.read(p); h=sha(data)
            suppbytes[h]=data;supp.append({"source_id":aid,"original_zip_sha256":rec["sha256"],"path":p,"bytes":len(data),"sha256":h,"stored":"supplement/"+h})
assert sum(map(len,suppbytes.values()))<5_000_000
for h,data in suppbytes.items():
    p=out/"supplement"/h;p.parent.mkdir(exist_ok=True);p.write_bytes(data)
summary={"artifact":ART,"outer_zip_sha256":ZIP_SHA,"bundle_sha256":BUNDLE_SHA,"verified_unique_blobs":len(seen),"native_arm64_ios_platform2":native,"original_ir":ir,"compiler":compiler,"metallibs":mtlb,"air":air,"unsigned_verifier":verifier,"supplement":supp,"supplement_unique":len(suppbytes),"supplement_raw_bytes":sum(map(len,suppbytes.values()))}
(out/"readback.json").write_text(json.dumps(summary,indent=2)+"\n")
print("READBACK",json.dumps({"unique_blobs":len(seen),"native_platform2":len(native),"original_ir":len(ir),"compiler":len(compiler),"metallibs":len(mtlb),"air":len(air),"verifier":len(verifier),"supplement":len(supp),"supplement_unique":len(suppbytes),"supplement_raw_bytes":summary["supplement_raw_bytes"]}),flush=True)
print("NATIVE",json.dumps(native),flush=True)
print("IR",json.dumps(ir),flush=True)
print("COMPILER",json.dumps(compiler),flush=True)
print("VERIFIER",json.dumps(verifier),flush=True)
