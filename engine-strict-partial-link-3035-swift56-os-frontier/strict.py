#!/usr/bin/env python3
"""Strict original-order partial Engine link diagnostic, no SDK or fake source object.
Native-only profile and retained raw IR LTO profile are distinct; neither is full Engine."""
import collections as C,hashlib,io,json,os,pathlib,posixpath,re,sqlite3,struct,subprocess,sys,tarfile,tempfile,zipfile
ROOT,OUT,TOOLS=map(pathlib.Path,sys.argv[1:]); ROOT.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
REPO="CaiJingLong/ios-ci-linux-lab";assert os.environ["GITHUB_REPOSITORY"].lower()==REPO.lower()
sha=lambda b:hashlib.sha256(b).hexdigest()
def fh(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
write=lambda p,x:p.write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
load=lambda p:json.loads(p.read_text())
# Keep prior exact provenance; optional local ZIPs are verified against the
# independently pinned strict output receipt before any consumption.
from replay_inputs import ArtifactInputs
replay=ArtifactInputs.from_env(ROOT)
inputs=replay.inputs
def fetch(id,digest,expected_size=None,run=None,head=None):
    return replay.fetch(id,digest,expected_size,run,head)
# Hybrid lane: actual Apple compiler object from one exact upstream source,
# independently pinned source and artifact. Never copy SDK files or stock binary.
translation_t="obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/TranslateViewController.o"
translation_h="99f3ecd5375de6f7b940f18592975793c56817e11f0838645fe55fa260c09229"
translation_aid=18379206379
translation_zip=fetch(translation_aid,"8f91793b8e4b37470c72afb36d9bb1005eb8886181234625a233ce00655edc50",58714,53083865213,"5946d8da5e21dd974a591749b51b8cf514801b80")
with zipfile.ZipFile(translation_zip) as z:
    translation_receipt=json.loads(z.read("receipt.json"))
    translation_native=json.loads(z.read("native-macho.json"))
    translation_linked=json.loads(z.read("strict-link-macho.json"))
    translation_body=z.read("TranslateViewController.o")
    source=z.read("TranslateViewController.swift")
    assert sha(source)==translation_receipt["source_sha256"]=="e10082e1e4b397e725a5c5d68c77737535e0ce578313981030f93aff45a06c7a"
    assert hashlib.sha1(b"blob "+str(len(source)).encode()+b"\0"+source).hexdigest()=="5ff136c945ce321288096f07a7b1a796327bbf15"
    assert translation_receipt["engine_pin"]=="95122026668d749d712dbdb069255e7385e5029f"
    assert translation_receipt["historical_native_target"]==translation_t and translation_receipt["historical_module"]=="InternalFlutterSwift"
    assert translation_receipt["historical_flags"]==["-target","arm64-apple-ios15.0","-swift-version","5","-Osize","-g"]
    assert translation_receipt["modified_profile"] and translation_receipt["canonical_original_batch_credit"]==0
    assert not translation_receipt["sdk_files_uploaded"] and not translation_receipt["full_flutter_engine_built"] and not translation_receipt["device_runtime_tested"]
    assert translation_receipt["generated_bridge_consumer_success"] and translation_receipt["strict_isolated_sdk_link_success"]
    assert len(translation_body)==83608==translation_receipt["native_object_size"] and sha(translation_body)==translation_h==translation_receipt["native_object_sha256"]==translation_native["sha256"]
    assert translation_native["cpu"]=="0x100000c" and translation_native["filetype"]==1 and translation_native["platform"]==2 and translation_native["minos"]=="15.0.0"
    assert translation_linked["filetype"]==6 and translation_linked["platform"]==2 and translation_linked["minos"]=="15.0.0"
    assert len(translation_native["linker_options"])==65
    translation_undefined={r["name"]:r for r in translation_native["undefined_external"]}
    translation_defined={r["name"]:r for r in translation_native["defined_external"]}
    translation_linked_undefined={r["name"]:r for r in translation_linked["undefined_external"]}
    assert len(translation_undefined)==125 and len(translation_defined)==124 and len(translation_linked_undefined)==157
    assert all(translation_defined[n]["private_external"] for n in ("_OBJC_CLASS_$_FlutterTranslateViewController","_OBJC_METACLASS_$_FlutterTranslateViewController"))
    translation_opts=translation_native["linker_options"]
    translation_dylibs={r["ordinal"]:r for r in translation_linked["dylibs"]}
    for r in translation_linked_undefined.values():
        if r["library_path"]:assert translation_dylibs[r["library_ordinal"]]["path"]==r["library_path"]
    translation_load_text=z.read("strict-link-load-commands.txt").decode()
    translation_bridge=z.read("bridge-interface.txt").decode()
    assert "FlutterTranslateViewController" in translation_bridge and "initWithTerm:" in translation_bridge and "popoverSourceRect:" in translation_bridge
# Run small exact raw nlist and independent LLVM POSIX readback first.
# Swift reflection/witness-table symbols can contain spaces; splitting at the
# first whitespace is not a valid Mach-O symbol-name parser.
def translation_raw_nlist(b):
    assert struct.unpack_from("<IIII",b)==(0xfeedfacf,0x0100000c,0,1)
    ncmd,sz=struct.unpack_from("<II",b,16);off=32;syminfo=None
    for _ in range(ncmd):
        c,span=struct.unpack_from("<II",b,off);assert span>=8 and off+span<=32+sz<=len(b)
        if c==2:syminfo=struct.unpack_from("<IIII",b,off+8)
        off+=span
    assert syminfo and off==32+sz
    so,ns,st,ss=syminfo;assert so+16*ns<=len(b) and st+ss<=len(b)
    strings=b[st:st+ss];defs={};undefs={}
    for j in range(ns):
        ni,typ,sec,desc,val=struct.unpack_from("<IBBHQ",b,so+16*j)
        if typ&0xe0 or not typ&1:continue
        assert ni<len(strings)
        name=strings[ni:].split(b"\0",1)[0].decode(errors="replace")
        row={"name":name,"type":hex(typ),"desc":hex(desc),"private_external":bool(typ&0x10),"weak_ref":bool(desc&0x40),"weak_def_or_ref_to_weak":bool(desc&0x80)}
        output=undefs if typ&0xe==0 else defs
        assert name not in output
        output[name]=row
    return defs,undefs
translation_raw_def,translation_raw_undef=translation_raw_nlist(translation_body)
assert translation_raw_def==translation_defined and translation_raw_undef==translation_undefined
translation_preflight_p=ROOT/"preflight-translation.o"
assert not translation_preflight_p.exists()
translation_preflight_p.write_bytes(translation_body);assert fh(translation_preflight_p)==translation_h
def translation_preflight_nm(*flags):
    raw=subprocess.check_output([str(TOOLS/"llvm-nm"),*flags,"--format=posix",str(translation_preflight_p)],text=True)
    return raw.splitlines()
def translation_nm_exact(lines,known):
    # POSIX fields: full symbol name then type, value, size. Some LLVM views
    # leave absent value/size blank. Match only exact known names plus this
    # numeric suffix; do not split embedded whitespace in symbolic names.
    return {n for n in known if any(line.startswith(n) and re.fullmatch(r"\s+[A-Za-z?](?:\s+[0-9A-Fa-f]+){0,2}\s*",line[len(n):]) for line in lines)}
translation_nm_all_lines=translation_preflight_nm("--defined-only")
translation_nm_ext_lines=translation_preflight_nm("--extern-only","--defined-only")
translation_nm_undef_lines=translation_preflight_nm("--extern-only","--undefined-only")
translation_all_nm_defs=translation_nm_exact(translation_nm_all_lines,translation_defined)
translation_ext_nm_defs=translation_nm_exact(translation_nm_ext_lines,translation_defined)
translation_nm_undef=translation_nm_exact(translation_nm_undef_lines,translation_undefined)
write(OUT/"hybrid-translation-nm-readback.json",{"raw_defined":sorted(translation_defined),"raw_undefined":sorted(translation_undefined),"actual_llvm_nm_all_defined_lines":translation_nm_all_lines,"actual_llvm_nm_external_defined_lines":translation_nm_ext_lines,"actual_llvm_nm_undefined_lines":translation_nm_undef_lines,"full_name_all_defined_verified":sorted(translation_all_nm_defs),"full_name_external_defined_verified":sorted(translation_ext_nm_defs),"full_name_undefined_verified":sorted(translation_nm_undef)})
assert set(translation_undefined)==translation_nm_undef,(sorted(set(translation_undefined)-translation_nm_undef),translation_nm_undef_lines)
assert set(translation_defined)==translation_all_nm_defs,(sorted(set(translation_defined)-translation_all_nm_defs),translation_nm_all_lines)
assert {"_OBJC_CLASS_$_FlutterTranslateViewController","_OBJC_METACLASS_$_FlutterTranslateViewController"}<=translation_all_nm_defs
translation_preflight_p.unlink()
write(OUT/"hybrid-translation-preflight.json",{"artifact":translation_aid,"native_object_sha256":translation_h,"raw_nlist_exact_receipt_match":True,"llvm_nm_all_defined_contains_all_raw_external_and_private_external":True,"llvm_nm_external_defined_filtered_names":sorted(set(translation_defined)-translation_ext_nm_defs),"actual_names_with_whitespace":sorted(n for n in translation_defined if " " in n),"llvm_nm_undefined_match":True,"full_source_hydration_has_not_started":True})
print("TRANSLATION_RAW_NLIST_PREFLIGHT",len(translation_raw_def),len(translation_raw_undef),"private_filtered",len(set(translation_defined)-translation_ext_nm_defs),flush=True)
translation_overlap=set(translation_undefined)&set(translation_linked_undefined)
translation_native_only=set(translation_undefined)-translation_overlap
translation_selector_stubs={n for n in translation_native_only if n.startswith("_objc_msgSend$")}
assert len(translation_overlap)==105 and len(translation_selector_stubs)==18 and translation_native_only-translation_selector_stubs=={"___isPlatformVersionAtLeast","__swift_FORCE_LOAD_$_swiftCompatibility56"}
translation_weak_native={n for n in translation_overlap if translation_undefined[n]["weak_ref"]}
assert all(translation_linked_undefined[n]["weak_ref"] for n in translation_weak_native)
translation_true_weak={n for n in translation_overlap if translation_linked_undefined[n]["library_path"]=="/System/Library/Frameworks/_Translation_SwiftUI.framework/_Translation_SwiftUI"}
assert len(translation_true_weak)==2 and translation_true_weak<=translation_weak_native
assert all(translation_dylibs[translation_linked_undefined[n]["library_ordinal"]]["load_command"]=="0x80000018" for n in translation_true_weak)
# Validate the independent exact same-pin provider receipt before large hydration,
# then the late selection applies the same evidence to actual current object refs.
translation_preflight_release=fetch(18290682046,"eb84fb0878c4e34cdcae263d30619b37f1b5e0fa9a384a4bcc8af3078396ae21")
with zipfile.ZipFile(translation_preflight_release) as z:
    p=z.read("public-import-contract.json")
assert sha(p)=="6305a07bbba66fc02ee17e880820989fccdb625ae728ab4124017dfcaf18bd4b"
p=json.loads(p)
assert p["engine"]==translation_receipt["engine_pin"] and len(p["records"])==2
for n in sorted(translation_overlap):
    linked=translation_linked_undefined[n]
    rows0=[(variant,e) for variant,r in p["records"].items() for e in r["observed_imports"].get(n,[])]
    if n=="__swift_FORCE_LOAD_$_swiftCoreLocation":
        assert not rows0 and translation_undefined[n]["weak_ref"] and linked["weak_ref"]
        assert linked["library_path"]=="/usr/lib/swift/libswiftCoreLocation.dylib"
        assert translation_dylibs[linked["library_ordinal"]]["load_command"]=="0x80000018"
        path=linked["library_path"]
        blocks=[block for block in translation_load_text.split("Load command ") if re.search(r"(?m)^\s*name "+re.escape(path)+r" \(offset \d+\)$",block)]
        assert len(blocks)==1 and re.search(r"(?m)^\s*cmd LC_LOAD_WEAK_DYLIB$",blocks[0])
        assert re.search(r"(?m)^\s*current version 57\.0\.0$",blocks[0]) and re.search(r"(?m)^\s*compatibility version 1\.0\.0$",blocks[0])
        continue
    assert len({v for v,e in rows0})==2 and all({e["source"] for v,e in rows0 if v==variant}=={"LC_DYSYMTAB.nlist","LC_DYLD_CHAINED_FIXUPS.import"} for variant in p["records"]),n
    assert all(e["install_name"]==linked["library_path"] for v,e in rows0),n
    if n=="_$s12CoreGraphics7CGFloatVMn":
        assert not translation_undefined[n]["weak_ref"] and linked["weak_ref"] and all(not e["weak_reference"] for v,e in rows0)
    else:assert all(e["weak_reference"]==linked["weak_ref"] for v,e in rows0),n
print("TRANSLATION_RELEASE_PROVIDER_PREFLIGHT",len(translation_overlap),flush=True)
# Two independent source-profile corrections. Verify exact byte/host parity,
# genuine generated header consumer and provider contract BEFORE large replay.
cc_t="obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/ConnectionCollection.o"
cc_h="dfa3458610dcc136a072963f4b2ac2b8ca00971d0790fbba3571fafab2a34ecd"
cc_old="2f485f4e1f65ac7252c0e7842ea3c99f21429dd2001762e799183d5b3116ebdf"
cc_aid=18379292020
cc_zip=fetch(cc_aid,"988031a2f224dfdc79b52381b7d46ee90e80b0582b63891b50bbaf4d06268180",15988,53084517794,"e7e785389c0bcfd02a2f3e04aa8257d618d99a5e")
with zipfile.ZipFile(cc_zip) as z:
    cc_summary=json.loads(z.read("summary.json"));cc_body=z.read("FlutterConnectionCollection.o")
    cc_source=z.read("ConnectionCollection.swift")
    assert hashlib.sha1(b"blob "+str(len(cc_source)).encode()+b"\0"+cc_source).hexdigest()=="686bd7d8c278f765ba48854fc7b0e604c38ab3cf"
    assert sha(z.read("FlutterConnectionCollection.candidate.m"))==cc_summary["source_sha256"]=="1bcc0ed1ffbeae35992b98284bc0d7fa14c8d5adedb4af67fb5dfb3810606ed2"
    assert cc_summary["engine"]==translation_receipt["engine_pin"] and cc_summary["target"]==cc_t and cc_summary["artifact_only"]
    assert cc_summary["host_parity_trace_rows"]==56 and len(cc_summary["host_prior_mismatches"])==10 and z.read("candidate.trace")==z.read("swift.trace") and len(z.read("swift.trace").splitlines())==56 and z.read("old.trace")!=z.read("swift.trace")
    assert cc_summary["prior_artifact"]==18326316277 and cc_summary["previous"]["native_sha256"]==cc_old
    assert cc_summary["candidate"]["native_sha256"]==cc_h==sha(cc_body) and cc_summary["candidate"]["native_bytes"]==len(cc_body)==8800
    assert cc_summary["candidate"]["platform"]==2 and cc_summary["candidate"]["minimum"]=="15.0.0"
    assert cc_summary["candidate"]["methods"]==cc_summary["previous"]["methods"]
    assert set(cc_summary["candidate"]["external_defined"])-set(cc_summary["previous"]["external_defined"])=={"_OBJC_IVAR_$_FlutterConnectionCollection._originalSpellings"} and set(cc_summary["previous"]["external_defined"])<=set(cc_summary["candidate"]["external_defined"])
    assert set(cc_summary["candidate"]["selector_refs"])-set(cc_summary["previous"]["selector_refs"])=={"copy","precomposedStringWithCanonicalMapping"} and set(cc_summary["previous"]["selector_refs"])<=set(cc_summary["candidate"]["selector_refs"])
    assert cc_summary["removed_undefined"]==["_memset"] and cc_summary["new_undefined"]==[]
    assert not cc_summary["physical_device_verified"] and cc_summary["canonical_credit"]==0
    cc_raw_def,cc_raw_undef=translation_raw_nlist(cc_body)
    assert {n:int(r["desc"],16) for n,r in cc_raw_def.items()}==cc_summary["candidate"]["external_defined"]
    assert {n:int(r["desc"],16) for n,r in cc_raw_undef.items()}==cc_summary["candidate"]["external_undefined"]
up_t="obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/UIPressProxy.o"
up_h="b7859fc9c844e2af27b8f8a4b73c731c3df082080e85ca194760c4ada73ad5e9"
up_old="87db32a1ea34e52d0a9312ffcdd4b37d5eb76eff6abf559b4dc484d124ffebaf"
up_aid=18378289424
up_zip=fetch(up_aid,"8299cc97bd717561e45c701715e49157b5776cd00684979115a647c0dfcd7c3b",55027,53084748572,"d04357da58c1c2fa38dbc311c1d1b09e9e9dade2")
with zipfile.ZipFile(up_zip) as z:
    up_summary=json.loads(z.read("summary.json"));up_body=z.read("UIPressProxy.o");up_header=z.read("InternalFlutterSwift.uipress-generated.h")
    up_source=z.read("source/UIPressProxy.swift");up_port=z.read("port/UIPressProxy.swift")
    assert hashlib.sha1(b"blob "+str(len(up_source)).encode()+b"\0"+up_source).hexdigest()=="b3c81d3171a4cc9ad0f7df1d293973c77623ae11"
    assert up_source.count(b"import UIKit\n")==1 and up_source.replace(b"import UIKit\n",b"import FlutterUIPressPublicBridge\n")==up_port
    assert up_summary["actual_original_body_native_exit"]==up_summary["actual_original_body_ir_exit"]==0 and up_summary["negative_typecheck_exit"]!=0 and up_summary["body_unchanged"]
    assert up_summary["native_object"]["sha256"]==sha(up_body)==up_h and len(up_body)==up_summary["native_object"]["bytes"]==14680
    assert up_summary["native_object"]["platform"]==2 and up_summary["native_object"]["minimum"]=="15.0.0" and up_summary["target"]=="arm64-apple-ios15.0"
    assert up_summary["canonical_credit"]==0 and not up_summary["apple_sdk_used"] and not up_summary["device_runtime_verified"] and not up_summary["actor_isolation_equivalence_verified"]
    assert sha(up_header)==up_summary["generated_header_sha256"]=="a5e7608dad2e9b71ce63a3cf0a7d31fad793456083a84a943d170dae92bd97dc"
    up_raw_def,up_raw_undef=translation_raw_nlist(up_body)
    assert set(up_raw_def)==set(up_summary["native_object"]["definitions"]) and set(up_raw_undef)==set(up_summary["native_object"]["undefined"])
    assert len(up_raw_def)==39 and len(up_raw_undef)==15 and {"_OBJC_CLASS_$_FlutterUIPressProxy","_OBJC_METACLASS_$_FlutterUIPressProxy"}<=set(up_raw_def)
up_cons_aid=18379287724
up_cons_zip=fetch(up_cons_aid,"009c966639da3d2ef03fc8637257d37e1c3e4f6b6a349724f14a8baec1619ca7",9533,53085048193,"75339075113b66b42a78ca663c0f988eb55a32ac")
with zipfile.ZipFile(up_cons_zip) as z:
    up_cons=json.loads(z.read("consumer-summary.json"));up_cons_body=z.read("Consumer.o")
    assert json.loads(z.read("summary.json"))==up_summary and z.read("InternalFlutterSwift.uipress-generated.h")==up_header
    assert up_cons["consumer_exit"]==0 and up_cons["source_artifact"]==up_aid and up_cons["source_swift_object_sha256"]==up_h
    assert up_cons["compiler_generated_header_unmodified"] and up_cons["consumer_uses_existing_public_compatible_headers"] and up_cons["eligible_for_independent_profile_review"]
    assert not up_cons["original_swift_object_rebuilt"] and not up_cons["device_runtime_verified"] and up_cons["canonical_credit"]==0
    assert sha(up_cons_body)==up_cons["consumer_sha256"]=="5612497402b66543099ea07b71aa8baf53c1278a3d1e68577b96a13600620756" and len(up_cons_body)==up_cons["consumer_bytes"]==2472
    _,consumer_undefined=translation_raw_nlist(up_cons_body)
    assert "_OBJC_CLASS_$_FlutterUIPressProxy" in consumer_undefined and set(consumer_undefined)==set(z.read("consumer-undefined.txt").decode().splitlines())
    header=up_header.decode()
    assert all(x in header for x in ("@interface FlutterUIPressProxy : NSObject","initWithPress:","event:","UIPressPhase phase","UIKey * _Nullable key","UIEventType type","NSTimeInterval timestamp"))
# Only actual candidate strong raw references with exact same-pin observation.
up_compat="__swift_FORCE_LOAD_$_swiftCompatibility56"
assert up_raw_undef[up_compat]["weak_ref"]
up_obs={}
for n,row in up_raw_undef.items():
    if n==up_compat:continue # genuine Compatibility56 archive validated later
    assert not row["weak_ref"],n
    rr=[(v,e) for v,r in p["records"].items() for e in r["observed_imports"].get(n,[])]
    assert len({v for v,e in rr})==2 and all({e["source"] for v,e in rr if v==var}=={"LC_DYSYMTAB.nlist","LC_DYLD_CHAINED_FIXUPS.import"} for var in p["records"]),n
    assert all(not e["weak_reference"] for v,e in rr) and len({e["install_name"] for v,e in rr})==1,n
    up_obs[n]=rr
assert len(up_obs)==14
# Independent pinned-LLVM exact readback for the two new actual objects and
# actual generated-header consumer, using the full-name POSIX parser.
for label,b,defined,undefined in [("connection",cc_body,cc_raw_def,cc_raw_undef),("uipress",up_body,up_raw_def,up_raw_undef)]:
    pp=ROOT/("preflight-"+label+".o")
    pp.write_bytes(b);assert fh(pp)==sha(b)
    ll=subprocess.check_output([str(TOOLS/"llvm-nm"),"--defined-only","--format=posix",str(pp)],text=True).splitlines()
    uu=subprocess.check_output([str(TOOLS/"llvm-nm"),"--extern-only","--undefined-only","--format=posix",str(pp)],text=True).splitlines()
    assert translation_nm_exact(ll,defined)==set(defined),(label,ll)
    assert translation_nm_exact(uu,undefined)==set(undefined),(label,uu)
    pp.unlink()
write(OUT/"corrected-bridge-object-preflight.json",{"connection":cc_summary,"uipress":up_summary,"uipress_actual_consumer":up_cons,"uipress_actual_native_import_contract":up_obs,"canonical_credit":0,"changed_existing_slots_only":True,"native_only_in_both_profiles":True,"device_runtime_verified":False})
print("CORRECTED_BRIDGE_PREFLIGHT",len(cc_raw_def),len(cc_raw_undef),len(up_raw_def),len(up_raw_undef),len(up_obs),flush=True)
# Independent exact readback of the immediately preceding strict 3.50.3
# result: both profiles had precisely one unresolved Translation class.
hybrid_prior=fetch(18337320300,"598c39744d7494d9ea95e89ee8a96e1fe8ac0682f91a117bc5978114bf6a85e2",767590,52980983662,"d1b63e0ccef8269a1d54a09545c8a7165d3bc946")
with zipfile.ZipFile(hybrid_prior) as z:
    hybrid_prior_names={label:set(z.read(label+".undefined.txt").decode().splitlines()) for label in ("native-batched-source-profile","raw-ir-batched-source-profile")}
assert all(names=={"_OBJC_CLASS_$_FlutterTranslateViewController"} for names in hybrid_prior_names.values()),hybrid_prior_names
successful_hybrid_baseline=fetch(18379682995,"3773fbc468fd693bce3ed65a6cbc0a12d9933a502818d07454e9e4524cb8944c",4349560,53085166721,"3a2ed787a5f1d1fe6ce7a8b2df40c295144033fa")
with zipfile.ZipFile(successful_hybrid_baseline) as z:
    successful_hybrid=json.loads(z.read("strict-partial-summary.json"))
assert successful_hybrid["batched_profile_slots"]==3073 and successful_hybrid["canonical_original_targets_retained"]==3035 and successful_hybrid["hybrid_mac_translation_object_sha256"]==translation_h
assert all(r["exit"]==0 and r["undefined_diagnostic_names"]==0 and r["duplicate_diagnostic_names"]==0 and r["output_binary_created"] for r in successful_hybrid["reports"])
assert {r["partial_binary_sha256"] for r in successful_hybrid["reports"]}=={"44145089b4f49a75573a980dcb8c4414edd49dd8c789ac03e04699cea0730a27","dff8ffbaf32d9da3416fae4f506d4ce60f51694b108c5e07e9f82e1c7c6b7af4"}
index=fetch(18295300536,"2913fa5480d02d408b36bed86c0d89fadd0857a37c0e85907af957e1accb782f",19651469,52880784419,"bde83e4c33dcdfd26c239a2a9c34faa13909e82c")
with zipfile.ZipFile(index) as z:
    (ROOT/"index.sqlite").write_bytes(z.read("symbol-provider-index.sqlite"))
    rows=json.loads(z.read("link-required-map.json"));fl=json.loads(z.read("real-solink-filelist.json"));archives=json.loads(z.read("original-link-archives.json"))
assert len(rows)==3077 and len(fl["ordered_explicit_inputs"])==3005 and len(archives)==6
norm=posixpath.normpath; archive_keys={norm(p):p for p in archives}
expanded=[]
for i,x in enumerate(fl["ordered_explicit_inputs"]):
    x=norm(x)
    if x in archive_keys:
        for j,m in enumerate(archives[archive_keys[x]]["ordered_members"]):expanded.append((norm(m),i,x,j))
    else:expanded.append((x,i,None,None))
assert expanded==[(r["target"],r["filelist_order"],r["archive"],r["archive_member_order"]) for r in rows]
db=sqlite3.connect((ROOT/"index.sqlite").resolve().as_uri()+"?mode=ro",uri=True);db.row_factory=sqlite3.Row
assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
obj={r["sha256"]:dict(r) for r in db.execute("SELECT * FROM objects")}
arts={r["id"]:dict(r) for r in db.execute("SELECT * FROM artifacts")}
lower=fetch(18320513967,"1c7ace9ff8c559be32c0feb041100722d45105e97853998301358b228fbc7990",3854318,52945485386,"8b9cab2aaa776df4bebac2ea2cfb0abe531a0f7b")
with zipfile.ZipFile(lower) as z:
    lr=json.loads(z.read("lowering-results.json"));ls=json.loads(z.read("summary.json"));lowering_closure_delta=json.loads(z.read("closure-delta.json"))
    bundle=z.read("lowered-native.tar.gz")
assert sha(bundle)==ls["native_payload_sha256"]=="4e1c76d699188a652a80b2f4b506a351da99b692de2dbe15e4005ee4c1fb362a"
assert ls["native_lowering_succeeded"]==64 and ls["actual_old_potential_names_resolved"]==143 and ls["ir_to_native_missing_definition_target_count"]==13
native={};rawir={};missing=[];excluded=[]
for r in rows:
    t=r["target"];a=r["active_native_sha256"]
    if len(a)==1:native[t]=a[0]
    elif r["status"]=="native-inactive-original-exact":native[t]=r["native_sha256"][0]
    elif not r["native_sha256"] and r["ir_sha256"]:
        assert lr[t]["ir_sha256"] in r["ir_sha256"]
        native[t]=lr[t]["native_sha256"];rawir[t]=lr[t]["ir_sha256"]
    elif r["native_sha256"]:excluded.append({"target":t,"status":r["status"],"candidate_hashes":r["native_sha256"]})
    else:missing.append({"target":t,"status":r["status"],"source":r["source"]})
assert len(native)==3017 and len(rawir)==64 and len(missing)==57 and len(excluded)==3
original_native={h for t,h in native.items() if t not in rawir}

# Fail closed on exact prior closure schema and count before large retention hydration.
assert {"resolved","introduced"}<=set(lowering_closure_delta)
assert all(isinstance(lowering_closure_delta[k],list) and all(isinstance(x,str) for x in lowering_closure_delta[k]) for k in ("resolved","introduced"))
closure=fetch(18320198957,"140190cd5c5cf8eec3773b585a0d84fdf1bb89293c825e7ed57a4f14171d8bd4",970008,52945070215,"23f6f4e732ddabc7feebf18eeb48508730accb17")
with zipfile.ZipFile(closure) as z: prior=json.loads(z.read("whole-native-eager-unresolved.json"))
base_provider_names=({x["symbol"] for x in prior}-set(lowering_closure_delta["resolved"]))|set(lowering_closure_delta["introduced"])
assert len(base_provider_names)==758
print("PREHYDRATION_CLOSURE_SCHEMA_OK",len(base_provider_names),flush=True)
original_want=original_native|set(rawir.values())
lower_want={native[t] for t in rawir};assert len(lower_want)==64
blob=ROOT/"objects";blob.mkdir()
stored={};provenance={}
def native_macho(b,expected_min=0xf0000):
    assert len(b)>=32 and struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==1
    n,size=struct.unpack_from("<II",b,16);p=32;platforms=[]
    for _ in range(n):
        cmd,span=struct.unpack_from("<II",b,p);assert span>=8 and p+span<=32+size<=len(b)
        if cmd==0x32:platforms.append(struct.unpack_from("<II",b,p+8))
        if cmd==0x25:platforms.append((2,struct.unpack_from("<I",b,p+8)[0]))
        p+=span
    assert platforms==[(2,expected_min)]
def save(h,b,aid,loc,kind,expected_min=0xf0000):
    assert sha(b)==h
    if kind=="native":native_macho(b,expected_min)
    else:assert b[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b")
    if h in stored:return
    p=blob/(h+(".o" if kind=="native" else ".bc"));p.write_bytes(b);assert fh(p)==h
    stored[h]=p;provenance[h]={"artifact":aid,"location":loc,"kind":kind,"bytes":len(b)}
with tarfile.open(fileobj=io.BytesIO(bundle),mode="r:gz") as tf:
    for m in tf:
        h=pathlib.Path(m.name).stem;assert m.isfile() and m.name==f"objects/{h}.o" and h in lower_want
        save(h,tf.extractfile(m).read(),18320513967,m.name,"native")
assert lower_want<=set(stored)
# Existing independent retention receipt: essential shards only; optional IR
# shards intentionally not downloaded. Includes all 64 exact raw IRs.
receipt=load(pathlib.Path("engine-strict-partial-link-3035-swift56-os-frontier/retention-inputs.json"))
for s in receipt:
    aid=s["id"];p=fetch(aid,s["zip_sha256"],s["zip_bytes"],s.get("run"),s.get("head"))
    with zipfile.ZipFile(p) as z:
        v=json.loads(z.read("bundle-verification.json"));assert v["bundle_sha256"]==s["bundle_sha256"]
        with z.open("verified-retained-link-inputs.tar.gz") as src,tempfile.NamedTemporaryFile(dir=ROOT) as f:
            while b:=src.read(1<<20):f.write(b)
            f.flush(); tar=pathlib.Path(f.name);assert fh(tar)==s["bundle_sha256"]
            with tarfile.open(tar,"r:gz") as tf:
                for m in tf:
                    assert m.isfile()
                    if m.name=="retained-manifest.json":
                        mf=json.load(tf.extractfile(m));assert mf["engine"]=="95122026668d749d712dbdb069255e7385e5029f"
                        continue
                    h=pathlib.Path(m.name).stem
                    if h not in original_want or h in stored:continue
                    assert m.name==f"objects/{h}"+(".o" if obj[h]["status"]=="verified-native" else ".bc")
                    b=tf.extractfile(m).read();assert len(b)==obj[h]["bytes"]
                    save(h,b,aid,m.name,"native" if obj[h]["status"]=="verified-native" else "ir")
    p.unlink()
    print("REHYDRATE_ESSENTIAL",aid,"original_remaining",len(original_want-set(stored)),flush=True)
assert set(rawir.values())<=set(stored)
# Exact source occurrence fallback for remaining native objects, chosen
# deterministically by verified artifact size and real hash coverage; this
# does not execute or retain any unrelated artifact contents.
remaining=original_want-set(stored)
oc=C.defaultdict(dict)
allowed={"candidate","canonical-runtime","overlay","openat-overlay","historical-runtime"}
for row in db.execute("SELECT * FROM occurrences"):
    h,aid,loc=row["sha256"],row["artifact_id"],row["location"]
    a=arts[aid]
    if h in remaining and a["status"]=="verified" and a["policy"] in allowed and a["bytes"] and a["zip_sha256"]:
        oc[aid].setdefault(h,[]).append(loc)
def read_exact(f,n):
    b=f.read(n);assert len(b)==n;return b
def scan(aid,loc,f,size,want,depth=0):
    if depth>4:return
    low=loc.lower()
    if low.endswith(".o"):
        if size>512_000_000:return
        b=read_exact(f,size); h=sha(b)
        if h in want and h not in stored:
            assert loc in oc[aid][h] and len(b)==obj[h]["bytes"]
            save(h,b,aid,loc,"native" if obj[h]["status"]=="verified-native" else "ir")
    elif low.endswith(".a"):
        if read_exact(f,8)!=b"!<arch>\n":return
        gnu=b""
        while h:=f.read(60):
            assert len(h)==60 and h[-2:]==b"\x60\n"
            raw=h[:16].decode("ascii").strip();n=int(h[48:58]);b=read_exact(f,n)
            if n%2: read_exact(f,1)
            if raw.startswith("#1/"):
                l=int(raw[3:]);name=b[:l].rstrip(b"\0").decode();b=b[l:]
            elif raw=="//":gnu=b;continue
            elif raw.startswith("/") and raw[1:].isdigit():
                off=int(raw[1:]);end=gnu.find(b"/\n",off);assert end>=0;name=gnu[off:end].decode()
            else:name=raw.rstrip("/")
            if name.endswith(".o"):scan(aid,loc+"!"+name,io.BytesIO(b),len(b),want,depth+1)
    elif low.endswith((".tar.gz",".tgz",".tar")):
        with tarfile.open(fileobj=f,mode="r|*") as tf:
            for m in tf:
                if m.isfile() and m.name.lower().endswith((".o",".a",".tar.gz",".tgz",".tar",".zip")):
                    with tf.extractfile(m) as q:scan(aid,loc+"!"+m.name,q,m.size,want,depth+1)
    elif low.endswith(".zip"):
        with tempfile.SpooledTemporaryFile(max_size=16_000_000,dir=ROOT) as q:
            while b:=f.read(1<<20):q.write(b)
            q.seek(0)
            with zipfile.ZipFile(q) as z:
                for m in z.infolist():
                    if not m.is_dir() and m.filename.lower().endswith((".o",".a",".tar.gz",".tgz",".tar",".zip")):
                        with z.open(m) as rr:scan(aid,loc+"!"+m.filename,rr,m.file_size,want,depth+1)
while remaining:
    options=[(arts[aid]["bytes"]/len(set(hs)&remaining),arts[aid]["bytes"],aid) for aid,hs in oc.items() if set(hs)&remaining]
    assert options,("missing exact occurrence",len(remaining),sorted(remaining)[:15])
    _,_,aid=min(options); a=arts[aid];want=set(oc[aid])&remaining
    p=fetch(aid,a["zip_sha256"],a["bytes"],a["run_id"],a["head_sha"])
    roots={loc.split("!",1)[0] for h in want for loc in oc[aid][h]}
    with zipfile.ZipFile(p) as z:
        for n in sorted(roots):
            m=z.getinfo(n)
            with z.open(m) as f:scan(aid,n,f,m.file_size,want)
    assert want<=set(stored),("verified occurrence extraction failed",aid,sorted(want-set(stored))[:10])
    remaining-=want;p.unlink()
    print("REHYDRATE_EXACT_OCCURRENCES",aid,len(want),"remaining",len(remaining),flush=True)
assert original_want|lower_want<=set(stored)
# Apply only independently verified exact C ABI replacements.
cabi=fetch(18322647255,"6d1d7a5fdbac44c368a9b7e8b3eb092b95ec050b539f88114015993b007acf23",378818,52946946614,"6e1e39f4f585499f1c458a69deb72b367beb550e")
expected_overlay={
"libdart_builtin.fdutils_macos.o":("14f207045fc8939ac46751623407bf2570735cfbd2f2df1a9a20211f6154a3e1","5d4fd263e6bcea03dc6146703492eea65f8c82f660c0d746c329dc2b1ec523d8","550653a9edcf8c0da7fd69ebfdacdcd5de302aff2764ff197b625e8a6ff079f7",17),
"libdart_builtin.file_macos.o":("d669ce27a2da3dc93df6f1a1e247a1ca4efa3b5dbd4298c3a7807ccd955470cb","0317686e0dd14a009c97ee49774fa75286dda398cc288f629ee3c88cb5ae9ca7","2cdc79e72fabf130d36a6a84273166bf74db17272ce430068bfa490906ddbb63",67)}
overlay_ir={}
with zipfile.ZipFile(cabi) as z:
    overlay=json.loads(z.read("cabi-open-fcntl-overlay-manifest.json"))
    assert set(overlay["fixture_imports"])=={"_open","_fcntl"} and len(overlay["records"])==2
    for r in overlay["records"]:
        t=r["target"];n=pathlib.Path(t).name
        old,new,ir,count=expected_overlay[n]
        assert native[t]==old==r["old_native_sha256"] and r["new_native_sha256"]==new and r["new_original_sha256"]==ir and r["defined_symbols_unchanged"]==count
        assert t not in rawir
        save(new,z.read("native/"+n),18322647255,"native/"+n,"native")
        save(ir,z.read("original/"+n),18322647255,"original/"+n,"ir")
        native[t]=new;overlay_ir[t]=ir

# Three later exact control-verified replacements. Replacing old native and
# raw selected payloads only, exact same GN target slots. No duplicate objects.
cabi3_specs=[
(18327207763,"297cd630ed584a6378786e7ba8a4fb72a67e1812d9c67c92bf59352de299c9a1","0317686e0dd14a009c97ee49774fa75286dda398cc288f629ee3c88cb5ae9ca7","2cdc79e72fabf130d36a6a84273166bf74db17272ce430068bfa490906ddbb63","8b214ed2309f15c031ab2696ba223b2f93481b48dedf1b9caf8483ef7cb424f0","dac7cfa033f1bf8173a0fa685dce6ad15f762e4dabde76df793a211d188d4b87",{"__Z6utimesPKcPK7timeval","_realpath"},{"_utimes","_realpath$DARWIN_EXTSN"}),
(18327387370,"12154cbf70ce71eee66a20bf8177d18a650815b374cfb5b7795f3964766e32ab","1639a01081bfaa163c593635528f8681158b525ce4088e0860ee111e13621280","64ed9ce18c4ebaf64c3fd9764288c453d6bf9f7529dc525510a3e3a43646118d","52a1702486c5d026893f402249d4ec7e8e4bad63615b6ae3e4041cea8c4519e9","c8a4c3b0b009d0bac3d2feaa9d5aa57ddabf53dfcbae041599b4bb75082db9d0",{"__Z12gettimeofdayP7timevalPv"},{"_gettimeofday"}),
(18328495030,"406111b8bf32d4efc0b6245870acc80ef9fddeeae98b7514b26169dd1e202237","fa4df904ae456ec236d2875f3649ef55d64b9a951e9ae50a093da4628d3f2894","25f7be8fd0db69014cac9534d0aec40448c53d2a923da00d157cbaea5d511cdf","1e6084290316674fae895501f184b64d1b81dae3aede313985953d5819b4e863","dd768e2415f9207d23707095d3c0e7579da19ec890b1f902a17c8b5c17ef9176",{"_realpath"},{"_realpath$DARWIN_EXTSN"})]
cabi3=[]
for aid,digest,oldn,oldo,n,o,removed,added in cabi3_specs:
    p=fetch(aid,digest,run=52959525314)
    with zipfile.ZipFile(p) as z:
        m=json.loads(z.read("manifest.json"));t=m["target"]
        assert m["status"]=="verified-exact-source-cabi-overlay" and m["source_change"]=="none" and m["historical_driver_root_path_rebase_only"]
        assert m["old_native_sha256"]==m["control_native_sha256"]==oldn==native[t] and m["old_raw_sha256"]==m["control_raw_sha256"]==oldo
        assert m["control_matches_prior_all_defined_and_undefined_symbols"] and m["native_sha256"]==n and m["original_sha256"]==o
        assert (t not in overlay_ir or overlay_ir[t]==oldo) and (t not in rawir or rawir[t]==oldo)
        for kind in ("raw_symbol_delta","native_symbol_delta"):
            cabi_delta=m[kind];assert set(cabi_delta["removed"])==removed and set(cabi_delta["added"])==added and cabi_delta["defined_symbols_unchanged"]
        save(n,z.read(m["native_path"]),aid,m["native_path"],"native")
        save(o,z.read(m["original_path"]),aid,m["original_path"],"ir")
        native[t]=n;overlay_ir[t]=o;cabi3.append(m)
write(OUT/"cabi-three-exact-control-overlays.json",cabi3)
write(OUT/"exact-cabi-overlay.json",overlay)
write(OUT/"selected-inputs.json",{"target_order":[{"target":r["target"],"archive":r["archive"],"native_sha256":native.get(r["target"]),"raw_ir_sha256":overlay_ir.get(r["target"],rawir.get(r["target"]))} for r in rows],"missing":missing,"excluded":excluded,"payload_provenance":provenance,
"non_lto_lost_ir_definitions":[{"target":t,"missing":v["missing_ir_definitions"]} for t,v in lr.items() if v["missing_ir_definitions"]]})
# Genuine current-profile scene provider and distinct optional Logger consumer
# port variants. Their originals remain canonically missing. No object is
# fabricated or mapped into the exact-index retention; these are profile-only.
def verified_port_variant(artifact,digest,run,target,expected_native,status,required_names):
    zpath=fetch(artifact,digest,run=run)
    assert any(r["target"]==target for r in missing) and target not in native
    with zipfile.ZipFile(zpath) as z:
        m=json.loads(z.read("manifest.json"));assert m.get("canonical_credit")==0 or (m.get("schema") in {"platform-views-controller-and-original-port-profile-v1","actual-textinput-explicit-bridge-sourceport-v1","actual-accessibility-bridge-textinput-semantics-sourceport-v1","actual-enginegroup-headless-sourceport-v1"} and m["modified_port_candidates"]>=1 and m["canonical_candidates"]==0)
        rr=[r for r in m["objects"] if r["target"]==target]
        assert len(rr)==1
        r=rr[0];assert r["status"]==status and r["native_sha256"]==expected_native
        n=r["native_sha256"];o=r["original_sha256"]
        assert r["mach_o"]["platform"]==2 and r["mach_o"]["minimum"]=="15.0.0"
        save(n,z.read(r["native_path"]),artifact,r["native_path"],"native")
        payload=z.read(r["original_path"]);kind="ir" if payload[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b") else "native"
        save(o,payload,artifact,r["original_path"],kind)
        nm=TOOLS/"llvm-nm"
        defs=subprocess.check_output([str(nm),"--defined-only","--format=posix",str(stored[n])],text=True)
        assert all(x in defs for x in required_names)
        return {"target":target,"native":n,"raw":o,"kind":kind,"evidence":r,"artifact":artifact}
scene_t="obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterSceneLifeCycle.o"
scene=verified_port_variant(18322523562,"da3fa06fabbc9252ecb1703196237607e9735857358893efc7f2fec75bc09c3e",52948977333,scene_t,"c2d1eb7226afc54b42e60ef3acd7e0934233cb1b4ca11d080788ef7109bd4688","verified-scene-port-profile-native",["_OBJC_CLASS_$_FlutterPluginSceneLifeCycleDelegate","_OBJC_METACLASS_$_FlutterPluginSceneLifeCycleDelegate","_OBJC_CLASS_$_FlutterEnginePluginSceneLifeCycleDelegate"])
category_t="obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.UIViewController+FlutterScreenAndSceneIfLoaded.o"
texture_t="obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source.FlutterTextureRegistryRelay.o"
category=verified_port_variant(18322893893,"75a68ab2cd998b270104425376963da13a1b969fd9ef2040a69ed189ff20aa92",52949132258,category_t,"c1b7c6710330411fd6decf544372466a655ff22442bb0bc1c42482187038da56","verified-logger-consumer-port-profile-native",["flutterWindowSceneIfViewLoaded","flutterScreenIfViewLoaded"])
texture=verified_port_variant(18323183120,"d0d806396eb9961f7d10a95ec726351bd7220efecf844c4c1ff171e1d98a3299",52949339596,texture_t,"9cbb03c42e7cdb0db2d6e3d1e6feb2614f917d85029ec0d8fc9dfe5a0d96b4d8","verified-logger-consumer-port-profile-native",["_OBJC_CLASS_$_FlutterTextureRegistryRelay","_OBJC_METACLASS_$_FlutterTextureRegistryRelay"])
logger_t="obj/flutter/shell/platform/darwin/common/InternalFlutterSwiftCommon/Logger.o"
logger_h="ceb4301180ebe7a7dac5942b4cc98f511487b1bad4293ecc8ff16c4770cfdf6c"
assert any(r["target"]==logger_t for r in missing) and logger_t not in native
logger_zip=fetch(18220471653,"1fc07e2aa8ca01ece0d56328d9e512eb0c26e16920ee6e3b1d96b6108bc3f3e6",run=52701001464,head="050aad7ec824d651765811b060d136661cd24a49")
with zipfile.ZipFile(logger_zip) as z:
    assert z.read("generated-header-abi.o")==z.read("port-header-abi.o")
    assert z.read("fatal.exit").strip()==b"134"
    assert len(re.findall(rb"(?m)^PASS:",z.read("compatibility-tests.log")))==13
    assert "_OBJC_CLASS_$_FlutterLogger" in z.read("FlutterLogger.o.symbols.txt").decode()
    save(logger_h,z.read("FlutterLogger.o"),18220471653,"FlutterLogger.o","native")
scene_add={scene_t:scene["native"]};scene_raw={scene_t:scene["raw"]}
extended_add={**scene_add,category_t:category["native"],texture_t:texture["native"],logger_t:logger_h}
write(OUT/"profile-only-variant-inputs.json",{"scene":scene,"category":category,"texture":texture,"logger":{"target":logger_t,"native_sha256":logger_h,"artifact":18220471653,"original_device_swift_target_replacement_not_canonical":True},"canonical_missing_unchanged":57,"scene_profile_remaining_without_original_or_port":56,"extended_profile_remaining_without_original_or_port":53})
# Latest original canonical inventory independently accepted, verify exact
# per-target delta vs initial 3020 baseline and reuse already retained bytes.
latest_canonical=3035
newidx=fetch(18328778246,"8ac2845f917dc0d3edf4b762629bf144df66e4f6b83a9559d57632d37670da80",19817213,52964163967,"d591279508481bbdaf51a2c3ba249f0b1caa4302")
with zipfile.ZipFile(newidx) as z:newrows=json.loads(z.read("link-required-map.json"))
assert len(newrows)==len(rows)==3077
thread_t="obj/flutter/third_party/dart/runtime/bin/libdart_builtin.thread_macos.o"
thread_h="8cc7f33291b22a4249912ddcbbd20107680e0699fbf66f4fe18f95b51bbf8c43"
origbase="obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source."
orignew={
thread_t:(thread_h,"79b616823b158c430c1e5852a56b89b5e451243fe2d843dfbcebf453177e2a90"),
origbase+"FlutterView.o":("866e3859a65d13ecdb60bdb011f300c68fb2f26f27b142df198ae8f3b7c17ebe","4a930c21ffe9950652257c1cd7da0308b83249e311c785dc0793238a456314e9"),
"obj/flutter/shell/platform/darwin/graphics/graphics.FlutterDarwinContextMetalImpeller.o":("406d8fb783f9b8cfd3b60b2741b7bc03f0c790b9a3d1fe3305f5e77525b4b308","dfc4008c1154f1271ad179b0a244d0793f3875b7eef1d6339e098c3a66fb97e9"),
"obj/flutter/shell/platform/embedder/embedder_as_internal_library.embedder_surface_metal_impeller.o":("0b84725d210c1cfcf30c608f8637c5042946371c497649d6c979b1263bb1a0d3","33b3e4927c7a69d5d03e5b2853f15099fa80838060d9a7e7092c6df0d7e9f64a"),
origbase+"FlutterOverlayView.o":("188092855c2dfcd31c521d9a022bc9a9ee5633668aa8ad791730855ada8b403d","12e2b2b0a517835d8bd212808a66d10784a318aa2daf4116ebcf984e7847a7f1"),
origbase+"overlay_layer_pool.o":("23ecd1fff1213f33c91a9b82df9beba3793e792d9fe54b53b72ac476a5806cda","ee5d4689822e3e905911b10c7d5cf7225917b87716f3c8eeff392a17376bb257"),
"obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_external_view_embedder.o":("c541a8609a14da153b412cbdf0095e35a5fa2d9f73e2f20a7cbd26ff8382c069","198026d340f9416f5bc77d3adbdfde72d714a09721edbc579b8307862ae95b34")}
pv_t=origbase+"FlutterPlatformViews.o"
pv_r=next(r for r in newrows if r["target"]==pv_t)
assert pv_r["active_native_sha256"]==["f4c3da709268e27a5d49776e2b61fe459d791c0d5569933029a148891cfbd8d7"] and len(pv_r["ir_sha256"])==1
orignew[pv_t]=(pv_r["active_native_sha256"][0],pv_r["ir_sha256"][0])
orignew[origbase+"FlutterDartVMServicePublisher.o"]=("0dd685cc1250bf7ccf4e5d873b4e74143d2b223650352ab4c6d3b128c46f918b","2b7ad065ed4459a087f585b729a825ac555600cd75f84f5db317cc0fa501d69f")

def unique_missing(suffix):
    vals=[r["target"] for r in missing if r["target"].endswith(suffix)]
    assert len(vals)==1,(suffix,vals)
    return vals[0]
semantic_expected={
unique_missing("flutter_framework_source.FlutterSemanticsScrollView.o"):("463ad5c8cc2cf3ad8e6fb78e440242ea4bdbd3a75b6b23c29271c2a0cbe37060","b57c987797b8bc3382009a6548ce0aca990962b9a4118731baeb4714a9939046"),
unique_missing("flutter_framework_source.SemanticsObject.o"):("2879883d1f233164fdb70704cbf793a56bac6b2347e21afa1e80dbea64fbdad5","fa73359eb85ddf4130e698f66f82ed188e69dda21e17273d695b185f23492eb9"),
unique_missing("flutter_framework_source.SemanticsObject+UIFocusSystem.o"):("bde53a05b1255c884fc5d0e6a1f65243c463a937198ba97917352107df2bd6e5","cec6f549285fbcc2c0dd68e94a038e2e923c569d38031158565ef321ad9398c8")}
metal_expected={
"obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_surface_metal_impeller.o":("fed97d55aa74642dffadc60bff3098c21136f986788cddc312a28950c17c4d58","0d9e18e242741ce42c925b7f8f8fc0b352860952b9aaf3f3287041c7f193f7db"),
"obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_context_metal_impeller.o":("643a4d3c87311e0b2af5c9ea408efe44417af50bcb53d27c54ebbb067eb999fc","b3477194e8a0f7f42020acfcb160f6f658d5ca15c64b651cc0bfe4c5c4c896da")}
external_t="obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_external_texture_metal.o"
external_record=next(r for r in newrows if r["target"]==external_t)
assert external_record["active_native_sha256"]==["1167032cbb2ebf3213084755079c77035275103f2f24440bef6883b67910b7d9"] and external_record["ir_sha256"]==["9876c69115804de7b1a8e298ea8066279331c2fa53f4235b7bb7e12f8110827d"]
orignew[external_t]=(external_record["active_native_sha256"][0],external_record["ir_sha256"][0])
orignew.update(semantic_expected);orignew.update(metal_expected)
diff_targets=set()
for original,updated in zip(rows,newrows):
    assert original["target"]==updated["target"] and original["order"]==updated["order"] and original["archive"]==updated["archive"]
    if original["target"] in orignew:
        t=original["target"];n,o=orignew[t]
        assert not original["native_sha256"] and not original["ir_sha256"] and updated["active_native_sha256"]==[n] and n in updated["native_sha256"] and o in updated["ir_sha256"]
        diff_targets.add(t)
    else:
        for k in ("active_native_sha256","native_sha256","ir_sha256"):
            assert original[k]==updated[k],(original["target"],k)
assert diff_targets==set(orignew)
assert sum(bool(r["native_sha256"] or r["ir_sha256"]) for r in newrows)==latest_canonical==3020+len(orignew)
# Compact Dart archive uses exact retained original Thread plus two true
# modified-source ports; native/raw bytes separately independently verified
# via exact prior artifact. Thread remains canonical only once.
dart_zip=fetch(18323307863,"6921b2e16e7fc429c2e4018a4463e5b29093ed11c5e054a93429953266cc13e3",288820,52951094275,"e3fbc85db3acf759a26ec929a3aa2683e8142422")
dart_expected={
"common_embedder_dart_io.process_macos.o":("b250ea0125113dae2a4f4728c363db8b3d8c28107b6296bacad26353855d753a","17131990394a3b8b2fd069f9b73aaf03b539502065148654f50dd5eac2f2e2a7",False),
"common_embedder_dart_io.security_context_macos.o":("13fd0a47b3bee63866e207dffa67005201dc8e8c99007c2c49f6ec49d70a04d5","18882f8e2a31f834b332cc7e5a54f26bca442d891c5497457891857e7fa8fba4",False),
"libdart_builtin.thread_macos.o":(thread_h,"79b616823b158c430c1e5852a56b89b5e451243fe2d843dfbcebf453177e2a90",True)}
batch_variants=[]
batch_add=dict(extended_add);batch_raw={**scene_raw,category_t:category["raw"],texture_t:texture["raw"]}
def add_variant(t,n,raw=None):
    assert t not in batch_add and t not in native and any(r["target"]==t for r in missing)
    batch_add[t]=n
    if raw is not None:batch_raw[t]=raw
with zipfile.ZipFile(dart_zip) as z:
    dart=json.loads(z.read("manifest.json"))
    assert dart["canonical_index_id"]==18324770207 and dart["new_canonical_credit"]==0 and dart["exact_original_targets"]==1 and dart["source_port_targets"]==2
    assert sha(z.read(dart["archive_path"]))==dart["archive_sha256"]=="3461ddcb382e9cdee1e94bde2a3f3e5d565b25df2bb7bcd13ca58d837557aad6"
    assert len(dart["objects"])==3
    for r in dart["objects"]:
        t=r["target"];name=pathlib.Path(t).name
        n,o,exact=dart_expected[name]
        assert (r["native_sha256"],r["original_sha256"])==(n,o) and r["canonical_credit"]==int(exact) and r["source_modified"]== (not exact)
        assert r["status"]==("exact-original-native" if exact else "modified-source-port-native")
        save(n,z.read(r["native_path"]),18323307863,r["native_path"],"native")
        save(o,z.read(r["original_path"]),18323307863,r["original_path"],"ir")
        add_variant(t,n,o)
        batch_variants.append({"target":t,"native":n,"raw":o,"canonical_original":exact,"artifact":18323307863,"evidence":r})
# Exact new originals from accepted canonical delta. No duplicate Thread.
def add_exact_bundle(aid,digest,run,manifest_name,targets,standard=True):
    p=fetch(aid,digest,run=run)
    with zipfile.ZipFile(p) as z:
        m=json.loads(z.read(manifest_name))
        for t in targets:
            rs=[r for r in m["objects"] if r["target"]==t];assert len(rs)==1
            r=rs[0];n,o=orignew[t]
            assert r["native_sha256"]==n and r["original_sha256"]==o
            if standard:
                assert r["status"]=="verified-exact-source-native"
                np=r["native_path"];op=r["original_path"]
            else:
                np="native/"+t;op="original/"+t
            save(n,z.read(np),aid,np,"native")
            raw=z.read(op);kind="ir" if raw[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b") else "native"
            save(o,raw,aid,op,kind)
            add_variant(t,n,o)
            batch_variants.append({"target":t,"native":n,"raw":o,"canonical_original":True,"artifact":aid,"evidence":r})
add_exact_bundle(18324558532,"855e7923ceb5fa08cf59088fee008042ec082a35e860f125dbf42ec03d2b4f95",52954730265,"manifest.json",[origbase+"FlutterView.o"])
add_exact_bundle(18323794482,"911ab2a48fc2a51f5612cb5573fb1b5334c0049c40fabd11a0234547f1b1615e",52953775653,"metal-cpp-shell-native-manifest.json",["obj/flutter/shell/platform/darwin/graphics/graphics.FlutterDarwinContextMetalImpeller.o","obj/flutter/shell/platform/embedder/embedder_as_internal_library.embedder_surface_metal_impeller.o"],False)
add_exact_bundle(18325956397,"7fba6dfaf08887ed116ed35ededf7a7fe035e0480246c905083cc84d4f6cd61a",52955342756,"manifest.json",[origbase+"FlutterOverlayView.o",origbase+"overlay_layer_pool.o","obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_external_view_embedder.o"])
add_exact_bundle(18326795795,"18d177dbb2d67191ef926094568a245f4ca3f1520a33d6a3f9dbadc1bab58625",52956618136,"manifest.json",[pv_t])

add_exact_bundle(18327970890,"0758b59d15f8b7afe5e7102cf730fd30aa4f624d53433af66670e091b2b31e6b",52958969905,"manifest.json",list(semantic_expected))
add_exact_bundle(18327143202,"ea11f9af907659ab99bd1d59b8906ed4681a89ef9d618e07f797f3c49da49715",52960451501,"manifest.json",list(metal_expected))
add_exact_bundle(18329213129,"7c32f252fe29ab8bc82b2d52f3a8dcf44721fb11f2211675a6ef4e92b1f2f84b",52963673335,"manifest.json",[external_t])
# Exact verified release Publisher original candidate, independently rehash
# bytes/source/driver; canonical count remains the currently accepted index.
pub_t=origbase+"FlutterDartVMServicePublisher.o"
pubz=fetch(18326573277,"c2cbdd47bc30cb1f9e112f89f4f33a72d556ac3cd4fa4df115e72045821b1701",43777,52957442361)
with zipfile.ZipFile(pubz) as z:
    pm=json.loads(z.read("manifest.json"));assert pm["canonical_candidates"]==1 and pm["native_verified"]==1
    pub=pm["objects"][0]
    assert pub["target"]==pub_t and pub["status"]=="verified-exact-source-native" and pub["exact_canonical_driver_replay"] and pub["historical_driver_arguments_path_rebase_only"] and pub["source_change"]=="none"
    assert pub["upstream_source_git_blob"]=="78d5059843131a3156a61b31fdacdaab102c0578" and pub["source_sha256"]==pub["upstream_source_sha256"]
    assert pub["release_only"] and not pub["debug_profile_network_publication_verified"]
    assert pub["native_sha256"]=="0dd685cc1250bf7ccf4e5d873b4e74143d2b223650352ab4c6d3b128c46f918b" and pub["original_sha256"]=="2b7ad065ed4459a087f585b729a825ac555600cd75f84f5db317cc0fa501d69f"
    save(pub["native_sha256"],z.read(pub["native_path"]),18326573277,pub["native_path"],"native")
    save(pub["original_sha256"],z.read(pub["original_path"]),18326573277,pub["original_path"],"ir")
    add_variant(pub_t,pub["native_sha256"],pub["original_sha256"])
    pub_accepted=pub_t in orignew
    if pub_accepted:assert orignew[pub_t]==(pub["native_sha256"],pub["original_sha256"])
    batch_variants.append({"target":pub_t,"native":pub["native_sha256"],"raw":pub["original_sha256"],"verified_exact_original_candidate":True,"canonical_original":pub_accepted,"artifact":18326573277,"release_only":True,"evidence":pub})
# Genuine source-port current consumers with original target IDs; modified
# under explicitly verified profiles only, no original identity count.
baseios="obj/flutter/shell/platform/darwin/ios/framework/Source/flutter_framework_source."
life=verified_port_variant(18324695766,"7f9d9d338203398b19a200961806488250a5d70af8616256b3bcd176e40cc905",52950826598,baseios+"FlutterPluginAppLifeCycleDelegate.o","9b2949bfcc3e648e38633eed0a3aa2e1580fe23f85d8754a8057830cea8748ca","verified-app-lifecycle-port-profile-native",["_OBJC_CLASS_$_FlutterPluginAppLifeCycleDelegate","_OBJC_METACLASS_$_FlutterPluginAppLifeCycleDelegate"])
view=verified_port_variant(18326697085,"70a8c73ce53ae57ee5cc2ddafb657f7e53a4cfd6a096a40e75b1b24efccea9a0",52957972963,baseios+"FlutterViewController.o","7171b820d771fb8fb889a372bd75646b4a2f4843e949f2d6b3df892fced09800","verified-viewcontroller-consumer-port-profile-native",["_OBJC_CLASS_$_FlutterViewController","_OBJC_METACLASS_$_FlutterViewController"])
appdelegate=verified_port_variant(18324340866,"a7798ba25b6ef1b15b89b31ed5ecbaf5dabb7bac89b10c7a0d54917d1589745c",52950099478,baseios+"FlutterAppDelegate.o","3af6ebdf79fc9bb647c840cae0ab0768f0b14aed95ea0086b45077c59b7da51f","verified-launch-consumer-port-profile-native",["_OBJC_CLASS_$_FlutterAppDelegate","_OBJC_METACLASS_$_FlutterAppDelegate"])
keyboardmanager=verified_port_variant(18324791480,"2da430f70c411fbe3720cc872119655a9f284ceb1a2d9b6ef8fe08bf6ed77c65",52951756865,baseios+"FlutterKeyboardManager.o","6a2ecf6885c48b864f4d8354381299acb5e1441580ea8391130b70ef7c7ce1ee","verified-port-profile-native",["_OBJC_CLASS_$_FlutterKeyboardManager","_OBJC_METACLASS_$_FlutterKeyboardManager"])
embedderkey=verified_port_variant(18324791480,"2da430f70c411fbe3720cc872119655a9f284ceb1a2d9b6ef8fe08bf6ed77c65",52951756865,baseios+"FlutterEmbedderKeyResponder.o","3b0ed253529812f303b3bf9748f411d78042a1f63d636459ed0f29ed52576521","verified-port-profile-native",["_OBJC_CLASS_$_FlutterEmbedderKeyResponder","_OBJC_METACLASS_$_FlutterEmbedderKeyResponder"])
channel=verified_port_variant(18321133854,"5d92483d7ea5b419a1d37745b6ee0850bb5f46e21402f2dd3d4262a6b04b2b3e",52947166632,baseios+"FlutterChannelKeyResponder.o","80a849ce39a4c108ba167227005f084ec0503120f724a46757c62504852df8c6","verified-port-profile-native",["_OBJC_CLASS_$_FlutterChannelKeyResponder","_OBJC_METACLASS_$_FlutterChannelKeyResponder"])
dartproject=verified_port_variant(18326226594,"cb5b75460fbda520e1f3d798ca03e309f252e6e349f124fffa8abe2dbf9426b1",52955553092,baseios+"FlutterDartProject.o","ba8441c6064e31edf1a186863c04bd94374503bda1ded5e8aa3d7721b5e61616","verified-dartproject-platform-port-profile-native",["_OBJC_CLASS_$_FlutterDartProject","_OBJC_METACLASS_$_FlutterDartProject"])
platform=verified_port_variant(18326226594,"cb5b75460fbda520e1f3d798ca03e309f252e6e349f124fffa8abe2dbf9426b1",52955553092,baseios+"FlutterPlatformPlugin.o","105758214f67ed12005592bcc6e71e5ded60fd00cfda09903ba714e9551e4dea","verified-dartproject-platform-port-profile-native",["_OBJC_CLASS_$_FlutterPlatformPlugin","_OBJC_METACLASS_$_FlutterPlatformPlugin","__ZN7flutter33kOrientationUpdateNotificationKeyE","__ZN7flutter34kOrientationUpdateNotificationNameE","__ZN7flutter34kOverlayStyleUpdateNotificationKeyE","__ZN7flutter35kOverlayStyleUpdateNotificationNameE"])
engine=verified_port_variant(18326316277,"2e057dac7a18128128d77167363d810cad48f166712aa143a123116b921ccf7a",52956491430,baseios+"FlutterEngine.o","58ad09565a98d750b6ab44cd3052efbda282b2b6aedf1ca9ea398c543be0b338","verified-flutter-engine-port-profile-native",["_OBJC_CLASS_$_FlutterEngine","_OBJC_METACLASS_$_FlutterEngine"])
viewscontroller=verified_port_variant(18326690555,"65b31a920116e6873b07c9293622668674c48d52091dbefd7acbeb244f0e7982",52956109435,baseios+"FlutterPlatformViewsController.o","c9464798fd7cefa3b36ae467dbcbf9d8f4dd22bd2c9b59619732ccfce899a2eb","verified-port-profile-native",["_OBJC_CLASS_$_FlutterPlatformViewsController","_OBJC_METACLASS_$_FlutterPlatformViewsController"])
assert view["raw"]=="0e494aaea9d008dbbe8ed603f436e113362e07797e8fd5016016adf27804ba07"
assert "_CGPointEqualToPoint" not in view["evidence"]["observed_undefined"] and "__os_log_impl" not in view["evidence"]["observed_undefined"] and {"__os_log_error_impl","_os_log_type_enabled"}<=set(view["evidence"]["observed_undefined"])
assert dartproject["raw"]=="db13a8c734fbf0cf6a7c3e8d06b46305422ea7bc825b5ab31335114d12b2990d"
assert platform["raw"]=="61c499ede953d4f2efa680d4417b8f70b72f0e5f2d2955dd5651366725b8004b"
assert engine["raw"]=="8af4d5fb44b80e1910075dbd047d321c913a1c6e6a497f28c4dd40f7c18c6231"
for r in (life,view,appdelegate,keyboardmanager,embedderkey,channel,dartproject,platform,engine,viewscontroller):
    add_variant(r["target"],r["native"],r["raw"])
    batch_variants.append(r)
# Genuine newest current native port providers, all actual compiled objects
# and explicit unmodified original inventory identities (no original credit).
new_port_specs=[
(18330999875,"62c1ba63e7395318bdfbb13ab8184bcb69945c5457fe3cb44126f70571e2d505",52969572954,baseios+"FlutterEngineGroup.o","1338980d3383e2270032534c59f4bd8397b6da007b82dd09de8a44c32a80e47d","verified-port-profile-native",["_OBJC_CLASS_$_FlutterEngineGroup","_OBJC_METACLASS_$_FlutterEngineGroup","_OBJC_CLASS_$_FlutterEngineGroupOptions","_OBJC_METACLASS_$_FlutterEngineGroupOptions"]),
(18330999875,"62c1ba63e7395318bdfbb13ab8184bcb69945c5457fe3cb44126f70571e2d505",52969572954,baseios+"FlutterHeadlessDartRunner.o","7b5fb3285c016ca49410e730e3185e3f84d66b95bdc3040a9bee19513d9e04bd","verified-port-profile-native",["_OBJC_CLASS_$_FlutterHeadlessDartRunner","_OBJC_METACLASS_$_FlutterHeadlessDartRunner"]),
(18329084317,"a1860f7faeaefb04569544cc1a4b996372ff83430174957bd745b41647d2b61b",52964398149,unique_missing("flutter_framework_source.rendering_api_selection.o"),"e05cbc5ad6bce8af8fb2b747822e431139d4f4023e5af8fc3e046f9f0f10b8a6","verified-ios-integration-port-native",["__ZN7flutter26GetCoreAnimationLayerClassEv"]),
(18330025176,"f6fc424fb4182e059eda78310d5034280e0318a636f070903c2eb04b1afa2d89",52963538664,baseios+"FlutterMetalLayer.o","fdc5ec891518503b7cde07e01f6af01f61af0697b3b79a7662735042370fe24d","verified-ios-integration-port-native",["_OBJC_CLASS_$_FlutterMetalLayer","_OBJC_METACLASS_$_FlutterMetalLayer","nextDrawable","enabled"]),
(18330395420,"a99ffc71b458a5590dbfc307f82a65441ba3fc6c9989a1ecce0993f9af9413cc",52964385074,baseios+"FlutterTextInputPlugin.o","69744fdf63271dae3ddd2c2b2afda8a37b9675b6f31474d127b3cfccdbf2107b","verified-port-profile-native",["_OBJC_CLASS_$_FlutterTextInputPlugin","_OBJC_METACLASS_$_FlutterTextInputPlugin"]),
(18327583139,"9a434c90ee1b6296ccfdae0f4a42b0acfecde1c66e5b884e5f4c712762b9ebe4",52959609420,unique_missing("flutter_framework_source.accessibility_bridge.o"),"86183203bda639dedbe3288ffb4c3fbdfe537380c640594ede9aeec1feeacad5","verified-port-profile-native",["AccessibilityBridge"]),
(18327583139,"9a434c90ee1b6296ccfdae0f4a42b0acfecde1c66e5b884e5f4c712762b9ebe4",52959609420,unique_missing("flutter_framework_source.TextInputSemanticsObject.o"),"726942462979e7a96811834cb05c161ade151d22eb419041947bc69e4ba8c1d5","verified-port-profile-native",["_OBJC_CLASS_$_TextInputSemanticsObject"]),
(18328805121,"5716bcbfb98186fcb191a80c070988eb08545117e38b53ea1af5aa62a65caa7b",52960451501,unique_missing("flutter_framework_source.ios_context.o"),"5b678163fa678bf0058d1f2158f81b647a811a87354d46606a7237dfaf68b914","verified-ios-integration-port-native",["IOSContext6Create"]),
(18328805121,"5716bcbfb98186fcb191a80c070988eb08545117e38b53ea1af5aa62a65caa7b",52960451501,unique_missing("flutter_framework_source.ios_surface.o"),"59cb1a6c9070f9033dae50a0815796a6b3028d537c81fe8a5f545a769dacafe5","verified-ios-integration-port-native",["IOSSurface6Create"]),
(18328805121,"5716bcbfb98186fcb191a80c070988eb08545117e38b53ea1af5aa62a65caa7b",52960451501,unique_missing("flutter_framework_source.platform_view_ios.o"),"1208cf37ca129da82f4d8343dfde89f189d0cea29326062e9db1156b04bf444b","verified-ios-integration-port-native",["PlatformViewIOS10attachView","PlatformViewIOS22SetOwnerViewController","PlatformViewIOS23RegisterExternalTexture","PlatformViewIOSC1"])]
for spec in new_port_specs:
    r=verified_port_variant(*spec)
    if r["target"]==baseios+"FlutterTextInputPlugin.o":
        e=r["evidence"];assert r["raw"]=="3f31c30b3aea0d155d115bf97c55be2cbd5961358de91b72c26b50c224e4b54b"
        assert e["port_source_sha256"]=="7a0214260fa4232cb8e477b57c8517a49046ea2ff252c913a20d0cea71847e44"
        assert e["editmenu_guarded_positive_and_unguarded_negative"] and e["all_other_undefined_names_and_reference_strength_unchanged"]
        assert e["editmenu_weak_nlist"]=={n:{"prior":0,"corrected":64} for n in ("_OBJC_CLASS_$_UIEditMenuInteraction","_OBJC_CLASS_$_UIEditMenuConfiguration")}
    if r["artifact"]==18330999875:
        e=r["evidence"];assert e["source_sha256"]==e["upstream_source_sha256"]==e["port_source_sha256"]
        assert e["source_change"]=="none: original TU bytes unchanged; transitive generated imports replaced by tested explicit bridge contracts only"
        expected_blob={"FlutterEngineGroup.o":"3202c195d9db2b933719dd72c2c2ed6182e67e17","FlutterHeadlessDartRunner.o":"f85da98240a17168f35db54d5b6d921c8af10864"}[pathlib.Path(r["target"]).name.removeprefix("flutter_framework_source.")]
        assert e["upstream_source_git_blob"]==expected_blob
        e["independent_export_readback"]={}
        for label,h in (("native",r["native"]),("raw",r["raw"])):
            defs=subprocess.check_output([str(TOOLS/"llvm-nm"),"--extern-only","--defined-only","--format=posix",str(stored[h])],text=True)
            names={l.split()[0] for l in defs.splitlines() if l.split()}
            assert set(spec[-1])<=names
            e["independent_export_readback"][label]=sorted(names)
    add_variant(r["target"],r["native"],r["raw"]);batch_variants.append(r)
# The native genuine existing Logger source-port consumer was already built
# with actual tests; its original GN target still missing. No fake Bridge.
relay_t=unique_missing(".FlutterBinaryMessengerRelay.o")
relay_h="169b1e4264f8d461d1e2a5decaae0ae4009c6a40b85201661049afc7445ba645"
with zipfile.ZipFile(logger_zip) as z:
    hits=[n for n in z.namelist() if n.endswith("FlutterBinaryMessengerRelay.o") and sha(z.read(n))==relay_h]
    assert len(hits)==1,hits
    save(relay_h,z.read(hits[0]),18220471653,hits[0],"native")
    defs=subprocess.check_output([str(TOOLS/"llvm-nm"),"--defined-only","--format=posix",str(stored[relay_h])],text=True)
    assert "_OBJC_CLASS_$_FlutterBinaryMessengerRelay" in defs and "_OBJC_METACLASS_$_FlutterBinaryMessengerRelay" in defs
add_variant(relay_t,relay_h);batch_variants.append({"target":relay_t,"native":relay_h,"artifact":18220471653,"verified_genuine_relay_port":True,"original_target_credit":0})

# Real native Objective-C implementation of exact public source-port bridges,
# not an original Swift object or guessed provider. Validate actual class.
swiftbase="obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/"
def simple_bridge(artifact,digest,sname,member,native_sha,class_name):
    target=swiftbase+sname+".o"
    zpath=fetch(artifact,digest)
    with zipfile.ZipFile(zpath) as z:save(native_sha,z.read(member),artifact,member,"native")
    defs=subprocess.check_output([str(TOOLS/"llvm-nm"),"--defined-only","--format=posix",str(stored[native_sha])],text=True)
    assert "_OBJC_CLASS_$_"+class_name in defs and "_OBJC_METACLASS_$_"+class_name in defs
    add_variant(target,native_sha)
    batch_variants.append({"target":target,"native":native_sha,"artifact":artifact,"member":member,"genuine_actual_class":class_name,"original_swift_device_object":False})
simple_bridge(18326316277,"2e057dac7a18128128d77167363d810cad48f166712aa143a123116b921ccf7a","ConnectionCollection","FlutterConnectionCollection.o","2f485f4e1f65ac7252c0e7842ea3c99f21429dd2001762e799183d5b3116ebdf","FlutterConnectionCollection")
simple_bridge(18324865968,"708dd3167d88dc19303bdb2ac5432966761c81d9168ddf3fc7d4b6d93f034c92","AccessibilityFeatures","FlutterAccessibilityFeatures.o","0fcda5a8434f1ca93f215bd4416c4ae62ab1d24da91f9d7f6854ff18eb8365a4","FlutterAccessibilityFeatures")
simple_bridge(18217613834,"13be6b391a89e0145ff2442105b9e3ba55c008168009c24276fec37f4fe3ac48","DisplayLinkManager","FlutterDisplayLinkManager.o","dde16dc4b0779d0bfd04f3af43fd82452ee438ba04d646f07dcd674be62721fe","FlutterDisplayLinkManager")
simple_bridge(18225266887,"e823ee5dc39fb816e15d87218cc728764adcb79f37a0cdd5b1623dc9a43c8b08","SplashScreenManager","FlutterSplashScreenManager.o","e635df5e38eac4b48c00b3b5ede530fe1f73eeea2fe0acc3275b2b35569dfa0d","FlutterSplashScreenManager")
simple_bridge(18321808100,"ef4ff26f79874931cfdef1c86a74940aee3d9ed01288de9b86462c4a9832b239","UIPressProxy","FlutterUIPressProxy.o","87db32a1ea34e52d0a9312ffcdd4b37d5eb76eff6abf559b4dc484d124ffebaf","FlutterUIPressProxy")
simple_bridge(18324340866,"a7798ba25b6ef1b15b89b31ed5ecbaf5dabb7bac89b10c7a0d54917d1589745c","LaunchEngine","FlutterLaunchEngine.o","f2688cb6adb85c0f173fac167e7eee415b63baf91e5b4534b318a3eeac4dbecc","FlutterLaunchEngine")
# Verified VSync+current consumer pair; its exact retained FMLTaskRunner
# and FlutterTracing providers must already exist and never be duplicated.
vsync=verified_port_variant(18321752101,"558598cae44851b52168a533832ff3c873186deb1260af86cf986cc6acc975fc",52945843625,baseios+"vsync_waiter_ios.o","30a3007e4ded5c64abb56dc1a3e62b21f927eaf91b658dcc9e680f3a0b894492","verified-port-profile-native",["VsyncWaiterIOS"])
add_variant(vsync["target"],vsync["native"],vsync["raw"]);batch_variants.append(vsync)
simple_bridge(18321461422,"456fe21698e11e3bad4d11f55ffe6c404989af3d7eebeb1b59041733733203c9","VSyncClient","FlutterVSyncClient.o","7fc4e44bdb630ec8e3fa2b92ce77b03e74ce3523d74a3548c87eab53309aa0d0","FlutterVSyncClient")
for suffix,cls in [("flutter_engine_bindings.FlutterFMLTaskRunner.o","_OBJC_CLASS_$_FlutterFMLTaskRunner"),("flutter_engine_bindings.FlutterTracing.o","_OBJC_CLASS_$_FlutterTracing")]:
    targets=[t for t in native if t.endswith("/"+suffix)];assert len(targets)==1,(suffix,targets)
    assert db.execute("SELECT count(*) FROM symbols WHERE sha256=? AND symbol=? AND direction='defined'",(native[targets[0]],cls)).fetchone()[0]>0,(suffix,cls)
simple_bridge(18325351561,"3e43695098d5ed6179dadad889d871bba9fe02f5330fd2caba49639eb02adf6e","KeyboardInsetManager","FlutterKeyboardInsetManager.o","2e71a1740c6026e8afefe12f01e2f4c5e5d552a66ac2ba40047e08f3749bf3bf","FlutterKeyboardInsetManager")
spring=[{"target":t,"sha256":h} for t,h in native.items() if t.endswith("spring_animation.spring_animation.o") and db.execute("SELECT count(*) FROM symbols WHERE sha256=? AND symbol='_OBJC_CLASS_$_SpringAnimation' AND direction='defined'",(h,)).fetchone()[0]>0]
write(OUT/"spring-animation-selected-canonical-provider.json",spring)
# If SpringAnimation is absent the real class reference remains unresolved.

# Supplemental actual compiler-rt native object, not an original GN target.
compiler_rt=fetch(18325339973,"4a44e13513a2b60f4812d6b014986e2f7bfd42e5a9b98821c62f80b5123476e5",run=52955296428,head="52c61586725c03a55bbed6ead8a7ee99d05b7523")
with zipfile.ZipFile(compiler_rt) as z:
    cr=json.loads(z.read("manifest.json"))
    assert cr["canonical_credit"]==0 and cr["source_implementation_verified"] and not cr["source_modified"] and cr["archive_readback_verified"] and cr["actual_target_runtime_not_verified"]
    assert cr["native_sha256"]=="ed7de6759a6870c357e7717a135609d9ac5da3962a47de7c9f3d57f232e4e72d" and cr["ir_sha256"]=="b797cabc776cdd4d44d0d0ae305923943025147464e9ae91ed521a00fccf6325"
    assert cr["defined"]=={"___isOSVersionAtLeast":"strong-definition","___isPlatformVersionAtLeast":"strong-definition"}
    assert cr["undefined"]["__availability_version_check"]=="weak-reference"
    save(cr["native_sha256"],z.read(cr["native_path"]),18325339973,cr["native_path"],"native")
    assert sha(z.read(cr["ir_path"]))==cr["ir_sha256"]
supplemental_h=cr["native_sha256"]
wrapper_t="obj/flutter/shell/platform/darwin/common/availability_version_check.availability_version_check.o"
assert native[wrapper_t]=="2883fb9526616f4983c95c31dd3a7c4cb804f4e33b017fe063f78a2b8f7692b8"
assert db.execute("SELECT count(*) FROM symbols WHERE sha256=? AND symbol='__availability_version_check' AND direction='defined'",(native[wrapper_t],)).fetchone()[0]>0
write(OUT/"supplemental-compiler-rt-provider.json",{"actual_compiler_rt":cr,"existing_actual_flutter_wrapper":{"target":wrapper_t,"native_sha256":native[wrapper_t]},"original_target_credit":0,"same_native_object_in_both_profiles":True,"native_only_supplement_not_original_llvm24_IR":True})

# Current verified source-local CoreGraphics geometry corrections: controls
# byte-identical native+raw, actual original/port source unchanged; replaces
# existing current selected variants, never counts as a new original identity.
cg_specs=[
(18328352721,"0d38b7af9943eeea1a035ed0e4335bad7ae40cda39c01ed24750fa38f51786a1",origbase+"FlutterView.o","97adcfdf16cfb54a0b1b50dad1eabe2727b171fc6ab6be9f84064f38373bf6b9","f2484df3de684b3490d85c2f2e7c96acd7b7fbe493f57a9163dfde7485cbe5ac",{"_CGSizeEqualToSize"}),
(18328362429,"c24477f7d0b0f0105c9e556a598cfd84b8db9aa77ea9f4d4160b637a7463965c",origbase+"FlutterEngine.o","79013d39f8b7d443936a5bec5f61cab6ec85310552cc1566ce0ef0a75078faba","f0e27fcc361453ffe9e6dc1da74c392661b4ebab9ea69a46f20cb4c49d5afc58",{"_CGSizeEqualToSize"}),
(18327559234,"3feae8e92f11df5f46227fb1620d6fbe52f686a80c2eefa37475c17fb6c5c8d6",origbase+"FlutterPlatformViews.o","e847ebc0c452eb1972fd75948c0f4fada8ed663125b8a1f0a04ce30245bd0830","df8db7e6299b3fb38c15ffd98f029c3f3a599172744eddaf204eb4ca3fafd28b",{"_CGAffineTransformMake"}),
(18329037010,"1f8430c14bf989531a120cf1df9e7733e4f264a8f0be24eddf30bcb95903abd1","obj/flutter/shell/platform/darwin/ios/flutter_framework_source.ios_surface_metal_impeller.o","e238509d6f0d53bcd2ca63fa01e3ca59dcdf4d928b40bed23612a1fe92dbe710","039caac56b0f61545634e6f435870d996c015493f7e78acf1a3562af6c67ee53",{"_CGSizeEqualToSize"})]
cg_overlays=[]
def nit(h,flag):
    return {l.split()[0] for l in subprocess.check_output([str(TOOLS/"llvm-nm"),"--extern-only",flag,"--format=posix",str(stored[h])],text=True).splitlines() if l.split()}
for aid,digest,t,n,o,removed in cg_specs:
    p=fetch(aid,digest,run=52962607366 if aid==18329037010 else 52962133441)
    with zipfile.ZipFile(p) as z:
        m=json.loads(z.read("manifest.json"))
        assert m["status"]=="verified-actual-source-local-geometry-overlay" and m["target"]==t and m["source_change_vs_prior"]=="none" and m["historical_driver_unchanged_vs_prior"] and m["canonical_new_target_count"]==0 and m["official_geometry_evidence_artifact"]==18328477285 and m["official_geometry_evidence_zip_sha256"]=="84f48ef7829ff8902a26d68f1b7fe647bb6c556c4fa4ff1b8329748c5c9855f2"
        oldn=batch_add[t];oldo=batch_raw[t]
        assert m["old_native_sha256"]==m["control_native_sha256"]==oldn and m["old_raw_sha256"]==m["control_raw_sha256"]==oldo
        assert m["native_sha256"]==n and m["original_sha256"]==o
        save(n,z.read("corrected-native/"+t),aid,"corrected-native/"+t,"native")
        save(o,z.read("corrected-raw/"+t),aid,"corrected-raw/"+t,"ir")
        assert nit(oldn,"--defined-only")==nit(n,"--defined-only") and nit(oldo,"--defined-only")==nit(o,"--defined-only")
        assert nit(oldn,"--undefined-only")-nit(n,"--undefined-only")==removed and not nit(n,"--undefined-only")-nit(oldn,"--undefined-only")
        assert nit(oldo,"--undefined-only")-nit(o,"--undefined-only")==removed and not nit(o,"--undefined-only")-nit(oldo,"--undefined-only")
        batch_add[t]=n;batch_raw[t]=o;cg_overlays.append(m)

# Genuine selected native-only Skia font consumer correction; preserve its
# native-only slot in both replay modes (original raw was not selected).
skia_t="obj/flutter/third_party/skia/src/ports/fontmgr_mac_ct.SkScalerContext_mac_ct.o"
skia_old="677767a1e717df743fa5f3c00a279bcfc132e478fedd931dbcd2ec01c3d39835"
skia_rawold="b0c77cbcbf3d23a308257e30c238db956475b7a25a2f68d6023fe8042e9deb16"
skia_new="e0da50f6006270f47ba62e6f68302a13ff8f6ee4728b19bf6b2bef27e644d84d"
skia_rawnew="62f6470195a7b6280085fd4bb748e03b35e16ec01691314f816752f586e7f841"
skia_removed={"_CGAffineTransformMake","_CGSizeApplyAffineTransform"}
assert native[skia_t]==skia_old and skia_t not in rawir and skia_t not in overlay_ir
p=fetch(18329485617,"2243348fe6f704c6c095f2ad7c20b2172718865e3353f60809f3f4f7dd19e717",run=52962515685)
with zipfile.ZipFile(p) as z:
    m=json.loads(z.read("manifest.json"))
    assert m["status"]=="verified-actual-source-local-geometry-overlay" and m["target"]==skia_t and m["source_change_vs_prior"]=="none" and m["historical_driver_unchanged_vs_prior"] and m["canonical_new_target_count"]==0
    assert m["old_native_sha256"]==m["control_native_sha256"]==skia_old and m["old_raw_sha256"]==m["control_raw_sha256"]==skia_rawold
    assert m["native_sha256"]==skia_new and m["original_sha256"]==skia_rawnew
    for field in ["native_symbol_delta","raw_symbol_delta"]:
        d=m[field];assert set(d["removed"])==skia_removed and not d["added"] and d["external_defined_unchanged"] and not d["local_defined_removed"] and not d["local_defined_added"]
    save(skia_new,z.read("corrected-native/"+skia_t),18329485617,"corrected-native/"+skia_t,"native")
    save(skia_rawnew,z.read("corrected-raw/"+skia_t),18329485617,"corrected-raw/"+skia_t,"ir")
    assert nit(skia_old,"--defined-only")==nit(skia_new,"--defined-only")
    assert nit(skia_old,"--undefined-only")-nit(skia_new,"--undefined-only")==skia_removed and not nit(skia_new,"--undefined-only")-nit(skia_old,"--undefined-only")
    assert not (skia_removed&nit(skia_rawnew,"--undefined-only"))
    native[skia_t]=skia_new
    m["current_replay_selection"]="native_only_both_profiles";cg_overlays.append(m)
write(OUT/"actual-geometry-control-overlays.json",cg_overlays)

# Actual source-generated shader payload variants (structural candidates only).
# Canonical original Apple generated targets remain missing; exact target slots
# are used only in this explicitly modified generated-payload link profile.
shader_payloads=[]
def add_shader_payload(aid,digest,size,run,head,which,t,n,o,payload_sha,payload_bytes,entry_count):
    p=fetch(aid,digest,size,run,head)
    with zipfile.ZipFile(p) as z:
        m=json.loads(z.read("manifest.json"))
        assert m["status"]==f"verified-generated-{which.replace('_blend','')}-shader-payload-profile-native"
        assert m["target"]==t and m["canonical_credit"]==m["canonical_new_target_count"]==0 and not m["canonical_original_candidate"]
        assert m["updated_shader_abi_admission_sha256"]=="7066925a4e88643708f5928c8b9bc52b40abfd935da13d380e06d82314129043"
        assert m["generated_profile_distinct"] and m["historical_driver_arguments_path_rebase_only"] and m["generator_git_blob"]=="53e1dfc56a73e0b990189325f08a09e4783f4fd9"
        assert m["payload_sha256"]==m["native_readback_sha256"]==m["raw_readback_sha256"]==payload_sha and m["payload_bytes"]==m["length_value"]==payload_bytes
        assert len(m["payload_entries"])==entry_count and not m["payload_mtlb_profile"]["physical_gpu_verified"] and not m["payload_mtlb_profile"]["device_runtime_verified"]
        assert m["native_sha256"]==n and m["original_sha256"]==o and m["mach_o"]=={"arch":"ARM64","filetype":"MH_OBJECT","platform":2,"minimum":"15.0.0"}
        symbols={f"_impeller_{which}_shaders_data",f"_impeller_{which}_shaders_length"}
        assert set(m["defined_symbols"])==symbols and not m["undefined_symbols"]
        # Exact raw/native stored object bytes, independent real symbol table and
        # actual byte readbacks from producer; no placeholder shader data.
        nmember=m["native_path"];omember=m["original_path"]
        assert nmember=="generated-profile-native/"+t and omember=="generated-profile-raw/"+t
        nb=z.read(nmember);ob=z.read(omember)
        save(n,nb,aid,nmember,"native");save(o,ob,aid,omember,"ir")
        assert nit(n,"--defined-only")==nit(o,"--defined-only")==symbols and not nit(n,"--undefined-only") and not nit(o,"--undefined-only")
        bp=json.loads(z.read(m["native_byte_readback_proof"]))
        assert bp["native_object_sha256"]==n and bp["actual_native_payload_sha256"]==bp["raw_payload_sha256"]==payload_sha and bp["length_value"]==payload_bytes
        assert bp["byte_identical_to_verified_source_generated_candidate"] and set(bp["native_symbols"])==symbols
        data=bp["native_symbols"][f"_impeller_{which}_shaders_data"];length=bp["native_symbols"][f"_impeller_{which}_shaders_length"]
        assert data["bytes"]==payload_bytes and sha(nb[data["file_offset"]:data["file_offset"]+payload_bytes])==payload_sha
        assert length["bytes"]==8 and struct.unpack_from("<Q",nb,length["file_offset"])[0]==payload_bytes
        assert data["section"]["relocations"]==length["section"]["relocations"]==0
        assert sha(z.read(f"native-readback-{which}.metallib"))==sha(z.read(f"raw-readback-{which}.metallib"))==payload_sha
        add_variant(t,n,o)
        shader_payloads.append(m)
        batch_variants.append({"target":t,"native":n,"raw":o,"artifact":aid,"canonical_original":False,"verified_actual_generated_payload_profile":True,"payload_sha256":payload_sha,"physical_gpu_verified":False,"evidence":m})
add_shader_payload(18381002926,"1520da679aac4d79775fea60153e8bdc3c588451316ceb06acb5db6a43df8cbd",134446,53089184288,"e457d19ed19929e8f7d3381c8a08c1949bc722ec","modern","obj/BUILD_DIR/gen/flutter/impeller/entity/mtl/embed_mtl_modern_entity_shaders.modern_shaders.o","7edc52fc67fb4effc50a8e72647c111ae718a3244c1ea7d8baf512f8a13f2d25","eda23bd859dc332bbe1639bd13bee3efc44dd7c0f6412f32de70773b431aabca","043eaa2fc5a448b419d3777048ca2798c883af3d266977321a80040ff6262c1d",30958,5)
add_shader_payload(18380979767,"68665e401e3a8da2a52c00b4264a051b537c35796c0620a4cd522b9ea7719be6",81007,53089184288,"e457d19ed19929e8f7d3381c8a08c1949bc722ec","framebuffer_blend","obj/BUILD_DIR/gen/flutter/impeller/entity/mtl/embed_mtl_framebuffer_blend_entity_shaders.framebuffer_blend_shaders.o","379f2bb88454e8b46044a5f4249c9006c3a3fa6dbd6d7a255c455e23947278fb","47f65e8987c49417a0a11d3d98ebdfdd5e14d7556ea48467dfe9c7fd060ad401","245eb3460b96297b5557ac662f88021cfbcf0e1cb370f9963ef2b1bfe1b9631f",10996,2)
add_shader_payload(18381960308,"1f2b6c9c1418a72a9496d606b9b44faff06efd6a7ef8b157bcd2af6dee4fe49c",499390,53089184288,"e457d19ed19929e8f7d3381c8a08c1949bc722ec","entity","obj/BUILD_DIR/gen/flutter/impeller/entity/mtl/embed_mtl_entity_shaders.entity_shaders.o","f977c7d239c0ec67d687085bbfd729dd6d9a99855cf8334ba19b11012052c6d3","13cc8a66e48c6a696d3104e93659bb8cc0f39c0569446596959ee6a7c2b7d6a1","cb4bb00d396a30611975994ba39786e34d9fd38a9e7abba44aacce0f36169f6e",225121,57)
assert len(shader_payloads)==3 and sum(len(m["payload_entries"]) for m in shader_payloads)==64
write(OUT/"actual-generated-shader-payload-variants.json",{"canonical_original_credit":0,"physical_gpu_verified":False,"payloads":shader_payloads})

# A genuine ordinary non-Embedded Swift native source-port covers the exact
# original TraceScope slot; separate actual ObjC C-call bridge, no synthetic
# LLVM IR or Foundation runtime. Native object retained in BOTH profiles.
trace_t="obj/flutter/shell/platform/darwin/common/InternalFlutterSwiftCommon/Tracing+TraceScope.o"
tr=[r for r in newrows if r["target"]==trace_t]
assert len(tr)==1 and tr[0]["scope"]=="swift-device" and not tr[0]["native_sha256"] and not tr[0]["ir_sha256"]
assert any(r["target"]==trace_t for r in missing)
trace_h="5bc2e5bc7fcf96f512a9e9a88ed676ff6122e2c74d8820cb9941bed289a9c1d5"
trace_wrapper_h="15623c71b886b445e8f36b7f4dd99d9569fad5f3ff23f8d96bba90d6b131f974"
trace_p=fetch(18332368945,"b07b679ef77cb2848ef28a3de496730e7e12f7e75cbfdec901cb028d2221e8ce",run=52973054645,head="31fc87346b596be68dfbe91b447a1e0cfde4b568")
with zipfile.ZipFile(trace_p) as z:
    hsum=json.loads(z.read("header-only-summary.json"));rd=json.loads(z.read("trace-native-readback.json"))
    assert hsum["header_only_exit"]==0 and not hsum["native_source_rebuilt"] and hsum["native_preserved"]=={"TraceScope.o":trace_h,"TracePort.o":trace_wrapper_h} and hsum["canonical_credit"]==0
    assert not hsum["actual_device_runtime_verified"] and hsum["header_sha256"]=="7b2eb6a7da0a79d4e2fef659a4cc60e5ece285b71e8ce47946b2b777dbe8f719" and hsum["module_sha256"]=="417c442e2608452ffd0cde7d4083dcb5063c6ca4dfb206ea1fb4a783e743e50e"
    assert sha(z.read("InternalFlutterSwiftCommon.generated-internal-port.h"))==hsum["header_sha256"]
    assert sha(z.read("InternalFlutterSwiftCommon.header-only-port.swiftmodule"))==hsum["module_sha256"]
    assert re.search(r"@interface\s+FlutterTraceScope\s*:\s*NSObject",hsum["generated_class"]) and re.search(r"-\s*\(void\)\s*end",hsum["generated_end_selector"])
    assert rd["native_object_port_verified"] and rd["source_compile_reused"] and rd["generic_source_suffix_byte_identical"] and rd["canonical_credit"]==0
    assert not rd["device_runtime_verified"] and not rd["provider_availability_verified"]
    assert rd["native_objc_class_exact_symbol"] and rd["native_objc_end_selector"] and "FlutterTraceScope" in rd["native_objc_classnames"]
    assert rd["native_swift"]["sha256"]==trace_h and rd["native_objc_wrapper"]["sha256"]==trace_wrapper_h
    assert rd["native_swift"]["platform"]==rd["native_objc_wrapper"]["platform"]==2 and rd["native_swift"]["minimum"]==rd["native_objc_wrapper"]["minimum"]=="15.0.0"
    save(trace_h,z.read("TraceScope.o"),18332368945,"TraceScope.o","native")
    save(trace_wrapper_h,z.read("TracePort.o"),18332368945,"TracePort.o","native")
    td=nit(trace_h,"--defined-only");tu=nit(trace_h,"--undefined-only");wd=nit(trace_wrapper_h,"--defined-only");wu=nit(trace_wrapper_h,"--undefined-only")
    required_defs={"_OBJC_CLASS_$_FlutterTraceScope","_OBJC_METACLASS_$_FlutterTraceScope","_$s26InternalFlutterSwiftCommon10TraceScopeC3endyyF","_$sSo14FlutterTracingC08InternalA11SwiftCommonE10beginScopeyAC05TraceG0CSSFZ","_$sSo14FlutterTracingC08InternalA11SwiftCommonE9withTraceyxSS_xyKXEtKlFZ"}
    assert required_defs<=td and {"_FlutterTraceBeginSectionObject","_FlutterTraceEndSectionObject"}<=wd
    assert {"_FlutterTraceBeginSectionObject","_FlutterTraceEndSectionObject","_OBJC_CLASS_$_NSObject","_$sSS23_bridgeToObjectiveCImplyXlyF","__swift_FORCE_LOAD_$_swiftCompatibility56"}<=tu
    assert {"_OBJC_CLASS_$_FlutterTracing","_objc_msgSend"}<=wu
    assert tu==set(rd["native_swift"]["native_undefined"]) and wu==set(rd["native_objc_wrapper"]["native_undefined"])
    assert rd["native_swift"]["native_external_definitions"] and set(n for n in rd["native_swift"]["native_external_definitions"] if " " not in n)<=td
    trace_native_evidence={"actual_target":trace_t,"native_sha256":trace_h,"supplementary_wrapper_sha256":trace_wrapper_h,"actual_native_defs":sorted(td),"actual_native_undefined":sorted(tu),"actual_wrapper_defs":sorted(wd),"actual_wrapper_undefined":sorted(wu),"artifact":18332368945,"header_only_proof":hsum,"native_readback_proof":rd,"profile":"same genuine ordinary Swift native object in both native and raw-LTO mixed profiles; real ObjC wrapper separate supplement","original_canonical_credit":0,"raw_swift_ir_fabricated":False}
    write(OUT/"genuine-swift-tracescope-sourceport-evidence.json",trace_native_evidence)
    add_variant(trace_t,trace_h)
    batch_variants.append(trace_native_evidence)



# Same exact TraceScope slot, new authentic ordinary Swift source-port using
# standard AnyObject bridge, with genuine companion ObjC fail-closed NSString
# class identity guard. Prior direct SPI variant is removed from link, not
# silently retained or combined. Generic exports remain actual.
trace_old_h=trace_h;trace_old_wrapper_h=trace_wrapper_h
trace_h="c7f05cbf326c8be03334ccfdaac3c562260932e738557e0d2c48c5adf7affd9f"
trace_wrapper_h="21117d7557c3873908e3b32869fab1391b8e2b5b31ecc90edb02b3f595e8ed04"
standard_p=fetch(18334826988,"5da084d52fee3dd638320546ab9cffce47949d9f9476d3100cc419a4b0945a17",37688,52976054567,"012006b197f2716c203f3c8b7c5ad26833c58dac")
swift_helper="_$ss38_bridgeAnythingNonVerbatimToObjectiveCyyXlxnlF"
direct_spi="_$sSS23_bridgeToObjectiveCImplyXlyF"
with zipfile.ZipFile(standard_p) as z:
    bs=json.loads(z.read("standard-bridge-summary.json"))
    assert bs["canonical_credit"]==0 and not bs["device_runtime_verified"] and bs["source_module_preserved"] and bs["source_generic_suffix_unchanged"]
    assert bs["retired_direct_bridge_import"]==direct_spi and bs["NSString_identity_runtime_check_present"] and not bs["NSString_identity_runtime_check_executed"]
    assert bs["old_native_objects_preserved"]=={"TraceScope.o":trace_old_h,"TracePort.o":trace_old_wrapper_h}
    assert bs["native_swift"]["sha256"]==trace_h and bs["native_objc_wrapper"]["sha256"]==trace_wrapper_h
    assert bs["native_swift"]["platform"]==bs["native_objc_wrapper"]["platform"]==2 and bs["native_swift"]["minimum"]==bs["native_objc_wrapper"]["minimum"]=="15.0.0"
    assert bs["actual_dynamic_bridge_symbols"]==[swift_helper]
    sh=z.read("InternalFlutterSwiftCommon.generated-internal-port.h")
    assert sha(sh)==bs["header_sha256"] and re.search(rb"@interface\s+FlutterTraceScope\b",sh) and re.search(rb"-\s*\(void\)\s*end\b",sh)
    guard=z.read("TracePort.m").decode()
    assert 'objc_getClass("NSString")' in guard and "isKindOfClass:cls" in guard and guard.count("if (!FlutterTraceIsNSStringObject(object)) abort();")==2
    save(trace_h,z.read("TraceScope.o"),18334826988,"TraceScope.o","native")
    save(trace_wrapper_h,z.read("TracePort.o"),18334826988,"TracePort.o","native")
    assert batch_add[trace_t]==trace_old_h and trace_t not in batch_raw
    std_defs=nit(trace_h,"--defined-only");std_undef=nit(trace_h,"--undefined-only")
    std_wdefs=nit(trace_wrapper_h,"--defined-only");std_wundef=nit(trace_wrapper_h,"--undefined-only")
    assert required_defs<=std_defs and td<=std_defs and wd<=std_wdefs and "_FlutterTraceIsNSStringObject" in std_wdefs
    assert direct_spi not in std_undef and swift_helper in std_undef and {"_objc_getClass","_abort","_OBJC_CLASS_$_FlutterTracing"}<=std_wundef
    assert std_undef==set(bs["native_swift"]["native_undefined"]) and std_wundef==set(bs["native_objc_wrapper"]["native_undefined"])
    batch_add[trace_t]=trace_h
    td,tu,wd,wu=std_defs,std_undef,std_wdefs,std_wundef
    trace_std_evidence={"actual_target":trace_t,"old_native":trace_old_h,"old_wrapper":trace_old_wrapper_h,"native_sha256":trace_h,"supplementary_wrapper_sha256":trace_wrapper_h,"actual_native_defs":sorted(td),"actual_native_undefined":sorted(tu),"actual_wrapper_defs":sorted(wd),"actual_wrapper_undefined":sorted(wu),"artifact":18334826988,"source_port_proof":bs,"canonical_credit":0,"no_raw_swift_ir_fabricated":True,"device_runtime_verified":False}
    write(OUT/"genuine-swift-standard-bridge-replacement-evidence.json",trace_std_evidence)
    batch_variants.append(trace_std_evidence)
# Actual revised Accessibility source-port; replace old native-only bridge in
# the SAME target slot. Real public Swift getters observed weak on the exact
# same-pin release, guard preserved and actual ARC ownership independently
# verified. No raw C names guessed and no dynamic lookup.
ax_t=swiftbase+"AccessibilityFeatures.o"
ax_old="0fcda5a8434f1ca93f215bd4416c4ae62ab1d24da91f9d7f6854ff18eb8365a4"
ax_new="a869236833feffc6779efac04209687464dcdab015e4d6b8c7d43cf992a3e3a7"
ax_mapping={"AXAnimatedImagesEnabled":"_$sSo21AccessibilitySettingsV0A0E21animatedImagesEnabledSbvgZ","AXPrefersNonBlinkingTextInsertionIndicator":"_$sSo21AccessibilitySettingsV0A0E40prefersNonBlinkingTextInsertionIndicatorSbvgZ","AXAnimatedImagesEnabledDidChangeNotification":"_$sSo21AccessibilitySettingsV0A0E42animatedImagesEnabledDidChangeNotificationSo18NSNotificationNameavgZ"}
ax_names=set(ax_mapping.values());assert batch_add[ax_t]==ax_old and ax_t not in batch_raw
p=fetch(18333632746,"25a38764362be94e635746eca6b09d9a5994bdeed7f10f749c915b770bf3b847",run=52975498580,head="14f88997d3440f65e75f5daeef1ca594188e6466")
with zipfile.ZipFile(p) as z:
    m=json.loads(z.read("manifest.json"));assert m["mapping"]==ax_mapping and m["native_verified"] and m["canonical_credit"]==0 and m["original_ios18_guard_preserved"]
    assert m["native_path"]=="FlutterAccessibilityFeatures.o" and m["old_native_sha256"]==ax_old and m["native_sha256"]==ax_new and m["all_other_undefined_and_defined_symbols_unchanged"] and m["guarded_positive_unguarded_negative"]
    assert m["source_pin"]=="95122026668d749d712dbdb069255e7385e5029f" and m["source_blob"]=="de21e82711472d4a568c82cdbfef141b84786774"
    save(ax_new,z.read(m["native_path"]),18333632746,m["native_path"],"native")
    assert nit(ax_new,"--defined-only")==nit(ax_old,"--defined-only")
    old_u=nit(ax_old,"--undefined-only");new_u=nit(ax_new,"--undefined-only")
    assert old_u-new_u=={"_"+n for n in ax_mapping} and ax_names<=new_u-old_u and (new_u-old_u)-ax_names<={"_objc_autoreleaseReturnValue"}
    assert set(m["native_undefined"])==new_u and all(m["native_undefined"][n]&64 for n in ax_names)
    ir=z.read("Accessibility.device.ll").decode()
    for n in ax_names:
        lines=[l for l in ir.splitlines() if n[1:] in l]
        assert any("declare extern_weak swiftcc" in l for l in lines) and any("call swiftcc" in l for l in lines)
    assert "objc_autoreleaseReturnValue" in ir or "objc.autoreleaseReturnValue" in ir
    batch_add[ax_t]=ax_new
    ax_evidence={"target":ax_t,"old_native":ax_old,"native":ax_new,"artifact":18333632746,"actual_new_native_defs":sorted(nit(ax_new,"--defined-only")),"actual_new_native_imports":sorted(new_u),"source_and_abi_evidence":m,"canonical_credit":0,"same_native_in_both_profiles":True}
    write(OUT/"actual-accessibility-observed-swift-sourceport.json",ax_evidence)
    batch_variants.append(ax_evidence)
# Actual full source-built static SwiftCompatibility56 candidate, genuine
# force-load symbol and hook tables. Natural archive search: unresolved real
# __swift_FORCE_LOAD_$_swiftCompatibility56 pulls Overrides.cpp, and the static
# archive's real references pull any additional members. No -all_load, fake
# hook, synthetic provider or direct unreferenced member insertion.
compat_old_art=fetch(18333492502,"7eece914665f8ce64e638417521f1c4a87d56005b14aa4c715308fbe2ec6935e",92130,52975343079,"7daf93a5b823ed1e8659c51889d5156aa2559e91")
with zipfile.ZipFile(compat_old_art) as z: compat_old_summary=json.loads(z.read("summary.json"));compat_old_profile=json.loads(z.read("profile.json"))
compat_art=fetch(18335589246,"c50e35b6fa3ac8ac4893db764361298dfde8b1a4db455a7fc4ba2417535910c0",109422,52980048724,"768d873d93a903e64639577bfeef9e5c5134d623")
compat_hash="6cf8f66ae2b611d5a08d4bfd5efdff7b2d30e505cdd0e2437dcd1e9956901b8e"
compat_path=ROOT/"libswiftCompatibility56-candidate.a";compat_objects={}
with zipfile.ZipFile(compat_art) as z:
    cs=json.loads(z.read("summary.json"));cp=json.loads(z.read("profile.json"))
    assert cs["represented"]==cs["passed"]==cs["actual_archive_member_count"]==15 and cs["genuine_full_archive_candidate"] and cs["archive_sha256"]==compat_hash
    assert cs["actual_internal_resolved"]==22 and len(cs["external_unresolved_imports"])==48
    assert cp["target"]=="arm64-apple-ios15.0" and cp["swift_source"]=="51bb1b87378c36f0b1dc9cfbb5491d6bb4af3ac2" and cp==compat_old_profile
    assert cs["actor_upstream_min7_profile"] and cs["actor_reference_strength_verified"] and cs["canonical_original_credit"]==0
    ap=json.loads(z.read("Actor-public-availability-profile.json"));assert ap["upstream_min"]=="7.0" and ap["actor_original_git_blob"]=="459c118b92f8c3eec2e3d6551e01592c271a9f8e" and ap["voucher_shims_original_git_blob"]=="8aa6f0d8e9a08993105e26abcf1ed3c76774da2a"
    arefs=json.loads(z.read("Actor-native-reference-strength.json"));assert arefs["old_native_sha256"]==cs["actor_old_native_sha256"]=="fdabcff0347a16b9d2496d6042c74b6ade80a98208fb67cfb730d1ba0bb88873" and arefs["new_native_sha256"]==cs["actor_new_native_sha256"]=="76d9afa76c8d8fe13916ea0f8cf4d49a16a75cb978f4b85fc9c7e94fd1342931"
    assert arefs["changed_undefined"]=={n:{"prior":0,"new":64} for n in ("_os_release","_voucher_adopt")} and not arefs["defined_added"] and not arefs["defined_removed"]
    assert {k:v for k,v in arefs["old_undefined"].items() if k not in arefs["changed_undefined"]}=={k:v for k,v in arefs["new_undefined"].items() if k not in arefs["changed_undefined"]}
    prior_member_hashes={r["path"]:r["native_sha256"] for r in compat_old_summary["results"]}
    assert len(prior_member_hashes)==15 and sum(r["native_sha256"]==prior_member_hashes[r["path"]] for r in cs["results"])==14
    assert len(cp["targets"])==15 and {r["path"] for r in cp["targets"]}=={r["path"] for r in cs["results"]}
    compat_path.write_bytes(z.read(compat_path.name));assert fh(compat_path)==compat_hash
    members=subprocess.check_output([str(TOOLS/"llvm-ar"),"t",str(compat_path)],text=True).splitlines()
    expected_members=sorted(r["path"].replace("/","_")+".o" for r in cs["results"])
    assert members==expected_members and len(set(members))==15
    all_defined=set();all_imports=set();compat_active=0
    for r in cs["results"]:
        member=r["path"].replace("/","_")+".o";digest=r["native_sha256"];compat_member_bytes=z.read("native/"+member)
        assert sha(compat_member_bytes)==digest==sha(subprocess.check_output([str(TOOLS/"llvm-ar"),"p",str(compat_path),member]))
        actor_member=member.endswith("_Actor.cpp.o")
        assert (digest==cs["actor_new_native_sha256"])==actor_member
        expected_min=0x70000 if actor_member else 0xf0000
        save(digest,compat_member_bytes,18335589246,"native/"+member,"native",expected_min)
        assert r["native_audit"]["platform"]==2 and r["native_audit"]["minos"]==expected_min and r["exit"]==0
        d=nit(digest,"--defined-only");u=nit(digest,"--undefined-only")
        assert d==set(r["native_audit"]["defined"]) and u==set(r["native_audit"]["undefined"]),(member,d,u)
        compat_active+=bool(d or u);all_defined|=d;all_imports|=u
        compat_objects["archive-member-evidence:"+member]=digest
    assert compat_active==10 and len(all_imports&all_defined)==22 and all_imports-all_defined==set(cs["external_unresolved_imports"])
    assert {"_Swift56ConcurrencyOverrides","_Swift56RuntimeOverrides","__swift_FORCE_LOAD_$_swiftCompatibility56"}<=all_defined
    assert {"__s_async_hook","__swift56_hooks"}<=set(cs["real_hook_sections"])
    tasklocal=json.loads(z.read("TaskLocal-sourceport.json"))
    assert tasklocal["modified_source_port"] and not tasklocal["original_source_credit"] and tasklocal["removed_unused_include"]=="asl.h"
    write(OUT/"actual-swiftCompatibility56-archive-evidence.json",{"artifact":18335589246,"archive_sha256":compat_hash,"prior_archive_artifact":18333492502,"actor_actual_reference_strength_proof":arefs,"actor_upstream_compatibility_min_profile":ap,"actual_archive_members":members,"active_native_members":compat_active,"intentional_empty_members":15-compat_active,"all_actual_native_imports_external":sorted(all_imports-all_defined),"all_actual_native_definitions":sorted(all_defined),"profile":cp,"native_member_audit":cs,"tasklocal_only_source_edit":tasklocal,"link_strategy":"regular static archive after ordered original slots and genuine supplemental objects; actual force-load symbol triggers extraction; not -force_load or -all_load","canonical_credit":0,"device_runtime_verified":False})
save(translation_h,translation_body,translation_aid,"TranslateViewController.o","native")
assert nit(translation_h,"--undefined-only")==set(translation_undefined)
assert translation_raw_def==translation_defined and set(translation_defined)<=translation_all_nm_defs
assert len(native)+len(batch_add)==3072
add_variant(translation_t,translation_h)
assert translation_t not in batch_raw and len(native)+len(batch_add)==3073
batch_variants.append({"target":translation_t,"native":translation_h,"canonical_original":False,"artifact":translation_aid,"hybrid_mac_source_profile":True,"source_receipt":translation_receipt})
write(OUT/"hybrid-translation-source-object-evidence.json",{"receipt":translation_receipt,"native_sha256":translation_h,"native_symbols":translation_native,"isolated_real_sdk_link_metadata":translation_linked,"actual_raw_imports_not_in_isolated_dylib":sorted(translation_native_only),"selector_stubs_must_be_synthesized_by_actual_linker":sorted(translation_selector_stubs),"isolated_link_only_additional_imports_not_admitted":sorted(set(translation_linked_undefined)-translation_overlap),"same_native_both_profiles":True,"canonical_credit":0})
# Replace only two already selected modified-source slots: the original
# canonical count, proof exclusions, actual filelist order and source target
# identities stay unchanged. Both real replacement objects are native in
# both profiles; never synthesize or substitute a mismatched raw IR.
assert batch_add[cc_t]==cc_old and batch_add[up_t]==up_old and cc_t not in batch_raw and up_t not in batch_raw
cc_old_def,cc_old_undef=translation_raw_nlist(stored[cc_old].read_bytes())
assert {n:int(r["desc"],16) for n,r in cc_old_def.items()}==cc_summary["previous"]["external_defined"] and {n:int(r["desc"],16) for n,r in cc_old_undef.items()}==cc_summary["previous"]["external_undefined"]
up_old_def,up_old_undef=translation_raw_nlist(stored[up_old].read_bytes())
assert {"_OBJC_CLASS_$_FlutterUIPressProxy","_OBJC_METACLASS_$_FlutterUIPressProxy"}<=set(up_old_def)
save(cc_h,cc_body,cc_aid,"FlutterConnectionCollection.o","native")
save(up_h,up_body,up_aid,"UIPressProxy.o","native")
for slot,old,new,aid,evidence in [(cc_t,cc_old,cc_h,cc_aid,cc_summary),(up_t,up_old,up_h,up_aid,up_cons)]:
    prev=[r for r in batch_variants if r.get("target")==slot and r.get("native")==old]
    assert len(prev)==1
    prev[0]["superseded_by_verified_native"]=new
    batch_add[slot]=new
    batch_variants.append({"target":slot,"native":new,"replaces":old,"verified_source_profile_correction":True,"artifact":aid,"evidence":evidence,"canonical_original":False,"native_both_profiles":True})
assert len(native)+len(batch_add)==3073 and cc_t not in batch_raw and up_t not in batch_raw
write(OUT/"corrected-selected-slot-evidence.json",{"connection":{"slot":cc_t,"old":cc_old,"new":cc_h,"host_parity_rows":56,"new_undefined":[],"new_objc_selectors":sorted(set(cc_summary["candidate"]["selector_refs"])-set(cc_summary["previous"]["selector_refs"]))},"uipress":{"slot":up_t,"old":up_old,"new":up_h,"actual_generated_header_consumer":up_cons,"native_external_contract":up_obs,"compatibility56_archive_reference":up_compat},"both_original_slots_replaced_only":True,"canonical_credit":0,"selected_target_slots_unchanged":3073,"body_or_behavior_evidence_not_device_runtime":True})
write(OUT/"batch-variant-inputs.json",{"canonical_index":18328778246,"canonical_original_delta":sorted(orignew),"canonical_missing":3077-latest_canonical,"new_variants":batch_variants,"previous_profile_variants":[scene_t,category_t,texture_t,logger_t],"selected_target_count":len(native)+len(batch_add),"selected_remaining_without_original_or_port":57-len(batch_add)})
# Expand observed metadata candidate names ONLY from actual compiled object
# undefined symbol table, not from predicted names or arbitrary SDK exports.
batch_imports=set()
for t,h in {**batch_add,**{t:native[t] for t in overlay_ir},skia_t:skia_new,"supplemental-compiler-rt":supplemental_h,"supplemental-tracescope-wrapper":trace_wrapper_h,**compat_objects}.items():
    raw=subprocess.check_output([str(TOOLS/"llvm-nm"),"--extern-only","--undefined-only","--format=posix",str(stored[h])],text=True)
    batch_imports|={l.split()[0] for l in raw.splitlines() if l.split()}
write(OUT/"actual-batch-undefined-names.json",sorted(batch_imports))
# Reconstruct two distinct partial profiles from the genuine exact order.
ar=TOOLS/"llvm-ar";ld=TOOLS/"ld64.lld"
version=subprocess.check_output([str(ld),"--version"],text=True);print("PINNED_LINKER",version.strip(),flush=True)
def layout(name,use_raw,additional=None,additional_raw=None):
    additional=additional or {};additional_raw=additional_raw or {}
    assert not set(additional)&set(native)
    chosen={**native,**additional}
    root=ROOT/name;root.mkdir()
    for t,h in chosen.items():
        if use_raw and t in rawir:h=rawir[t]
        if use_raw and t in overlay_ir:h=overlay_ir[t]
        if use_raw and t in additional_raw:h=additional_raw[t]
        p=root/t;assert not p.exists() and ".." not in pathlib.PurePosixPath(t).parts and not t.startswith("/")
        p.parent.mkdir(parents=True,exist_ok=True);os.link(stored[h],p)
    for a,key in archive_keys.items():
        members=[norm(x) for x in archives[key]["ordered_members"]]
        assert all(t in chosen for t in members),a
        p=root/a;p.parent.mkdir(parents=True,exist_ok=True)
        subprocess.run([str(ar),"--format=darwin","rcsD",str(p),*[str(root/m) for m in members]],check=True,timeout=90)
        got=subprocess.check_output([str(ar),"t",str(p)],text=True).splitlines()
        assert got==[pathlib.Path(m).name for m in members],(a,got,members)
    files=[str(root/norm(x)) for x in fl["ordered_explicit_inputs"] if norm(x) in archive_keys or norm(x) in chosen]
    assert len(files)==2945+len(additional),len(files) # original ordered slots, archives all present
    # Exactly one separately labelled native supplementary object after original order.
    supplementary=root/"supplemental-compiler-rt"/"os_version_check.ios-arm64.o";supplementary.parent.mkdir();os.link(stored[supplemental_h],supplementary);files.append(str(supplementary))
    trace_supplementary=root/"supplemental-tracescope"/"TracePort.o";trace_supplementary.parent.mkdir();os.link(stored[trace_wrapper_h],trace_supplementary);files.append(str(trace_supplementary))
    compat_supplementary=root/"supplemental-swiftCompatibility56"/compat_path.name;compat_supplementary.parent.mkdir();os.link(compat_path,compat_supplementary);files.append(str(compat_supplementary))
    rf=root/"ordered-filelist.txt";rf.write_text("\n".join(files)+"\n")
    return root,rf
nroot,nfile=layout("native-batched-source-profile",False,batch_add)
lroot,lfile=layout("raw-ir-batched-source-profile",True,batch_add,batch_raw)
# Authoritative public exact metadata only, not any SDK/system binaries.
want=set(base_provider_names)
assert len(want)==758
want|={"_open","_fcntl"}|batch_imports
obs=C.defaultdict(list)
for mode,aid,dg in [("release",18290682046,"eb84fb0878c4e34cdcae263d30619b37f1b5e0fa9a384a4bcc8af3078396ae21"),("profile",18291132841,"037467e67e04cea312f1cb31072c0d36c290dbc2aeac72abb50fa18c38c2a3aa"),("debug",18290673832,"899e96b832be8e39e7111f6672d98286a19759920742379a61343510e65808b9")]:
    p=fetch(aid,dg)
    with zipfile.ZipFile(p) as z:
        contents=z.read("public-import-contract.json")
        if mode=="release":assert sha(contents)=="6305a07bbba66fc02ee17e880820989fccdb625ae728ab4124017dfcaf18bd4b"
        data=json.loads(contents)
    assert data["engine"]=="95122026668d749d712dbdb069255e7385e5029f" and len(data["records"])==2
    for variant,r in data["records"].items():
        assert all(x["platform"]==2 and x["minimum"]==0xf0000 for x in r["platform"])
        for s in want:
            for e in r["observed_imports"].get(s,[]):
                libs=[l for l in r["load_dylibs"] if l["install_name"]==e["install_name"] and l["ordinal"]==e["ordinal"]]
                obs[s].append({"mode":mode,"variant":variant,"binary":r["binary_sha256"],"observation":e,"library":libs[0] if len(libs)==1 else None})

# For actual Translation object refs, independently cross-check the isolated real
# Mac SDK link import contract against the exact pinned release's two variants.
# Only actual Mach-O undefineds participate; no bulk SDK export or linked-only names.
translation_check={}
translation_isolated_only={"__swift_FORCE_LOAD_$_swiftCoreLocation"}
translation_weak_strength_difference={"_$s12CoreGraphics7CGFloatVMn"}
for n in sorted(translation_overlap):
    linked=translation_linked_undefined[n]
    rr=[r for r in obs.get(n,[]) if r["mode"]=="release"]
    if n in translation_isolated_only:
        assert not rr and translation_undefined[n]["weak_ref"] and linked["weak_ref"]
        assert linked["library_path"]=="/usr/lib/swift/libswiftCoreLocation.dylib"
        assert translation_dylibs[linked["library_ordinal"]]["load_command"]=="0x80000018"
        translation_check[n]={"only_real_mac_sdk_link_observed":True,"native_reference":translation_undefined[n],"isolated_link":linked}
        continue
    assert len({r["variant"] for r in rr})==2,(n,rr)
    assert all({r["observation"]["source"] for r in rr if r["variant"]==v}=={"LC_DYSYMTAB.nlist","LC_DYLD_CHAINED_FIXUPS.import"} for v in {r["variant"] for r in rr}),(n,rr)
    assert all(r["observation"]["install_name"]==linked["library_path"] for r in rr),(n,rr,linked)
    if n in translation_weak_strength_difference:
        assert not translation_undefined[n]["weak_ref"] and linked["weak_ref"] and all(not r["observation"]["weak_reference"] for r in rr)
    else:assert all(r["observation"]["weak_reference"]==linked["weak_ref"] for r in rr),(n,rr,linked)
    translation_check[n]={"native_reference":translation_undefined[n],"isolated_real_mac_sdk_link":linked,"same_pin_both_release_observations":rr,"isolated_vs_official_strength_differs":n in translation_weak_strength_difference}
write(OUT/"hybrid-translation-provider-crosscheck.json",{"actual_native_overlap":translation_check,"isolated_only":sorted(translation_isolated_only),"isolated_vs_official_strength_difference":sorted(translation_weak_strength_difference),"non_admitted_isolated_link_only":sorted(set(translation_linked_undefined)-translation_overlap)})
# Independently cross-check the exact weak public Swift Getter imports against
# the full same-pin official release metadata and actual native new refs.
ax_off=fetch(18334385136,"83f3e630c6200aca8024ba2302561281cfccb714ead8b1e23d4cf5327533fac6",2909,52973907133,"aadb66b222f6671d11d1e3535d1500d8e9a1a89e")
with zipfile.ZipFile(ax_off) as z: ax_observed=json.loads(z.read("official-swift-imports.json"))
assert ax_observed==ax_evidence["source_and_abi_evidence"]["official_imports"]
assert len(ax_observed)==2
for variant,rs in ax_observed.items():
    for n in ax_names:
        assert len(rs[n])==2 and {x["source"] for x in rs[n]}=={"LC_DYSYMTAB.nlist","LC_DYLD_CHAINED_FIXUPS.import"}
        assert all(x["weak_reference"] and x["ordinal"]==20 and x["install_name"]=="/System/Library/Frameworks/Accessibility.framework/Accessibility" for x in rs[n])
        actual=[x["observation"] for x in obs[n] if x["mode"]=="release" and x["variant"]==variant]
        assert sorted(actual,key=lambda x:x["source"])==sorted(rs[n],key=lambda x:x["source"]),(variant,n,actual)
write(OUT/"exact-swift-accessibility-observation-crosscheck.json",ax_observed)

# Exact independent/same-pin four OS imports, and source-backed runtime SPI
# boundary. No blanket application-safe or public API assertion.
osproof_p=fetch(18335433419,"8473db17137e4404265e8434243feb2e77d7f100bdaf57822d7b418d157ff080",4879,52978940099,"e54b4d906de1e640dbe898ac041732051e928913")
with zipfile.ZipFile(osproof_p) as z:
    osproof=json.loads(z.read("compatibility56-independent-imports.json"));os_source=json.loads(z.read("compatibility56-real-source-proof.json"))
os_weak_names={"_os_release","_voucher_adopt"}
os_strong_names={"_os_unfair_lock_lock","_os_unfair_lock_unlock"}
os_all_names=os_weak_names|os_strong_names
assert set(osproof["actual_independent_provider_observed"])>=os_all_names and len(os_source["sources"])==10 and "SPI_AVAILABLE" in os_source["voucher_classification"]
for variant,rrs in osproof["official_same_pin"].items():
    for n in os_all_names:
        rr=rrs[n];assert len(rr)==2 and {x["source"] for x in rr}=={"LC_DYSYMTAB.nlist","LC_DYLD_CHAINED_FIXUPS.import"}
        assert all(x["weak_reference"] and x["ordinal"]==1 and x["install_name"]=="/usr/lib/libSystem.B.dylib" for x in rr)
        actual=[x["observation"] for x in obs[n] if x["mode"]=="release" and x["variant"]==variant]
        assert sorted(actual,key=lambda x:x["source"])==sorted(rr,key=lambda x:x["source"])
assert len(osproof["official_same_pin"])==2
utm=[r for r in osproof["records"] if r["binary_sha256"]=="36ff1a3a7f4fb6177d554a0bc705de8a6288d50d61882b5a44c71c552387ff63"]
assert len(utm)==1;utm=utm[0]
assert utm["project"]=="UTM Remote" and utm["release_sha256"]=="1b0911ebb7675312518c6e592a9d8d478688f893b5d500125ed2d5d434f69c0b" and utm["mach_o"]=={"cpu":"arm64","platform":2,"minimum_hex":"0xf0000"}
for n in os_all_names:
    rr=utm["observed_imports"][n]
    assert {x["source"] for x in rr}=={"LC_DYSYMTAB.nlist","LC_DYLD_CHAINED_FIXUPS.import"}
    assert all(x["install_name"]=="/usr/lib/libSystem.B.dylib" and x["ordinal"]==42 and x["weak_reference"]==(n in os_weak_names) for x in rr)
utm_os_lib=utm["loaded_libraries"][41];assert utm_os_lib["install_name"]=="/usr/lib/libSystem.B.dylib" and utm_os_lib["load_command"]=="0xc"
groups={};rejected={}
for s,rr in obs.items():
    # A symbol is admitted only if every observation is strongly imported
    # from one ordinary actual dylib with an identical version contract,
    # and it occurred in both normal and extension-safe variants of at least one mode.
    if any(x["observation"]["weak_reference"] or not x["library"] or x["library"]["load_command"]!="0xc" for x in rr):rejected[s]="weak or not ordinary dylib";continue
    contracts={(x["library"]["install_name"],x["library"]["current_version"],x["library"]["compatibility_version"]) for x in rr}
    if len(contracts)!=1:rejected[s]="provider/version ambiguity";continue
    if not any(len({x["variant"] for x in rr if x["mode"]==m})==2 for m in ("release","profile","debug")):rejected[s]="not in both true variants of any mode";continue
    install,current,compat=next(iter(contracts))
    if not install.startswith(("/usr/lib/","/System/Library/Frameworks/")):rejected[s]="not system install path";continue
    q=groups.setdefault((install,current,compat),{})
    q[s]=rr
assert all(any(k[0]==rr[0][1]["install_name"] and n in syms for k,syms in groups.items()) for n,rr in up_obs.items()),"Actual UIPress original-body profile system imports must have exact observed strong contracts"
# Confirm all six previously newly exposed system symbols are genuine
# exact same-pin strong observed release imports, both variants and both
# nlist+chained-fixups. Current added set broadens the query only for actual
# native import names, preserving the previous source-backed distinctions.
six={
"_OBJC_CLASS_$_NSMutableSet":("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation",11),
"_OBJC_CLASS_$_NSPointerArray":("/System/Library/Frameworks/Foundation.framework/Foundation",10),
"_OBJC_CLASS_$_NSUserActivity":("/System/Library/Frameworks/Foundation.framework/Foundation",10),
"_OBJC_CLASS_$_NSLock":("/System/Library/Frameworks/Foundation.framework/Foundation",10),
"_OBJC_CLASS_$_UIViewController":("/System/Library/Frameworks/UIKit.framework/UIKit",9),
"_dispatch_once":("/usr/lib/libSystem.B.dylib",1)}
for n,(path,ordinal) in six.items():
    rr=[r for r in obs[n] if r["mode"]=="release"]
    assert len({r["variant"] for r in rr})==2
    assert all(not r["observation"]["weak_reference"] and r["library"]["install_name"]==path and r["library"]["ordinal"]==ordinal and r["library"]["load_command"]=="0xc" for r in rr)
    assert all({r["observation"]["source"] for r in rr if r["variant"]==v}=={"LC_DYSYMTAB.nlist","LC_DYLD_CHAINED_FIXUPS.import"} for v in {r["variant"] for r in rr})
    assert any(k[0]==path and n in syms for k,syms in groups.items()),(n,path,rejected.get(n))
write(OUT/"six-exact-same-pin-system-provider-evidence.json",{n:obs[n] for n in six})
# Strictly observed same-pin contracts for both corrected C names.
system_key=("/usr/lib/libSystem.B.dylib",88866816,65536)
assert {"_open","_fcntl"}<=set(groups[system_key])
# Distinguish public-source-backed seven names from current binary observations.
system_evidence=fetch(18321547912,"dc8330a97f8ae4619a5b3ccf9cb06f6e8a4b86a7d27eca0d149017dd822b14b2")
with zipfile.ZipFile(system_evidence) as z: source_proof=json.loads(z.read("system-import-provenance.json"))
names7={"_isdigit_l","_isxdigit_l","_tolower","_toupper","_sigaddset","_sigemptyset","_sigfillset"}
assert set(source_proof["source_backed_libSystem_symbols"])==names7
assert not source_proof["current_device_binary_providers_verified"] and not source_proof["apple_sdk_used"]
assert set(source_proof["prior_ctype_actual_bound_contract"])=={"_isdigit_l","_isxdigit_l","_tolower","_toupper"}
assert set(source_proof["prior_ctype_actual_bound_contract"].values())=={system_key[0]}
assert set(source_proof["signal_declaration_only_probe"]["imports"])=={"_sigaddset","_sigemptyset","_sigfillset"}
assert len(source_proof["signal_public_source_chain"])>=10
assert not names7.intersection(set().union(*(set(v) for v in groups.values())))
previous=fetch(18320869461,"38cf4f53c857407d73739ee058c27d94e15f9b894760857219a62e6b67750587",387879,52946153917,"213c72cc24a7205e2bed2badff08ee7fb70b9516")
assert source_proof["strict_actual_artifact"]==18320869461
with zipfile.ZipFile(previous) as z:
    old_logs={name:set(re.findall(r"undefined symbol: (.+)",z.read(name).decode())) for name in ("native-observed-interfaces.log","raw-ir-observed-interfaces.log")}
assert all(v==set(source_proof["exact_strict_logs"][k]) for k,v in old_logs.items())
assert all(len(v)==12 for v in old_logs.values())
write(OUT/"source-backed-system-evidence.json",source_proof)
ver=lambda v:f"{v>>16}.{(v>>8)&255}.{v&255}"
def render_interfaces(label,syms_by_provider):
    interfaces=ROOT/label;interfaces.mkdir()
    paths=[];man=[]
    for i,((path,current,compat),syms) in enumerate(sorted(syms_by_provider.items())):
        p=interfaces/f"contract-{i}.tbd";p.write_text("--- !tapi-tbd\n"+"tbd-version: 4\ntargets: [ arm64-ios ]\n"+"install-name: "+json.dumps(path)+"\ncurrent-version: "+ver(current)+"\ncompatibility-version: "+ver(compat)+"\nexports:\n  - targets: [ arm64-ios ]\n    symbols: [ "+", ".join(json.dumps(s) for s in sorted(syms))+ " ]\n...\n")
        paths.append(p);man.append({"install_name":path,"current_version":current,"compatibility_version":compat,"symbols":syms,"interface_sha256":fh(p)})
    return paths,man
tbds,provider_manifest=render_interfaces("observed-contracts",groups)
source_groups={k:dict(v) for k,v in groups.items()}
for n in names7:
    source_groups[system_key][n]=[{"source_backed_only":True,"artifact":18321547912,"symbol":n,"not_current_binary_provider":True}]
# Two additional real public Darwin C API source-backed candidates in
# modified Dart ports. Exact pinned implementation/prototype/build inputs,
# previously verified LibSystem reexport chain, no current binary export claim.
# If an exact same-pin observed provider exists it takes priority.
darwin_source_names={"_execvp","_usleep"}
def verify_source_file(repo,pin,path,blob):
    data=subprocess.check_output(["curl","-fLsS","--retry","2","--max-time","60",f"https://raw.githubusercontent.com/{repo}/{pin}/{path}"],timeout=90)
    assert hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==blob
    return data.decode()
libc_pin="71bbe350ab79eef58113991d817ccc6165061a64"
srcpins={"gen/FreeBSD/exec.c":"f4cdf57f318d66e79383fdd1862685d9accf7c88","gen/FreeBSD/usleep.c":"47525d33e707a0e4f638ce0f4c63eaf69c666054","include/unistd.h":"c5b71680b8824d8bfc6dc9f6b14aebcc1d9c9693","Libc.xcodeproj/project.pbxproj":"605df4949bd5e140617480f55ef35f22ad09de0f","xcodescripts/libc.xcconfig":"0e8cff8c957b035b585a965a05a998b8daa5525a","xcodescripts/alias.list":"c162edc4ef355614a234c96a6a1e006b834e67ec"}
srcs={p:verify_source_file("apple-oss-distributions/Libc",libc_pin,p,h) for p,h in srcpins.items()}
assert re.search(r"(?m)^execvp\(const char \*name, char \* const \*argv\)\s*\n\{",srcs["gen/FreeBSD/exec.c"])
assert re.search(r"(?m)^usleep\(useconds_t useconds\)\s*\n\{",srcs["gen/FreeBSD/usleep.c"])
assert re.search(r"(?m)^int\s+execvp\(",srcs["include/unistd.h"])
assert re.search(r"(?m)^int\s+usleep\(useconds_t\) __DARWIN_ALIAS_C\(usleep\);",srcs["include/unistd.h"])
pbx=srcs["Libc.xcodeproj/project.pbxproj"]
assert re.search(r"C9257ECF138E1B5000B3107C /\* FreeBSD \*/ = \{[^}]*?C9257ECC138E1B5000B3107C /\* Sources \*/",pbx,re.S)
phase=re.search(r"C9257ECC138E1B5000B3107C /\* Sources \*/ = \{(.*?)\n\s*\};",pbx,re.S);assert phase
assert "C9257F1C138E1C8200B3107C /* exec.c in Sources */" in phase.group(1)
assert "C9257F56138E1C8200B3107C /* usleep.c in Sources */" in phase.group(1)
assert re.search(r"SUPPORTED_PLATFORMS\s*=.*\biphoneos\b",srcs["xcodescripts/libc.xcconfig"])
assert re.search(r"BUILD_ARCHIVES\s*=.*\bFreeBSD\b",srcs["xcodescripts/libc.xcconfig"])
assert "LIBSYSTEM_C_LDFLAGS = -all_load" in srcs["xcodescripts/libc.xcconfig"]
assert not re.search(r"\b(?:execvp|usleep)\b",srcs["xcodescripts/alias.list"])
cdefs_pin="e7776783b89a353188416a9a346c6cdb4928faad";cdefs_blob="84d5aecf9a5e7651c52c44928df1f9c145776bc7"
cdefs=verify_source_file("apple-oss-distributions/xnu",cdefs_pin,"bsd/sys/cdefs.h",cdefs_blob)
part=cdefs[cdefs.index("#ifdef PLATFORM_iPhoneOS"):cdefs.index("#endif /* PLATFORM_iPhoneOS */")]
assert re.search(r"__DARWIN_ONLY_UNIX_CONFORMANCE\s+1",part)
assert re.search(r'#\s*define __DARWIN_ALIAS_C\(sym\)\s+__asm\("_" __STRING\(sym\) __DARWIN_SUF_NON_CANCELABLE __DARWIN_SUF_UNIX03\)',cdefs)
assert re.search(r"(?m)^#\s*define __DARWIN_NON_CANCELABLE\s+0$",cdefs)
# Prior signal source chain already verifies required system_c and reexport.
assert "Libsystem/requiredlibs" in source_proof["signal_public_source_chain"] and "Libsystem/xcodescripts/linker_arguments.sh" in source_proof["signal_public_source_chain"]
# Explicit candidate-only interface, separate from exact binary observations.
new_source_only=darwin_source_names-set().union(*(set(v) for v in groups.values()))
for n in new_source_only:
    source_groups[system_key][n]=[{"source_backed_only":True,"symbol":n,"public_libc_pin":libc_pin,"source_blobs":srcpins,"system_reexport_chain_artifact":18321547912,"not_current_binary_provider":True}]
write(OUT/"dart-extra-source-backed-system-evidence.json",{"candidate_names":sorted(darwin_source_names),"source_backed_only_names":sorted(new_source_only),"public_libc_pin":libc_pin,"source_blobs":srcpins,"xnu_ordinary_iphoneos_cdefs":{"pin":cdefs_pin,"blob":cdefs_blob},"prior_libSystem_reexport_chain_artifact":18321547912,"current_binary_export_proven":False})
source_tbds,source_manifest=render_interfaces("source-backed-plus-observed-contracts",source_groups)
# Independent older public iOS binary observed both CoreFoundation providers.
# The same-pin Flutter CoreFoundation library version is observed, but the
# two individual symbols at this version are not: report distinct evidence.
independent=fetch(18322672848,"973bcaec37ce6ca07d940dec0110219695671db7ef816fefc599344f5f1bc64b")
with zipfile.ZipFile(independent) as z: cf_proof=json.loads(z.read("observed-corefoundation-provider.json"))
assert cf_proof["evidence_scope"]["independent_public_project_version_not_flutter_pin"]
assert not cf_proof["evidence_scope"]["exact_flutter_ios15_sdk_provider_observed"]
assert not cf_proof["evidence_scope"]["system_dylib_or_sdk_copied"]
assert cf_proof["official_swiftpm_distribution"]["published_archive_sha256"]=="0ef9e1219d89094283b1cd94cc2cb8935e92699a22e8049d0e6ffa41b74c7317"
binary=cf_proof["binary"]
assert binary["sha256"]=="8d8e6aecfd44e98b1a3f22582ded95bcd74d5f03e5778f401ad4e02ac9e3cc6b" and binary["platform"]==2 and binary["minimum_ios"]=="12.0" and binary["sdk_version"]=="16.4" and binary["two_level_namespace"]
cf_key=("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation",275316736,9830400)
cf_names={"_NSInternalInconsistencyException","_OBJC_CLASS_$_NSException"}
assert set(binary["actual_imports"])==cf_names
assert binary["separate_foundation_load"]["ordinal"]==17
assert cf_key in groups and len(groups[cf_key])>=96
for n,r in binary["actual_imports"].items():
    assert r["external_undefined"] and not r["weak"] and r["ordinal"]==20
    assert r["library"]=={"ordinal":20,"name":cf_key[0],"load_command":"0xc","current":129171456,"compatibility":9830400}
    assert n not in set().union(*(set(v) for v in source_groups.values()))
third_groups={k:dict(v) for k,v in source_groups.items()}
for n in cf_names:
    third_groups[cf_key][n]=[{"independent_public_binary_provider_only":True,"artifact":18322672848,"symbol":n,"older_current_version":129171456,"same_pin_library_observed_current_version":275316736,"not_same_pin_symbol_provider":True}]
# Weak observed provider admission only when every actual selected native
# reference is weak (N_WEAK_REF). No claim of provider definition strength.
weak_candidates={"_AXPrefersNonBlinkingTextInsertionIndicatorDidChangeNotification","_OBJC_CLASS_$_UIWindowSceneGeometryPreferencesIOS","_OBJC_CLASS_$_UIEditMenuConfiguration","_OBJC_CLASS_$_UIEditMenuInteraction"}|ax_names|os_weak_names|translation_weak_native
def actual_macho_refs(b,requested):
    hits={}
    if not any(n.encode()+b"\0" in b for n in requested):return hits
    assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c)
    ncmd=struct.unpack_from("<I",b,16)[0];off=32;sym=None
    for _ in range(ncmd):
        c,sz=struct.unpack_from("<II",b,off);assert sz>=8 and off+sz<=len(b)
        if c==2:sym=struct.unpack_from("<IIII",b,off+8)
        off+=sz
    assert sym is not None
    so,ns,st,ss=sym
    for j in range(ns):
        ni,nt,sect,desc,val=struct.unpack_from("<IBBHQ",b,so+16*j)
        if (nt&0xe0) or (nt&0x0e) or not nt&1 or val or not ni:continue
        name=b[st+ni:b.find(b"\0",st+ni)].decode(errors="replace")
        if name in requested:
            hits.setdefault(name,[]).append({"weak_reference":bool(desc&0x40),"n_desc":desc})
    return hits
weak_actual=C.defaultdict(list)
for t,h in {**native,**batch_add,"supplemental-compiler-rt":supplemental_h,"supplemental-tracescope-wrapper":trace_wrapper_h,**compat_objects}.items():
    for name,refs in actual_macho_refs(stored[h].read_bytes(),weak_candidates).items():
        for ref in refs:weak_actual[name].append({"target":t,"native_sha256":h,**ref})
weak_admitted={};weak_rejected={};weak_library_loads=set()
for n in sorted(weak_candidates):
    refs=weak_actual.get(n,[]);rr=obs.get(n,[])
    if not refs or not all(x["weak_reference"] for x in refs):
        weak_rejected[n]="no actual weak-only native reference set";continue
    if not rr or any(not r["observation"]["weak_reference"] or not r["library"] or r["library"]["load_command"] not in ("0xc","0x80000018") for r in rr):
        weak_rejected[n]="no uniformly weak observed provider";continue
    # For the raw/LTO replay, verify any substituted LLVM bitcode retains
    # the external weak linkage as well; native-only bridge inputs are the
    # identical real Mach-O in both profiles.
    raw_weak=[];raw_ok=True
    for ref in refs:
        t=ref["target"];h=batch_raw.get(t,overlay_ir.get(t,rawir.get(t)))
        if h is None or stored[h].suffix==".o":
            raw_weak.append({"target":t,"profile":"identical-native-weak-reference"});continue
        try:
            ir=subprocess.check_output([str(TOOLS/"clang"),"-target","arm64-apple-ios15.0","-Werror=override-module","-S","-emit-llvm","-x","ir",str(stored[h]),"-o","-"],text=True,timeout=60)
            decl=[l.strip() for l in ir.splitlines() if l.lstrip().startswith("@") and "extern_weak" in l and n[1:] in l]
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired):decl=[]
        if not decl:raw_ok=False
        raw_weak.append({"target":t,"raw_sha256":h,"extern_weak_declarations":decl[:4]})
    if not raw_ok:
        weak_rejected[n]={"reason":"raw/LTO weak declaration proof absent","raw_weak_refs":raw_weak};continue
    rr0=[r for r in rr if r["mode"]=="release"];variants={r["variant"] for r in rr0}
    if len(variants)!=2 or not all({r["observation"]["source"] for r in rr0 if r["variant"]==v}=={"LC_DYSYMTAB.nlist","LC_DYLD_CHAINED_FIXUPS.import"} for v in variants):
        weak_rejected[n]="both release variants nlist and chained fixups unproven";continue
    contracts={(r["library"]["install_name"],r["library"]["current_version"],r["library"]["compatibility_version"]) for r in rr}
    if len(contracts)!=1:
        weak_rejected[n]="provider/version ambiguous";continue
    key=next(iter(contracts))
    expected_path="/usr/lib/libSystem.B.dylib" if n in os_weak_names else ("/System/Library/Frameworks/Accessibility.framework/Accessibility" if n.startswith("_AX") or n in ax_names else "/System/Library/Frameworks/UIKit.framework/UIKit")
    if n in translation_weak_native:expected_path=translation_linked_undefined[n]["library_path"]
    assert key[0]==expected_path
    commands={r["library"]["load_command"] for r in rr}
    if len(commands)!=1:weak_rejected[n]="provider library load strength ambiguity";continue
    weak_library=(next(iter(commands))=="0x80000018")
    if weak_library and key in groups:weak_rejected[n]="would alter ordinary provider load for other observed names";continue
    if weak_library:weak_library_loads.add(key[0])
    third_groups.setdefault(key,{})[n]=[{"weak_reference_compatible_observed_only":True,"observations":rr,"actual_native_weak_refs":refs,"raw_weak_refs":raw_weak,"weak_library_load":weak_library,"provider_definition_strength_unverified":True}]
    weak_admitted[n]={"provider_contract":key,"actual_native_weak_refs":refs,"raw_weak_refs":raw_weak,"observations":rr,"weak_library_load":weak_library}
# CoreLocation force-load is not observed in the same-pin release; the actual
# one-TU object introduces the weak-only reference and its real Mac SDK link
# proves the weak load. Use this narrow contract only when no other selected
# native or raw profile references it. Do not infer a strong definition.
n="__swift_FORCE_LOAD_$_swiftCoreLocation"
refs=weak_actual.get(n,[])
if refs and all(r["weak_reference"] and r["target"]==translation_t and r["native_sha256"]==translation_h for r in refs) and not obs.get(n):
    linked=translation_linked_undefined[n]
    path=linked["library_path"]
    assert path=="/usr/lib/swift/libswiftCoreLocation.dylib" and linked["weak_ref"]
    assert translation_dylibs[linked["library_ordinal"]]["load_command"]=="0x80000018"
    ldblocks=[block for block in translation_load_text.split("Load command ") if re.search(r"(?m)^\s*name "+re.escape(path)+r" \(offset \d+\)$",block)]
    assert len(ldblocks)==1
    block=ldblocks[0];assert re.search(r"(?m)^\s*cmd LC_LOAD_WEAK_DYLIB$",block)
    assert re.search(r"(?m)^\s*current version 57\.0\.0$",block) and re.search(r"(?m)^\s*compatibility version 1\.0\.0$",block)
    key=(path,57<<16,1<<16)
    assert not any(k[0]==path for k in third_groups)
    third_groups[key]={n:[{"same_pin_symbol_observation":False,"isolated_real_sdk_link_only":True,"artifact":translation_aid,"actual_native_refs":refs,"isolated_load_command":block,"raw_lto_identical_native_object":True,"provider_definition_strength_unverified":True}]}
    weak_library_loads.add(path)
    weak_admitted[n]={"provider_contract":key,"actual_native_weak_refs":refs,"actual_mac_sdk_link":linked,"weak_library_load":True,"same_pin_symbol_observation":False}
    weak_rejected.pop(n,None)
write(OUT/"actual-weak-reference-provider-evidence.json",{"admitted":weak_admitted,"rejected":weak_rejected,"actual_refs":weak_actual,"scope":"Weak observed imports and weak actual references only, not proof of provider definition strength; no actual Apple SDK or device runtime."})
# Separate real independent SDL public iOS binary provider evidence.
# Same-name provider library contracts from actual Flutter metadata have
# their own versions; symbol evidence is independent, not same Flutter pin.
sdlp=fetch(18325703607,"527e855e5339fdb4a6b0bd319a85a2fbe2fce5f4538c1993d070c14a02f63589",run=52956708367,head="19b1c0b87f097dc2f42ed0815c363eb4faa5814a")
with zipfile.ZipFile(sdlp) as z:sdl=json.loads(z.read("independent-ios-import-evidence.json"))
assert sdl["binary_sha256"]=="c728d2e3913027b7ca44fec72a1f1cc6442cf4adcf406b58ea39b87856c00f8e" and sdl["mach_o"]=={"cpu":"arm64","minimum_hex":"0xb0000","platform":2}
assert sdl["official_release_asset_sha256"]=="9f5e89a9280b25ed82fc74f647d56fc75e5aac10da3e79851db43c9725365231" and sdl["source_release"]=="release-3.4.22"
sdl_names={"___objc_personality_v0","_CAFrameRateRangeMake"}
sdl_actual=C.defaultdict(list)
for t,h in {**native,**batch_add,"supplemental-compiler-rt":supplemental_h,"supplemental-tracescope-wrapper":trace_wrapper_h,**compat_objects}.items():
    for n,refs in actual_macho_refs(stored[h].read_bytes(),sdl_names).items():
        for ref in refs:sdl_actual[n].append({"target":t,"native_sha256":h,**ref})
sdl_admitted={};sdl_rejected={}
for name,path,ordinal,weak in [("___objc_personality_v0","/usr/lib/libobjc.A.dylib",12,False),("_CAFrameRateRangeMake","/System/Library/Frameworks/QuartzCore.framework/QuartzCore",10,True)]:
    imports=sdl["observed_imports"][name]
    assert imports==[{"install_name":path,"ordinal":ordinal,"source":"LC_DYSYMTAB.nlist","weak_reference":weak}]
    ldmeta=sdl["loaded_libraries"][ordinal-1];assert ldmeta["install_name"]==path and ldmeta["load_command"]=="0xc"
    keys=[k for k in groups if k[0]==path];assert len(keys)==1 and keys[0][2]==ldmeta["compatibility_version"]
    refs=sdl_actual.get(name,[])
    if not refs:
        sdl_rejected[name]="no current actual native reference";continue
    if weak and any(not r["weak_reference"] for r in refs):
        # Exact public iOS15 availability accommodates strong device iOS15
        # callers; older independent min11 weak import, not direct strong
        # external export evidence. Never claim same-pin provider observation.
        doc_url="https://developer.apple.com/documentation/quartzcore/caframeraterangemake.md"
        doc=subprocess.run(["curl","-fLsS","--retry","1","--max-time","30",doc_url],capture_output=True)
        txt=doc.stdout.decode(errors="replace")
        doc_meta=re.search(r"(?s)<!--\s*(\{.*?\})\s*-->",txt)
        metadata=json.loads(doc_meta.group(1)) if doc_meta else {}
        availability_ok=doc.returncode==0 and sha(doc.stdout)=="122c6c747dc5a009a006f6b2c5ac35a10e4168df59098141962f7e85f28c800d" and "iOS: 15.0.0 -" in metadata.get("availability",[]) and metadata.get("symbol",{}).get("preciseIdentifier")=="c:@F@CAFrameRateRangeMake" and "extern CAFrameRateRange CAFrameRateRangeMake(float minimum, float maximum, float preferred);" in txt
        write(OUT/"ca-frame-rate-public-availability.json",{"url":doc_url,"sha256":sha(doc.stdout) if doc.returncode==0 else None,"exact_availability_and_signature":availability_ok,"strong_native_minimum":"15.0","independent_weak_import_minimum":"11.0","current_binary_provider_strength_unverified":True})
        if not availability_ok:
            sdl_rejected[name]="independent weak import; current strong ref but exact public iOS15 availability proof absent";continue
    third_groups.setdefault(keys[0],{})[name]=[{"independent_public_binary_provider_only":True,"artifact":18325703607,"independent_metadata":imports,"independent_library":ldmeta,"same_pin_library_contract":keys[0],"actual_native_refs":refs,"current_device_export_strength_unverified":True}]
    sdl_admitted[name]={"provider_contract":keys[0],"independent_library":ldmeta,"independent_weak_reference":weak,"actual_native_refs":refs,"not_same_pin_symbol_observation":True}
write(OUT/"independent-sdl-provider-evidence.json",{"metadata":sdl,"admitted":sdl_admitted,"rejected":sdl_rejected,"scope":"Actual public independent iOS binary import only, no redistributed binary or system SDK."})

# Distinct verified independent public release provider metadata, both direct
# observed import strength and actual load ordinal validated. Never admit
# ordinal 0 or unknown provider. Source-backed isxdigit declared separately.
p7=fetch(18328645175,"e61e81907ce4c026a95df5ab47d92fd3764fc4b6f98efe9275492078276615c5",run=52960695870,head="38f105d020f5e5a7e66fbebbbfda02044bc7f128")
with zipfile.ZipFile(p7) as z:
    independent7=json.loads(z.read("independent-ios-import-evidence.json"))
    isxproof=json.loads(z.read("source-backed-isxdigit.json"))
SYS="/usr/lib/libSystem.B.dylib"
CG="/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
ind_names={"_CGPointApplyAffineTransform":CG,"_atanf":SYS,"_faccessat":SYS,"_feof":SYS,"_ferror":SYS,"_mkdirat":SYS,"_strsignal":SYS,"_gettimeofday":SYS,"_realpath$DARWIN_EXTSN":SYS}
assert set(ind_names)<=set(independent7["actual_provider_observed"]) and "_isxdigit" not in independent7["actual_provider_observed"]
auth_binary={
"36ff1a3a7f4fb6177d554a0bc705de8a6288d50d61882b5a44c71c552387ff63":"1b0911ebb7675312518c6e592a9d8d478688f893b5d500125ed2d5d434f69c0b",
"f4f4d8204a294100cfb4411b46f68ef65ecb9140652c43ade5c7e16b93065cca":"1b0911ebb7675312518c6e592a9d8d478688f893b5d500125ed2d5d434f69c0b",
"fc40f3eb016aa4e375b254bc41c7126964ed537f99f6b7089290e71cba0f3e3d":"1b0911ebb7675312518c6e592a9d8d478688f893b5d500125ed2d5d434f69c0b",
"199a180002e055598a42abf5da6adeee4722ae4d42d590840573b95995597424":"1b0911ebb7675312518c6e592a9d8d478688f893b5d500125ed2d5d434f69c0b",
"fe7e64112459ddf6b0fa48e28fb2aae41ecd657d25af9f7dac04f62578b59bc7":"1b0911ebb7675312518c6e592a9d8d478688f893b5d500125ed2d5d434f69c0b",
"c4b4d502c8b9dd02e1b02d008f4323d5ac3d8177d345de68040c1df674e9639e":"74b22a209340c5dc6e94975d8c07e4814ae2299dfe0b62cfa22640090d80f36c"}
assert set(r["binary_sha256"] for r in independent7["records"])==set(auth_binary) and len(independent7["records"])==len(auth_binary)
ind_admitted={};ind_rejected={};ind_actual=C.defaultdict(list)
for t,h in {**native,**batch_add,"supplemental-compiler-rt":supplemental_h,"supplemental-tracescope-wrapper":trace_wrapper_h,**compat_objects}.items():
    for n,refs in actual_macho_refs(stored[h].read_bytes(),set(ind_names)|{"_isxdigit"}).items():
        for ref in refs:ind_actual[n].append({"target":t,"native_sha256":h,**ref})
for n,path in ind_names.items():
    records=[]
    for r in independent7["records"]:
        assert auth_binary[r["binary_sha256"]]==r["release_sha256"]
        assert r["mach_o"]["cpu"]=="arm64" and r["mach_o"]["platform"]==2
        rr=r["observed_imports"].get(n,[])
        if not rr:continue
        if not all(x["install_name"]==path and not x["weak_reference"] and 0<x["ordinal"]<=len(r["loaded_libraries"]) for x in rr):continue
        loaded=[r["loaded_libraries"][x["ordinal"]-1] for x in rr]
        assert all(x["install_name"]==path and x["load_command"]=="0xc" for x in loaded)
        if r["project"]=="UTM Remote":assert {x["source"] for x in rr}=={"LC_DYSYMTAB.nlist","LC_DYLD_CHAINED_FIXUPS.import"}
        records.append({"binary_sha256":r["binary_sha256"],"observed_imports":rr,"loaded_libraries":loaded,"release_sha256":r["release_sha256"]})
    assert records,(n,path)
    keys=[k for k in groups if k[0]==path];assert len(keys)==1 and all(x["compatibility_version"]==keys[0][2] for r in records for x in r["loaded_libraries"])
    # Exact actual import evidence; do not add predicted names with no current reference.
    refs=ind_actual.get(n,[])
    if not refs:ind_rejected[n]="no current actual native reference";continue
    if n not in third_groups.get(keys[0],{}):
        third_groups.setdefault(keys[0],{})[n]=[{"independent_public_binary_provider_only":True,"artifact":18328645175,"observations":records,"actual_native_refs":refs,"not_same_pin_symbol_observation":True}]
    ind_admitted[n]={"provider_contract":keys[0],"observations":records,"actual_native_refs":refs}
assert isxproof["symbol"]=="_isxdigit" and isxproof["candidate_install_name"]==SYS
assert isxproof["evidence_kind"]=="public-source externalized C function, not observed binary provider" and len(isxproof["sources"])==6
assert any(0==x["ordinal"] and x["install_name"] is None for r in independent7["records"] for x in r["observed_imports"].get("_isxdigit",[]))
isx_refs=ind_actual.get("_isxdigit",[])
if isx_refs:
    third_groups.setdefault(system_key,{})["_isxdigit"]=[{"source_backed_only":True,"artifact":18328645175,"actual_native_refs":isx_refs,"not_current_binary_provider":True}]
write(OUT/"independent-provider-seven-plus-source-backed.json",{"metadata":independent7,"admitted":ind_admitted,"rejected":ind_rejected,"source_only_isxdigit":isxproof,"actual_isxdigit_refs":isx_refs})

# Two separately verified public iPhoneOS app imports only. Both actual
# strong references with independent iOS14/15 minimum observations, matched
# to existing same-pin actual library contracts (not claimed same-pin symbol
# exports or independent version numbers). No other independent names added.
bridge_p=fetch(18335440449,"b2a35c3b6534cef105b30db42883c6616529850bd810a38d280cfad50b8c77eb",1752,52976735432,"9f9c1bc15c945bd395b39858d36e337ce1810768")
with zipfile.ZipFile(bridge_p) as z: bridge_observed=json.loads(z.read("provider-observation.json"))
verified_bridge_records={
"0cd96b05d495eb39ef937430ba4131290ed41fb36b18612866e27f14aefec34a":("Aidoku/Aidoku","v0.9.1","565497e095bbd7f37d437d3d78a9be2676cec9f9c9e9f6248b8a8d6f8868ff18",[15,0,0],{swift_helper:("/usr/lib/swift/libswiftCore.dylib",42)}),
"d534b6c1b8abb83c2b3cc1987a0b0ef70924e3b4e52c6126ac2b759c8f2ade34":("Aidoku/Aidoku","v0.4","9fe74d90a60ce30d388ab9e95f5e656f5a1cdb98e13e962d74d96bdcaf7a82fb",[14,0,0],{swift_helper:("/usr/lib/swift/libswiftCore.dylib",26),"_objc_getClass":("/usr/lib/libobjc.A.dylib",3)}),
"1896be1b3de5923c6222192c1d02b04d6ad223924bad177f69ba564ea4d6dc3e":("altstoreio/AltStore","v2.3","3cffaf3045f34a6728f51f1462fa14de7555130a4342c62837604563bdabef34",[17,4,0],{swift_helper:("/usr/lib/swift/libswiftCore.dylib",44),"_objc_getClass":("/usr/lib/libobjc.A.dylib",11)})}
bridge_admitted={}
for n,path in [(swift_helper,"/usr/lib/swift/libswiftCore.dylib"),("_objc_getClass","/usr/lib/libobjc.A.dylib")]:
    observed=[]
    for r in bridge_observed["observations"]:
        if r["native_slice_sha256"] not in verified_bridge_records:continue
        repo,tag,asset,minimum,symbols=verified_bridge_records[r["native_slice_sha256"]]
        assert r["repository"]==repo and r["release_tag"]==tag and r["asset_sha256"]==asset and r["minimum_os"]==[minimum] and r["platform"]==2
        if n not in symbols:continue
        expected_path,ordn=symbols[n];assert expected_path==path
        rr=r["observed"][n];assert {x["source"] for x in rr}=={"actual_nlist_undefined","actual_chained_fixups_import"}
        assert all(x["name"]==path and x["ordinal"]==ordn and not x["weak_reference"] and x["load_command"]=="0xc" for x in rr)
        observed.append({"binary_sha256":r["native_slice_sha256"],"minimum":minimum,"release_tag":tag,"asset_sha256":asset,"observations":rr})
    assert any(r["minimum"]<=[15,0,0] for r in observed) and len(observed)>=2
    keys=[k for k in groups if k[0]==path];assert len(keys)==1
    refs=[]
    for t,h in [(trace_t,trace_h),("supplemental-tracescope-wrapper",trace_wrapper_h)]:
        for ref in actual_macho_refs(stored[h].read_bytes(),{n}).get(n,[]):refs.append({"target":t,"native_sha256":h,**ref})
    assert refs and all(not r["weak_reference"] for r in refs)
    if n not in third_groups.get(keys[0],{}):
        third_groups.setdefault(keys[0],{})[n]=[{"independent_public_binary_provider_only":True,"artifact":18335440449,"actual_native_refs":refs,"independent_observations":observed,"same_pin_library_contract_not_independent_version":keys[0],"provider_definition_strength_unverified":True}]
    bridge_admitted[n]={"provider_contract":keys[0],"actual_native_refs":refs,"independent_observations":observed,"not_same_pin_symbol_observation":True}
write(OUT/"independent-swift-standard-bridge-provider-evidence.json",{"metadata":bridge_observed,"admitted":bridge_admitted,"ordinary_source_port_runtime_verified":False})

# Strong lock imports genuinely observed as strong in the independent
# min15 binary (same-pin Flutter's own calls were weak); the two Actor
# references now actual weak min7/availability8, independently verified.
os_strong_admitted={}
assert utm_os_lib["compatibility_version"]==system_key[2]
os_refs=C.defaultdict(list)
for t,h in {**native,**batch_add,"supplemental-compiler-rt":supplemental_h,"supplemental-tracescope-wrapper":trace_wrapper_h,**compat_objects}.items():
    for n,refs in actual_macho_refs(stored[h].read_bytes(),os_all_names).items():
        for ref in refs:os_refs[n].append({"target":t,"native_sha256":h,**ref})
for n in os_strong_names:
    assert os_refs[n] and any(not x["weak_reference"] for x in os_refs[n])
    third_groups.setdefault(system_key,{})[n]=[{"independent_public_binary_provider_only":True,"artifact":18335433419,"actual_native_refs":os_refs[n],"same_pin_official_weak_observations":osproof["official_same_pin"],"strong_independent_observations":utm["observed_imports"][n],"actual_independent_binary_sha256":utm["binary_sha256"],"not_same_pin_strong_symbol_observation":True}]
    os_strong_admitted[n]={"provider_contract":system_key,"actual_native_refs":os_refs[n]}
for n in os_weak_names:
    assert os_refs[n] and all(x["weak_reference"] for x in os_refs[n])
    assert n in weak_admitted,(n,weak_rejected.get(n))
write(OUT/"actual-compatibility56-system-provider-admission.json",{"independent_metadata":osproof,"source_backed_classification":os_source,"actor_reference_strength_proof":arefs,"strong_admitted":os_strong_admitted,"weak_admitted":{n:weak_admitted[n] for n in os_weak_names},"voucher_runtime_SPI_not_app_safe":True,"current_device_runtime_verified":False})
third_tbds,third_manifest=render_interfaces("independent-provider-plus-source-backed-and-observed",third_groups)
third_args=[]
for p,m in zip(third_tbds,third_manifest):
    if m["install_name"] in weak_library_loads:third_args.extend(["-weak_library",p])
    else:third_args.append(p)
write(OUT/"independent-corefoundation-evidence.json",cf_proof)
write(OUT/"independent-provider-link-interfaces.json",{"providers":third_manifest,"independent_provider_symbols":sorted(cf_names),"weak_reference_compatible_observed_only":sorted(weak_admitted),"independent_sdl_provider_names":sorted(sdl_admitted),"scope":"Independent iOS12 SDK16.4 public project imports, exact same Flutter pin CoreFoundation library version separately observed; no proof of two symbols in exact pin device binaries, no Apple SDK/current device/runtime verification."})
last=fetch(18323340211,"cc56697467733320bc409fd33a8461c41768306cc48846012103db845405d6ff",434291,52947808605,"c0fe502d070b90312be1ec2aa908e39ab4c135bd")
with zipfile.ZipFile(last) as z:
    previous3={name:set(z.read(name+".undefined.txt").decode().splitlines()) for name in ("native-corrected-source-backed","raw-ir-corrected-source-backed")}
assert all(v==cf_names|{"_OBJC_CLASS_$_FlutterPluginSceneLifeCycleDelegate"} for v in previous3.values())
write(OUT/"observed-interfaces.json",{"providers":provider_manifest,"rejected":rejected,"unobserved_names":sorted(want-set(obs)),"scope":"Link-interface diagnostics from observed same-pin public Flutter import metadata only."})
write(OUT/"source-backed-plus-observed-interfaces.json",{"providers":source_manifest,"added_source_backed_only":sorted(names7|new_source_only),"scope":"Link-interface diagnostic, previous seven plus additional explicitly source-backed C names only; no current Apple SDK or device binary proof. Foundation documentation alone is not admitted; no implementations."})
# Original source-pinned unexported list, optional if not available. Never
# substitute guessed names. The original command graph itself is verified.
exp=ROOT/"new-delete.exp"
url="https://llvm.googlesource.com/llvm-project/libcxxabi/+/a4dda1589d37a7e4b4f7a81ebad01b1083f2e726/lib/new-delete.exp?format=TEXT"
q=subprocess.run(["curl","-fLsS","--retry","2","--max-time","30",url],capture_output=True)
import base64
if q.returncode==0:
    try:
        data=base64.b64decode(q.stdout,validate=False)
        if not data or b"\0" in data or b"<html" in data.lower():raise ValueError("not textual export list")
        exp.write_bytes(data)
    except ValueError:pass
actual_exp={"source":url,"available":exp.exists(),"sha256":fh(exp) if exp.exists() else None}
write(OUT/"original-link-flags.json",{"original_flags":fl["bindings"],"unexported_symbols_list":actual_exp,"note":"No unverified external SDK system frameworks passed; observed variants use only verified link-interface declarations."})
scene_prior=fetch(18322532947,"675fcb401ca1f8f07c47546fd190e302b4a976df2e9bf616807886f23dc13ba3",494090,52948195700,"824d2d59322ee81d755b24da77cd1baa59705689")
with zipfile.ZipFile(scene_prior) as z:
    prior1={n:set(z.read(n+".undefined.txt").decode().splitlines()) for n in ("native-independent-corefoundation","raw-ir-independent-corefoundation")}
assert all(v=={"_OBJC_CLASS_$_FlutterPluginSceneLifeCycleDelegate"} for v in prior1.values())
previous_batch=fetch(18324465241,"77ac9e8f1ea381abe9b39e07223e110c0df194321f4c569375b40b7186fd6c1a",502778,52949899884,"52a51ed3cd58b12093dab2f5df297ec89b5b9fa3")
with zipfile.ZipFile(previous_batch) as z:prior8=set(z.read("native-scene-plus-logger-profile.undefined.txt").decode().splitlines())
assert len(prior8)==8 and set(six)<=prior8 and {"_OBJC_CLASS_$_FlutterPluginAppLifeCycleDelegate","_OBJC_CLASS_$_FlutterViewController"}<=prior8
prior19zip=fetch(18325471058,"1da0cb32a68c1b73a1e05cba7154d4e31725d8a07505358fccd2b18c61043beb",567068,52953681553,"5637ad2d7e5f74816ac6f4703e62fd4cc167d3b5")
with zipfile.ZipFile(prior19zip) as z:
    prior19n=set(z.read("native-batched-source-profile.undefined.txt").decode().splitlines());prior19r=set(z.read("raw-ir-batched-source-profile.undefined.txt").decode().splitlines())
assert len(prior19n)==19 and prior19n==prior19r



prior5zip=fetch(18335082128,"72bf5fe88e4ae571b97b3b90d43b04cd2a1e1aab4813b6a29ea613b43b370be6",758825,52977393516,"9b1bcda85527ea6e34c68c0982e74c4fb4ab2445")
with zipfile.ZipFile(prior5zip) as z:
    prior5n=set(z.read("native-batched-source-profile.undefined.txt").decode().splitlines());prior5r=set(z.read("raw-ir-batched-source-profile.undefined.txt").decode().splitlines())
assert len(prior5n)==5 and prior5n==prior5r
prior_trace6zip=fetch(18333727342,"71f23c0d8c3147d6bc2a58698a7a6b03c205c0b080b6adf076c374decfe659c9",731517,52973961929,"9d16207399f053156e356152d2d5ad68e9b8cb63")
with zipfile.ZipFile(prior_trace6zip) as z:
    prior_trace6n=set(z.read("native-batched-source-profile.undefined.txt").decode().splitlines());prior_trace6r=set(z.read("raw-ir-batched-source-profile.undefined.txt").decode().splitlines())
assert len(prior_trace6n)==6 and prior_trace6n==prior_trace6r
prior4zip=fetch(18332210751,"348e889b69e06446861b5071b5cc627c828c37c9a4554116cece83d7b0a66e7f",719814,52968602313,"f784b02c885969603c4e431336dad99e1055f03a")
with zipfile.ZipFile(prior4zip) as z:
    prior4n=set(z.read("native-batched-source-profile.undefined.txt").decode().splitlines());prior4r=set(z.read("raw-ir-batched-source-profile.undefined.txt").decode().splitlines())
assert len(prior4n)==4 and prior4n==prior4r
prior6zip=fetch(18331035933,"5b105490cdd01e9d1bd10f8e6c799e9428ac2c3bd8366f9d3deb899598e409d1",697871,52966999820,"75fa4d72f4b443861fcea20d1e3afab7c34a1adb")
with zipfile.ZipFile(prior6zip) as z:
    prior6n=set(z.read("native-batched-source-profile.undefined.txt").decode().splitlines());prior6r=set(z.read("raw-ir-batched-source-profile.undefined.txt").decode().splitlines())
assert len(prior6n)==6 and prior6n==prior6r
prior10zip=fetch(18330680511,"cb72aca335b71a8e1a1fa95e6e251d34c1dcc10f52393f368208e41858e4922f",691601,52964795629,"37de9543e0fdb495f0d710eb6241c9912aa5cf3c")
with zipfile.ZipFile(prior10zip) as z:
    prior10n=set(z.read("native-batched-source-profile.undefined.txt").decode().splitlines());prior10r=set(z.read("raw-ir-batched-source-profile.undefined.txt").decode().splitlines())
assert len(prior10n)==10 and prior10n==prior10r
prior14zip=fetch(18330070315,"a9f6a7b0ff07ec130f5faa6952abb286070a167c32f45b89ceb6f8df7621e3b2",681337,52963203482,"04dc173bc6954e7fe6899f1b00af38eacb3ac5c8")
with zipfile.ZipFile(prior14zip) as z:
    prior14n=set(z.read("native-batched-source-profile.undefined.txt").decode().splitlines());prior14r=set(z.read("raw-ir-batched-source-profile.undefined.txt").decode().splitlines())
assert len(prior14n)==14 and prior14n==prior14r
prior35zip=fetch(18328110220,"7153bd61f5e2bf99088b09511f9cc7e45fdfb9f70413ac3dad727e6d0c74d06f",625171,52958364587,"1b50648cc06275e58ccb66d4d3de22d605c2e00f")
with zipfile.ZipFile(prior35zip) as z:
    prior35n=set(z.read("native-batched-source-profile.undefined.txt").decode().splitlines());prior35r=set(z.read("raw-ir-batched-source-profile.undefined.txt").decode().splitlines())
assert len(prior35n)==35 and prior35n==prior35r
candidate_dir=OUT.parent/"hybrid-linked-candidate"
candidate_bytes=0
reports=[]
for label,rf,interfaces0 in [
    ("native-batched-source-profile",nfile,third_args),("raw-ir-batched-source-profile",lfile,third_args)]:
    dest=ROOT/(label+".dylib");mapfile=OUT/(label+".map")
    cmd=[str(ld),"-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-application_extension","-install_name","@rpath/Flutter.framework/Flutter","-dead_strip","-undefined","error","--error-limit=0","-why_load","-filelist",str(rf),"-map",str(mapfile),*map(str,interfaces0),"-o",str(dest)]
    if exp.exists():cmd[1:1]=["-unexported_symbols_list",str(exp)]
    write(OUT/(label+".command.json"),cmd)
    try:
        q=subprocess.run(cmd,capture_output=True,text=True,timeout=240);txt=q.stdout+q.stderr;rc=q.returncode
    except subprocess.TimeoutExpired as e:
        txt=(e.stdout or b"").decode(errors="replace")+(e.stderr or b"").decode(errors="replace");rc=124
    # Retain only successful real linker candidates, separately from diagnostic logs.
    (OUT/(label+".log")).write_text(txt)
    names=set(re.findall(r"undefined symbol: (.+)",txt));dups=set(re.findall(r"duplicate symbol: (.+)",txt))
    # LLD may strip Mach-O underscore/demangle; report exact diagnostic strings,
    # do not compare as raw symbol identity.
    other=[l for l in txt.splitlines() if "error:" in l and "undefined symbol:" not in l and "duplicate symbol:" not in l]
    loaded=sorted(set(re.findall(r"([^\s()]+\.a\([^)]*\.o\))",txt)))
    (OUT/(label+".undefined.txt")).write_text("\n".join(sorted(names))+"\n")
    rec={"profile":label,"exit":rc,"undefined_diagnostic_names":len(names),"duplicate_diagnostic_names":len(dups),"other_errors":other[:30],"why_load_members":len(loaded),"map_present":mapfile.exists(),"output_binary_created":dest.exists(),"full_engine":False,"actual_sdk":False}
    if dest.exists():
        b=dest.read_bytes();assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==6
        cmd_count=struct.unpack_from("<I",b,16)[0];off=32;plats=[]
        for _ in range(cmd_count):
            cmd_id,span=struct.unpack_from("<II",b,off);assert span>=8 and off+span<=len(b)
            if cmd_id==0x32:plats.append(struct.unpack_from("<II",b,off+8))
            off+=span
        assert plats==[(2,0xf0000)]
        rec["partial_binary_sha256"]=fh(dest);rec["diagnostic_non_installable_unvalidated"]=True
        rec["partial_binary_platform"]=2;rec["partial_binary_minimum"]="15.0.0";rec["partial_binary_retained"]=False
        (OUT/(label+".partial-load-commands.txt")).write_text(subprocess.check_output([str(TOOLS/"llvm-objdump"),"--macho","--private-headers",str(dest)],text=True))
        # Preserve successful experimental actual binaries only; this is not
        # final framework, not canonical, not runtime/device proof.
        if rc==0 and not names and not dups and not other and len(b)<=80_000_000 and candidate_bytes+len(b)<=120_000_000:
            candidate_dir.mkdir(parents=True,exist_ok=True)
            target=candidate_dir/(label+".diagnostic-unvalidated.dylib")
            assert not target.exists()
            target.write_bytes(b);assert fh(target)==rec["partial_binary_sha256"]
            candidate_bytes+=len(b)
            rec["partial_binary_retained"]=True
            rec["partial_binary_retention_name"]=target.name
            rec["partial_binary_bytes"]=len(b)
            (OUT/(label+".actual-imports.txt")).write_text(subprocess.check_output([str(TOOLS/"llvm-nm"),"--extern-only","--undefined-only","--format=posix",str(dest)],text=True))
            (OUT/(label+".actual-exports.txt")).write_text(subprocess.check_output([str(TOOLS/"llvm-nm"),"--extern-only","--defined-only","--format=posix",str(dest)],text=True))
        dest.unlink()
    rec["before_hybrid_strict1"]=sorted(hybrid_prior_names[label])
    rec["resolved_vs_hybrid_strict1"]=sorted(hybrid_prior_names[label]-names)
    rec["introduced_vs_hybrid_strict1"]=sorted(names-hybrid_prior_names[label])
    rec["before_prior_5"]=sorted(prior5n);rec["resolved_vs_prior_5"]=sorted(prior5n-names);rec["introduced_vs_prior_5"]=sorted(names-prior5n);rec["before_prior_trace6"]=sorted(prior_trace6n);rec["resolved_vs_prior_trace6"]=sorted(prior_trace6n-names);rec["introduced_vs_prior_trace6"]=sorted(names-prior_trace6n);rec["before_prior_4"]=sorted(prior4n);rec["resolved_vs_prior_4"]=sorted(prior4n-names);rec["introduced_vs_prior_4"]=sorted(names-prior4n);rec["before_prior_6"]=sorted(prior6n);rec["resolved_vs_prior_6"]=sorted(prior6n-names);rec["introduced_vs_prior_6"]=sorted(names-prior6n);rec["before_prior_10"]=sorted(prior10n);rec["resolved_vs_prior_10"]=sorted(prior10n-names);rec["introduced_vs_prior_10"]=sorted(names-prior10n);rec["before_prior_14"]=sorted(prior14n);rec["resolved_vs_prior_14"]=sorted(prior14n-names);rec["introduced_vs_prior_14"]=sorted(names-prior14n);rec["before_prior_35"]=sorted(prior35n);rec["resolved_vs_prior_35"]=sorted(prior35n-names);rec["introduced_vs_prior_35"]=sorted(names-prior35n);rec["before_prior_19"]=sorted(prior19n);rec["resolved_vs_prior_19"]=sorted(prior19n-names);rec["introduced_vs_prior_19"]=sorted(names-prior19n);rec["supplemental_actual_object_count"]=2;rec["supplemental_actual_archive_count"]=1;rec["compatibility56_archive_load_evidence"]=[l for l in txt.splitlines() if "libswiftCompatibility56-candidate.a" in l];rec["before_prior_8"]=sorted(prior8);rec["resolved_vs_prior_8"]=sorted(prior8-names);rec["introduced_vs_prior_8"]=sorted(names-prior8);rec["before_prior_1"]=sorted(prior1["native-independent-corefoundation"]);rec["resolved_vs_prior_1"]=sorted(prior1["native-independent-corefoundation"]-names);rec["introduced_vs_prior_1"]=sorted(names-prior1["native-independent-corefoundation"]);rec["profile_object_slots"]=3017+len(batch_add);rec["profile_remains_without_original_or_port"]=57-len(batch_add);rec["canonical_missing"]=3077-latest_canonical;rec["before_prior_3"]=sorted(previous3["native-corrected-source-backed"]);rec["resolved_vs_prior_3"]=sorted(previous3["native-corrected-source-backed"]-names);rec["introduced_vs_prior_3"]=sorted(names-previous3["native-corrected-source-backed"]);rec["before_original_12"]=sorted(old_logs["native-observed-interfaces.log"]);rec["resolved_vs_previous"]=sorted(old_logs["native-observed-interfaces.log"]-names);rec["introduced_vs_previous"]=sorted(names-old_logs["native-observed-interfaces.log"]);reports.append(rec);print("STRICT_PARTIAL_PROFILE",json.dumps(rec),flush=True)
summary={"canonical_original_targets_retained":latest_canonical,"actual_partial_selected_slots":latest_canonical-3,"canonical_selected_ordered_link_entries":2945+len(orignew),"batched_ordered_link_entries":2945+len(batch_add),"missing":3077-latest_canonical,"proof_excluded":3,"archive_count":6,"archive_member_count":78,"non_lto_native_variants":64,"lowered_modules_missing_some_ir_definitions":13,"observed_link_interface_names":sum(len(x["symbols"]) for x in provider_manifest),"observed_link_interface_provider_count":len(provider_manifest),"source_backed_only_names":sorted(names7|new_source_only|({"_isxdigit"} if isx_refs else set())),"independent_public_binary_provider_names":sorted(ind_admitted),"corrected_original_raw_ir_variants":len(overlay_ir),"same_pin_open_fcntl_confirmed":True,"new_six_exact_same_pin_confirmed":sorted(six),"batched_profile_slots":3017+len(batch_add),"supplemental_actual_object_count":2,"supplemental_actual_archive_count":1,"swiftCompatibility56_archive_member_count":15,"swiftCompatibility56_archive_sha256":compat_hash,"compatibility56_system_strong_admitted":sorted(os_strong_admitted),"compatibility56_system_weak_admitted":sorted(os_weak_names),"compatibility56_actor_source_profile_min7":True,"voucher_runtime_SPI_not_app_safe":True,"swiftCompatibility56_actual_extraction_per_profile":[r["compatibility56_archive_load_evidence"] for r in reports],"swift_trace_native_only_profile_slot":trace_t,"swift_trace_wrapper_supplementary":True,"swift_trace_actual_undefined":sorted(tu),"swift_standard_bridge_independent_provider_names":sorted(bridge_admitted),"swift_standard_bridge_runtime_identity_verified":False,"swift_trace_actual_wrapper_undefined":sorted(wu),"geometry_replacement_count":len(cg_overlays),"generated_shader_payload_variant_count":len(shader_payloads),"generated_payloads_no_original_canonical_credit":True,"generated_payload_gpu_runtime_verified":False,"canonical_target_identities_unchanged_by_profile_overlays":True,"weak_reference_compatible_observed_names":sorted(weak_admitted),"observed_weak_library_loads":sorted(weak_library_loads),"independent_sdl_provider_names":sorted(sdl_admitted),"modified_profile_count":len(batch_add)-len(orignew)-(0 if pub_accepted else 1),"verified_original_candidate_not_yet_canonical_count":0 if pub_accepted else 1,"independent_provider_only_cf_names":sorted(cf_names),"artifact_read_bytes":replay.downloaded,"original_unexported_list_used":exp.exists(),"reports":reports,
"scope":"Strict real ld64.lld partial original-order diagnostics only. Missing/proof targets intentionally omitted. Native lowering separate from original IR LTO; observed interfaces are not SDK or runtime. No partial binary uploaded."}
summary["hybrid_mac_translation_object_sha256"]=translation_h
summary["hybrid_mac_translation_artifact_id"]=translation_aid
summary["hybrid_mac_translation_profile_only"]=True
summary["hybrid_candidate_retained_bytes"]=candidate_bytes
summary["corrected_existing_bridge_slots"]={cc_t:{"previous":cc_old,"selected":cc_h,"verified_artifact":cc_aid},up_t:{"previous":up_old,"selected":up_h,"verified_artifact":up_aid,"independent_consumer_artifact":up_cons_aid}}
summary["prior_successful_hybrid_strict_artifact"]=18379682995
summary["scope"]="Strict actual Linux ld64.lld hybrid partial original-order diagnostic, one Mac-built exact Translation source TU only, system provider contracts observed not SDK binaries, 3 proof-only and absent test-only compute targets omitted, no framework/runtime proof."
if candidate_dir.exists():
    write(candidate_dir/"receipt.json",{"scope":"Experimental linked Mach-O diagnostic candidates only; not complete Flutter.framework, not signed or device validated.","mac_object_artifact":translation_aid,"linux_selected_profile_slots":3017+len(batch_add),"original_canonical_targets":latest_canonical,"candidate_bytes":candidate_bytes,"reports":reports})
write(OUT/"strict-partial-summary.json",summary)
write(OUT/"verified-artifact-inputs.json",inputs)
write(OUT/"verified-artifact-replay-sources.json",replay.sources)
print("STRICT_PARTIAL_SUMMARY",json.dumps(summary),flush=True)
assert any(r["undefined_diagnostic_names"] or r["duplicate_diagnostic_names"] or r["output_binary_created"] for r in reports),"No substantive strict link diagnostic obtained"
