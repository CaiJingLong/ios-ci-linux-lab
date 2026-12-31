"""Independent exact canonical3020 delta restoration and narrow provenance supplement."""
import hashlib,io,json,os,pathlib,struct,subprocess,zipfile
BASE="https://api.github.com/repos/CaiJingLong/ios-ci-linux-lab/actions/artifacts/"
ART=18295785759
ART_SHA="3fb0f359958b247cc4ce7b142ad07cf0c9d9b89795723f5b3ce59f95c5420afb"
BSHA="d87e87d96d3e818327484021f473fd569ddebd7cb75c18e8ea5830d6d3893f5e"
SHORT=18294315239; SHORT_SHA="42968d8a470ffc084f27ea5b1c968c9a5e22a2656cc108e8c5f4ec4c3a4cf1cd"
SUPP=18294425660; SUPP_SHA="04c88b313546669a6079443954e3e7b346f7ca7eb02415c54804b977b8e67d79"
GRAPHICS=18294535723; SHADERS=18294569517
ALIAS="8b66796480f1b2d7a13939488786306d64fa7e503f535d0da7cff217db776da2"
MTLB={"94d76280123055c47e84a96eb73e5bb74ea28e61d4f5cb7d4d2ad7d0ce25e22b","d00e68f3622ab3f6c9fecf7d1c653e4c59b320513b5f3a3372316a364a8b654b","648df118a31f0129746b26daa54508b12e69720d4842b370bb230df7a715d615"}
def sha(b):return hashlib.sha256(b).hexdigest()
def fetch(aid,h):
    def req(url,limit):
        return subprocess.check_output(["curl","-fsSL","--retry","2","--max-time","120","--max-filesize",str(limit),"-H","Authorization: Bearer "+os.environ["GH_TOKEN"],"-H","Accept: application/vnd.github+json",url])
    m=json.loads(req(BASE+str(aid),100000));assert m["id"]==aid and m["digest"]=="sha256:"+h and not m["expired"] and m["size_in_bytes"]<=20_000_000
    b=req(BASE+str(aid)+"/zip",m["size_in_bytes"]+100000);assert len(b)==m["size_in_bytes"] and sha(b)==h
    return zipfile.ZipFile(io.BytesIO(b))
with fetch(ART,ART_SHA) as z:
    receipt=json.loads(z.read("receipt.json"));bundle=z.read("exact-canonical3020-delta.zip")
assert sha(bundle)==BSHA==receipt["bundle_sha256"] and len(bundle)==receipt["bundle_bytes"]
with fetch(SHORT,SHORT_SHA) as z:
    old=zipfile.ZipFile(io.BytesIO(z.read("exact-short-inputs.zip")))
supp=fetch(SUPP,SUPP_SHA)
prev={x["sha256"]:{"artifact":SHORT,"stored":x["stored"]} for r in json.loads(old.read("manifest.json"))["sources"] for x in r["members"]}
for x in json.loads(supp.read("readback.json"))["supplement"]:
    prev.setdefault(x["sha256"],{"artifact":SUPP,"stored":x["stored"]})
def read_ref(x):
    ref=x["reused_from"];assert ref["artifact"] in (SHORT,SUPP)
    return (old if ref["artifact"]==SHORT else supp).read(ref["stored"])
new=set();reused=set();native=[];ir=[];metal=[];sources=[];aliases=[];extra={};extras=[]
out=pathlib.Path("canonical-delta-readback");out.mkdir()
with zipfile.ZipFile(io.BytesIO(bundle)) as z:
    m=json.loads(z.read("manifest.json"));assert m["future_covered_target_count"]==3020 and len(m["new_exact_target_hashes"])==3
    assert len(m["new_long_lived_target_mappings"])==105 and len(m["previously_covered_target_mappings"])==17
    for src in m["sources"]:
        aid=src["source"]["id"]
        for x in src["members"]:
            h=x["sha256"];p=x["path"]
            if "stored" in x:
                assert h not in prev;b=z.read(x["stored"]);new.add(h)
            else:b=read_ref(x);reused.add(h)
            assert sha(b)==h and len(b)==x["bytes"]
            if x["kind"]=="exact-new-canonical-target":
                assert h in m["new_exact_target_hashes"] and x["path"]==m["new_exact_target_hashes"][h]["chosen"]["location"]
                if b[:4]==b"\xcf\xfa\xed\xfe":
                    hdr=struct.unpack_from("<8I",b);assert hdr[1]==0x100000c and hdr[3]==1
                    p0=32;platforms=[]
                    for _ in range(hdr[4]):
                        cmd,n=struct.unpack_from("<II",b,p0);assert n>=8 and p0+n<=32+hdr[5]<=len(b)
                        if cmd==0x32:platforms.append(struct.unpack_from("<II",b,p0+8))
                        p0+=n
                    assert platforms==[(2,0xf0000)]
                    native.append(x)
                else:
                    assert b[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b")
                    ir.append(x)
                target=pathlib.Path("rehydrated")/str(aid)/p
                target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b);assert sha(target.read_bytes())==h
            if aid==SHADERS and p.endswith(".metallib"):
                assert b.startswith(b"MTLB");metal.append(x)
        sources.append(src["source"])
        # Retrieve specific newly relevant command/input/validation manifests.
        # No old input byte copy, no SDK or API execution.
        if aid==GRAPHICS:
            names={"external-video-real-imports.txt","graphics-targets.txt","input-artifacts.txt","latest-canonical-graphics-missing.json","metal-cpp-shell-native-manifest.json","public-corevideo-evidence.txt","skia-slimpeller-symbols.txt"}
        else:
            names={"inputs.txt"}|{x["path"] for x in src["omitted"] if x["path"].endswith((".original.dis.log",".original.val.log",".variant.dis.log",".variant.val.log"))}
        with fetch(aid,src["source"]["digest"][7:]) as orig:
            for p in sorted(names):
                b=orig.read(p);h=sha(b);entry={"source_id":aid,"original_zip_sha256":src["source"]["digest"][7:],"path":p,"sha256":h,"bytes":len(b)}
                if h in prev:entry["reused_from"]=prev[h]
                elif h in new:entry["reused_from"]={"artifact":ART,"stored":"blobs/"+h}
                else:extra.setdefault(h,b);entry["stored"]="supplement/"+h
                extras.append(entry)
            if aid==GRAPHICS:
                p="native/obj/flutter/shell/platform/darwin/graphics/graphics.FlutterDarwinContextMetalSkia.o"
                commands=orig.read("graphics-batch-commands.txt")
                print("BROAD_COMMAND_GRAPH_OMITTED",sha(commands),len(commands),"exact per-target driver proofs and canonical index commands retained",flush=True)
                b=orig.read(p);assert sha(b)==ALIAS and sha(old.read(prev[ALIAS]["stored"]))==ALIAS
                aliases.append({"source_id":aid,"path":p,"sha256":ALIAS,"bytes":len(b),"reused_from":prev[ALIAS],"new_target_identity":"graphics.FlutterDarwinContextMetalSkia.o; original inactive exact source"})
    assert len(new)==m["new_unique_blobs"]==25 and set(z.namelist())=={"manifest.json"}|{"blobs/"+h for h in new}
    assert len(native)==1 and len(ir)==2 and len(aliases)==1
    assert MTLB<={x["sha256"] for x in metal}
print("SUPPLEMENT_RAW",sum(map(len,extra.values())),[(x["path"],x["bytes"]) for x in extras],flush=True)
assert sum(map(len,extra.values()))<=3000000
assert not set(extra)&(new|set(prev))
for h,b in extra.items():
    p=out/"supplement"/h;p.parent.mkdir(exist_ok=True);p.write_bytes(b);assert sha(p.read_bytes())==h
summary={"artifact":ART,"zip_sha256":ART_SHA,"bundle_sha256":BSHA,"new_verified":len(new),"prior_reused_unique":len(reused),"native":native,"original_ir":ir,"inactive_native_alias":aliases,"shader_metallib":metal,"requested_new_shader_hashes":sorted(MTLB),"supplement":extras,"supplement_unique":len(extra),"supplement_raw_bytes":sum(map(len,extra.values())),"exact_target_coverage":3020}
(out/"readback.json").write_text(json.dumps(summary,indent=2)+"\n")
print("READBACK",json.dumps({k:v for k,v in summary.items() if k!="supplement"}),flush=True)
