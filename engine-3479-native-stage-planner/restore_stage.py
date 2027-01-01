#!/usr/bin/env python3
"""Restore independently verified exact old native stage, without re-downloading 120 inputs.

This module is fail-closed. No runner dispatch, source build, or linker execution.
"""
import collections, hashlib, json, os, pathlib, shutil, subprocess, tarfile, tempfile
import admission as a
import planner as p
import strict_native as s
import strict_execute as e

SNAPSHOT={"artifact_id":18415518741,"zip_bytes":210597586,"zip_sha256":"3752142277865b9dcb7840d07af3c51cea6a62653c4dd243ad17bb5f5c4c6460","expires_at":None}
RECEIPT_SHA="6c1216db28daa08de3b975ad238f796554daaaf6e64e66b33966dcc39959a855"
CONTAINER_SHA="1f7b1194d2e787910a4b62a6302c7f7ba2a3b46025d681fc1111c7721e16d126"
TAR_SHA="0801c0aed2badca071f202b4401db87a6b9aed1883ea6fa42590d72d3970c005"
PROD_RSP_SHA="5f22872c90e2661edb56b1267c7a44ac83921b8a0f81d060b4d1d24a23a0bf34"
BASE_SELECTION_SHA="6848d860a77857be9883ed988a9f452333ff957597988b489f71d5fac80c425d"
PROOF_NAMES=("metadata-selection.json","actual-native-admission.json","archive-receipt.json","original.rsp","production-without-compute-test.rsp")
def require(ok,msg):s.require(ok,msg)

def checked_receipt(raw,g):
    require(len(raw)==735984 and p.sha(raw)==RECEIPT_SHA,"exact snapshot receipt lock mismatch")
    r=p.json_data(raw)
    require(r["schema"]=="old3479-verified-native-stage-snapshot-v1" and r["engine"]==p.ENGINE
            and r["graph_artifact_id"]==p.GRAPH_ARTIFACT and r["original_rsp_sha256"]==g["rsp_sha256"]
            and r["expanded_order_sha256"]==g["expanded_sha256"]
            and r["container_name"]=="old3479-verified-stage.tar.zst" and r["container_bytes"]==209861294 and r["container_sha256"]==CONTAINER_SHA
            and r["inner_tar_bytes"]==1079705600 and r["inner_tar_sha256"]==TAR_SHA and r["member_count"]==3085
            and r["native_slot_count"]==3070 and r["archive_count"]==6 and r["support_count"]==4 and r["proof_file_count"]==5
            and r["all_members_actual_readback_verified"] is True and r["archive_readbacks_reverified"] is True
            and r["no_raw_lto_materialized"] is True and r["canonical_credit_added"]==0
            and r["framework_created"] is False and r["apple_sdk_used"] is False
            and r["system_provider_bodies_included"] is False and r["prior_artifacts_modified"] is False,"unexpected snapshot identity/scope")
    rows=r["members"]
    require(len(rows)==r["member_count"] and len({x["path"] for x in rows})==len(rows),"snapshot duplicate/missing members")
    for x in rows:
        p.path(x["path"]);p.digest(x["sha256"]);p.positive(x["bytes"],"snapshot member bytes")
        require(set(x)=={"path","sha256","bytes","kind"} and x["bytes"]<=a.MAX_MEMBER,"snapshot member schema/size")
    require([x["path"] for x in rows[:3070]]==["stage/"+t for t in g["flat"]] and all(x["kind"]=="native-slot" for x in rows[:3070]),"snapshot native order differs from original graph")
    require([x["path"] for x in rows[3070:3076]]==["stage/"+t for t in p.ARCHIVES] and all(x["kind"]=="original-archive" for x in rows[3070:3076]),"snapshot archives not exact original order")
    require(all(x["kind"]=="explicit-support" and x["path"].startswith("support/") and x["path"].count("/")==1 for x in rows[3076:3080]),"snapshot support identities")
    require([x["path"] for x in rows[3080:]]==["proof/"+n for n in PROOF_NAMES] and all(x["kind"]=="admission-proof" for x in rows[3080:]),"snapshot proof file order")
    return r

def restore_snapshot(provider,private_root,g,toolchain):
    """One exact artifact; stream unpack in fresh private stage and reverify."""
    s.exact_graph(g);toolchain=s.revalidate_toolchain(toolchain)
    root=pathlib.Path(private_root)
    require(root.is_dir() and not root.is_symlink() and not any(root.iterdir()),"snapshot restore root must be fresh empty private directory")
    root=root.resolve(strict=True)
    require(shutil.disk_usage(root).free>=2*1024**3,"snapshot restore disk preflight insufficient")
    require(shutil.which("zstd") is not None,"zstd missing")
    with provider(SNAPSHOT) as (zip_path,meta):
        with a.verified_zip(zip_path,meta,SNAPSHOT) as (z,names):
            require(names=={"snapshot-receipt.json","old3479-verified-stage.tar.zst"},"snapshot ZIP contains unexpected content")
            receipt=checked_receipt(a.read_small(z,"snapshot-receipt.json"),g)
            comp=root/"snapshot-container.tmp"
            with z.open(receipt["container_name"]) as src,comp.open("xb") as out:
                h,n=a.hash_copy(src,out,expected_bytes=receipt["container_bytes"],cap=receipt["container_bytes"])
            require(h==receipt["container_sha256"],"snapshot compressed bytes changed")
    for d in ("stage","support","proof"):(root/d).mkdir()
    proc=subprocess.Popen(["zstd","-q","-d","-c",str(comp)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    try:
        reader=a.HashingReader(proc.stdout,receipt["inner_tar_bytes"])
        count=0
        with tarfile.open(fileobj=reader,mode="r|") as tf:
            for m in tf:
                require(count<len(receipt["members"]),"snapshot extra inner member")
                r=receipt["members"][count];name=p.path(m.name)
                require(name==r["path"] and m.size==r["bytes"] and m.isfile() and not m.issym() and not m.islnk() and not getattr(m,"sparse",None),"snapshot inner path/order/type/size mismatch")
                dst=root/name;dst.parent.mkdir(parents=True,exist_ok=True)
                require(dst.parent.resolve().is_relative_to(root) and not dst.exists() and not dst.is_symlink(),"snapshot destination collision or escape")
                with tf.extractfile(m) as src,dst.open("xb") as out:
                    h,n=a.hash_copy(src,out,expected_bytes=r["bytes"],cap=r["bytes"])
                require(h==r["sha256"],"restored member checksum differs: "+name)
                if r["kind"] in ("native-slot","explicit-support"):a.verify_macho(dst)
                elif r["kind"]=="original-archive":
                    with dst.open("rb") as f:require(f.read(8)==b"!<arch>\n","snapshot restored archive not regular")
                count+=1
        while reader.read(a.CHUNK):pass
        require(proc.wait(timeout=120)==0 and count==receipt["member_count"] and reader.size==receipt["inner_tar_bytes"]
                and reader.hash.hexdigest()==receipt["inner_tar_sha256"],"snapshot decompressed full tar mismatch")
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
        proc.stdout.close()
        comp.unlink(missing_ok=True)
    stage=root/"stage";proof=root/"proof"
    admitted=p.json_data(s.checked_local(proof,"actual-native-admission.json").read_bytes())
    arcs=p.json_data(s.checked_local(proof,"archive-receipt.json").read_bytes())
    meta=p.json_data(s.checked_local(proof,"metadata-selection.json").read_bytes())
    require(meta["selection_sha256"]==BASE_SELECTION_SHA and meta["checkpoint_index_blob"]=="c6b074705c71627a910d55df22885b3db2d2566c"
            and meta["alternate_selection_blob"]=="69b1fb2fb0593c09e139cbdd7d2a0de3c86ce49e"
            and meta["test_compute_lock_blob"]=="016a3b489c6202edefd38cc42ab058a44063c028"
            and meta["native_original_slots"]==3057 and meta["alternate_slots"]==13,"restored exact selection proof mismatch")
    require(s.checked_local(proof,"original.rsp").read_bytes()==s.response_bytes(g)
            and s.file_hash(s.checked_local(proof,"production-without-compute-test.rsp"))[0]==PROD_RSP_SHA,"restored exact original/production RSP mismatch")
    s.verify_admitted_stage(stage,g,admitted,with_archives=True)
    s.verify_archive_receipt(stage,g,admitted,arcs,ar=s.checked_tool(toolchain,"llvm-ar"))
    support=[]
    for r in admitted["alternate_support_receipt"]:
        name=r["identity"].split("::support:",1)[1];f=s.checked_local(root/"support",name)
        require(s.file_hash(f)==(r["sha256"],r["bytes"]),"restored support receipt mismatch")
        support.append((r["identity"],f))
    require(len(support)==4 and [r["path"] for r in receipt["members"][3076:3080]]==["support/"+f.name for _,f in support],"restored exact support order mismatch")
    return {"stage":stage,"proof":proof,"support":support,"admitted":admitted,"archive_receipt":arcs,
            "selection":meta,"snapshot_receipt":receipt,
            "restored_receipt":{"artifact":SNAPSHOT,"receipt_sha256":RECEIPT_SHA,"actual_full_inner_sha256":TAR_SHA,
                                "actual_all_members_rehashed":True,"actual_six_archives_member_readback_verified":True,
                                "native_slots":3070,"support_objects":4,"baseline_selection_sha256":BASE_SELECTION_SHA,
                                "prior_artifacts_modified":False,"link_executed":False}}

def exact_symbol_delta(before,after):
    db,ub=e.nlist(before);da,ua=e.nlist(after)
    norms=lambda d:{k:sorted(set(v)) for k,v in d.items()}
    db,ub,da,ua=map(norms,(db,ub,da,ua))
    return {"defined_removed":sorted(set(db)-set(da)),"defined_added":sorted(set(da)-set(db)),
            "defined_strength_changes":{k:{"old":db[k],"new":da[k]} for k in sorted(set(db)&set(da)) if db[k]!=da[k]},
            "undefined_removed":sorted(set(ub)-set(ua)),"undefined_added":sorted(set(ua)-set(ub)),
            "undefined_strength_changes":{k:{"old":ub[k],"new":ua[k]} for k in sorted(set(ub)&set(ua)) if ub[k]!=ua[k]}}

def admit_overlay(provider,spec,g,restored,scratch,*,producer_adapter):
    """Per-producer actual proof adapter REQUIRED. No generic fallback.

    The eventual concrete adapter must validate actual artifact manifest schema,
    exact pinned SHA, actual source + old historical/actual driver and prior
    compiled control native and raw hash/size. Only then return the specified
    measured receipt. Generic verification independently checks real raw/native
    bytes, old physical stage candidate and actual nlist delta.
    """
    t=p.path(spec["target"],target=True)
    require(t in g["flat"] and callable(producer_adapter),"target not original or concrete producer adapter absent")
    prior=next(r for r in restored["admitted"]["ordered_native_receipts"] if r["target"]==t)
    require(prior["candidate_id"]==spec["prior_candidate_id"] and prior["native_sha256"]==spec["prior_native_sha256"]
            and prior["native_bytes"]==spec["prior_native_bytes"],"overlay prior candidate mismatch")
    before=s.checked_local(restored["stage"],t)
    require(s.file_hash(before)==(prior["native_sha256"],prior["native_bytes"]),"overlay old physical stage candidate changed")
    expected=p.zip_record(spec["artifact"]);scratch=pathlib.Path(scratch)
    require(scratch.is_dir() and not scratch.is_symlink(),"overlay scratch unsafe")
    dest=scratch/(str(expected["artifact_id"])+"-"+p.sha(t.encode())+".o")
    with provider(expected) as (f,meta):
        with a.verified_zip(f,meta,expected) as (z,names):
            # No self-reported receipt-only acceptance. The concrete adapter must
            # read actual producer manifest/control/driver/evidence files.
            proof=producer_adapter(z,names,spec,g,prior)
            require(proof==spec["actual_producer_proof"] and proof["target"]==t
                    and proof["control_native_sha256"]==prior["native_sha256"]
                    and proof["control_native_bytes"]==prior["native_bytes"]
                    and proof["control_raw_sha256"]==spec["prior_raw_sha256"]
                    and proof["control_raw_bytes"]==spec["prior_raw_bytes"]
                    and proof["source_driver_and_controls_verified"] is True and proof["canonical_credit"]==0
                    and proof["actual_source_sha256"]==spec["actual_source_sha256"]
                    and proof["historical_driver_sha256"]==p.sha(json.dumps(g["commands"][t],separators=(",",":")).encode()),
                    "actual producer proof differs from reviewed old control/source/driver lock")
            native=spec["native"];raw=spec["raw"]
            with z.open(p.path(raw["path"])) as src:
                magic=src.read(4);require(magic in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"),"overlay actual raw not LLVM IR")
                hh=hashlib.sha256(magic);nn=4
                while b:=src.read(a.CHUNK):
                    hh.update(b);nn+=len(b);require(nn<=raw["bytes"],"overlay raw exceeds receipt")
                require(nn==raw["bytes"] and hh.hexdigest()==p.digest(raw["sha256"]),"overlay raw byte hash mismatch")
            with z.open(p.path(native["path"])) as src,dest.open("xb") as out:
                h,n=a.hash_copy(src,out,expected_bytes=native["bytes"],cap=native["bytes"])
            require(h==native["sha256"],"overlay actual native SHA mismatch")
    macho=a.verify_macho(dest)
    delta=exact_symbol_delta(before,dest)
    require(delta==spec["exact_symbol_delta"],"overlay actual native symbol/weak strength delta differs from reviewed lock")
    require(spec["canonical_credit"]==0 and spec["new_profile"]=="measured-old-source-header-overlay","overlay modified profile must remain distinct")
    return {"target":t,"old_candidate":dict(prior),"native_path":str(dest),"new_native_sha256":h,"new_native_bytes":n,
            "new_raw_sha256":raw["sha256"],"new_raw_bytes":raw["bytes"],"new_profile":spec["new_profile"],"canonical_credit":0,
            "artifact":expected,"actual_producer_proof":proof,"actual_symbol_delta":delta,"macho":macho,
            "old_physical_candidate_reverified":True,"raw_materialized":False}

def apply_overlays(restored,g,toolchain,overlays):
    """After every actual producer-specific overlay admission succeeds.

    Fresh private restored snapshot only. All original paths/order/count remain;
    rebuild only original archives whose exact member target was replaced.
    """
    import copy
    stage=restored["stage"];admitted=copy.deepcopy(restored["admitted"]);arcs=copy.deepcopy(restored["archive_receipt"])
    s.verify_archive_receipt(stage,g,admitted,arcs,ar=s.checked_tool(toolchain,"llvm-ar"))
    require(len(overlays)==len({r["target"] for r in overlays}),"duplicate overlay slot")
    rows={r["target"]:r for r in admitted["ordered_native_receipts"]}
    by_archive={t:entry["path"] for entry in g["ordered"] if entry["kind"]=="archive" for t in entry["members"]}
    affected=set()
    for ov in overlays:
        t=ov["target"];require(ov["old_candidate"]==rows[t] and ov["old_physical_candidate_reverified"] is True and ov["canonical_credit"]==0,
                               "overlay baseline or proof changed")
        src=pathlib.Path(ov["native_path"]);dst=s.checked_local(stage,t)
        require(not src.resolve().is_relative_to(stage.resolve()),"overlay source must be outside stage")
        require(s.file_hash(src)==(ov["new_native_sha256"],ov["new_native_bytes"]) and a.verify_macho(src)==ov["macho"]
                and exact_symbol_delta(dst,src)==ov["actual_symbol_delta"],"overlay actual source/body changed after admission")
        if t in by_archive:affected.add(by_archive[t])
    # All overlays have passed exact admission before modifying this private
    # copy. Any exception blocks link and the caller discards this private stage.
    for ov in overlays:
        t=ov["target"];old=rows[t];src=pathlib.Path(ov["native_path"]);dst=s.checked_local(stage,t)
        with tempfile.TemporaryDirectory(prefix="overlay-",dir=dst.parent) as td:
            tmp=pathlib.Path(td)/dst.name;shutil.copyfile(src,tmp)
            require(s.file_hash(tmp)==(ov["new_native_sha256"],ov["new_native_bytes"]),"overlay copy corrupted")
            os.replace(tmp,dst)
        old.update(candidate_id=str(ov["artifact"]["artifact_id"])+":"+ov["new_native_sha256"]+":"+ov["new_profile"],
                   native_sha256=ov["new_native_sha256"],native_bytes=ov["new_native_bytes"],macho=ov["macho"],profile=ov["new_profile"],
                   canonical_credit=0,raw_credited=False)
    admitted["native_bytes_admitted"]=sum(r["native_bytes"] for r in rows.values())
    admitted["overlay_receipts"]=[{k:v for k,v in ov.items() if k!="native_path"} for ov in overlays]
    admitted["baseline_snapshot_artifact"]=SNAPSHOT;admitted["baseline_selection_sha256"]=BASE_SELECTION_SHA
    # Exact all six archive instruction rows in original order, with only
    # genuinely affected member hashes replaced.
    for ins in admitted["archive_reconstruction_instructions"]:
        for m in ins["members"]:
            t=m["target"];m["native_sha256"]=rows[t]["native_sha256"];m["native_bytes"]=rows[t]["native_bytes"]
    ar=s.checked_tool(toolchain,"llvm-ar");ranlib=s.checked_tool(toolchain,"llvm-ranlib")
    arcrows={r["path"]:r for r in arcs["archives"]}
    for ins in admitted["archive_reconstruction_instructions"]:
        path=ins["path"]
        if path not in affected:continue
        target=s.checked_local(stage,path)
        with tempfile.TemporaryDirectory(prefix="rebuild-archive-",dir=target.parent) as td:
            tmp=pathlib.Path(td)/target.name
            subprocess.run([ar,"rcD",str(tmp)]+[m["target"] for m in ins["members"]],cwd=stage,check=True,timeout=120,capture_output=True)
            subprocess.run([ranlib,"-D",str(tmp)],cwd=stage,check=True,timeout=120,capture_output=True)
            rr=s.actual_archive_readback(ar,tmp,stage,ins["members"])
            hh,nn=s.file_hash(tmp);os.replace(tmp,target)
            arcrows[path].update(archive_sha256=hh,archive_bytes=nn,members=rr,
                                 listing=[m["basename"] for m in ins["members"]],all_member_readbacks_verified=True)
    s.verify_archive_receipt(stage,g,admitted,arcs,ar=ar)
    return {**restored,"admitted":admitted,"archive_receipt":arcs,
            "reselection_receipt":{"baseline_snapshot":SNAPSHOT,"baseline_selection_sha256":BASE_SELECTION_SHA,
                                    "overlay_count":len(overlays),"overlay_targets":[r["target"] for r in overlays],
                                    "affected_original_archives":[t for t in p.ARCHIVES if t in affected],
                                    "unchanged_archive_count":6-len(affected),"all_six_actual_readbacks_verified":True,
                                    "original_graph_order_preserved":True,"canonical_credit":0,"link_executed":False}}
