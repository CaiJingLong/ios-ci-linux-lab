#!/usr/bin/env python3
"""Metadata-only checkpoint adapter. Compact rows lack the producer tar/driver metadata;
they select a provisional identity, never grant admission or linker permission.
No remote I/O, extraction, or object/link work is performed by these functions."""
import collections, gzip, json, re, pathlib
from planner import *

REPLACEMENTS={
 "obj/flutter/third_party/boringssl/src/crypto/bio/boringssl.socket_helper.o":("boringssl",18381152150,"__Z5fcntliiz","_fcntl"),
 "obj/flutter/third_party/dart/third_party/perfetto/src/src/base/base.pipe.o":("perfetto",18381586077,"__Z5fcntliiz","_fcntl"),
 "obj/flutter/third_party/dart/runtime/bin/libdart_builtin.file_macos.o":("dart-io",18381045047,"__Z6utimesPKcPK7timeval","_utimes"),
 "obj/flutter/third_party/libcxx/src/filesystem/libcxx.operations.o":("libcxx",18382286410,"__Z6utimesPKcPK7timeval","_utimes")
}
def nms(xs):return {x.split()[0] for x in xs if x.split()}
def checked_compact(f,b):
    require(sha(b)==digest(f["gzip_sha256"]) and len(b)==f["gzip_bytes"],"compact gzip identity")
    a=json_data(gzip.decompress(b))
    require(a["artifact_id"]==f["artifact_id"] and a["artifact_zip_sha256"]==f["artifact_zip_sha256"]
            and a["artifact_zip_bytes"]==f["artifact_zip_bytes"] and a["count"]==f["target_slots"],
            "compact receipt index mismatch")
    return a
def compact_catalog_add(catalog,graph,f,b):
    a=checked_compact(f,b)
    require(a["engine_pin"]==ENGINE and a["original_manifest"]==f["manifest"],"compact engine/manifest mismatch")
    require(a["count"]==len(a["rows"]) and a["count"]>0,"compact count mismatch")
    art=zip_record({"artifact_id":f["artifact_id"],"zip_sha256":f["artifact_zip_sha256"],"zip_bytes":f["artifact_zip_bytes"]})
    for r in a["rows"]:
        t=path(r["target"],target=True)
        require(t in graph["census"] and t not in catalog,"compact duplicate or extra slot: "+t)
        require(t in graph["commands"] and r.get("path_only_rebase") is True,"compact historical command not admitted: "+t)
        require(r["status"]=="verified-native-and-raw" and r.get("canonical_eligible") is not True
                and r.get("compile_exit")==0 and r.get("native-lower_exit")==0
                and r.get("retained_payload_kinds")==["raw","native"] and r.get("raw_retained",True) is True,
                "compact row missing native/IR receipt: "+t)
        require(r.get("payload_layout")=="tar.zst" and r.get("payload_container")=="verified-payloads.tar.zst","compact payload layout")
        require(r.get("source_blob_sha") is not None and r.get("source_sha256") is not None,"compact source identity")
        # The compact export does NOT retain original tar summary or actual driver.
        # Native candidate normalization can validate platform/hash/size, but intentionally leave packing absent.
        p="source-body-port-compact" if r.get("source_ported_sha256") else "source-header-profile-compact"
        c=native_candidate(t,p,{**r,"payload_layout":"zip"},art,f["manifest"],canonical=False,source_schema="compact-export-provisional")
        c.update(payload_layout="tar.zst",payload_container="verified-payloads.tar.zst",packed=None,
                 raw_member="raw/"+t,compact_gzip_sha256=f["gzip_sha256"],compact_gzip_path=f["path"],
                 historical_driver_sha256=sha(json.dumps(graph["commands"][t],separators=(",",":")).encode()),
                 producer_full_driver_recheck_required=True,packed_summary_recheck_required=True,
                 admission_verified=False)
        add_candidate(catalog,c,graph)
    return a["count"]
def replacement_select(catalog,graph,f,b,base_rows):
    a=checked_compact(f,b)
    require(a["count"]==0 and a["replacement_count"]==4 and len(a["rows"])==len(a["prior_rows"])==4,"replacement receipt count")
    art=zip_record({"artifact_id":f["artifact_id"],"zip_sha256":f["artifact_zip_sha256"],"zip_bytes":f["artifact_zip_bytes"]})
    require(art["artifact_id"]==18413861245,"unreviewed replacement receipt")
    prior={r["target"]:r for r in a["prior_rows"]}
    require(len(prior)==4 and set(prior)==set(REPLACEMENTS),"replacement prior set mismatch")
    selected={}
    for r in a["rows"]:
        t=r["target"];require(t in REPLACEMENTS and t not in selected,"replacement target mismatch")
        group,old_id,bad,good=REPLACEMENTS[t]
        orig=prior[t]
        require(orig==base_rows[t],"replacement prior differs from pinned v7 ledger")
        prev=r["replacement_for"]
        require(prev["artifact_id"]==orig["artifact"]==old_id
                and prev["artifact_sha256"]==orig["artifact_sha256"]
                and prev["raw_sha256"]==orig["raw_sha256"] and prev["native_sha256"]==orig["native_sha256"],"replacement old identity mismatch")
        require(r["status"]=="verified-native-and-raw" and r["unique_slot_credit"]==0 and r["canonical_eligible"] is False
                and r["source_blob_sha"]==orig["source_blob_sha"] and r["source_sha256"]==orig["source_sha256"],
                "replacement source/profile mismatch")
        require(r["historical_driver"]==graph["commands"][t] and r["path_only_rebase"] is True,"replacement driver mismatch")
        old_work="/home/runner/work/_temp/engine-3479-pure-linux"
        old=r["historical_driver"]; actual=r["actual_driver"]; suffix=old[0][len(old_work):]
        require(old[0].startswith(old_work+"/") and actual[0].endswith(suffix),"replacement compiler suffix mismatch")
        new_work=actual[0][:-len(suffix)]
        require(actual==[s.replace(old_work,new_work) for s in old],"replacement driver differs from path rebase")
        require(nms(r["defined_symbols"])==nms(orig["defined_symbols"])
                and nms(r["undefined_symbols"])==(nms(orig["undefined_symbols"])-{bad})|{good}
                and r["removed_undefined"]==[bad] and r["added_undefined"]==[good]
                and r["removed_defined"]==r["added_defined"]==[],"replacement symbol delta mismatch")
        require(any(c["artifact"]["artifact_id"]==old_id and c["native_sha256"]==orig["native_sha256"] for c in catalog[t].values()),"replacement original candidate absent")
        c=native_candidate(t,"source-header-c-linkage-replacement",r,art,group+"/abi-repair-provenance.json",
              native_member=group+"/native/"+t,canonical=False,source_schema="explicit-cabi-replacement")
        c.update(raw_member=group+"/raw/"+t,prior_manifest=group+"/prior-row.json",replacement_for=prev,
                 removed_undefined=[bad],added_undefined=[good],compact_gzip_sha256=f["gzip_sha256"],
                 unique_slot_credit=0)
        add_candidate(catalog,c,graph)
        selected[t]=c["candidate_id"]
    require(set(selected)==set(REPLACEMENTS),"incomplete replacement coverage")
    return selected
def build_checkpoint(graph,catalog,base_rows,index,compressed):
    require(index["engine"]==ENGINE and index["base_target_slots"]==len(catalog),"checkpoint base identity")
    require(index["unique_denominator"]==len(graph["flat"]),"checkpoint denominator")
    require(len(index["files"])==len(compressed)==len(set(compressed)),"checkpoint receipt count")
    total=0; replacements={}
    for f in index["files"]:
        key=f["path"];require(key in compressed,"checkpoint missing gzip")
        if f["target_slots"]:
            total+=compact_catalog_add(catalog,graph,f,compressed[key])
        else:
            require(not replacements,"multiple replacement manifests")
            replacements=replacement_select(catalog,graph,f,compressed[key],base_rows)
    require(total==index["new_unique_slots"] and len(catalog)==index["unique_total"],"compact exact unique slot total")
    require(set(replacements)==set(REPLACEMENTS),"replacement selectors missing")
    selections=[]
    for t in graph["flat"]:
        options=catalog.get(t,{})
        if t in replacements:cid=replacements[t]
        elif len(options)==1:cid=next(iter(options))
        elif not options:continue
        else:raise PlanError("unexpected ambiguous candidate: "+t)
        selections.append({"target":t,"candidate_id":cid})
    plan=select_plan(graph,catalog,selections)
    plan["compact_checkpoint_provisional"]=True
    plan["payload_admission_verified"]=plan["link_permitted"]=plan["strict_link_verified"]=False
    plan["replacement_selections"]=replacements
    plan["explicit_selection_sha256"]=sha(json.dumps(selections,separators=(",",":"),sort_keys=True).encode())
    plan["selected_original_canonical_count"]=sum(catalog[s["target"]][s["candidate_id"]]["canonical_eligible"] for s in selections)
    plan["new_unique_slots_from_replacements"]=0
    return plan,selections

# Metadata-only alternate descriptors. These do not silently enter the original response order.
ALT_SWIFT=[
 {"artifact_id":18379281297,"zip_bytes":78427,"zip_sha256":"78fc46dfae5a0b8313b95bae0482af0b6af146b577c617b2ebf432eec664f1cd","target":"obj/flutter/shell/platform/darwin/common/InternalFlutterSwiftCommon/Tracing+TraceScope.o","manifest":"trace-summary.json","members":[["TraceScope.o",10912,"ff691ecf5751f3911bdf071c502e3e5eabeca652dfc007fda0f01c97fcf50cce"],["TracePort.o",2352,"21117d7557c3873908e3b32869fab1391b8e2b5b31ecc90edb02b3f595e8ed04"]]},
 {"artifact_id":18381076084,"zip_bytes":63108,"zip_sha256":"f93719082158ea073f4425b02394309f2f42e386e36009cb5451eb535b04088f","target":"obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/ConnectionCollection.o","manifest":"connection-dynamiccast-summary.json","members":[["ConnectionCollection.dynamiccast.o",18832,"1dca8022fa4cc422506c650002ff686b250fb1b8ff34865e18a88a23b8a104d0"],["ConnectionRuntime.o",1288,"23b6f79dbffe5cd23420e4b083b1bd4a8853d11936fb2899128be2e368cbfa84"]]},
 {"artifact_id":18382007538,"zip_bytes":96087,"zip_sha256":"5dac207990363f3348819c2bfa89bd046eb3fd093b264048a273b3c653aab80b","target":"obj/flutter/shell/platform/darwin/common/InternalFlutterSwiftCommon/Logger.o","manifest":"logger-summary.json","members":[["Logger.o",40200,"0f5b4ad89cfdc044d39252fa683b5fc225b7ced58b31ad7e8b1580e56ed19bf2"],["LoggerRuntime.o",1272,"2a9d4ecd8e09c9709e1706e413f01a9b4171c0eadab8672d15f5c359411a96be"]]},
 {"artifact_id":18413747983,"zip_bytes":88481,"zip_sha256":"e863b92422a7b9dbaa0f98262948be9a19329d19e2ed47987756dcfd9344c72d","target":"obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/UIPressProxy.o","manifest":"summary.json","members":[["UIPressProxy.o",15008,"f01dc970ef627bee6bf8d9f9f6747f93d449141cc384453e58e53a5311f5f99e"]]},
 {"artifact_id":18413747983,"zip_bytes":88481,"zip_sha256":"e863b92422a7b9dbaa0f98262948be9a19329d19e2ed47987756dcfd9344c72d","target":"obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/LaunchEngine.o","manifest":"launch/launch-summary.json","members":[["launch/LaunchEngine.o",11472,"f2ba9a485b6a99d19f15b6b9daa2fdbea6a4b64977e1c9101a89f04209d244e8"],["launch/LaunchRuntime.o",2072,"b9d46f645772b43886a07a6bec0d541cd280650f44a86344cbd66b1ed2f64309"]]}
]
COMPUTE={"artifact_id":18412673187,"zip_bytes":41949,"zip_sha256":"ac79462921e0c08c9070ff084ddc58976ae9bd296f8556e9792d34b8b776434d","target":"obj/BUILD_DIR/gen/flutter/impeller/renderer/mtl/embed_mtl_compute_shaders.compute_shaders.o","raw_bytes":12544,"raw_sha256":"9277f287100bf7f43ed8bd2652c3a17152d2b7d84f3a82d7fe5739c068b5a534","native_bytes":11864,"native_sha256":"402a46d55c2077209d935e28913d014479ed902adc70a32e1e6ceb5bcba9779d"}
def verify_native(b):
    import struct
    require(struct.unpack_from("<II",b)==(0xfeedfacf,0x100000c) and struct.unpack_from("<I",b,12)[0]==1,"alternate Mach-O architecture/filetype")
    off=32; plats=[]
    for _ in range(struct.unpack_from("<I",b,16)[0]):
        c,n=struct.unpack_from("<II",b,off)
        require(n>=8 and off+n<=len(b),"alternate Mach-O load command")
        if c==0x32:plats.append(struct.unpack_from("<II",b,off+8))
        off+=n
    require(plats==[(2,0xf0000)],"alternate Mach-O platform/min version")
def alternate_swift(d,z,graph,known):
    t=d["target"];require(t in graph["census"] and t not in known,"alternate Swift identity overlap")
    src=json_data(z.read(d["manifest"]))
    require(src["engine"]==ENGINE and src["canonical_credit"]==0 and src["device_runtime_verified"] is False
            and src["apple_sdk_used"] is False,"Swift alternate source/profile")
    if "original_target_slot" in src:require(src["original_target_slot"]==t,"Swift target mismatch")
    members=[]
    for name,size,digestx in d["members"]:
        b=z.read(name);require(len(b)==size and sha(b)==digestx,"Swift alternate physical SHA/size")
        verify_native(b);members.append({"member":name,"native_bytes":size,"native_sha256":digestx})
    result={**d,"members":members,"manifest_sha256":sha(z.read(d["manifest"])),"profile":src["profile"],
        "canonical_credit":0,"selected_for_original_rsp":False,"companions_require_independent_review":len(members)>1,
        "swift_actor_isolation_verified":src.get("actor_isolation_equivalence_verified"),
        "device_runtime_verified":False}
    if t.endswith("/UIPressProxy.o"):
        result["initial_consumer_exit"]=src["generated_header_consumer_exit"]
        result["second_consumer_summary_sha256"]=sha(z.read("uip-consumer/summary.json"))
        result["second_consumer_summary"]=json_data(z.read("uip-consumer/summary.json"))
    return result
def shader_alternate(d,z,graph,known,test_only=False):
    t=d["target"];require(t in graph["census"] and t not in known,"alternate shader identity overlap")
    raw=z.read("manifest.json"); r=json_data(raw)
    lock={"artifact_id":d["artifact_id"],"zip_bytes":d["zip_bytes"],"zip_sha256":d["zip_sha256"],"manifest_sha256":sha(raw)}
    if not test_only:
        cat={};shader_catalog_add(cat,graph,d,raw,lock)
        c=next(iter(cat[t].values()))
        require(r.get("test_only",False) is False,"production shader is test-only")
    else:
        require(r["schema"]=="older-3479-verified-compute-test-only-generated-profile-v1"
                and r["test_only"] is True and r["engine"]==ENGINE and r["target"]==t
                and r["canonical_credit"]==r["canonical_new_target_count"]==0 and r["canonical_original_candidate"] is False
                and r["original_graph_artifact"]==GRAPH_ARTIFACT and r["original_driver_path_rebase_only"] is True,
                "compute alternate profile mismatch")
        require(r["native_readback_sha256"]==r["raw_readback_sha256"]==r["payload_sha256"]
                and r["payload_bytes"]==r["length_value"] and r["compile_exit"]==r["lower_exit"]==0,"compute payload proof")
    require(r["native_path"]=="generated-profile-native/"+t and r["raw_path"]=="generated-profile-raw/"+t,"shader paths")
    for k in ["native","raw"]:
        b=z.read(r[k+"_path"])
        require(len(b)==r[k+"_bytes"]==d[k+"_bytes"] and sha(b)==r[k+"_sha256"]==d[k+"_sha256"],"shader physical SHA/size")
        if k=="native":verify_native(b)
        else:require(b[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"),"shader raw IR")
    return {**d,"manifest":"manifest.json","manifest_sha256":sha(raw),"native_member":r["native_path"],"raw_member":r["raw_path"],
           "profile":"generated-compute-test-only" if test_only else "generated-production-shader-alternate",
           "canonical_credit":0,"test_only":test_only,"selected_for_original_rsp":False,"physical_gpu_verified":False}

# New native Objective-C equivalents of Swift slots, explicit selection of only corrected members.
ALT_PORTS=[
 {"artifact_id":18414571785,"zip_bytes":22260,"zip_sha256":"f37ceead04c47dc7ef093149dde103bd20b013da089276c54b27b2d5e22318e9","target":"obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/AccessibilityFeatures.o","manifest":"ax-corrected-manifest.json","member":"FlutterAccessibilityFeatures.o","native_bytes":16480,"native_sha256":"263a214c1a0cc24082d3b2a48245a79beb70955336698ae86e2e9fd2fc170c36"},
 {"artifact_id":18414685818,"zip_bytes":41940,"zip_sha256":"d52619d04b974b5c9c716214226881e4b041cbad5ae327066f487b576c4b8b5f","target":"obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/SplashScreenManager.o","manifest":"old-port-manifest.json","member":"FlutterSplashScreenManager.o","native_bytes":15320,"native_sha256":"4222d16887052581ef72d964ce01142b39de1dd2f1f0cddc3225837f4301c7ee"}
]
def corrected_port_alternate(d,z,missing):
    require(d in ALT_PORTS and d["target"] in missing,"unreviewed corrected port alternate")
    raw=z.read(d["manifest"]);m=json_data(raw)
    require(m["canonical_credit"]==0 and m["physical_device_verified"] is False and m["apple_sdk_used"] is False,"port alternate credit mismatch")
    member=z.read(d["member"]);require(len(member)==d["native_bytes"] and sha(member)==d["native_sha256"],"port native identity")
    verify_native(member)
    if d["artifact_id"]==18414571785:
        r=m
        require(r["original_source_body_exact_after_public_modifier"] is True and r["previous_artifact"]==18414685818,"AX source/previous mismatch")
        require(b"onOffSwitchLabelsDidChangeNotification" in member and b"onOffSwitchLabelsStatusDidChangeNotification" not in member,"incorrect AX selector")
        require(b"onOffSwitchLabelsDidChangeNotification" in z.read("LabOriginalAX-Swift.h"),"AX generated source interface")
        a,b="ax-generated-header-abi.o","ax-port-header-abi.o"
    else:
        require(z.read("flutter-source-revision.txt").decode().strip()==ENGINE,"Splash engine pin")
        # The old AX object in this archive is never selected or admitted.
        r=m["objects"]["SplashScreenManager"]
        require(r["exact_body_unchanged_except_public_modifier"] is True,"Splash source body mismatch")
        require(b"SPLASH_SCREEN_MANAGER_COMPATIBILITY_TEST_PASS" in z.read("compatibility-tests.log"),"Splash behavioral proof")
        a,b="generated-header-abi.o","port-header-abi.o"
    require(r["target"]==d["target"] and r["native_path"]==d["member"] and r["native_sha256"]==d["native_sha256"] and r["native_bytes"]==d["native_bytes"],"port receipt identity")
    x,y=z.read(a),z.read(b);verify_native(x);verify_native(y);require(x==y,"generated vs port ABI probe mismatch")
    return {**d,"manifest_sha256":sha(raw),"profile":"source-equivalent-objc-port-alternate","canonical_credit":0,
           "device_runtime_verified":False,"selected_for_original_rsp":False,"generated_port_abi_equal":True,
           "source_sha256":digest(r["source_sha256"]),"abi_probe_sha256":sha(x)}
