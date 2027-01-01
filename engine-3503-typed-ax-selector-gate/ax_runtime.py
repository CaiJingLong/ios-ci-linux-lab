"""Actual selected AX replacement and post-link previous-v2 comparison.
No source or provider synthesis, no SDK files, no claim physical runtime."""
import hashlib,json,pathlib,struct,zipfile,re
from prior_assemble import macho,require
P=pathlib.Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
BAD="onOffSwitchLabelsStatusDidChangeNotification"
GOOD="onOffSwitchLabelsDidChangeNotification"
OLD="a869236833feffc6779efac04209687464dcdab015e4d6b8c7d43cf992a3e3a7"
AX="obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/AccessibilityFeatures.o"
V2RUN=53089469051
V2HEAD="ff420422ae830367659a6ab671cdd1c9bf9fab9c"
V2DIAG=(18380454553,"5bf310459ebb3cb530f7ff596515c804e890f58f95f88d6059154892f245be70",4384607)
V2CAND=(18380733918,"7bf1a382d19fe645082cde96e0a136c4efaadb8bea6ec5e6d1348d2e767c9e91",12126338)
OLD_BIN={"native-batched-source-profile":(18927968,"f6804fd5cd6bf89d0d3d89d68f9862eeede2a773e5dd4a64368a93d406575901"),
"raw-ir-batched-source-profile":(18881528,"a7695fc2d035c63f936609b28cc5e7f1e072daefa9850bc61f32cb1f8491b90a")}
SHADERS=[
 ("entity",18381960308,499390,"1f2b6c9c1418a72a9496d606b9b44faff06efd6a7ef8b157bcd2af6dee4fe49c",18331725750,578187,"b03a11db7256cdaeee19bd1b2c545e2a5708d05a44ac27811cd80210f5d5c8ea","cb4bb00d396a30611975994ba39786e34d9fd38a9e7abba44aacce0f36169f6e",225121),
 ("modern",18381002926,134446,"1520da679aac4d79775fea60153e8bdc3c588451316ceb06acb5db6a43df8cbd",18330114286,145025,"db34ec2dcb2f61ee58b29a36c2fd95752c354549f9e482a9f0800d1cc118ba2b","043eaa2fc5a448b419d3777048ca2798c883af3d266977321a80040ff6262c1d",30958),
 ("framebuffer_blend",18380979767,81007,"68665e401e3a8da2a52c00b4264a051b537c35796c0620a4cd522b9ea7719be6",18331250033,81166,"f6a2d4ad4063004f17c095f7295e5ec3f8d33e24f103cacdf54fbc415c1fc5ea","245eb3460b96297b5557ac662f88021cfbcf0e1cb370f9963ef2b1bfe1b9631f",10996)]
def selector_strings(b,filetype):
    require(struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==filetype,"actual ARM64 filetype")
    n,sz=struct.unpack_from("<II",b,16);off=32;seen=set();plats=[]
    for _ in range(n):
        c,s=struct.unpack_from("<II",b,off);require(s>=8 and off+s<=32+sz<=len(b),"bad load command")
        if c==0x32:plats.append(struct.unpack_from("<II",b,off+8))
        if c==0x19:
            nsects=struct.unpack_from("<I",b,off+64)[0]
            require(72+80*nsects<=s,"bad Mach-O section table")
            for i in range(nsects):
                k=off+72+80*i;sn=b[k:k+16].split(b"\0")[0]
                if sn!=b"__objc_methname":continue
                size,fileoff=struct.unpack_from("<QI",b,k+40)
                require(fileoff+size<=len(b),"bad selector section")
                seen.update(x.decode("utf-8","replace") for x in b[fileoff:fileoff+size].split(b"\0") if x)
        off+=s
    require(plats==[(2,0xf0000)] and off==32+sz and seen,"selector/device platform missing")
    return seen
def open_exact(g,aid,digest,size,run=None,head=None):
    path=g["fetch"](aid,digest,size,run,head)
    require(path.stat().st_size==size and sha(path.read_bytes())==digest,"exact replay ZIP SHA/size")
    z=zipfile.ZipFile(path)
    require(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),"replay ZIP CRC/duplicate")
    return z
def apply(g):
    pin=json.loads((P/"ax-pin.json").read_text())
    require(pin["prior_artifact"]==18333632746 and pin["prior_native_sha256"]==OLD and pin["target"]==AX,"not the exact v2 selected object")
    require(g["batch_add"][AX]==OLD and AX not in g["batch_raw"],"prior AX selected slot differs")
    old=g["stored"][OLD].read_bytes()
    require(sha(old)==OLD and BAD in selector_strings(old,1) and GOOD not in selector_strings(old,1),"prior actual AX selector")
    with open_exact(g,pin["artifact_id"],pin["zip_sha256"],pin["zip_bytes"],pin["run_id"],pin["head_sha"]) as z:
        raw=z.read(pin["manifest"]);require(sha(raw)==pin["manifest_sha256"],"corrected manifest pin")
        m=json.loads(raw);new=z.read(pin["member"])
        require(len(new)==pin["native_bytes"] and sha(new)==pin["native_sha256"],"corrected actual object SHA/size")
        require(m["selected_previous_artifact"]==18333632746 and m["selected_previous_native_sha256"]==OLD and m["selected_actual_all_defined_and_undefined_strengths_unchanged"] and m["selector_only_diff"] and m["generated_header_consumer_byte_identical"] and m["native_verified"] and m["canonical_credit"]==0 and m["source_pin"]=="95122026668d749d712dbdb069255e7385e5029f" and m["source_blob"]=="de21e82711472d4a568c82cdbfef141b84786774" and m["mapping"]==g["ax_mapping"] and m["official_imports"]==g["ax_evidence"]["source_and_abi_evidence"]["official_imports"],"exact corrected source profile manifest")
        with open_exact(g,18333632746,"25a38764362be94e635746eca6b09d9a5994bdeed7f10f749c915b770bf3b847",39973,52975498580,"14f88997d3440f65e75f5daeef1ca594188e6466") as prior:
            for f,count in [("FlutterAccessibilityFeatures.h",1),("FlutterAccessibilityFeatures.m",2),("PublicAccessibilityImports.h",0)]:
                src=prior.read(f);require(src.count(BAD.encode())==count and src.replace(BAD.encode(),GOOD.encode())==z.read(f),"source differs beyond selector: "+f)
        x=z.read("ax-generated-header-abi.o");y=z.read("ax-port-header-abi.o")
        require(x==y and sha(x)==m["generated_header_actual_consumer_sha256"] and len(x)==m["generated_header_actual_consumer_bytes"],"actual generated header ABI consumer difference")
        # The producer is separately audited. Exact header/body/IR bytes are retained in its pinned manifest/artifact.
        for name,digest in pin.get("evidence_member_sha256",{}).items():
            require(sha(z.read(name))==digest,"corrected support receipt differs")
        od,ou=g["translation_raw_nlist"](old);nd,nu=g["translation_raw_nlist"](new)
        require(od==nd and ou==nu,"unexpected native definition/import reference-strength delta")
        names=set(g["ax_mapping"].values())|{"_AXPrefersNonBlinkingTextInsertionIndicatorDidChangeNotification"};require(names<=set(nu) and all(nu[n]["weak_ref"] for n in names),"observed Swift weak getter ABI drift")
        prev=selector_strings(old,1);corrected=selector_strings(new,1)
        require(corrected-prev=={GOOD} and prev-corrected=={BAD},"actual ObjC selector section delta not isolated")
        h=pin["native_sha256"]
        g["save"](h,new,pin["artifact_id"],pin["member"],"native")
        require(g["nit"](h,"--defined-only")==g["nit"](OLD,"--defined-only") and g["nit"](h,"--undefined-only")==g["nit"](OLD,"--undefined-only"),"llvm native symbols changed")
        g["batch_add"][AX]=h
        e={"target":AX,"native":h,"replaces":OLD,"artifact":pin["artifact_id"],"canonical_original":False,"canonical_credit":0,"source_profile_selector_correction_only":True,"native_both_profiles":True,"actual_removed_selector":BAD,"actual_added_selector":GOOD,"actual_native_nlist_definitions_equal":True,"actual_native_nlist_imports_equal":True,"observed_weak_swift_getters":sorted(names),"producer_manifest_sha256":sha(raw),"producer_manifest":m}
        g["batch_variants"].append(e)
        g["ax_selector_evidence"]=e
        g["write"](g["OUT"]/"actual-selected-ax-selector-only-replacement.json",e)
    require(AX not in g["batch_raw"],"unexpected AX raw substitution")
    print("AX_EXACT_SELECTED_PROFILE_CORRECTED",json.dumps({k:v for k,v in e.items() if k!="producer_manifest"}),flush=True)
def extras(b,expected_id,allowed_local=()):
 # Inspect actual two-level imports, including reference strength and load commands.
 require(struct.unpack_from("<IIII",b)==(0xfeedfacf,0x0100000c,struct.unpack_from("<I",b,8)[0],6),"expected ARM64 dylib")
 n,sz,flags=struct.unpack_from("<III",b,16);require(flags&0x80 and not flags&0x100,"flat namespace")
 off=32;idname=[];loads=[];rpaths=[];vers=[];sym=None;chain=None;code_signature=[]
 for _ in range(n):
  c,s=struct.unpack_from("<II",b,off);require(s>=8 and off+s<=32+sz,"bad load command")
  if c in (0xd,0xc,0x80000018,0x8000001f,0x80000023,0x20,0x8000001c):
   q=struct.unpack_from("<I",b,off+8)[0];end=b.find(b"\0",off+q,off+s);require(0<q<s and end>=off+q,"bad dylib/rpath")
   name=b[off+q:end].decode()
   if c==0xd:idname.append(name)
   elif c==0x8000001c:rpaths.append(name)
   else:loads.append({"install_name":name,"load_command":hex(c),"weak_load":c==0x80000018})
  elif c==0x32:vers.append(struct.unpack_from("<II",b,off+8))
  elif c==2:sym=struct.unpack_from("<IIII",b,off+8)
  elif c==0x80000034:chain=struct.unpack_from("<II",b,off+8)
  elif c==0x1d:code_signature.append(list(struct.unpack_from("<II",b,off+8)))
  off+=s
 require(idname==[expected_id] and vers==[(2,0xf0000)],"install name or minOS mismatch")
 require(all(x["install_name"].startswith(("/System/Library/Frameworks/","/usr/lib/")) or x["install_name"] in allowed_local for x in loads),"unexpected load provider")
 require(not rpaths,"unexpected embedded rpath")
 imports={}
 def add(name,ordinal,weak,source):
  require(1<=ordinal<=len(loads),"nonordinary ordinal "+name)
  v={"provider":loads[ordinal-1]["install_name"],"weak":bool(weak)}
  if name not in imports: imports[name]={**v,"observations":[]}
  require(imports[name]["provider"]==v["provider"] and imports[name]["weak"]==v["weak"],"import strength/provider disagreement "+name)
  imports[name]["observations"].append(source)
 if sym:
  so,ns,st,ss=sym
  for i in range(ns):
   ix,t,sect,desc,val=struct.unpack_from("<IBBHQ",b,so+16*i)
   if (t&0xe)==0 and t&1 and not t&0xe0:
    end=b.find(b"\0",st+ix,st+ss);require(end>=st+ix,"bad symbol")
    add(b[st+ix:end].decode(),desc>>8,desc&0x40,"nlist")
 if chain:
  o,z=chain;v,starts,io,sy,nimp,fmt,sfmt=struct.unpack_from("<IIIIIII",b,o)
  require(v==0 and sfmt==0 and fmt in (1,2,3),"unsupported chained imports")
  for i in range(nimp):
   if fmt in (1,2):
    packed=struct.unpack_from("<I",b,o+io+i*(4 if fmt==1 else 8))[0];ordinal=packed&255;weak=(packed>>8)&1;nameoff=packed>>9
    if ordinal&128:ordinal-=256
   else:
    packed=struct.unpack_from("<Q",b,o+io+i*16)[0];ordinal=packed&65535;weak=(packed>>16)&1;nameoff=packed>>32
    if ordinal&32768:ordinal-=65536
   begin=o+sy+nameoff;end=b.find(b"\0",begin,o+z);require(end>=begin,"bad chained name")
   add(b[begin:end].decode(),ordinal,weak,"chained-fixups")
 require(imports,"no actual import evidence")
 return {"install_name":expected_id,"platform":2,"minimum":"15.0","loads":loads,"rpaths":rpaths,"imports":imports,"code_signature_load_commands":code_signature,"application_extension_safe":bool(flags&0x02000000)}

def audit(g):
    out=g["OUT"]; e=g["ax_selector_evidence"];newhash=e["native"]
    with open_exact(g,*V2DIAG,V2RUN,V2HEAD) as d,open_exact(g,*V2CAND,V2RUN,V2HEAD) as c:
        for name in ("selected-inputs.json","actual-generated-shader-payload-variants.json","hybrid-translation-source-object-evidence.json","actual-batch-undefined-names.json","corrected-selected-slot-evidence.json","actual-accessibility-observed-swift-sourceport.json"):
            require((out/name).read_bytes()==d.read(name),"unrelated prior v2 selection/evidence changed: "+name)
        oldbatch=json.loads(d.read("batch-variant-inputs.json"));batch=json.loads((out/"batch-variant-inputs.json").read_text())
        rows=[r for r in batch["new_variants"] if r.get("source_profile_selector_correction_only") is True]
        require(rows==[e],"not exactly one corrected slot row")
        batch["new_variants"]=[r for r in batch["new_variants"] if r not in rows]
        require(batch==oldbatch,"other v2 candidate rows changed")
        def normalized(v):
            if isinstance(v,dict):return {k:normalized(x) for k,x in v.items()}
            if isinstance(v,list):return [normalized(x) for x in v]
            return OLD if isinstance(v,str) and v==newhash else v
        pnew=json.loads((out/"independent-provider-link-interfaces.json").read_text())
        pold=json.loads(d.read("independent-provider-link-interfaces.json"))
        require(normalized(pnew)==pold,"provider requirements or evidence changed except actual selected AX native SHA")
        package=open_exact(g,18335261027,"5077d775c4eb3ca6766b4112e82963185044b5ef3a9f50507d6c5a184a5802dc",526449,52977216181,"0e1c31d823a3dc98d2d09859b09236aa619cce5d")
        pm=package.read("manifest.json");require(sha(pm)=="145736911d7a32b1afc98bd61935e54cf81c102db3d3c50ea3d07ffb66ab3031","required public ABI manifest")
        required=set(json.loads(pm)["required_public_export_symbols"]);require(len(required)==57,"public ABI count")
        groups={}
        for stem,aid,size,h,oldaid,oldsize,oldh,gh,glen in SHADERS:
            with open_exact(g,aid,h,size) as z,open_exact(g,oldaid,oldh,oldsize) as prev:
                k=f"generated/{stem}.metallib";data=z.read(k);older=prev.read(k)
                require(sha(data)==gh and len(data)==glen and data!=older,"typed shader artifact identity")
                groups[stem]=(data,older,gh)
        prior_reports=json.loads(c.read("receipt.json"))["reports"]
        reports=g["reports"];actual={}
        for r in reports:
            label=r["profile"];prior=next(x for x in prior_reports if x["profile"]==label)
            require(r["exit"]==r["undefined_diagnostic_names"]==r["duplicate_diagnostic_names"]==0 and r["other_errors"]==[] and r["partial_binary_retained"],"actual strict link failed")
            b=(g["candidate_dir"]/r["partial_binary_retention_name"]).read_bytes()
            old=c.read(prior["partial_binary_retention_name"]);sz,h=OLD_BIN[label]
            require(len(old)==sz and sha(old)==h and sha(b)==r["partial_binary_sha256"] and len(b)==r["partial_binary_bytes"],"actual linked old/new candidate identity")
            require(sha(b)!=h,"selector correction did not change resulting linked bytes")
            prev=macho(old);now=macho(b)
            require(prev==now and len(now["exports"])==475 and required<=set(now["exports"]),"unexpected actual exported/imported ABI change")
            old_extra=extras(old,"@rpath/Flutter.framework/Flutter");new_extra=extras(b,"@rpath/Flutter.framework/Flutter")
            for k in ("install_name","platform","minimum","loads","rpaths","imports","application_extension_safe"):
                require(old_extra[k]==new_extra[k],"actual provider/strength/loads change "+k)
            require(len(new_extra["imports"])==973 and len(new_extra["loads"])==39,"v2 provider cardinality changed")
            oldsel=selector_strings(old,6);newsel=selector_strings(b,6)
            require(oldsel-newsel=={BAD} and newsel-oldsel=={GOOD},"final linked ObjC selector delta not exactly isolated")
            weak=set(g["ax_mapping"].values())|{"_AXPrefersNonBlinkingTextInsertionIndicatorDidChangeNotification"}
            require(all(new_extra["imports"][n]["weak"] for n in weak),"linked weak Swift getter strength changed")
            require(all(v["weak"] for n,v in new_extra["imports"].items() if v["provider"].endswith("/_Translation_SwiftUI")),"Translation weak provider strength")
            shaders={}
            for stem,(data,older,gh) in groups.items():
                require(old.count(data)==b.count(data)==1 and older not in old and older not in b,"typed shader payload changed")
                shaders[stem]={"sha256":gh,"bytes":len(data),"offset":b.find(data),"previous_offset":old.find(data)}
            actual[label]={"sha256":sha(b),"bytes":len(b),"prior_sha256":h,"public_exports":57,"all_exports":475,"ordinary_imports":973,"dylib_loads":39,"actual_provider_contract_equal":True,"selector_removed":BAD,"selector_added":GOOD,"typed_shader_payloads":shaders,"physical_device_verified":False}
        require(len(actual)==2,"missing native or mixed-LTO profile")
        x={"engine":"95122026668d749d712dbdb069255e7385e5029f","prior_typed_strict_run":V2RUN,"prior_candidate_artifact":V2CAND[0],"prior_diagnostic_artifact":V2DIAG[0],"selected_ax_correction":e,"prior_exact_v2_batch_rows_unchanged":True,"same_mac_translation_object":g["translation_h"],"canonical_original_targets":3035,"selected_target_slots":3073,"actual":actual,"sdk_runtime_verified":False,"framework_created":False}
        require(g["translation_h"]=="99f3ecd5375de6f7b940f18592975793c56817e11f0838645fe55fa260c09229" and g["latest_canonical"]==3035 and 3017+len(g["batch_add"])==3073,"prior baseline identity")
        g["write"](out/"typed-v2-ax-selector-final-gate.json",x)
        g["write"](g["candidate_dir"]/"ax-selector-replay-gate.json",x)
        g["summary"]["ax_selector_correction_gate"]=x
        g["summary"]["artifact_read_bytes"]=g["replay"].downloaded
        g["write"](out/"strict-partial-summary.json",g["summary"])
        g["write"](out/"verified-artifact-inputs.json",g["inputs"])
        g["write"](out/"verified-artifact-replay-sources.json",g["replay"].sources)
        print("TYPED_V2_AX_FINAL_GATE",json.dumps(actual),flush=True)
