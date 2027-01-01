#!/usr/bin/env python3
"""Concrete measured producer adapters for old geometry/availability and AX overlays."""
import hashlib,json,pathlib
import admission as a
import planner as p
import strict_native as s
import strict_execute as e
import restore_stage as restore

SKIA_LOCK={
 "artifact":{"artifact_id":18415603801,"zip_bytes":638024,"zip_sha256":"9bf365f196d387b8e489c7fce9cbf43837f7c60cd664646e41271433f12ef2c3","expires_at":None},
 "manifest_path":"skia-geometry-availability-replacements.json","manifest_sha256":"556600fb001ecdd30ade817d771c1e4f5331af274a111d49df5d38e969b4c042","manifest_bytes":32713,
 "control_path":"skia-control-provenance.json","control_sha256":"e756e85a0a444f28dc73065d3d94efe317914c586235afac1278b53750bde28a","control_bytes":32455,
 "targets":[{
 "target":"obj/flutter/third_party/skia/src/ports/fontmgr_mac_ct.SkScalerContext_mac_ct.o",
 "prior_artifact_id":18379829652,"prior_artifact_zip_sha256":"241258da8652debc1c2f1abbe7ccda36cc0bd0bbc31d48f41505d1836394d728",
 "prior_native_sha256":"030032cc992113a59405cef315c25ae619af0d0ab406af586fb73c795f8520ae","prior_native_bytes":423552,
 "prior_raw_sha256":"07308d20a1eb00e037e94e2a2c5a99be52b279695cda3effe2a8af05d3028de7","prior_raw_bytes":565568,
 "native_sha256":"604c1a970e264a34766523cecae737c38716b66678f187a0fa2b7b15fd93fa88","native_bytes":423664,
 "raw_sha256":"9a4dd4ee84c2afc6cb6b079971fd27612a4bae329647adfabc8ef2d6966048af","raw_bytes":565680,
 "source_sha256":"51ae02f432f2a9c730e750cae26c21e0bcc5bb6a84836f0354aff0389bc19b0b",
 "removed_undefined":["_CGAffineTransformMake","_CGPointApplyAffineTransform","_CGSizeApplyAffineTransform"],"added_undefined":[],"weak_imports_changed":[]}],
 "evidence":[
 ("geometry-public-evidence/skia-CGAffineTransform.h.patch",1706,"ea4053c15bad120923f77dbfada842b302c9532a4c0a295ca72e1f9c2a5e1478"),
 ("geometry-public-evidence/CGAffineTransform.h",1452,"1c5abed506bb34a4c4219851038d8d6d5b82cec5adc5b35835b45bdcefcdeba6"),
 ("geometry-public-evidence/CGGeometry.h",2297,"58a68ae698f70b85e1b0bcf291a2249a39f6b215cea14052daaf0fd601ee089f"),
 ("geometry-public-evidence/CoreGraphics.c",17711,"268fbea6ee92d67643e0b353af312c10956b239ee68afc8aa5af6e9b1aaacaae")]}
SHELL_LOCK=json.loads(r"""{"artifact":{"artifact_id":18417165389,"zip_bytes":3735424,"zip_sha256":"b7d4aa2c4cf3d74817711a5ec199fd41cb7a35d3bb00dccb6c07ecde6b448bc3","expires_at":null},"manifest_path":"shell-geometry-availability-replacements.json","manifest_sha256":"5ff7ec75e4c5bd37a70cd40df6b1818ee5cd3968186c9958f0474051534d5f1f","manifest_bytes":278567,"control_path":"shell-control-provenance.json","control_sha256":"698b661fb35a2ab1e150e96601b9a2f15e915639fbf69639c63ada4ba0869c26","control_bytes":276722,"targets":[{"target":"obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterPlatformViews.o","prior_artifact_id":18413444790,"prior_artifact_zip_sha256":"7164c03873b5ce991f537a055b6a16550a07aeda0a44d282aca3543378a3e495","prior_native_sha256":"22e3dec29d1df8d8c2c421e2b0cf45295ad41d6619eee749f32d4583a3f8d7c2","prior_raw_sha256":"2cac0a34b5be4a00737edb0a7504cf7d403b6a88a61e05c26e6a2a157a25efbc","native_sha256":"dc5cf5e04bd3fc2d2465d5a58703ab28856e99821b04ccd0103d6fb0b00c239f","native_bytes":486584,"raw_sha256":"9f6b3a791d2fed979b6821aef676816f109c6b4b57ed3719a3aa36ea44f5ae47","raw_bytes":613600,"source_sha256":"499e9ec2161f773648a253ea6c5a986ae5ba27a0b2022cd4b3c918ccfe9fda39","removed_undefined":["_CGAffineTransformMake"],"added_undefined":[],"weak_imports_changed":[],"prior_native_bytes":486376,"prior_raw_bytes":613424},{"target":"obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterView.o","prior_artifact_id":18412949213,"prior_artifact_zip_sha256":"67f42b7d955098cf914e8230753c5babf478d8534c90b0ca26363e8aa924abf1","prior_native_sha256":"3d9d5a936b54b9802f4bdf14695aa3fa04078d68fbc422afc8c4ad1834b98ff9","prior_raw_sha256":"79224704031b03142ed32454c46ee4f274d41403bd7eeb7b99250855419127c6","native_sha256":"b3db21b129daa9ca49c557f17d255c0a9a4ab5d9734ef59c3d1b130dc6812e58","native_bytes":2255536,"raw_sha256":"7d835abbe233d37d410eddc81f9c04b64c9f1e55af6f0b1828bde89c0a422db7","raw_bytes":2997952,"source_sha256":"d3ee45d97b725bb22f11c161693cd77a4c6bf05dbc46cbcb73615854162b092d","removed_undefined":["_CGSizeEqualToSize"],"added_undefined":[],"weak_imports_changed":[],"prior_native_bytes":2255800,"prior_raw_bytes":2997984},{"target":"obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_surface_metal_impeller.o","prior_artifact_id":18412949213,"prior_artifact_zip_sha256":"67f42b7d955098cf914e8230753c5babf478d8534c90b0ca26363e8aa924abf1","prior_native_sha256":"0cbcc01d10e53135578dded2531d68915911e894b23323dc11e1c19af199e85f","prior_raw_sha256":"752d0f1ec386481ecf03d7284515bc759c50c3b39ce5747b71fefc42ff9d971c","native_sha256":"6a954ed8c7832ba259d0eedfe3541f35f1e63a8e37e02ac414e5e7a7d9afb22e","native_bytes":1413080,"raw_sha256":"a82d37071d9e1132b751deb73c83cc82eadb13e6fd1c2681792c099993073720","raw_bytes":1851424,"source_sha256":"bf1e9555d34a5a697eb1902adbccb5533e7b5550bd6d090976e13be90a1cdefd","removed_undefined":["_CGSizeEqualToSize"],"added_undefined":[],"weak_imports_changed":[],"prior_native_bytes":1413200,"prior_raw_bytes":1851376},{"target":"obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterTextInputPlugin.o","prior_artifact_id":18414191844,"prior_artifact_zip_sha256":"12e890cb09884b5965bdd882de1942bc043ffd8caf232f98fdf7f5c16d4d9f25","prior_native_sha256":"445edb7d3106ef3807082eff302440502e110455a68161c0bdaa27f7dfcccebe","prior_raw_sha256":"a7970333fcc7b6d9130976ff93f3d7abb8628274843194bb2e099bf17391bb84","native_sha256":"8ea495fbac1d463e98fee4a21ac08aa05d29c81b3edc693144b50179a6129159","native_bytes":707264,"raw_sha256":"3f7999e73b1347b2c32e271d8fcfdeb80015401972deb330f571687f31f9501d","raw_bytes":783360,"source_sha256":"6d11c9a3d5d6eafc974b83ffd1c06038dc52100d2d31b2908394211e77d21de1","removed_undefined":[],"added_undefined":[],"weak_imports_changed":["_OBJC_CLASS_$_UIEditMenuConfiguration","_OBJC_CLASS_$_UIEditMenuInteraction"],"prior_native_bytes":707264,"prior_raw_bytes":783360},{"target":"obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterViewController.o","prior_artifact_id":18414895982,"prior_artifact_zip_sha256":"69e35c3afc611f31bb9704d5ecf30c9c730c138d4fa67bc81e40735a672dbacb","prior_native_sha256":"2d16a2d85266f982aae9a3a52f6be3567a08fa70a9ee7d7ac5ab90667d761973","prior_raw_sha256":"d1d61788de79b5b0bffea11ad7fd94f0ffc522ab9073ef80339d44e592e8d831","native_sha256":"46c5c4ee34972230a742867313a53ddfdcb0c5d1188d7fd30843c8a67f0cc986","native_bytes":665736,"raw_sha256":"c60e1f0f34276324e2cfb1d9a048c876b0ae27e68e7db824ed39a20fbf991524","raw_bytes":763792,"source_sha256":"0f93f5ededef689fb4799a191078290210892a1c38e5fbba5446c87fc962cfd9","removed_undefined":["_CGPointEqualToPoint","__os_log_impl"],"added_undefined":["__os_log_error_impl"],"weak_imports_changed":["_OBJC_CLASS_$_UIWindowSceneGeometryPreferencesIOS"],"prior_native_bytes":665808,"prior_raw_bytes":763744}],"evidence":[["geometry-public-evidence/shell-CGGeometry.h.patch",648,"2a5d0b5b674dda81ab0147203a736bd18e6e646135ae4d7203a2edf6ca4995ad"],["geometry-public-evidence/shell-CGAffineTransform.h.patch",780,"5fa132e8164a5fc4c0fd962f4a08c55f991eb4eaacdd33f98d570dd1a5777daf"],["geometry-public-evidence/shell-UIEditMenuInteraction.h.patch",1114,"e27b1ff0a9547ec95a47c986f9765b7dca837e093595f27540ec84bdfb92da9e"],["geometry-public-evidence/shell-UIOrientation.h.patch",536,"1ffce70c3c075b354f29dd8d05d296239c3f3bd2bcd0a4f0fa457e784b67909a"],["geometry-public-evidence/old-error-log-header.patch",1813,"59b037a8be1a9faa87ccfcccafddc3a8c71df46fe91a9c7c0aed55b519a99ec5"],["geometry-public-evidence/official-point-log-instruction-proof.json",1759,"c96b94204d4ddda2b49e3e5f2d81b1a6d88e8280d83b5d02f9e22ec638465f0d"],["geometry-public-evidence/log-error-fixture-symbols.json",642,"2c98a269bb36b317c7e4633f3c7c841b1da0985b487ab26bb3694735b697e1f8"],["geometry-public-evidence/log-error-fixture.ll",3987,"0c51e713dd37931c8eeafe9e35b6354271bca8ffc3be93b4941a9c617aca5d55"],["geometry-public-evidence/NSMutableSet-public-capacity-declaration.h",143,"6362fca1b5d0da9adac0cc1c9eed555a3026329da40d57ba202e30147d6259b7"],["geometry-public-evidence/availability-fixture-symbols.json",601,"22ea6725756c26202c530b345fa2da64628a6a041c902a72de479fd97034d038"]]}""")
AX={"artifact_id":18416299988,"zip_bytes":41257,"zip_sha256":"6331dcd6e45a2e95d7dff698ac90a2c985edf767715a3156189fb1acda1dc070","expires_at":None}
AX_TARGET="obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/AccessibilityFeatures.o"
AX_PRIOR="263a214c1a0cc24082d3b2a48245a79beb70955336698ae86e2e9fd2fc170c36"
AX_NEW="59cbba9d5cadc2a613861b2e6010ee9d74552561746b368cc38727139f8fe12f"
AX_MANIFEST="473feb44de1432402baaf7f12bad376e79b868166cb820c9d9656e371a255d4c"
AX_REMOVED={"_AXAnimatedImagesEnabled","_AXAnimatedImagesEnabledDidChangeNotification","_AXPrefersNonBlinkingTextInsertionIndicator"}
AX_ADDED={"_$sSo21AccessibilitySettingsV0A0E21animatedImagesEnabledSbvgZ","_$sSo21AccessibilitySettingsV0A0E40prefersNonBlinkingTextInsertionIndicatorSbvgZ","_$sSo21AccessibilitySettingsV0A0E42animatedImagesEnabledDidChangeNotificationSo18NSNotificationNameavgZ"}
def require(ok,msg):s.require(ok,msg)
def materialize_native(scratch,name,body):
    root=pathlib.Path(scratch);require(root.is_dir() and not root.is_symlink(),"overlay private scratch missing")
    dest=root/p.path(name)
    require(dest.parent==root and not dest.exists() and not dest.is_symlink(),"overlay destination collision")
    with dest.open("xb") as out:out.write(body)
    return dest

def read_locked(z,name,n,h):
    b=a.read_small(z,name);require(len(b)==n and p.sha(b)==h,"actual overlay evidence member mismatch "+name);return b
def driver(row,g,t):
    old=row["historical_driver"];actual=row["actual_driver"];prefix="/home/runner/work/_temp/engine-3479-pure-linux"
    require(old==g["commands"][t] and row["path_only_rebase"] is True and old[0].startswith(prefix+"/"),"actual overlay historical driver mismatch")
    suffix=old[0][len(prefix):];require(actual[0].endswith(suffix),"actual overlay driver suffix")
    new=actual[0][:-len(suffix)];require(bool(new) and actual==[x.replace(prefix,new) for x in old],"actual overlay driver changed beyond path-only rebase")
    require(row["cc1-proof_exit"]==row["compile_exit"]==row["native-lower_exit"]==0 and row["native_platform"]==[[2,983040]],"actual producer compile/target evidence")
    return p.sha(json.dumps(old,separators=(",",":")).encode())
def symbol_maps(path):
    d,u=e.nlist(path);return {"defined":{k:sorted(v) for k,v in d.items()},"undefined":{k:sorted(v) for k,v in u.items()}}
def prior_row(restored,t):
    rows=[r for r in restored["admitted"]["ordered_native_receipts"] if r["target"]==t]
    require(len(rows)==1,"missing/duplicate old selected target");return rows[0]

def admit_geometry_batch(provider,lock,g,restored,scratch):
    """One verified producer ZIP per reviewed actual batch (no repeated hydration)."""
    expected=p.zip_record(lock["artifact"]);result=[]
    with provider(expected) as (f,meta):
        with a.verified_zip(f,meta,expected) as (z,names):
            raw=read_locked(z,lock["manifest_path"],lock["manifest_bytes"],lock["manifest_sha256"])
            craw=read_locked(z,lock["control_path"],lock["control_bytes"],lock["control_sha256"])
            rr=p.json_data(raw);cc=p.json_data(craw)
            rows={x["target"]:x for x in rr};controls={x["target"]:x for x in cc}
            target_specs={x["target"]:x for x in lock["targets"]}
            require(len(rows)==len(rr)==len(target_specs)==len(lock["targets"]) and set(rows)==set(target_specs)
                    and len(cc)==len(controls) and set(target_specs)<=set(controls),"actual geometry batch slots differ from reviewed lock")
            for name,n,h in lock["evidence"]:read_locked(z,name,n,h)
            for t,exp in target_specs.items():
                r=rows[t];c=controls[t];prior=prior_row(restored,t);before=s.checked_local(restored["stage"],t)
                require(t in g["commands"] and r["status"]=="verified-old-geometry-availability-replacement" and r["phase"]=="corrected"
                        and c["status"]=="verified-geometry-availability-control" and c["phase"]=="control"
                        and r["canonical_eligible"] is False and r["unique_slot_credit"]==0 and r["raw_lto_link_verified"] is False,
                        "actual geometry replacement status/profile mismatch")
                for k in ("prior_artifact_id","prior_artifact_zip_sha256","prior_native_sha256","prior_raw_sha256"):
                    require(r[k]==c[k]==exp[k],"actual geometry prior identity mismatch "+k)
                require(prior["candidate_id"].startswith(str(exp["prior_artifact_id"])+":"+exp["prior_native_sha256"]+":")
                        and s.file_hash(before)==(exp["prior_native_sha256"],exp["prior_native_bytes"]),"geometry old snapshot target differs")
                require(c["raw_sha256"]==exp["prior_raw_sha256"]==r["control_raw_sha256"] and c["raw_bytes"]==exp["prior_raw_bytes"]
                        and c["native_sha256"]==exp["prior_native_sha256"]==r["control_native_sha256"] and c["native_bytes"]==exp["prior_native_bytes"]
                        and c["control_same_raw"] is True and c["control_same_native"] is True
                        and r["control_prior_raw_equal"] is True and r["control_prior_native_equal"] is True
                        and r["control_prior_external_names_and_strength_equal"] is True,"actual old control raw/native/strength not byte-identical")
                hd=driver(r,g,t);require(driver(c,g,t)==hd and r["actual_driver"]==c["actual_driver"],"corrected/control actual driver differs")
                require(r["source_sha256"]==c["source_sha256"]==exp["source_sha256"] and r["source_blob_sha"]==c["source_blob_sha"]
                        and r["actual_source_blob_sha"]==c["actual_source_blob_sha"] and r["source_port_receipt"]==c["source_port_receipt"],
                        "actual corrected source/body differs from old exact control")
                require(symbol_maps(before)==r["old_native_symbols"]==c["old_native_symbols"]==c["new_native_symbols"],
                        "old actual native symbol names/strength not identical to producer control")
                require(r["removed_undefined"]==exp["removed_undefined"] and r["added_undefined"]==exp["added_undefined"]
                        and r["weak_imports_changed"]==exp["weak_imports_changed"] and r["added_defined"]==r["removed_defined"]==[],
                        "producer exact reviewed symbol change differs")
                require(r["raw_path"]=="corrected/raw/"+t and r["native_path"]=="corrected/native/"+t,
                        "geometry corrected member paths differ")
                for k in ("raw_sha256","raw_bytes","native_sha256","native_bytes"):require(r[k]==exp[k],"geometry replacement locked payload mismatch")
                rawbytes=read_locked(z,r["raw_path"],r["raw_bytes"],r["raw_sha256"])
                require(rawbytes[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"),"actual corrected raw not IR")
                body=read_locked(z,r["native_path"],r["native_bytes"],r["native_sha256"])
                dest=materialize_native(scratch,str(expected["artifact_id"])+"-"+p.sha(t.encode())+".o",body)
                macho=a.verify_macho(dest)
                require(symbol_maps(dest)==r["new_native_symbols"],"new actual native symbol map/strength differs")
                delta=restore.exact_symbol_delta(before,dest)
                require(delta["undefined_removed"]==r["removed_undefined"] and delta["undefined_added"]==r["added_undefined"]
                        and sorted(delta["undefined_strength_changes"])==r["weak_imports_changed"]
                        and not delta["defined_removed"] and not delta["defined_added"] and not delta["defined_strength_changes"],
                        "actual measured native symbol/strength delta differs")
                result.append({"target":t,"old_candidate":dict(prior),"native_path":str(dest),"new_native_sha256":r["native_sha256"],
                     "new_native_bytes":r["native_bytes"],"new_raw_sha256":r["raw_sha256"],"new_raw_bytes":r["raw_bytes"],
                     "new_profile":"measured-old-source-header-overlay","canonical_credit":0,"artifact":expected,
                     "actual_producer_proof":{"target":t,"manifest_sha256":lock["manifest_sha256"],"control_manifest_sha256":lock["control_sha256"],
                        "control_native_sha256":c["native_sha256"],"control_native_bytes":c["native_bytes"],"control_raw_sha256":c["raw_sha256"],
                        "control_raw_bytes":c["raw_bytes"],"actual_source_sha256":r["source_sha256"],"actual_source_blob_sha":r["actual_source_blob_sha"],
                        "source_port_receipt":r["source_port_receipt"],"historical_driver_sha256":hd,"source_driver_and_controls_verified":True,
                        "evidence":lock["evidence"],"canonical_credit":0},
                     "actual_symbol_delta":delta,"macho":macho,"old_physical_candidate_reverified":True,"raw_materialized":False})
    return result

def admit_ax(provider,g,restored,scratch,old_observed):
    """Only exact selected old AX alternate replaced by measured Swiftcc source-port."""
    t=AX_TARGET;require(t in g["flat"],"not old AX slot")
    prior=prior_row(restored,t);before=s.checked_local(restored["stage"],t)
    require(prior["candidate_id"].startswith("18414571785:"+AX_PRIOR+":") and s.file_hash(before)==(AX_PRIOR,16480),"prior actual old AX alternate changed")
    with provider(AX) as (f,meta):
        with a.verified_zip(f,meta,AX) as (z,names):
            m=p.json_data(read_locked(z,"ax-observed-manifest.json",4298,AX_MANIFEST))
            require(m["target"]==t and m["previous_artifact"]==18414571785 and m["native_sha256"]==AX_NEW and m["native_bytes"]==16616
                    and m["platform"]==2 and m["minimum"]=="15.0.0" and m["canonical_credit"]==0
                    and m["physical_device_verified"] is False and m["apple_sdk_used"] is False
                    and m["actual_old_stock_weak_swiftcc"] is True and m["original_source_body_exact_after_public_modifier"] is True
                    and m["guarded_positive_unguarded_negative"] is True,"actual old AX source-port evidence differs")
            pm=p.json_data(read_locked(z,"prior-port-manifest.json",3506,"500c404a6298a48248b7a1f38d13f4048902dc69346fdb094bda444d682a6b5c"))
            require(pm["native_sha256"]==AX_PRIOR and pm["source_sha256"]==m["source_sha256"],"actual prior/source AX evidence mismatch")
            read_locked(z,"old-AccessibilityFeatures.swift",8761,m["source_sha256"])
            read_locked(z,"LabOriginalAX-Swift.h",15487,m["header_sha256"])
            read_locked(z,"FlutterAccessibilityFeatures.h",1534,m["corrected_header_sha256"])
            read_locked(z,"FlutterAccessibilityFeatures.m",5302,m["corrected_implementation_sha256"])
            probe=m["generated_and_corrected_abi_probe"]
            require(read_locked(z,"ax-generated-header-abi.o",probe["native_bytes"],probe["native_sha256"])==
                    read_locked(z,"ax-port-header-abi.o",probe["native_bytes"],probe["native_sha256"]),"actual AX generated/port ABI consumer bytes differ")
            obs=p.json_data(read_locked(z,"observed-contract.json",6952,"66be81f4f8618cf7b9b2619e5c39bb2e626e1991d9ee7f4d279ca06c293554cc"))
            require(obs["old_source_pin"]==p.ENGINE and obs["old_stock_artifact"]==e.OBS["artifact_id"]
                    and set(obs["mapping"].values())==AX_ADDED,"actual old AX observed mapping lock mismatch")
            for n in AX_ADDED:
                for variant in old_observed["records"].values():
                    contract,why=e.contract(variant,n);require(why is None and contract[0]==32 and contract[4]=="0x80000018" and contract[5] is True,"old actual weak Swiftcc observation differs")
            for version,n,h in [(17,393,"9cb3781cf92abd3fe9c3da86d6acfcc1074fdfb02c3fc7965a36dd3bc3c6577f"),(18,75,"a5cd32b1179ca64d0838ef25c5bef82f430a39276cfbf9fc30328cdd44659623")]:
                b=read_locked(z,"policy-"+str(version)+".log",n,h)
                require(("ACCESSIBILITY_TEST_PASS version "+str(version)+" all 2048 combinations, "+("9" if version==17 else "11")+" notifications").encode() in b,"actual AX behavior evidence absent")
            dest=materialize_native(scratch,"actual-old-AX-swiftcc.o",read_locked(z,m["native_path"],m["native_bytes"],AX_NEW))
    macho=a.verify_macho(dest);delta=restore.exact_symbol_delta(before,dest)
    require(set(delta["undefined_removed"])==AX_REMOVED==set(m["removed"]) and set(delta["undefined_added"])==AX_ADDED==set(m["added"])
            and not delta["undefined_strength_changes"] and not delta["defined_removed"] and not delta["defined_added"] and not delta["defined_strength_changes"],
            "actual old AX native delta differs from reviewed weak Swiftcc source-port")
    nd,nu=e.nlist(dest)
    require(set(nd)==set(m["definitions"]) and set(nu)==set(m["undefined"]) and {n for n,v in nu.items() if all(v)}==set(m["weak"])
            and set(m["weak"])==AX_ADDED|{"_AXPrefersNonBlinkingTextInsertionIndicatorDidChangeNotification"},
            "actual old AX definitions/import strength differs")
    return {"target":t,"old_candidate":dict(prior),"native_path":str(dest),"new_native_sha256":AX_NEW,"new_native_bytes":16616,
            "new_raw_sha256":None,"new_raw_bytes":None,"new_profile":"measured-old-AX-observed-Swiftcc-native-source-port",
            "canonical_credit":0,"artifact":AX,"actual_producer_proof":{"target":t,"manifest_sha256":AX_MANIFEST,
              "prior_manifest_sha256":"500c404a6298a48248b7a1f38d13f4048902dc69346fdb094bda444d682a6b5c",
              "actual_source_sha256":m["source_sha256"],"actual_corrected_implementation_sha256":m["corrected_implementation_sha256"],
              "generated_and_port_ABI_consumer_sha256":probe["native_sha256"],"actual_policy_behavior_cases":4096,
              "actual_old_observed_weak_Swiftcc":True,"no_raw_credit":True,"canonical_credit":0},
            "actual_symbol_delta":delta,"macho":macho,"old_physical_candidate_reverified":True,"raw_materialized":False}
