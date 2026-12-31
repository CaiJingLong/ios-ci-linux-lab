#!/usr/bin/env python3
"""Reconcile exact retained target identities against the actual original ordered link graph."""
import collections,csv,json,pathlib,posixpath,sqlite3,sys
out,graph=map(pathlib.Path,sys.argv[1:])
db=sqlite3.connect(out/"symbol-provider-index.sqlite")
assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
def norm(t):
    assert isinstance(t,str) and not t.startswith("/") and "\\" not in t
    n=posixpath.normpath(t)
    assert not n.startswith("../")
    return n
# The previous index ZIP has a SHA-verified original graph census and
# byte-for-byte original filelist/archive JSON copies. Reuse those exact
# copied files and the proven normalized target/scope/input identities.
prior=json.loads((graph/"link-graph-coverage-summary.json").read_text())
assert prior["link_graph_artifact"]==18246390530
assert prior["link_graph_zip_sha256"]=="bb47077837484a53893ef0d39ad2352e0aa02d3514e9f4ee0127a2ffded5dc75"
assert prior["expanded_link_required"]["targets"]==3077
assert prior["expanded_link_required"]["any_exact_retained"]==3013
objects=json.loads((graph/"link-required-map.json").read_text())
rows={norm(r["target"]):r for r in objects}
assert len(rows)==len(objects)==3077
assert [r["order"] for r in objects]==list(range(3077))
archives=json.loads((graph/"original-link-archives.json").read_text())
filelist=json.loads((graph/"real-solink-filelist.json").read_text())
original=filelist["ordered_explicit_inputs"];assert len(original)==3005
assert filelist["query_explicit_order_matches"] is True
archive_keys={norm(p):p for p in archives};assert len(archive_keys)==6
expanded=[]
for ix,p in enumerate(original):
    t=norm(p)
    if t in archive_keys:
        a=archives[archive_keys[t]]
        assert a["query_order_matches"] is True
        for j,m in enumerate(a["ordered_members"]):
            expanded.append((norm(m),ix,t,j))
    else:
        assert t.endswith(".o")
        expanded.append((t,ix,None,None))
assert len(expanded)==3077 and len({r[0] for r in expanded})==3077
assert {r[0] for r in expanded}==set(rows)
assert expanded==[(norm(r["target"]),r["filelist_order"],r["archive"],r["archive_member_order"]) for r in objects]
targets={r[0]:r[1:] for r in db.execute("SELECT target,source,status,command_json FROM targets")}
device={t for t,r in rows.items() if r["scope"]=="device-object"}
swift={t for t,r in rows.items() if r["scope"]=="swift-device"}
assert len(device)==3066 and len(swift)==11
assert device<=set(targets) and not (swift&set(targets))
assert len(set(targets)-device)==1
active={"native-mixed-profile-candidate","canonical-runtime-native","authoritative-ABI-corrected"}
inactive_proof={"obj/third_party/abseil-cpp/absl/base/internal/base.unscaledcycleclock.o":"f61d2b817e5631ed4916611a2e22b0dd2991c0238d4ed9590746bb6b15efa019","obj/third_party/abseil-cpp/absl/debugging/internal/debugging_internal.elf_mem_image.o":"c88e2fbed0ff14fc61e301f48a804de32288a14f07be77d4ce9d5b57b70cce5c","obj/third_party/abseil-cpp/absl/debugging/internal/debugging_internal.vdso_support.o":"22dca196df4aa2c2175c252c29aad634c38d0165974463f3af4b1e33cd445580","obj/third_party/abseil-cpp/absl/synchronization/internal/synchronization.futex_waiter.o":"a1567d6e5a31d174972c2d082fd80bd15441811d91efe19218123b463a700e76","obj/third_party/abseil-cpp/absl/synchronization/internal/synchronization.win32_waiter.o":"d5a42dc5739f01fba502cb92ed428a7786ac25b3eb0de43051bf4e85a3ffa005","obj/third_party/abseil-cpp/absl/synchronization/internal/synchronization.sem_waiter.o":"e16559cd4a883618fcc36304a2ce554f543c87325cf6f510eadf07574d4adbe5","obj/flutter/shell/platform/darwin/graphics/graphics.FlutterDarwinContextMetalSkia.o":"8b66796480f1b2d7a13939488786306d64fa7e503f535d0da7cff217db776da2"}
records=[]
for order,(t,ix,a,j) in enumerate(expanded):
    g=rows[t];target=targets.get(t)
    candidates=collections.defaultdict(lambda:{"mapping_methods":set(),"mapping_artifact_ids":set(),"payload_occurrence_artifact_ids":set()})
    for h,kind,st,disposition,method,aid in db.execute("""
        SELECT DISTINCT o.sha256,o.kind,o.status,d.disposition,m.method,m.artifact_id
        FROM mappings m JOIN objects o ON m.sha256=o.sha256
        JOIN dispositions d ON d.sha256=o.sha256
        WHERE m.target=? AND o.status IN('verified-native','verified-ir-not-native')
        ORDER BY o.sha256,m.method,m.artifact_id""",(t,)):
        c=candidates[h]; c.update(sha256=h,kind=kind,status=st,disposition=disposition)
        c["mapping_methods"].add(method);c["mapping_artifact_ids"].add(aid)
    for h,c in candidates.items():
        c["payload_occurrence_artifact_ids"].update(i for i, in db.execute("SELECT DISTINCT artifact_id FROM occurrences WHERE sha256=?",(h,)))
        for key in ("mapping_methods","mapping_artifact_ids","payload_occurrence_artifact_ids"):c[key]=sorted(c[key])
    if t not in inactive_proof:
        prior_cands={p["sha256"]:p for p in g["candidates"]}
        for h,c in candidates.items():
            if c["disposition"]=="verified-native-inactive-exact-source" and h in prior_cands:
                # Prior target's proven status is not transferred from an identical byte payload of a different target.
                c["disposition"]=prior_cands[h]["disposition"]
                print("SHARED_INACTIVE_NATIVE_BYTES_PRIOR_TARGET_STATUS_PRESERVED",t,h,c["disposition"],flush=True)
    native=[h for h,c in candidates.items() if c["status"]=="verified-native"]
    ir=[h for h,c in candidates.items() if c["status"]=="verified-ir-not-native"]
    active_native=[h for h in native if candidates[h]["disposition"] in active]
    overlay=db.execute("SELECT authoritative_sha256,old_sha256,artifact_id FROM overlays WHERE target=?",(t,)).fetchone()
    if overlay:
        assert overlay[0] in native
    if g["scope"]=="swift-device":
        status="swift-required-no-exact-retained-object" if not candidates else "swift-required-exact-candidate"
    elif t in inactive_proof:
        assert native==[inactive_proof[t]] and not active_native and candidates[native[0]]["disposition"]=="verified-native-inactive-exact-source",(t,native)
        status="native-inactive-original-exact"
    elif any(c["disposition"]=="verified-native-inactive-exact-source" for c in candidates.values()):
        # Same zero-symbol native bytes at another target are not independent source-guard proof.
        # Preserve exact payload membership but never count this as another proven inactive/provider.
        status="native-retained-unclassified-shared-inactive-bytes"
        print("SHARED_INACTIVE_NATIVE_BYTES_NOT_SOURCE_PROOF",t,native,flush=True)
    elif native:status="native-and-ir" if ir else "native-only"
    elif ir:status="ir-only-not-native"
    else:status="missing-exact-retained-payload"
    records.append({"order":order,"filelist_order":ix,"archive":a,"archive_member_order":j,"target":t,"rule":g["rule"],"scope":g["scope"],"source":target[0] if target else None,"original_inputs":g["original_inputs"],"status":status,"native_sha256":native,"active_native_sha256":active_native,"ir_sha256":ir,"candidates":list(candidates.values()),"authoritative_overlay":dict(zip(("native_sha256","old_sha256","artifact_id"),overlay)) if overlay else None,"profile_compatibility":"original default generic unwinder is explicitly disabled and returns zero; no functional backtrace claim" if t=="obj/third_party/abseil-cpp/absl/debugging/stacktrace.stacktrace.o" else "not-established","multiple_native_byte_variants":len(native)>1,"multiple_active_native_byte_variants":len(active_native)>1})
def summarize(rs):
    return {"targets":len(rs),"inactive_exact_native":sum(r["status"]=="native-inactive-original-exact" for r in rs),"native":sum(bool(r["native_sha256"]) for r in rs),"native_and_ir":sum(bool(r["native_sha256"] and r["ir_sha256"]) for r in rs),"active_native_candidate":sum(bool(r["active_native_sha256"]) for r in rs),"ir":sum(bool(r["ir_sha256"]) for r in rs),"ir_only":sum(bool(r["ir_sha256"]) and not r["native_sha256"] for r in rs),"any_exact_retained":sum(bool(r["candidates"]) for r in rs),"missing_exact_retained":sum(not r["candidates"] for r in rs),"multiple_native_byte_variants":sum(r["multiple_native_byte_variants"] for r in rs),"multiple_active_native_byte_variants":sum(r["multiple_active_native_byte_variants"] for r in rs),"overlay_targets":sum(bool(r["authoritative_overlay"]) for r in rs)}
def group(t):
    p=t.split("/")
    if p[:3]==["obj","flutter","third_party"]:return "/".join(p[:4])
    return "/".join(p[:4] if p[:2]==["obj","BUILD_DIR"] else p[:3])
missing=[r for r in records if not r["candidates"]]
manifest=json.loads((out/"verified-increment-input-manifest.json").read_text())
expected={t:h for m in manifest for t,h in m["expected_native"].items()}
assert len(missing)==64-len(expected)
was_missing={t for t,r in rows.items() if not r["candidates"]}
now_missing={r["target"] for r in missing}
assert len(was_missing)==64 and was_missing-now_missing==set(expected) and now_missing<=was_missing
for t,h in expected.items():
    r=next(r for r in records if r["target"]==t)
    assert r["native_sha256"]==[h] and r["scope"]=="device-object",(t,r)
assert summarize(records)["any_exact_retained"]==3013+len(expected) and summarize(records)["inactive_exact_native"]==7,(summarize(records),[(r["target"],r["status"]) for r in records if "inactive" in r["status"]])
s={"link_graph_reused_from_sha_verified_index_artifact":18293664355,"link_graph_artifact":18246390530,"link_graph_zip_sha256":"bb47077837484a53893ef0d39ad2352e0aa02d3514e9f4ee0127a2ffded5dc75","ordered_direct_filelist_inputs":len(original),"direct_object_count":sum(a is None for t,ix,a,j in expanded),"archive_count":len(archives),"expanded_link_required":summarize(records),"ordinary_device_link_required":summarize([r for r in records if r["scope"]=="device-object"]),"swift_device_link_required":summarize([r for r in records if r["scope"]=="swift-device"]),"archive_member_census":{a:summarize([r for r in records if r["archive"]==a]) for a in archive_keys},"ordinary_nonlink_target":sorted(set(targets)-device),"missing_by_target_group":dict(collections.Counter(group(r["target"]) for r in missing)),"missing_ordinary_by_target_group":dict(collections.Counter(group(r["target"]) for r in missing if r["scope"]=="device-object")),"system_link_contract":{"libs":filelist["bindings"].get("libs"),"frameworks":filelist["bindings"].get("frameworks"),"ldflags":filelist["bindings"].get("ldflags"),"implicit_module_inputs":filelist["implicit_inputs"],"availability":"not demonstrated; real Apple system runtime absent from retained-object index"},"caveat":"Exact retained target membership only. No original full link attempt or source rebuild. Distinct byte variants and mixed profiles are not ABI compatibility evidence. Swift-to-ObjC prototypes cannot establish exact Swift object/module identity."}
(out/"link-required-map.json").write_text(json.dumps(records,indent=2)+"\n")
fields=["order","filelist_order","archive","archive_member_order","target","rule","scope","source","status","native_sha256","active_native_sha256","ir_sha256","multiple_native_byte_variants","multiple_active_native_byte_variants","profile_compatibility"]
for filename,rs in [("link-required-map.csv",records),("link-required-missing-exact.csv",missing)]:
    with (out/filename).open("w") as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore");w.writeheader()
        for r in rs:w.writerow({**r,**{k:";".join(r[k]) for k in ("native_sha256","active_native_sha256","ir_sha256")}})
(out/"link-graph-coverage-summary.json").write_text(json.dumps(s,indent=2)+"\n")
print("EXACT_LINK_GRAPH_CENSUS",json.dumps(s),flush=True)
db.close()
