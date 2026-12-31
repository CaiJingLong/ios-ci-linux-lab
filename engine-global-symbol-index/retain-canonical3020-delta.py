"""Materialize only exact missing canonical3020 and new shader evidence.
No source compilation, SDK copy, or artifact execution.
"""
import hashlib,io,json,os,pathlib,struct,subprocess,zipfile,re
BASE="https://api.github.com/repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/"
PLAN_ID=18295011840
PLAN_SHA="31b482c283dc1ae7c7d9dc847b7007114e682cf9d1350171ec6267a43f8982b0"
SHORT_ID=18294315239
SHORT_SHA="42968d8a470ffc084f27ea5b1c968c9a5e22a2656cc108e8c5f4ec4c3a4cf1cd"
SUPP_ID=18294425660
SUPP_SHA="04c88b313546669a6079443954e3e7b346f7ca7eb02415c54804b977b8e67d79"
GRAPHICS=18294535723
SHADERS=18294569517
MTLB={"94d76280123055c47e84a96eb73e5bb74ea28e61d4f5cb7d4d2ad7d0ce25e22b","d00e68f3622ab3f6c9fecf7d1c653e4c59b320513b5f3a3372316a364a8b654b","648df118a31f0129746b26daa54508b12e69720d4842b370bb230df7a715d615"}
BASELINE=578149298+23830
CAP=600000000
def sha(b):return hashlib.sha256(b).hexdigest()
def fetch(aid,h,maxlen=15000000):
    def req(url,limit):
        return subprocess.check_output(["curl","-fsSL","--retry","2","--max-time","120","--max-filesize",str(limit),"-H","Authorization: Bearer "+os.environ["GH_TOKEN"],"-H","Accept: application/vnd.github+json",url])
    meta=json.loads(req(BASE+str(aid),100000));assert meta["id"]==aid and not meta["expired"] and meta["digest"]=="sha256:"+h and meta["size_in_bytes"]<=maxlen
    data=req(BASE+str(aid)+"/zip",meta["size_in_bytes"]+100000)
    assert len(data)==meta["size_in_bytes"] and sha(data)==h
    return meta,zipfile.ZipFile(io.BytesIO(data))
_,pz=fetch(PLAN_ID,PLAN_SHA)
with pz:plan=json.loads(pz.read("difference-plan.json"))
assert plan["canonical"]["id"]==18295300536 and len(plan["wanted"])==3 and len(plan["new_long"])==105 and len(plan["already_covered"])==17 and plan["future_target_count"]==3020 and not plan["unprotected_targets"]
_,sz=fetch(SHORT_ID,SHORT_SHA)
with sz:
    with zipfile.ZipFile(io.BytesIO(sz.read("exact-short-inputs.zip"))) as z:
        prev=json.loads(z.read("manifest.json"));existing={x["sha256"]:{"artifact":SHORT_ID,"stored":x["stored"]} for r in prev["sources"] for x in r["members"]}
assert len(existing)==411
_,uz=fetch(SUPP_ID,SUPP_SHA)
with uz:
    supp=json.loads(uz.read("readback.json"))
    for x in supp["supplement"]:
        assert sha(uz.read(x["stored"]))==x["sha256"]
        existing.setdefault(x["sha256"],{"artifact":SUPP_ID,"stored":x["stored"]})
payload={};sources=[];found=set();metal=set()
for aid in (GRAPHICS,SHADERS):
    meta0=plan["known"][str(aid)]
    meta,z=fetch(aid,meta0["digest"][7:])
    assert all(meta[k]==meta0[k] for k in ("id","name","size_in_bytes","digest","expires_at","workflow_run"))
    m={"source":meta0,"members":[],"omitted":[]}
    expected={x["chosen"]["location"]:h for h,x in plan["wanted"].items() if x["chosen"]["artifact"]["id"]==aid}
    # This aliases an already-retained byte hash to a new exact source target.
    aliases={x["chosen"]["location"]:h for h,x in plan["already_covered"].items() if x["chosen"]["artifact"]["id"]==aid}
    with z:
        for i in z.infolist():
            p=i.filename;name=pathlib.PurePosixPath(p).name
            assert not p.startswith("/") and ".." not in pathlib.PurePosixPath(p).parts and "\\" not in p
            if i.is_dir():continue
            data=z.read(i);h=sha(data);kind=None
            if aid==GRAPHICS:
                if p in expected:
                    assert h==expected[p] and len(data)==plan["wanted"][h]["bytes"]
                    st=plan["wanted"][h]["status"]
                    if st=="verified-native":
                        assert struct.unpack_from("<II",data)==(0xfeedfacf,0x100000c) and struct.unpack_from("<I",data,12)[0]==1
                        n,s=struct.unpack_from("<II",data,16);off=32;plats=[]
                        for _ in range(n):
                            cmd,size=struct.unpack_from("<II",data,off);assert size>=8 and off+size<=32+s<=len(data)
                            if cmd==0x32:plats.append(struct.unpack_from("<II",data,off+8))
                            off+=size
                        assert plats==[(2,0xf0000)]
                    else:assert st=="verified-ir-not-native" and data[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b")
                    kind="exact-new-canonical-target";found.add(h)
                elif p in aliases:
                    assert h==aliases[p] and h in existing;kind="exact-previously-retained-new-alias"
                elif p.startswith(("driver-proofs/","diagnostics/")) and name.endswith((".json",".txt",".compile.log",".ir.log",".lower.log")):
                    kind="graphics-provenance"
                elif name in ("coverage-evidence.json","generated-source-provenance.json","provider-selection.json","actual-args.gn","gclient_args.gni","all-portable-shell-device-targets.txt","framework-dependencies.txt","header-only-deps.txt","status.txt","versions.txt","shell-final-remaining-platform-boundaries.json","strong-duplicate-definitions.json","applied.patch","SHA256SUMS") or name.endswith(("-revision.txt","-sha.txt","-shas.txt")) or p=="apple-metal-cpp-evidence/LICENSE.txt":
                    kind="graphics-provenance"
            else:
                if name.endswith((".air",".metallib",".spv",".metal",".glsl",".ll",".spvasm",".json",".patch",".sha256")):
                    kind="shader"
                    if name.endswith(".metallib"):assert data.startswith(b"MTLB");metal.add(h)
                elif name.endswith((".replay.log",".translate.log",".spirv-val.log",".llvm-dis.log",".normalized-validate.log",".spirv-dis.log")) or name in ("README.md","SHA256SUMS","input-artifacts.txt","converter-LICENSE.txt","converter-revision.txt","spirv-headers-LICENSE.txt","spirv-headers-revision.txt"):
                    kind="shader-provenance"
                elif re.search("spirv2air|compiler",name,re.I) and data[:4]==b"\x7fELF":kind="actual-linux-compiler"
            if not kind:
                m["omitted"].append({"path":p,"bytes":len(data)});continue
            rec={"path":p,"bytes":len(data),"sha256":h,"kind":kind}
            if h in existing:rec["reused_from"]=existing[h]
            else:
                payload.setdefault(h,data);rec["stored"]="blobs/"+h
            m["members"].append(rec)
    sources.append(m)
    print("SELECTED",aid,len(m["members"]),sum("stored" in x for x in m["members"]),"reused",sum("reused_from" in x for x in m["members"]),"omitted",[x["path"] for x in m["omitted"]],flush=True)
assert found==set(plan["wanted"]),found
assert MTLB<=metal,(MTLB,metal)
assert not set(payload)&set(existing)
out=pathlib.Path("canonical-delta-preserved");out.mkdir()
manifest={"engine":plan["engine"],"canonical":plan["canonical"],"difference_plan":{"id":PLAN_ID,"sha256":PLAN_SHA},"previous_preserved_bytes":BASELINE,"new_exact_target_hashes":plan["wanted"],"previously_covered_target_mappings":plan["already_covered"],"new_long_lived_target_mappings":plan["new_long"],"sources":sources,"new_unique_blobs":len(payload),"raw_bytes":sum(map(len,payload.values())),"verified_new_shader_metallib_hashes":sorted(metal),"verified_shader_3_requested":sorted(MTLB),"future_covered_target_count":3020}
bundle=out/"exact-canonical3020-delta.zip"
with zipfile.ZipFile(bundle,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for h,b in sorted(payload.items()):z.writestr("blobs/"+h,b)
    z.writestr("manifest.json",json.dumps(manifest,indent=2)+"\n")
b=bundle.read_bytes();assert len(b)+BASELINE+1000000<=CAP
with zipfile.ZipFile(bundle) as z:
    assert json.loads(z.read("manifest.json"))==manifest and len(z.infolist())==len(payload)+1
    for h in payload:assert sha(z.read("blobs/"+h))==h
receipt={"bundle_sha256":sha(b),"bundle_bytes":len(b),"new_unique_blobs":manifest["new_unique_blobs"],"raw_bytes":manifest["raw_bytes"],"native_or_ir_exact_new":len(found),"all_targets_covered":3020,"shader_metallib_hashes":sorted(metal),"sources":[{"id":m["source"]["id"],"run":m["source"]["workflow_run"]["id"],"original_expiry":m["source"]["expires_at"],"original_sha256":m["source"]["digest"][7:],"selected":len(m["members"]),"reused":sum("reused_from" in x for x in m["members"])} for m in sources]}
(out/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
print("RECEIPT",json.dumps(receipt),flush=True)
