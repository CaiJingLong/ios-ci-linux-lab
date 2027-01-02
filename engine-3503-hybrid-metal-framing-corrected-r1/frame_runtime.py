"""Only three generated data/length objects change. Use existing actual AIR
bytes and the original selected native objects, not stock shader data/SDK.
Native objects are used for these slots in BOTH profiles; all other raw
IR/native selections, exact AX and Mac Translation object are unchanged."""
import json,struct,subprocess,hashlib,pathlib,zipfile
from ax_runtime import extras,selector_strings,open_exact,require
from prior_assemble import macho
from mtlb_framing import parse,corrected
sha=lambda b:hashlib.sha256(b).hexdigest()
V3RUN=53172012619
V3HEAD="487f48fcac1d6879d8effe690114a669d833b66e"
V3DIAG=(18415126557,"b4b4aac8b6ce86ff5c8e830a66abd309e612de5b44014084292adb9ace88ca1e",4397121)
V3CAND=(18415615027,"5f055cbeca6b0d2d846c7e6d72d94c4f68e9c4c39d6648f6e4920a52837bed77",12130102)
V3BIN={
    "native-batched-source-profile": (18927960,"e3e5e1b24ff409c06a9eb7073c037ce8fa3f8155f9925a849220e2575ddd7c34"),
    "raw-ir-batched-source-profile":(18881520,"607ae7e4f16e2b14c48b788c1127b8cd6617fe2784d612383170d0a65ca3168e"),
}
# Public source generated-gate groups, exact previous and locally independently corrected payloads.
PINS={
"entity":(57,225121,"cb4bb00d396a30611975994ba39786e34d9fd38a9e7abba44aacce0f36169f6e","a7110ca7d3d6ab0b4a5b9dc0263a631a0f666b69b8bee96ac97c2bf7d82170b2"),
"modern":(5,30958,"043eaa2fc5a448b419d3777048ca2798c883af3d266977321a80040ff6262c1d","61eca254c9bf3724eb414085af92ad848a8bb8a5ce18d136d6127a73de7d5ee4"),
"framebuffer_blend":(2,10996,"245eb3460b96297b5557ac662f88021cfbcf0e1cb370f9963ef2b1bfe1b9631f","262a6a329a15ee95c29dedf0f8426db8fce4d4b9ce09f88570674a11e9fd3381"),
}
def read_symbols(b,expected_type,expected_sizes):
    h=struct.unpack_from("<8I",b)
    require(h[:2]==(0xfeedfacf,0x100000c) and h[3]==expected_type,"expected arm64 native type")
    off=32;sects=[];sym=None;versions=[]
    for _ in range(h[4]):
        c,s=struct.unpack_from("<II",b,off);require(s>=8 and off+s<=32+h[5]<=len(b),"Mach-O command range")
        if c==0x19:
            for j in range(struct.unpack_from("<I",b,off+64)[0]):
                p=off+72+80*j
                sn=b[p:p+16].rstrip(b"\0").decode();sg=b[p+16:p+32].rstrip(b"\0").decode()
                va,size,fo,align,reloff,nrel,flags,r1,r2,r3=struct.unpack_from("<QQIIIIIIII",b,p+32)
                sects.append(dict(name=sn,segment=sg,va=va,size=size,file_offset=fo,align=align,nrel=nrel,flags=flags))
        if c==0x2:sym=struct.unpack_from("<4I",b,off+8)
        if c==0x32:versions.append(struct.unpack_from("<2I",b,off+8))
        off+=s
    require(off==32+h[5] and versions==[(2,0xf0000)] and sym,"iOS15 platform/symtab")
    so,ns,st,ss=sym;require(so+16*ns<=len(b) and st+ss<=len(b),"symtab ranges")
    out={}
    for j in range(ns):
        ni,t,s,d,v=struct.unpack_from("<IBBHQ",b,so+j*16)
        if not ni or t&0xe0:continue
        name=b[st+ni:b.index(b"\0",st+ni,st+ss)].decode(errors="replace")
        if name not in expected_sizes:continue
        require(name not in out and t&0x0e==0xe and 1<=s<=len(sects),"data/length definition")
        sec=sects[s-1];delta=v-sec["va"];n=expected_sizes[name]
        require(sec["segment"]=="__TEXT" and sec["name"]=="__const" and sec["nrel"]==0,"data section contract")
        require(0<=delta and delta+n<=sec["size"] and sec["file_offset"]+delta+n<=len(b),"data section range")
        p=sec["file_offset"]+delta
        out[name]={"symbol_address":v,"n_type":t,"n_desc":d,"section":sec,"file_offset":p,"bytes":n,"sha256":sha(b[p:p+n])}
    require(set(out)==set(expected_sizes),"missing data/length symbols")
    return out
def get_contents(b,x):
    return b[x["file_offset"]:x["file_offset"]+x["bytes"]]
def stem_for(t):
    for stem in PINS:
        if t.endswith(f".{stem}_shaders.o"):return stem
    raise ValueError(t)
def apply(g):
    require(g["translation_h"]=="99f3ecd5375de6f7b940f18592975793c56817e11f0838645fe55fa260c09229","Translation source object")
    require(g["latest_canonical"]==3035 and 3017+len(g["batch_add"])==3073,"original slot count")
    work=g["ROOT"]/"metal-framing-data-objects";work.mkdir()
    receipt=g["OUT"]/"generated-shader-framing-data";receipt.mkdir()
    g["frame_old_selection"]={"native":dict(g["batch_add"]),"raw":dict(g["batch_raw"])}
    results={}
    for m in g["shader_payloads"]:
        t=m["target"];stem=stem_for(t);n,oldsize,oldh,newh=PINS[stem]
        oh,rh=m["native_sha256"],m["original_sha256"]
        require(g["batch_add"][t]==oh and g["batch_raw"][t]==rh,"exact v3 shader native/raw selection")
        b=g["stored"][oh].read_bytes();data=f"_impeller_{stem}_shaders_data";length=f"_impeller_{stem}_shaders_length"
        oldsym=read_symbols(b,1,{data:oldsize,length:8});old=get_contents(b,oldsym[data])
        require(sha(old)==oldh and struct.unpack("<Q",get_contents(b,oldsym[length]))==(oldsize,),"old actual payload/length verified")
        new,rows=corrected(old)
        require(len(rows)==n and len(new)==oldsize-4 and sha(new)==newh,"corrected payload exact pin")
        newrows=parse(new);require(len(newrows)==n,"corrected parser")
        # Negative controls: incorrect framing and incorrect metadata length refused.
        malformed=bytearray(new);struct.pack_into("<I",malformed,newrows[0]["p_record_offset"],0)
        try:parse(bytes(malformed))
        except AssertionError:pass
        else:raise AssertionError("malformed metadata accepted")
        payload=work/(stem+".metallib");payload.write_bytes(new)
        # Native object is data-only assembly, with the same two measured
        # external symbol strengths, section, max alignment, and 64-bit length.
        # This does not copy binaries/implementations; the only bytes are our
        # freshly re-framed, source-generated AIR container.
        labels=sorted((data,length),key=lambda k:oldsym[k]["symbol_address"])
        assembly=['.section __TEXT,__const']
        for label in labels:
            a=oldsym[label]
            require(a["n_type"]&1 and a["n_desc"]==0,"original strong external data symbol")
            assembly += ['.globl '+label]
            if a["n_type"]&0x10:assembly+=['.private_extern '+label]
            alignment=a["section"]["align"] if label==data else 3
            require(alignment<=8 and (label!=data or a["symbol_address"]%(1<<alignment)==0),"original data alignment")
            assembly += [f".p2align {alignment}",label+':']
            if label==data:assembly += [".incbin "+json.dumps(str(payload))]
            else:assembly += [f".quad {len(new)}"]
        src=work/(stem+".S");src.write_text("\n".join(assembly)+"\n")
        dest=work/(stem+".o")
        command=[str(g["TOOLS"]/"clang"),"-target","arm64-apple-ios15.0","-c","-x","assembler",str(src),"-o",str(dest)]
        q=subprocess.run(command,text=True,capture_output=True,timeout=60);(receipt/(stem+".compile.log")).write_text(q.stdout+q.stderr)
        require(q.returncode==0 and dest.is_file(),"clang data assembler failed")
        nb=dest.read_bytes();h=sha(nb);ns=read_symbols(nb,1,{data:len(new),length:8})
        require(get_contents(nb,ns[data])==new and struct.unpack("<Q",get_contents(nb,ns[length]))==(len(new),),"new native payload/length exact")
        for k in (data,length):
            require((ns[k]["n_type"],ns[k]["n_desc"])==(oldsym[k]["n_type"],oldsym[k]["n_desc"]),"native data symbol strength changed")
        require(ns[data]["section"]["align"]>=oldsym[data]["section"]["align"] and ns[length]["symbol_address"]%8==0,"native alignment")
        # Check all original and new external definitions and undefined names.
        g["save"](h,nb,"local-framing-rebuild",stem+".S","native")
        require(g["nit"](h,"--defined-only")==g["nit"](oh,"--defined-only")=={data,length} and not g["nit"](h,"--undefined-only") and not g["nit"](oh,"--undefined-only"),"external symbol contract")
        g["batch_add"][t]=h
        # Explicitly replace these three raw shader data candidates with the
        # new verified native data objects, keeping all other raw IR identical.
        del g["batch_raw"][t]
        e={"target":t,"old_native":oh,"old_raw":rh,"new_native":h,"old_payload_sha256":oldh,"new_payload_sha256":newh,"old_payload_bytes":oldsize,"new_payload_bytes":len(new),"entries":n,"metadata_records":2*n,"source_variant_native_both_profiles":True,"old_symbols":oldsym,"new_symbols":ns,"command":command,"actual_air_and_metadata_body_unchanged":True,"canonical_credit":0}
        results[stem]=e;g["batch_variants"].append({"target":t,"native":h,"replaces":oh,"raw_removed":rh,"canonical_original":False,"verified_framing_only_correction":True,"native_both_profiles":True,"payload_sha256":newh,"physical_gpu_verified":False})
        (receipt/(stem+".S")).write_bytes(src.read_bytes());(receipt/(stem+".metallib")).write_bytes(new);(receipt/(stem+".o")).write_bytes(nb)
        print("FRAMING_OBJECT_OK",stem,newh,h,n,flush=True)
    g["framing_corrections"]=results
    require(set(results)==set(PINS) and sum(x["metadata_records"] for x in results.values())==128,"exact three shader groups")
    before=g["frame_old_selection"];targets={x["target"] for x in results.values()}
    require(set(before["native"])==set(g["batch_add"]) and {k for k in before["native"] if before["native"][k]!=g["batch_add"][k]}==targets and {k:v for k,v in before["raw"].items() if k not in targets}==g["batch_raw"],"non-shader selected object changed")
    g["write"](g["OUT"]/"framing-object-proof.json",results)
def audit(g):
    out=g["OUT"];selected=g["framing_corrections"]
    reverse={x["new_native"]:x["old_native"] for x in selected.values()}
    def norm(v):
        if isinstance(v,dict):return {k:norm(x) for k,x in v.items()}
        if isinstance(v,list):return [norm(x) for x in v]
        return reverse.get(v,v) if isinstance(v,str) else v
    actual={}
    with open_exact(g,*V3DIAG,V3RUN,V3HEAD) as d,open_exact(g,*V3CAND,V3RUN,V3HEAD) as c:
        for name in ("selected-inputs.json","actual-generated-shader-payload-variants.json","hybrid-translation-source-object-evidence.json","actual-batch-undefined-names.json","corrected-selected-slot-evidence.json","actual-accessibility-observed-swift-sourceport.json","actual-selected-ax-selector-only-replacement.json"):
            require((out/name).read_bytes()==d.read(name),"unrelated v3 evidence changed "+name)
        ob=json.loads(d.read("batch-variant-inputs.json"));nb=json.loads((out/"batch-variant-inputs.json").read_text())
        additional=[r for r in nb["new_variants"] if r.get("verified_framing_only_correction")]
        require(len(additional)==3 and {r["target"] for r in additional}=={e["target"] for e in selected.values()},"exactly 3 overlay records")
        nb["new_variants"]=[r for r in nb["new_variants"] if r not in additional]
        require(nb==ob,"v3 prior candidate rows changed")
        require(norm(json.loads((out/"independent-provider-link-interfaces.json").read_text()))==json.loads(d.read("independent-provider-link-interfaces.json")),"provider requirements changed")
        package=open_exact(g,18335261027,"5077d775c4eb3ca6766b4112e82963185044b5ef3a9f50507d6c5a184a5802dc",526449,52977216181,"0e1c31d823a3dc98d2d09859b09236aa619cce5d")
        pm=package.read("manifest.json");require(sha(pm)=="145736911d7a32b1afc98bd61935e54cf81c102db3d3c50ea3d07ffb66ab3031","public ABI manifest")
        required=set(json.loads(pm)["required_public_export_symbols"]);require(len(required)==57,"public exports count")
        priorreports=json.loads(c.read("receipt.json"))["reports"]
        for r in g["reports"]:
            label=r["profile"];prior=next(x for x in priorreports if x["profile"]==label)
            require(r["exit"]==r["undefined_diagnostic_names"]==r["duplicate_diagnostic_names"]==0 and not r["other_errors"] and r["partial_binary_retained"],"strict link failed")
            b=(g["candidate_dir"]/r["partial_binary_retention_name"]).read_bytes();old=c.read(prior["partial_binary_retention_name"])
            oldsize,oldh=V3BIN[label]
            require(len(old)==oldsize and sha(old)==oldh and sha(b)==r["partial_binary_sha256"] and len(b)==r["partial_binary_bytes"],"actual prior/new identity")
            a=macho(old);m=macho(b)
            require(a==m and len(m["exports"])==475 and required<=set(m["exports"]),"public/export ABI drift")
            ae=extras(old,"@rpath/Flutter.framework/Flutter");me=extras(b,"@rpath/Flutter.framework/Flutter")
            for k in ("install_name","platform","minimum","loads","rpaths","imports","application_extension_safe"):
                require(ae[k]==me[k],"provider/load contract changed "+k)
            require(len(me["imports"])==973 and len(me["loads"])==39,"provider cardinality")
            require(selector_strings(old,6)==selector_strings(b,6),"ObjC selector drift")
            expected={}
            for stem,e in selected.items():
                expected[f"_impeller_{stem}_shaders_data"]=e["new_payload_bytes"];expected[f"_impeller_{stem}_shaders_length"]=8
            syms=read_symbols(b,6,expected)
            linked={}
            for stem,e in selected.items():
                data=f"_impeller_{stem}_shaders_data";length=f"_impeller_{stem}_shaders_length"
                blob=get_contents(b,syms[data]);require(sha(blob)==e["new_payload_sha256"] and b.count(blob)==1,"exact linked corrected payload")
                require(struct.unpack("<Q",get_contents(b,syms[length]))==(e["new_payload_bytes"],),"actual linked 64-bit length")
                oldpos=old.find(b"MTLB\x01\x00\x02\x00\x02\x00")
                original=g["stored"][e["old_native"]].read_bytes();olddata=get_contents(original,e["old_symbols"][data])
                require(sha(olddata)==e["old_payload_sha256"] and old.count(olddata)==1 and olddata not in b,"old data retained")
                rebuilt,rows=corrected(olddata);require(blob==rebuilt and len(parse(blob))==e["entries"],"independent final MTLB parsing")
                linked[stem]={"payload":syms[data],"length":syms[length],"entries":e["entries"],"inclusive_metadata_records":2*e["entries"],"air_and_metadata_body_unchanged":True}
            actual[label]={"sha256":sha(b),"bytes":len(b),"prior_sha256":oldh,"public_exports":57,"all_exports":475,"ordinary_imports":973,"dylib_loads":39,"actual_provider_contract_equal":True,"all_objc_selectors_equal":True,"linked_shaders":linked,"physical_device_verified":False}
    require(len(actual)==2,"missing native or mixed profile")
    result={"engine":"95122026668d749d712dbdb069255e7385e5029f","prior_run":V3RUN,"same_mac_translation_object":g["translation_h"],"selected_slots":3073,"original_canonical_targets":3035,"actual":actual,"shader_data_native_both_profiles":True,"raw_only_other_slots_unchanged":True,"metadata_records":128,"known_PRODUCT_mode_mismatch_unmodified":True,"physical_device_verified":False,"no_new_framework_release":True}
    g["write"](out/"final-framing-strict-gate.json",result);g["write"](g["candidate_dir"]/"final-framing-strict-gate.json",result)
    g["summary"]["metal_framing_gate"]=result;g["write"](out/"strict-partial-summary.json",g["summary"]);g["write"](out/"verified-artifact-inputs.json",g["inputs"]);g["write"](out/"verified-artifact-replay-sources.json",g["replay"].sources)
    print("HYBRID_V3_FRAMING_STRICT_FINAL_GATE",json.dumps(actual),flush=True)
