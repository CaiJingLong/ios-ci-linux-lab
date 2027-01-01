#!/usr/bin/env python3
"""Actual strict old native replay from one independently verified snapshot and measured overlays."""
import argparse, collections, json, pathlib, re, struct, subprocess, tempfile
import admission as a
import planner as p
import strict_native as s
import strict_execute as e
import hydrate_link as h
import restore_stage as restore
import measured_overlays as overlays
import runtime_supplements as runtime
import provider_additions as additional
import candidate_inspection as candidate

def require(ok,msg):s.require(ok,msg)
def validate_candidate(output):
    with output.open("rb") as f:
        header=f.read(32);magic,cpu,sub,typ,ncmd,sz,flags,res=struct.unpack("<8I",header)
        require((magic,cpu,typ)==(0xfeedfacf,0x0100000c,6) and 0<sz<=a.MAX_METADATA and sz<=output.stat().st_size-32,"diagnostic candidate not ARM64 MH_DYLIB")
        lc=f.read(sz)
    off=0;platform=[];ids=[]
    for _ in range(ncmd):
        cmd,n=struct.unpack_from("<II",lc,off);require(n>=8 and off+n<=sz,"candidate load command extent")
        if cmd==0x32:platform.append(struct.unpack_from("<II",lc,off+8))
        if cmd==0xd:
            idx=struct.unpack_from("<I",lc,off+8)[0];require(24<=idx<n,"candidate install-name extent")
            ids.append(lc[off+idx:off+n].split(b"\0",1)[0])
        off+=n
    require(off==sz and platform==[(2,0xf0000)] and ids==[b"@rpath/Flutter.framework/Flutter"],"candidate platform/min/id mismatch")
    return s.file_hash(output)
def main():
    ap=argparse.ArgumentParser()
    for key in ("toolchain-zip","toolchain-root","export-list","scratch","output","public-doc","swift-receipts","public-lock-header"):
        ap.add_argument("--"+key,type=pathlib.Path,required=True)
    ap.add_argument("--execute-real-strict",action="store_true")
    args=ap.parse_args();require(args.execute_real_strict,"explicit authorized actual replay only")
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    tool=s.verify_toolchain(args.toolchain_zip,args.toolchain_root);s.verify_export_list(args.export_list)
    with tempfile.TemporaryDirectory(prefix="old3479-snapshot-replay-",dir=args.scratch) as temp:
        root=pathlib.Path(temp);cache=root/"fetch";cache.mkdir();stage_root=root/"restored";stage_root.mkdir()
        overlay_scratch=root/"overlays";overlay_scratch.mkdir();supp=root/"supplements";supp.mkdir()
        provider=h.GithubArtifacts(cache)
        with h.checked(provider,h.GRAPH) as (z,names):
            files={k:a.read_small(z,k) for k in p.GRAPH_HASHES};g=p.parse_graph(files);command=files["link-command.txt"]
        restored=restore.restore_snapshot(provider,stage_root,g,tool)
        e.write_json(out/"snapshot-restored.json",restored["restored_receipt"])
        print("SNAPSHOT_RESTORE_VERIFIED",restored["restored_receipt"],flush=True)
        old=e.load_observed(provider)
        ov=overlays.admit_geometry_batch(provider,overlays.SKIA_LOCK,g,restored,overlay_scratch)
        ov+=overlays.admit_geometry_batch(provider,overlays.SHELL_LOCK,g,restored,overlay_scratch)
        ov.append(overlays.admit_ax(provider,g,restored,overlay_scratch,old))
        require(len(ov)==7 and len({x["target"] for x in ov})==7,"exact six source/header + one AX overlay count")
        current=restore.apply_overlays(restored,g,tool,ov)
        require(current["reselection_receipt"]["affected_original_archives"]==[],"reviewed overlay unexpectedly affects original archive member")
        e.write_json(out/"overlay-reselection.json",current["reselection_receipt"])
        e.write_json(out/"actual-native-admission.json",current["admitted"])
        e.write_json(out/"archive-receipt.json",current["archive_receipt"])
        print("ACTUAL_OVERLAYS",[(x["target"],x["new_native_sha256"]) for x in ov],flush=True)
        crt=runtime.admit_crt(provider,current,supp);sw=runtime.admit_swift_archive(provider,current,supp,tool)
        e.write_json(out/"actual-crt-supplement.json",crt["receipt"])
        e.write_json(out/"actual-swift56-supplement.json",sw["receipt"])
        support=current["support"]+[(crt["identity"],crt["path"])]
        require(len(support)==5 and len({t for t,_ in support})==5,"exact four old supports plus one actual CRT direct object")
        # Actual archive member reads inform symbol/provider diagnosis; never
        # insert individual archive members as extra direct object inputs.
        paths=[(t,s.checked_local(current["stage"],t)) for t in g["flat"]]+support
        defs,refs=e.selected_symbols(paths)
        for member in sw["members"]:
            f=member["path"];require(s.file_hash(f)==(member["sha256"],member["bytes"]),"Swift archive proof member changed")
            d,u=runtime.actor_nlist(f) if member["actor_legacy_min7"] else e.nlist(f)
            require(d==member["definitions"] and u==member["references"],"Swift archive actual member nlist changed")
            name="swiftCompatibility56:"+member["name"]
            for n,vs in d.items():defs.setdefault(n,[]).extend({"target":name,"weak":v} for v in vs)
            for n,vs in u.items():refs.setdefault(n,[]).extend({"target":name,"weak":v} for v in vs)
        require(s.file_hash(sw["path"])==(runtime.SWIFT_ARCHIVE_SHA,45520),"Swift regular archive changed after member verification")
        groups,rejected=e.observed_projection(old,defs,refs)
        initial_groups=sum(len(v) for v in groups.values())
        public=additional.public_system_additions(groups,old,defs,refs,provider,args.public_doc)
        swift=additional.swift20_additions(groups,old,defs,refs,args.swift_receipts)
        measured_locks=additional.two_measured_lock_additions(groups,old,defs,refs,provider,args.swift_receipts,args.public_lock_header)
        admitted_names={n for v in groups.values() for n in v}
        require(sum(len(v) for v in groups.values())==len(admitted_names),"conflicting provider projections")
        ifaces,group_receipt=e.render_observed(groups,out/"interfaces")
        e.write_json(out/"projected-provider-evidence.json",{"initial_exact_same_pin_observed_count":initial_groups,
              "all_admitted_interface_names":len(admitted_names),"actual_static_unresolved_before_providers":len(set(refs)-set(defs)),
              "remaining_static_unprojected":{k:v for k,v in rejected.items() if k not in admitted_names},
              "public_system":public,"swift20":swift,"two_actual_loaded_runtime_lock_facts":measured_locks,"providers":group_receipt,
              "provider_proof_not_Apple_SDK_or_current_runtime":True,"unobserved_compatibility48_not_blanket_admitted":True})
        actual_driver=e.original_driver(command,tool,current["stage"],out,args.export_list);e.write_json(out/"driver.json",actual_driver)
        require(not actual_driver["implicit_compiler_rt_paths"],"actual old driver implicit archive changed; reviewed supplement only")
        s.verify_archive_receipt(current["stage"],g,current["admitted"],current["archive_receipt"],ar=s.checked_tool(tool,"llvm-ar"))
        # Exact previous response bytes, original and explicit test-only omission.
        oldrsp=s.checked_local(current["proof"],"original.rsp").read_bytes()
        prodrsp=s.checked_local(current["proof"],"production-without-compute-test.rsp").read_bytes()
        require(oldrsp==s.response_bytes(g) and p.sha(prodrsp)==restore.PROD_RSP_SHA,"actual previous response bytes changed")
        (out/"original.rsp").write_bytes(oldrsp);(out/"production-without-compute-test.rsp").write_bytes(prodrsp)
        ld=s.checked_tool(tool,"ld64.lld");reports=[]
        for label,rsp in [("original-test-inclusive","original.rsp"),("production-without-compute-test","production-without-compute-test.rsp")]:
            output=out/(label+".dylib");map_path=out/(label+".map")
            argv=[ld,"--error-limit=0","-dylib","-arch","arm64","-platform_version","ios","15.0","15.0","-install_name","@rpath/Flutter.framework/Flutter",
                  "-application_extension","-dead_strip","-unexported_symbols_list",str(args.export_list.resolve()),
                  "-undefined","error","-filelist",str(out/rsp),"-why_load","-map",str(map_path),"-o",str(output)]+[str(f.resolve()) for _,f in support]+[str(sw["path"].resolve())]+ifaces
            require(not any(v in argv for v in ("-flat_namespace","dynamic_lookup","-U","-all_load","-force_load")),"unresolved/forced loading override forbidden")
            proc=subprocess.run(argv,cwd=current["stage"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=600,check=False)
            (out/(label+".stdout")).write_bytes(proc.stdout);(out/(label+".stderr")).write_bytes(proc.stderr)
            stderr=proc.stderr.decode("utf-8","replace");stdout=proc.stdout.decode("utf-8","replace")
            missing=sorted(set(re.findall(r"^ld64\.lld: error: undefined symbol: (.+)$",stderr,re.M)))
            lines=[l for l in (stdout+"\n"+stderr).splitlines() if "libswiftCompatibility56-candidate.a(" in l]
            other=[l for l in stderr.splitlines() if l.startswith("ld64.lld: error:") and "undefined symbol:" not in l]
            report={"profile":label,"exit":proc.returncode,"argv":argv,"rsp_sha256":s.file_hash(out/rsp)[0],
                "actual_unique_undefined":missing,"actual_unique_undefined_count":len(missing),"other_link_errors":other,
                "error_limit_unlimited":True,"actual_swiftCompatibility56_archive_load_evidence":lines,
                "natural_archive_search_only":True,"runtime_force_load_override_used":False,
                "strict_undefined_error_link":proc.returncode==0,"framework_created":False,"actual_SDK_used":False,"device_runtime_verified":False,
                "system_provider_runtime_verified":False,"original_slot_count":3070 if label=="original-test-inclusive" else 3069}
            if proc.returncode==0:
                hh,nn=validate_candidate(output);report.update(diagnostic_dylib_sha256=hh,diagnostic_dylib_bytes=nn)
                try:
                    info=candidate.inspect_dylib(output,label,groups)
                    e.write_json(out/(label+".candidate-macho-metadata.json"),info)
                    report.update(candidate_inspection_completed=True,native_candidate_structural_core_ok=info["native_candidate_structural_core_ok"],
                                  actual_export_count=info["actual_export_count"],actual_dynamic_import_count=info["actual_dynamic_import_count"],
                                  actual_weak_dynamic_import_count=info["actual_weak_dynamic_import_count"],
                                  production_all_three_shader_payload_hashes_match=info["production_all_three_shader_payload_hashes_match"])
                except Exception as exc:
                    report.update(candidate_inspection_completed=False,native_candidate_structural_core_ok=False,candidate_inspection_error=str(exc))
            elif output.exists():output.unlink()
            reports.append(report);e.write_json(out/(label+".json"),report)
            print("ACTUAL_REPLAY_STRICT",label,proc.returncode,len(missing),other,"SWIFT_ARCHIVE_EXTRACTION",lines,flush=True)
        e.write_json(out/"strict-summary.json",{"engine":p.ENGINE,"reports":reports,"baseline_snapshot":restore.SNAPSHOT,
            "actual_source_overlay_count":7,"actual_CRT_direct_supplement":1,"actual_Swift56_regular_archive_supplement":1,
            "canonical_credit_added":0,"framework_created":False,"system_provider_runtime_verified":False,
            "raw_lto_materialized":False,"actual_download_count":provider.requests,"actual_download_bytes":provider.bytes,
            "old_baseline_actual_undefined_count":63,"previous_actual_replay_undefined_count":2,"prior_artifacts_modified":False})
        return 0 if all(r["exit"]==0 for r in reports) else 2
if __name__=="__main__":raise SystemExit(main())
