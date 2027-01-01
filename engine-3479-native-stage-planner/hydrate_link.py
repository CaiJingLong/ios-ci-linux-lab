#!/usr/bin/env python3
"""Hydrate actual verified old inputs once, then execute fail-closed native diagnostics."""
import argparse, collections, contextlib, gzip, hashlib, json, os, pathlib, shutil, subprocess, tempfile
import planner as p
import admission as a
import strict_native as s
import checkpoint_adapter as c
import strict_execute as e
import stage_snapshot as snapshot

REPO="CaiJingLong/ios-ci-linux-lab"
GRAPH={"artifact_id":p.GRAPH_ARTIFACT,"zip_bytes":707975,"zip_sha256":"5708e18ade9d45dad911082521e3e2fc838a7766d9c77b837a7763b86f5f395e","expires_at":None}
BASE={"artifact_id":p.BASE_ARTIFACT,"zip_bytes":1734705,"zip_sha256":"2f3e512823409da928ea129e5203d1f43afe49598abdb0dbfd2e5ca823318a5a","expires_at":None}
CHECKPOINT_BLOB="c6b074705c71627a910d55df22885b3db2d2566c"
ALTERNATES_BLOB="69b1fb2fb0593c09e139cbdd7d2a0de3c86ce49e"
COMPUTE_LOCK_BLOB="016a3b489c6202edefd38cc42ab058a44063c028"
COMPUTE_MANIFEST_SHA="770e97b98bc10e5f12fad89137374b13234aad4217ade842a948cf6fa082331b"
COMPUTE_SOURCE_ADMISSION_SHA="5939ba2e4ddd17fb91f57134ddc2e8830b1279fe7302ea06269ff5d91afe36e4"
# Producer rows from these exact three batches predate canonical_eligible.
# Their pinned summary explicitly declares compatibility-header profile, and
# every selected actual row says modified_header_profile=true. The compact
# receipt expressly denies canonical credit. This is a conservative schema
# translation only; no producer flag is fabricated in artifact bytes.
COMPACT_MISSING_CANONICAL={
18412611795:("247bfaf68d432d5b6ff98a592307715225e99d71f2144281db0df3cf73c90261","35fb63adf07e1d56eb0dd969099911ce4d5d00e2b478f88ebfecdcafd462d303",25),
18413880256:("f2f7f8ea7b4624aa200c8b5657afff90d491a8e1bc24a98e56c18f6c0f8f3dbe","9f9aa7d72d0ece4f052fa425087e0e61498e04016d3d7fcb3037e833cf08c35d",54),
18413885883:("7be5dcf605b86d2e1a27799bae0e97b5a1e9d2eb2b17f3e693415970e0e85155","a86e34bbc5a4a6a86be4233eee973bb08966b4b1f6cf8925f3cad4d18e917d9f",4)}
COMPACT_CONSERVATIVE_CREDIT="Retained exact target-slot identity under actual modified Linux profile; not canonical SDK/native Swift or strict-link success"
HERE=pathlib.Path(__file__).resolve().parent
def require(ok,msg):s.require(ok,msg)
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()

class GithubArtifacts:
    """Private temporary files, fixed repository, no shell, no remote mutation."""
    def __init__(self,scratch):
        self.scratch=pathlib.Path(scratch)
        require(bool(os.environ.get("GH_TOKEN")),"runner GH_TOKEN missing")
        self.requests=0;self.bytes=0
    def fetch(self,endpoint,destination):
        # Runner ephemeral GH_TOKEN, no login, no token persistence or token in argv.
        with pathlib.Path(destination).open("xb") as f:
            subprocess.run(["gh","api","--method","GET",endpoint],stdout=f,stderr=subprocess.PIPE,check=True,timeout=630)
    @contextlib.contextmanager
    def __call__(self,expected):
        aid=p.positive(expected["artifact_id"],"artifact ID")
        endpoint="repos/"+REPO+"/actions/artifacts/"+str(aid)
        with tempfile.TemporaryDirectory(prefix="artifact-"+str(aid)+"-",dir=self.scratch) as td:
            root=pathlib.Path(td);meta=root/"metadata.json";f=root/"artifact.zip"
            self.fetch(endpoint,meta)
            m=p.json_data(meta.read_bytes());a.validate_meta(m,expected)
            self.fetch(endpoint+"/zip",f)
            self.requests+=1;self.bytes+=f.stat().st_size
            yield f,m

@contextlib.contextmanager
def checked(provider,expected):
    with provider(expected) as (f,meta):
        with a.verified_zip(f,meta,expected) as (z,names):yield z,names

def metadata(provider,checkpoint):
    with checked(provider,GRAPH) as (z,n):
        files={k:a.read_small(z,k) for k in p.GRAPH_HASHES}
        graph=p.parse_graph(files);command=files["link-command.txt"]
    s.exact_graph(graph)
    with checked(provider,BASE) as (z,n):
        files={k:a.read_small(z,k) for k in p.BASE_HASHES}
        catalog=p.base_catalog(files,graph)
        base_rows={r["target"]:r for r in p.json_data(files["ordered-target-ledger.json"])}
    for d in p.json_data((HERE/"known_receipts.json").read_bytes()):
        expected=p.zip_record(d)
        with checked(provider,expected) as (z,n):
            raw=a.read_small(z,d["manifest"]);summary=a.read_small(z,d["summary"])
            lock={k:d[k] for k in ("artifact_id","zip_bytes","zip_sha256")}
            lock.update(manifest_sha256=p.sha(raw),summary_sha256=p.sha(summary))
            p.latest_catalog_add(catalog,graph,d,raw,summary,lock)
    idx_raw=(checkpoint/"index.json").read_bytes()
    alt_raw=(checkpoint/"selected-alternatives.json").read_bytes()
    require(blob(idx_raw)==CHECKPOINT_BLOB and blob(alt_raw)==ALTERNATES_BLOB,"exact final checkpoint/alternate lock mismatch")
    compute_raw=(checkpoint/"test-only-compute.json").read_bytes()
    require(blob(compute_raw)==COMPUTE_LOCK_BLOB,"separate exact test-only compute lock mismatch")
    compute=p.json_data(compute_raw)
    require(all(compute[k]==v for k,v in c.COMPUTE.items()) and compute["canonical_credit"]==0 and compute["unique_original_slot_credit"]==0,"compute lock descriptor mismatch")
    idx=p.json_data(idx_raw);alt=p.json_data(alt_raw)
    require(idx["unique_total"]==3057 and idx["new_unique_slots"]==328 and len(idx["files"])==18,"wrong final checkpoint totals")
    compressed={f["path"]:(checkpoint/p.path(f["path"])).read_bytes() for f in idx["files"]}
    plan,selections=c.build_checkpoint(graph,catalog,base_rows,idx,compressed)
    selected={r["target"]:catalog[r["target"]][r["candidate_id"]] for r in selections}
    require(len(selected)==3057 and all(selected[t]["artifact"]["artifact_id"]==18413861245 for t in c.REPLACEMENTS),"four ABI replacements not explicitly selected")
    # Full compact rows retained independently from live producer proof, never trust a receipt-only count.
    compact={}
    for f in idx["files"]:
        rec=c.checked_compact(f,compressed[f["path"]])
        if f["artifact_id"] in COMPACT_MISSING_CANONICAL:
            require(rec["profile_credit"]==COMPACT_CONSERVATIVE_CREDIT,"compact classification does not explicitly deny canonical credit")
        for row in rec["rows"]:
            require(row["target"] not in compact,"duplicate compact receipt")
            compact[row["target"]]=row
    require(alt["schema"]=="old-flutter-engine-selected-swift-alternatives-v1" and alt["engine"]==p.ENGINE
            and len(alt["slots"])==9 and len(alt["selected_shader_production_alternatives"])==3
            and alt["compute_test_only_excluded"] is True,"unexpected final alternates")
    alternate_targets=[x["target"] for x in alt["slots"]+alt["selected_shader_production_alternatives"]]+[c.COMPUTE["target"]]
    require(len(set(alternate_targets))==13 and not (set(selected)&set(alternate_targets))
            and set(selected)|set(alternate_targets)==set(graph["flat"]),"unrepresented or overlapping old graph slots")
    return graph,command,plan,selected,compact,base_rows,alt

def check_driver(actual,g,t):
    old=actual["historical_driver"];new=actual["actual_driver"]
    require(old==g["commands"][t] and actual["path_only_rebase"] is True,"compact actual old driver mismatch: "+t)
    prefix="/home/runner/work/_temp/engine-3479-pure-linux"
    require(old[0].startswith(prefix+"/"),"original driver prefix")
    suffix=old[0][len(prefix):]
    require(new[0].endswith(suffix),"actual driver suffix mismatch")
    new_prefix=new[0][:-len(suffix)]
    require(bool(new_prefix) and new==[v.replace(prefix,new_prefix) for v in old],"actual compact driver beyond path rebase")
    return p.sha(json.dumps(old,separators=(",",":")).encode()),p.sha(json.dumps(new,separators=(",",":")).encode())

def full_compact(z,names,candidate,compact,g):
    t=candidate["target"];raw=a.read_small(z,candidate["manifest"])
    rows=p.json_data(raw);actual=[r for r in rows if r["target"]==t]
    require(len(actual)==1,"missing/duplicate actual compact target "+t)
    actual=actual[0]
    require(all(actual.get(k)==v for k,v in compact[t].items()),"actual compact row differs from independent receipt "+t)
    hd,dd=check_driver(actual,g,t)
    stem=candidate["manifest"].removesuffix("-provenance.json")
    full_summary=stem+"-summary.json"
    require(full_summary in names,"missing actual compact full summary "+full_summary)
    smr=a.read_small(z,full_summary);sm=p.json_data(smr)
    require(sm["engine"]==p.ENGINE and sm["graph_artifact_id"]==p.GRAPH_ARTIFACT and sm["compiler_revision"]==s.CLANG_REV
            and sm["compiler_bin_sha256"]==s.CLANG_BIN and sm["all_inner_members_roundtrip_verified"] is True
            and sm["payload_layout"]=="tar.zst","actual packed producer summary mismatch")
    packed=p.pack_info({"container_sha256":sm["packed_payload_sha256"],"tar_sha256":sm["inner_tar_sha256"],
                        "packed_payload_bytes":sm["packed_payload_bytes"],"packed_members":sm["packed_members"]})
    result={**candidate,"source_schema":"compact","packed":packed,"manifest_sha256":p.sha(raw),
            "summary_member":full_summary,"summary_sha256":p.sha(smr),
            "historical_driver_sha256":hd,"actual_driver_sha256":dd}
    aid=candidate["artifact"]["artifact_id"]
    if aid in COMPACT_MISSING_CANONICAL:
        mh,sh,count=COMPACT_MISSING_CANONICAL[aid]
        require(p.sha(raw)==mh and p.sha(smr)==sh and "canonical_eligible" not in actual
                and actual["modified_header_profile"] is True and compact[t]["modified_header_profile"] is True
                and candidate["canonical_eligible"] is False and candidate["profile"]=="source-header-profile-compact"
                and sm["source_changed"] is False and sm["profile"]=="exact source/driver under public source-backed compatibility declarations; no licensed SDK"
                and sm["actual_system_framework_link"] is False and sm["device_runtime_verified"] is False,
                "missing canonical field without exact verified conservative evidence: "+t)
        result["conservative_missing_canonical_field"]={"artifact_id":aid,"manifest_sha256":mh,"summary_sha256":sh,"expected_rows":count,"canonical_credit":0}
    return result

def verify_candidate_manifest(z,cand,cache):
    adapter=cand.get("conservative_missing_canonical_field")
    if adapter is not None and cand["manifest"] not in cache:
        raw=a.read_small(z,cand["manifest"]);rows=p.json_data(raw)
        require(p.sha(raw)==adapter["manifest_sha256"] and isinstance(rows,list),"conservative manifest lock changed")
        indexed={};count=0
        for row in rows:
            t=p.path(row["target"],target=True);require(t not in indexed,"duplicate actual compact producer row")
            if row["status"]=="verified-native-and-raw":
                require("canonical_eligible" not in row and row["modified_header_profile"] is True,"canonical omission not exact producer schema")
                # Retain original bytes as the verified manifest; classify only
                # this reviewed row noncanonical in the transient check view.
                indexed[t]={**row,"canonical_eligible":False};count+=1
            else:indexed[t]=row
        require(count==adapter["expected_rows"],"conservative classification count differs")
        cache[cand["manifest"]]=(raw,False,indexed)
    a.verify_manifest(z,cand,cache)

def verify_replacement(z,candidate,compact,base_rows,g):
    t=candidate["target"];actual=p.json_data(a.read_small(z,candidate["manifest"]))
    require(len(actual)==1 and actual[0]["target"]==t
            and all(actual[0].get(k)==v for k,v in compact[t].items()),"C ABI actual replacement row mismatch")
    require(p.json_data(a.read_small(z,candidate["prior_manifest"]))==base_rows[t],"C ABI prior base row mismatch")
    check_driver(actual[0],g,t)
    bad=candidate["removed_undefined"];good=candidate["added_undefined"]
    require(actual[0]["removed_undefined"]==bad and actual[0]["added_undefined"]==good
            and actual[0]["removed_defined"]==actual[0]["added_defined"]==[],"actual C ABI delta mismatch")

# The normalized v7 ledger uses generated_header_sha256; the actual
# reflection producer used header_sha256. Exact artifact-specific adapter only.
REFLECTION_ID=18381154360
REFLECTION_MANIFEST_SHA="257a1b31e21b686f24bc9d35e22de438184ce7324bd865f5a080ffd5a9ccac5f"
REFLECTION_INPUT_SHA="448d896f0749f0c18f7f398e9b84fba55a4da8f10cfde78df481a63a1895f81f"
REFLECTION_GENERATOR={"artifact_id":18379513942,"zip_bytes":686335,"zip_sha256":"095f8916b6df9979df5f238c8402573daa7557f642fb0edaf6654643c1d85aba","expires_at":None}
def reflection_manifest_adapter(provider,z,candidates,g,base_rows):
    raw=a.read_small(z,"reflection-native-provenance.json")
    inp=a.read_small(z,"generated-reflection-inputs.json")
    require(p.sha(raw)==REFLECTION_MANIFEST_SHA and p.sha(inp)==REFLECTION_INPUT_SHA,"reflection exact producer/input manifest lock mismatch")
    rows=p.json_data(raw);meta=p.json_data(inp)
    actual={r["target"]:r for r in rows};inputs={r["source_path"]:r for r in meta["rows"]}
    require(len(candidates)==len(rows)==len(actual)==len(inputs)==68
            and set(actual)=={c["target"] for c in candidates}
            and meta["engine"]==p.ENGINE and meta["graph_artifact_id"]==p.GRAPH_ARTIFACT
            and meta["generator_artifact_id"]==REFLECTION_GENERATOR["artifact_id"]
            and meta["restored_count"]==136 and meta["all_six_outputs_verified_per_action"] is True
            and meta["actual_mtlb_generated"] is False,"reflection producer/generator scope mismatch")
    with checked(provider,REFLECTION_GENERATOR) as (gen,_):
        for cand in candidates:
            t=cand["target"];r=actual[t];b=base_rows[t];i=inputs[r["source"]]
            require(cand["source_schema"]=="v7" and cand["profile"]=="original-generated"
                    and cand["artifact"]["artifact_id"]==REFLECTION_ID and cand["manifest_artifact"]["artifact_id"]==REFLECTION_ID
                    and cand["manifest"]=="reflection-native-provenance.json","reflection normalization cannot apply elsewhere")
            require("generated_header_sha256" not in r and r["header_sha256"]==cand["generated_header_sha256"]==b["generated_header_sha256"]==i["header_sha256"]
                    and r["generator_artifact_id"]==b["generator_artifact_id"]==REFLECTION_GENERATOR["artifact_id"]
                    and r["source_sha256"]==cand["source_sha256"]==i["source_sha256"]
                    and r["header"]==i["header_path"] and r["historical_driver"]==r["actual_driver"]==g["commands"][t]
                    and g["commands"][t][g["commands"][t].index("-c")+1]==r["source"],
                    "reflection field alias is not independently verified: "+t)
            for kind in ("source","header"):
                raw_member=a.read_small(gen,"generated/"+r[kind])
                require(len(raw_member)==i[kind+"_bytes"] and p.sha(raw_member)==i[kind+"_sha256"],"actual generated reflection source/header differs: "+t)
            # Do not remove/ignore any field: verified exact schema alias is added
            # for this candidate only, then normal strict receipt checks run.
            a.compare_row({**r,"generated_header_sha256":r["header_sha256"]},cand)
    return {"producer_artifact":REFLECTION_ID,"producer_manifest_sha256":REFLECTION_MANIFEST_SHA,
            "inputs_manifest_sha256":REFLECTION_INPUT_SHA,"generator_artifact":REFLECTION_GENERATOR,
            "verified_target_count":68,"actual_generated_source_header_count":136,
            "historical_actual_driver_count":68,"normalized_field_alias":"generated_header_sha256 == actual header_sha256",
            "selected_payload_hash_checks_unchanged":True}

def payload_admission(provider,stage,scratch,g,selected,compact,base_rows):
    payload=collections.defaultdict(list);manifest=collections.defaultdict(list);artifacts={}
    for candidate in selected.values():
        ai=candidate["artifact"];mi=candidate["manifest_artifact"]
        payload[ai["artifact_id"]].append(candidate);manifest[mi["artifact_id"]].append(candidate)
        for r in (ai,mi):
            key=r["artifact_id"];require(key not in artifacts or artifacts[key]==r,"conflicting artifact metadata");artifacts[key]=r
    # Preserve raw only as hash receipts, never materialize. Actual stage bytes plus one artifact,
    # one nested Zstd and recombined archive overhead; use 2x stage bound with additional 2 GiB.
    native_bytes=sum(x["native_bytes"] for x in selected.values())
    estimate=2*native_bytes+3*max(x["zip_bytes"] for x in artifacts.values())+2*1024**3
    free=shutil.disk_usage(scratch).free
    require(free>=estimate,"insufficient disk for old actual native stage")
    print("NATIVE_STAGE_PREFLIGHT",native_bytes,estimate,free,flush=True)
    admitted={};verified_manifests=set();schema_receipts=[]
    for i,aid in enumerate(sorted(artifacts)):
        print("VERIFY_ARTIFACT",i+1,len(artifacts),aid,artifacts[aid]["zip_bytes"],flush=True)
        with checked(provider,artifacts[aid]) as (z,names):
            cache={};normalized={}
            if aid==REFLECTION_ID:
                schema_receipts.append(reflection_manifest_adapter(provider,z,manifest[aid],g,base_rows))
            for cand in manifest[aid]:
                t=cand["target"];require(t not in verified_manifests,"duplicate manifest verification")
                if cand["source_schema"]=="compact-export-provisional":
                    cand=full_compact(z,names,cand,compact,g)
                elif cand["source_schema"]=="explicit-cabi-replacement":
                    verify_replacement(z,cand,compact,base_rows,g)
                if aid!=REFLECTION_ID:verify_candidate_manifest(z,cand,cache)
                if cand.get("conservative_missing_canonical_field") and not any(rr.get("artifact_id")==aid for rr in schema_receipts):
                    schema_receipts.append(cand["conservative_missing_canonical_field"])
                    print("VERIFIED_NONCANONICAL_SCHEMA_CLASSIFICATION",aid,flush=True)
                normalized[t]=cand;verified_manifests.add(t)
            rows=[normalized.get(cand["target"],cand) for cand in payload[aid]]
            if not rows:continue
            require(len({x["payload_layout"] for x in rows})==1,"mixed artifact payload layouts")
            if rows[0]["payload_layout"]=="tar.zst":
                new=a.packed_admit(z,names,rows,stage,scratch)
            else:
                new={}
                for cand in rows:
                    t=cand["target"]
                    if cand["manifest_artifact"]["artifact_id"]!=aid:
                        a.compare_row(p.json_data(a.read_small(z,"logs/"+t+".json")),cand)
                    raw_member=cand.get("raw_member","raw/"+t)
                    if cand["raw_retained"]:
                        with z.open(raw_member) as f:
                            h,n=a.hash_copy(f,expected_bytes=cand["raw_bytes"])
                        require(h==cand["raw_sha256"],"actual raw member SHA differs "+t)
                    else:require(raw_member not in names,"native-only artifact unexpectedly includes raw")
                    with z.open(cand["native_member"]) as f:new[t]=a.admit_native(f,stage,cand)
            require(not set(new)&set(admitted),"duplicate native target")
            admitted.update(new)
    require(set(admitted)==set(selected)==verified_manifests,"payload/manifest/selection coverage mismatch")
    return admitted,sorted(set(artifacts)|{REFLECTION_GENERATOR["artifact_id"]}),{"disk_free":free,"disk_lower_bound":estimate,"verified_schema_adapters":schema_receipts}

def exact_member(z,row):
    b=a.read_small(z,row["path"])
    require(len(b)==row["bytes"] and p.sha(b)==row["sha256"],"alternate member SHA/size mismatch: "+row["path"])
    return b
def put_native(dst,b,expect):
    dst.parent.mkdir(parents=True,exist_ok=True)
    with dst.open("xb") as f:f.write(b)
    ev=a.verify_macho(dst)
    if "defined_symbols" in expect:
        ds,us=e.nlist(dst)
        require(set(ds)==set(expect["defined_symbols"]) and set(us)==set(expect["undefined_symbols"]),
                "actual alternate external D/U set differs")
    return ev

def alt_admission(provider,stage,support_dir,g,alt,admitted):
    support=[];artifacts=[]
    items=collections.defaultdict(list)
    for row in alt["slots"]:
        require(row["canonical_eligible"] is False and row["unique_original_slot_credit"]==0 and row["actual_runtime_verified"] is False,"invalid Swift alternative credit")
        items[row["artifact_id"]].append(row)
    for aid,rows in sorted(items.items()):
        first=rows[0];expected=p.zip_record({"artifact_id":aid,"zip_bytes":first["artifact_zip_bytes"],"zip_sha256":first["artifact_zip_sha256"]})
        with checked(provider,expected) as (z,names):
            for r in rows:
                require((r["artifact_zip_bytes"],r["artifact_zip_sha256"])==(expected["zip_bytes"],expected["zip_sha256"]),"alternate ZIP mismatch")
                t=r["target"];require(t not in admitted,"Swift alternate collision")
                for proof in r["evidence"]:exact_member(z,proof)
                ne=r["native"];b=exact_member(z,ne);macho=put_native(stage/t,b,ne)
                admitted[t]={"target":t,"candidate_id":str(aid)+":"+ne["sha256"]+":"+r["profile"],"native_sha256":ne["sha256"],"native_bytes":ne["bytes"],
                             "macho":macho,"profile":r["profile"],"raw_credited":False,"alternate_kind":"Swift","canonical_credit":0}
                for j,member in enumerate(r["support"]):
                    b=exact_member(z,member)
                    dest=support_dir/(str(aid)+"-"+pathlib.PurePosixPath(t).stem+"-"+str(j)+".o")
                    put_native(dest,b,member)
                    support.append((t,dest))
        artifacts.append(aid)
    for r in [*alt["selected_shader_production_alternatives"],c.COMPUTE]:
        expected=p.zip_record(r);aid=expected["artifact_id"];test=r==c.COMPUTE
        with checked(provider,expected) as (z,names):
            proof=c.shader_alternate(r,z,g,admitted,test_only=test)
            if test:
                require(proof["manifest_sha256"]==COMPUTE_MANIFEST_SHA and p.sha(a.read_small(z,"old-compute-admission.json"))==COMPUTE_SOURCE_ADMISSION_SHA,
                        "test compute proof lock mismatch")
            t=r["target"];b=a.read_small(z,proof["native_member"]);macho=put_native(stage/t,b,{})
            admitted[t]={"target":t,"candidate_id":str(aid)+":"+r["native_sha256"]+":"+proof["profile"],"native_sha256":r["native_sha256"],
                        "native_bytes":r["native_bytes"],"profile":proof["profile"],"raw_credited":False,"macho":macho,
                        "alternate_kind":"shader-test" if test else "shader-production","canonical_credit":0}
        artifacts.append(aid)
    require(len(support)==4 and len({s.file_hash(f)[0] for _,f in support})==4,"old selected support exact count/duplicates")
    positions={t:i for i,t in enumerate(g["flat"])}
    support.sort(key=lambda row:positions[row[0]])
    support=[(t+"::support:"+f.name,f) for t,f in support]
    return sorted(artifacts),support

def assembly_manifest(stage,g,admitted,artifacts,disk):
    require(set(admitted)==set(g["flat"]) and len(admitted)==3070,"full exact original graph not admitted")
    arcs=[]
    for row in g["ordered"]:
        if row["kind"]=="archive":
            arcs.append({"path":row["path"],"members":[{"target":t,"basename":pathlib.PurePosixPath(t).name,
                         "native_sha256":admitted[t]["native_sha256"],"native_bytes":admitted[t]["native_bytes"]} for t in row["members"]],
                         "reconstruct_exact_order_only":True,"archive_created":False})
    info={"engine":p.ENGINE,"graph_artifact_id":p.GRAPH_ARTIFACT,"native_payload_admission_verified":True,"native_objects_admitted":len(admitted),
          "native_bytes_admitted":sum(r["native_bytes"] for r in admitted.values()),"raw_objects_materialized":0,"raw_lto_link_verified":False,
          "original_rsp_sha256":g["rsp_sha256"],"expanded_order_sha256":g["expanded_sha256"],"verified_artifact_ids":artifacts,
          "ordered_native_receipts":[admitted[t] for t in g["flat"]],"archive_reconstruction_instructions":arcs,
          "archive_created":False,"link_permitted":False,"strict_link_verified":False,"disk_preflight":disk,
          "original_slot_physical_verified":3057,"Swift_alternate_slots":9,"production_shader_alternate_slots":3,"test_only_shader_slot":1}
    s.verify_admitted_stage(stage,g,info)
    return info

def main():
    ap=argparse.ArgumentParser()
    for key in ("checkpoint","toolchain-zip","toolchain-root","export-list","scratch","output"):
        ap.add_argument("--"+key,type=pathlib.Path,required=True)
    ap.add_argument("--execute-real-strict",action="store_true")
    ap.add_argument("--snapshot-output",type=pathlib.Path,help="optional separately retained verified native-stage snapshot (<=1 GB)")
    args=ap.parse_args()
    require(args.execute_real_strict,"explicit actual diagnostic switch required")
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    tool=s.verify_toolchain(args.toolchain_zip,args.toolchain_root)
    s.verify_export_list(args.export_list)
    with tempfile.TemporaryDirectory(prefix="old3479-actual-strict-",dir=args.scratch) as temp:
        root=pathlib.Path(temp);stage=root/"native";stage.mkdir();scratch=root/"scratch";scratch.mkdir();support_dir=root/"support";support_dir.mkdir()
        provider=GithubArtifacts(scratch)
        g,command,plan,selected,compact,base_rows,alt=metadata(provider,args.checkpoint)
        e.write_json(out/"metadata-selection.json",{"engine":p.ENGINE,"checkpoint_index_blob":CHECKPOINT_BLOB,
            "alternate_selection_blob":ALTERNATES_BLOB,"test_compute_lock_blob":COMPUTE_LOCK_BLOB,"selection_sha256":plan["explicit_selection_sha256"],
            "original_rsp_sha256":g["rsp_sha256"],"expanded_order_sha256":g["expanded_sha256"],
            "replacement_selections":plan["replacement_selections"],"native_original_slots":len(selected),
            "alternate_slots":13,"canonical_eligible":plan["selected_original_canonical_count"],"metadata_only":True})
        adm,arts,disk=payload_admission(provider,stage,scratch,g,selected,compact,base_rows)
        alt_art,support=alt_admission(provider,stage,support_dir,g,alt,adm)
        manifest=assembly_manifest(stage,g,adm,sorted(set(arts+alt_art)),disk)
        manifest["alternate_support_receipt"]=[{"identity":t,"sha256":s.file_hash(f)[0],"bytes":s.file_hash(f)[1]} for t,f in support]
        e.write_json(out/"actual-native-admission.json",manifest)
        print("ALL_NATIVE_3070_ADMITTED",manifest["native_bytes_admitted"],len(support),flush=True)
        result=e.verified_link(stage,g,manifest,tool,args.export_list,command,provider,support,out,authorized=True)
        e.write_json(out/"download-summary.json",{"actual_requests":provider.requests,"downloaded_bytes":provider.bytes,"previous_artifacts_modified":False})
        if args.snapshot_output is not None:
            # Strict results already written. Snapshot is optional; a snapshot
            # failure cannot hide or change actual linker exit status.
            try:
                saved=snapshot.create_snapshot(stage,g,manifest,tool,support,out,args.snapshot_output.resolve())
                e.write_json(out/"snapshot-status.json",{"snapshot_verified":True,**saved})
                print("STAGE_SNAPSHOT_VERIFIED",saved["container_bytes"],saved["container_sha256"],flush=True)
            except Exception as exc:
                e.write_json(out/"snapshot-status.json",{"snapshot_verified":False,"reason":str(exc),"strict_results_preserved":True})
                print("OPTIONAL_STAGE_SNAPSHOT_SKIPPED",str(exc),flush=True)
        print("STRICT_LINK_RESULTS",[(r["profile"],r["exit"]) for r in result],flush=True)
        # Diagnostic linker nonzero is valid evidence; job reports failure while retaining logs.
        return 0 if all(r["strict_undefined_error_link"] for r in result) else 2
if __name__=="__main__":raise SystemExit(main())
