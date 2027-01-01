#!/usr/bin/env python3
"""Separately locked observed/source-backed system interface projections.
No system bodies, SDK, stock engine object, or guessed providers."""
import json,pathlib
import admission as a
import planner as p
import strict_native as s
import strict_execute as e

PUBLIC_DOC_SHA="e61b2d04cbe04651e73b0c1e6f12ef942fb43872b0ede00356998f8c2d50eb6f"
SWIFT_PROOF_SHA="10cde6ae30e30bbe078014b3c668b656d3705c7e18be6e98cb2c15c2fb524ff0"
SWIFT_REUSE_SHA="8188f18ccddedd3e4278d0e3a10cc0487338fef74770846132f735b39926e97b"
SWIFT_EXTERNAL_SHA="07eb079805c4fbf1b197d9f856ae515a4e08227c306b6a61d50ed72299f5fc1d"
CF={"artifact_id":18322672848,"zip_bytes":1345,"zip_sha256":"973bcaec37ce6ca07d940dec0110219695671db7ef816fefc599344f5f1bc64b","expires_at":None}
OBJC={"artifact_id":18335440449,"zip_bytes":1752,"zip_sha256":"b2a35c3b6534cef105b30db42883c6616529850bd810a38d280cfad50b8c77eb","expires_at":None}
SDL={"artifact_id":18325703607,"zip_bytes":13142,"zip_sha256":"527e855e5339fdb4a6b0bd319a85a2fbe2fce5f4538c1993d070c14a02f63589","expires_at":None}
SYSTEM="/usr/lib/libSystem.B.dylib"
OBJC_PATH="/usr/lib/libobjc.A.dylib"
CF_PATH="/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
SWIFT_CORE="/usr/lib/swift/libswiftCore.dylib"
LIBC={"_tolower","_toupper","_isxdigit","_isdigit_l","_isxdigit_l","_sigemptyset","_sigfillset","_sigaddset",
      "_realpath","_ferror","_feof","_fgets","_strsignal","_usleep","_exit"}
KERNEL={"_faccessat","_mkdirat","_mach_timebase_info","_mach_absolute_time","_mach_error_string","_vm_read_overwrite",
        "_thread_get_state","_thread_suspend","_thread_resume"}
def require(ok,msg):s.require(ok,msg)
def local_lock(path,sha,size):
    raw=pathlib.Path(path).read_bytes();require(len(raw)==size and p.sha(raw)==sha,"exact reviewed metadata lock mismatch "+str(path));return raw
def artifact_json(provider,expected,name,sha,size):
    with provider(expected) as (f,meta):
        with a.verified_zip(f,meta,expected) as (z,_):
            raw=a.read_small(z,name);require(len(raw)==size and p.sha(raw)==sha,"independent provider proof member mismatch")
            return p.json_data(raw)
def library_contract(old,path):
    contracts=[]
    for record in old["records"].values():
        rows=[r for r in record["load_dylibs"] if r["install_name"]==path]
        require(len(rows)==1,"old same-pin library contract absent/ambiguous: "+path)
        r=rows[0];contracts.append((r["ordinal"],path,r["current_version"],r["compatibility_version"],r["load_command"]))
    require(len(contracts)==2 and contracts[0]==contracts[1],"old cross-variant library contract differs: "+path)
    return contracts[0]

def add_confirmed(groups,old,defs,refs,n,path,evidence,*,actual_strong=True):
    """Only actual retained consumer references, never blanket entire libraries."""
    if n in defs:return {"symbol":n,"not_admitted":"actual local selected definition exists"}
    if n not in refs:return {"symbol":n,"not_admitted":"no actual selected external reference"}
    if actual_strong:
        require(any(not x["weak"] for x in refs[n]),"reviewed strong actual reference missing: "+n)
    key=library_contract(old,path)
    require(key[4]=="0xc","confirmed ordinary provider must be old ordinary load")
    require(not any(n in syms for syms in groups.values()),"observed/additional provider duplicated symbol "+n)
    groups.setdefault(key,{})[n]={"actual_native_refs":refs[n],"evidence":evidence,"provider_definition_runtime_verified":False}
    return {"symbol":n,"library_contract":key,"kind":evidence["kind"]}

def public_system_additions(groups,old,defs,refs,provider,public_doc):
    # Exact reviewed public source declarations, real build-chain and reexport
    # metadata. A public source fact is distinct from actual old binary import.
    doc=local_lock(public_doc,PUBLIC_DOC_SHA,9907).decode("utf-8")
    require(len(LIBC)==15 and len(KERNEL)==9 and all(n in doc for n in LIBC|KERNEL),"public source evidence map incomplete")
    require("c23b51183e46e613375dc7639fb4bf11fbf59ba8" in doc and "-Wl,-reexport-l" in doc
            and "71bbe350ab79eef58113991d817ccc6165061a64" in doc
            and "f6217f891ac0bb64f3d375211650a4c1ff8ca1ea" in doc,"public reexport/source lock missing")
    result=[]
    for n in sorted(LIBC|KERNEL):
        result.append(add_confirmed(groups,old,defs,refs,n,SYSTEM,{"kind":"public_source_and_real_reexport_diagnostic_only",
                "reviewed_doc_sha256":PUBLIC_DOC_SHA,"actual_implementation_library":"/usr/lib/system/libsystem_c.dylib" if n in LIBC else "/usr/lib/system/libsystem_kernel.dylib",
                "apple_Libc_pin":"71bbe350ab79eef58113991d817ccc6165061a64" if n in LIBC else None,
                "apple_xnu_pin":"f6217f891ac0bb64f3d375211650a4c1ff8ca1ea" if n in KERNEL else None,
                "umbrella_Libsystem_pin":"c23b51183e46e613375dc7639fb4bf11fbf59ba8",
                "same_pin_symbol_observed":False,"exact_old_SDK_export_verified":False}))
    cf=artifact_json(provider,CF,"observed-corefoundation-provider.json","fe7c4305b51bab9d484ea1d99d29fda85681e3ab64f524bcebc0fd30e57a1c9a",3015)
    require(cf["binary"]["platform"]==2 and cf["binary"]["minimum_ios"]=="12.0" and cf["binary"]["separate_foundation_load"]["name"]=="/System/Library/Frameworks/Foundation.framework/Foundation","actual independent CF metadata mismatch")
    for n in ("_NSInternalInconsistencyException","_OBJC_CLASS_$_NSException"):
        obs=cf["binary"]["actual_imports"][n]
        require(obs["external_undefined"] is True and obs["weak"] is False and obs["ordinal"]==20
                and obs["library"]["name"]==CF_PATH and obs["library"]["load_command"]=="0xc","actual independent CF provider mismatch")
        result.append(add_confirmed(groups,old,defs,refs,n,CF_PATH,{"kind":"independent_public_binary_observation",
                     "artifact":CF,"actual_observation":obs,"same_pin_symbol_observed":False}))
    ob=artifact_json(provider,OBJC,"provider-observation.json","a3b339f52da824e9b12b6b8cb8dbcc35970155f5702902db11f22010595b09de",7933)
    by=[r for r in ob["observations"] if r["repository"]=="Aidoku/Aidoku" and r["release_tag"]=="v0.4"]
    require(len(by)==1 and by[0]["platform"]==2 and by[0]["minimum_os"]==[[14,0,0]],"actual independent ObjC observation mismatch")
    r=by[0]["observed"]["_objc_getClass"]
    require({x["source"] for x in r}=={"actual_nlist_undefined","actual_chained_fixups_import"} and all(x["ordinal"]==3 and x["name"]==OBJC_PATH and x["load_command"]=="0xc" and x["weak_reference"] is False for x in r),"actual objc_getClass provider mismatch")
    result.append(add_confirmed(groups,old,defs,refs,"_objc_getClass",OBJC_PATH,{"kind":"independent_public_binary_observation",
                           "artifact":OBJC,"actual_observations":r,"same_pin_symbol_observed":False}))
    sdl=artifact_json(provider,SDL,"independent-ios-import-evidence.json","2babcf6b27b922beaaa4b640d4c405262ad14e5dc2e01d7bcb3670602dfbc848",5811)
    r=sdl["observed_imports"]["___objc_personality_v0"]
    require(sdl["mach_o"]["platform"]==2 and r==[{"install_name":OBJC_PATH,"ordinal":12,"source":"LC_DYSYMTAB.nlist","weak_reference":False}]
            and sdl["loaded_libraries"][11]["install_name"]==OBJC_PATH and sdl["loaded_libraries"][11]["load_command"]=="0xc","actual ObjC personality provider mismatch")
    result.append(add_confirmed(groups,old,defs,refs,"___objc_personality_v0",OBJC_PATH,{"kind":"independent_public_binary_observation",
                           "artifact":SDL,"actual_observations":r,"same_pin_symbol_observed":False}))
    require("049b95f4c01b266e9117994058066d4099e52f60" in doc and "b5433ea2fbdd34362632b859aa08d7389609ac42" in doc,"actual objc retain handoff declaration/implementation evidence absent")
    result.append(add_confirmed(groups,old,defs,refs,"_objc_retainAutoreleaseReturnValue",OBJC_PATH,{"kind":"public_source_and_real_dylib_build_diagnostic_only",
                           "reviewed_doc_sha256":PUBLIC_DOC_SHA,"objc4_pin":"fb265098298302243cd7eeaa1f63f0ba7786dd9a",
                           "actual_OBJC_EXPORT_iOS5":True,"same_pin_symbol_observed":False,"exact_old_SDK_export_verified":False}))
    return result

def swift20_additions(groups,old,defs,refs,receipt_dir):
    root=pathlib.Path(receipt_dir)
    proof=p.json_data(local_lock(root/"swift-stdlib-20-provider-receipt.json",SWIFT_PROOF_SHA,47026))
    reuse=p.json_data(local_lock(root/"compatibility56-reuse-receipt.json",SWIFT_REUSE_SHA,27262))
    potential=p.json_data(local_lock(root/"compatibility56-external-import-observations.json",SWIFT_EXTERNAL_SHA,53185))
    require(proof["schema"]=="old-3479-independent-swift-stdlib-20-import-receipt-v1" and proof["old_engine"]==p.ENGINE
            and proof["old_original_target_count_credit"]==0 and proof["no_apple_binary_or_sdk_retained"] is True
            and proof["actual_device_runtime_verified"] is False and len(proof["entries"])==20
            and proof["old_full_diagnostic"]["member_sha256"]=="863c9f8a2d059e27ade6ac6e0a7ed267d5c6e2b70eb6d1d26ba690f14f73159d"
            and proof["old_system_contract"]["member_sha256"]==e.OBS_JSON,"exact reviewed Swift20 import receipt mismatch")
    lc=library_contract(old,SWIFT_CORE)
    require(lc==(20,SWIFT_CORE,0,0,"0xc"),"old real libswiftCore contract mismatch")
    require(all(r["install_name"]==SWIFT_CORE and r["ordinal"]==20 and r["current_version"]==r["compatibility_version"]==0 and r["load_command"]=="0xc"
                for r in proof["old_system_contract"]["same_pin_library_contract_both_variants"].values()),"Swift proof old library contract differs")
    sources=proof["independent_application_sources"]
    require(sources["aidoku91"]["minimum_os"]==[[15,0,0]] and sources["aidoku91"]["platform"]==2 and sources["aidoku91"]["publisher_digest_confirmed"] is True
            and sources["altstore23"]["minimum_os"]==[[17,4,0]] and sources["altstore23"]["platform"]==2 and sources["altstore23"]["publisher_digest_confirmed"] is True,
            "actual independent Swift apps minOS/platform/digest evidence")
    result=[]
    for n,r in sorted(proof["entries"].items()):
        require(r["provider"]==SWIFT_CORE and r["reference_strength"]=="strong" and r["same_pin_symbol_observed"] is False
                and r["exact_old_linker_diagnostic"].startswith("ld64.lld: error: undefined symbol: "+n+"\n"),
                "Swift20 actual diagnostic/provider scope differs")
        for app in ("aidoku91","altstore23"):
            rows=r["independent_observations"][app]
            require({x["source"] for x in rows}=={"actual_nlist_undefined","actual_chained_fixups_import"}
                    and all(x["name"]==SWIFT_CORE and x["load_command"]=="0xc" and x["weak_reference"] is False and x["ordinal"]>0 for x in rows),
                    "Swift20 independent app strong provider mismatch")
        require(all(x["weak_reference"] is False and any(y["target"]==x["target"] and y["weak"] is False for y in refs.get(n,[]))
                    for x in r["old_actual_native_refs"]),"old Swift20 exact actual selected strong refs changed")
        result.append(add_confirmed(groups,old,defs,refs,n,SWIFT_CORE,{"kind":"independent_two_public_binary_observations",
                           "reviewed_receipt_sha256":SWIFT_PROOF_SHA,"exact_old_actual_refs":r["old_actual_native_refs"],
                           "actual_independent_observations":r["independent_observations"],"same_pin_symbol_observed":False}))
    # Only exact known old live 20 are added. Archive external48 proof remains
    # evidence for later actual unresolved/extraction events, not blanket projection.
    require(reuse["natural_archive_search_only"] is True and reuse["canonical_original_slot_credit"]==0
            and reuse["actual_device_runtime_verified"] is False and len(reuse["members"])==15
            and len(potential["observations"])==48,"reviewed separately locked Swift archive metadata mismatch")
    return {"actual_swift20_projection":result,"compatibility56_reuse_receipt_sha256":SWIFT_REUSE_SHA,
            "compatibility56_external_observations_sha256":SWIFT_EXTERNAL_SHA,"potential_archive_imports_not_automatically_admitted":True}

# Exact previously measured old replay after all seven overlays and real CRT/
# natural Swift56 archive, only two actual live undefineds remained.
PREVIOUS_REPLAY={"artifact_id":18417492130,"zip_bytes":363939,"zip_sha256":"6e85e1050d50b6c7f1cf65c920787703e815c25a5b31710b7ead85dd1c617e5e","expires_at":None}
PREVIOUS_REPLAY_SUMMARY_SHA="387ca8cfe8d17fdb6e70be32cedc0ba5583a59c70207d650a6dfa63e61f07fe5"
LOCK_HEADER_PIN="215b09856ab5765b7462a91be7076183076600df"
LOCK_HEADER_SHA="02125eb8da23e895cfdb26767960da1cc51b43bc27c7d377866beb7d19b9d1f2"
LOCK_HEADER_BLOB="5c46f28e94697e440ed5c85626b61241624593fe"
LOCK_PAIR={"_os_unfair_lock_lock","_os_unfair_lock_unlock"}
def two_measured_lock_additions(groups,old,defs,refs,provider,receipt_dir,public_lock_header):
    """Only actual pulled archive member's two real previous errors.

    Public source declares iOS10+; actual selected target min15. Independent
    real min15 and min17.4 app imports are strong. Old stock weak facts are
    preserved, not reclassified; actual stronger evidence is separate.
    """
    import hashlib
    header=local_lock(public_lock_header,LOCK_HEADER_SHA,5506)
    require(hashlib.sha1(b"blob "+str(len(header)).encode()+b"\0"+header).hexdigest()==LOCK_HEADER_BLOB,
            "authoritative public lock header Git blob mismatch")
    text=header.decode("utf-8")
    require("#define OS_UNFAIR_LOCK_AVAILABILITY" in text and "__API_AVAILABLE(macos(10.12), ios(10.0), tvos(10.0), watchos(3.0))" in text,
            "actual public lock header iOS10 availability missing")
    for name in ("os_unfair_lock_lock","os_unfair_lock_unlock"):
        require("OS_UNFAIR_LOCK_AVAILABILITY\nOS_EXPORT OS_NOTHROW OS_NONNULL_ALL\nvoid "+name+"(os_unfair_lock_t lock);" in text,
                "actual public lock function declaration missing")
    with provider(PREVIOUS_REPLAY) as (f,meta):
        with a.verified_zip(f,meta,PREVIOUS_REPLAY) as (z,_):
            raw=a.read_small(z,"strict-summary.json");require(len(raw)==16183 and p.sha(raw)==PREVIOUS_REPLAY_SUMMARY_SHA,"actual previous replay summary lock mismatch")
            sm=p.json_data(raw);require(sm["engine"]==p.ENGINE and sm["old_baseline_actual_undefined_count"]==63
                  and sm["actual_source_overlay_count"]==7 and sm["actual_CRT_direct_supplement"]==sm["actual_Swift56_regular_archive_supplement"]==1
                  and sm["baseline_snapshot"]["artifact_id"]==18415518741,"actual previous replay baseline/features differ")
            for report in sm["reports"]:
                require(report["exit"]==1 and set(report["actual_unique_undefined"])==LOCK_PAIR and report["actual_unique_undefined_count"]==2
                        and report["error_limit_unlimited"] is True and report["natural_archive_search_only"] is True
                        and report["runtime_force_load_override_used"] is False and "-force_load" not in report["argv"]
                        and report["other_link_errors"]==[],"actual previous measured strict frontier differs")
                require(any("forced load" in line and "libswiftCompatibility56-candidate.a(stdlib_toolchain_Compatibility56_Concurrency_MutexPThread.cpp.o)" in line for line in report["actual_swiftCompatibility56_archive_load_evidence"]),
                        "actual previous Swift archive member not naturally extracted")
                stderr=a.read_small(z,report["profile"]+".stderr");require(len(stderr)==1800 and p.sha(stderr)=="cbd02e57b05b972ce5ddf38dd9fcf4083a60329f57b5d335bdd6a50bb0668e6c",
                        "actual previous strict stderr lock mismatch")
                for name in LOCK_PAIR:
                    require(("ld64.lld: error: undefined symbol: "+name+"\n").encode() in stderr and b"libswiftCompatibility56-candidate.a(stdlib_toolchain_Compatibility56_Concurrency_MutexPThread.cpp.o)" in stderr,
                            "actual live archive error absent")
    proof=p.json_data(local_lock(pathlib.Path(receipt_dir)/"compatibility56-external-import-observations.json",SWIFT_EXTERNAL_SHA,53185))
    apps=proof["independent_application_sources"]
    require(apps["aidoku91"]["minimum_os"]==[[15,0,0]] and apps["aidoku91"]["platform"]==2 and apps["aidoku91"]["publisher_digest_confirmed"] is True
            and apps["altstore23"]["minimum_os"]==[[17,4,0]] and apps["altstore23"]["platform"]==2 and apps["altstore23"]["publisher_digest_confirmed"] is True,
            "actual independent lock provider app evidence differs")
    result=[]
    for n in sorted(LOCK_PAIR):
        r=proof["observations"][n]
        require(r["must_check_actual_archive_extraction_and_existing_link_provider"] is True,"archive evidence actual extraction gate missing")
        for variant,record in old["records"].items():
            actual,why=e.contract(record,n)
            require(why is None and actual==(1,SYSTEM,88866816,65536,"0xc",True)
                    and r["same_pin_import_observations"][variant]==record["observed_imports"][n],"old actual weak observation must remain exact")
        for app in ("aidoku91","altstore23"):
            observations=r["independent_import_observations"][app]
            require({v["source"] for v in observations}=={"actual_nlist_undefined","actual_chained_fixups_import"}
                    and all(v["name"]==SYSTEM and v["load_command"]=="0xc" and v["weak_reference"] is False and v["ordinal"]>0 for v in observations),
                    "independent real strong System lock provider evidence differs")
        actual=[v for v in refs.get(n,[]) if v["target"]=="swiftCompatibility56:stdlib_toolchain_Compatibility56_Concurrency_MutexPThread.cpp.o"]
        require(actual and all(v["weak"] is False for v in actual),"actual current selected archive member strong reference differs")
        result.append(add_confirmed(groups,old,defs,refs,n,SYSTEM,{"kind":"actual_pulled_archive_member_and_independent_strong_provider_public_ios10_availability",
            "previous_actual_replay_artifact":PREVIOUS_REPLAY,"previous_actual_replay_summary_sha256":PREVIOUS_REPLAY_SUMMARY_SHA,
            "public_darwin_libplatform_source_pin":LOCK_HEADER_PIN,"public_header_sha256":LOCK_HEADER_SHA,
            "public_header_git_blob":LOCK_HEADER_BLOB,"public_iOS10_availability_observed":True,
            "old_same_pin_weak_observations_preserved":r["same_pin_import_observations"],
            "independent_strong_observations":r["independent_import_observations"],
            "actual_prior_archive_member_naturally_loaded":True,"exact_receipt_sha256":SWIFT_EXTERNAL_SHA,
            "exact_old_SDK_export_verified":False}))
    require(len(result)==2,"only two measured lock provider facts allowed")
    return result
