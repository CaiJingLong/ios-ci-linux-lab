#!/usr/bin/env python3
"""Assemble a real, still unsigned, minimal iPhoneOS Flutter app with the exact
corrected hybrid framework. Never use old stock Flutter/Runner from retained
AOT archives; only select their already-generated App.framework files."""
from pathlib import Path, PurePosixPath
import hashlib,io,json,os,plistlib,re,shutil,struct,subprocess,sys,tarfile,zipfile
ROOT,OUT,SDK,TOOLS=map(Path,sys.argv[1:]); SRC=Path(__file__).resolve().parent; REPO=SRC.parent
sys.path.insert(0,str(REPO/"hybrid-framework-gate"))
from prior_assemble import macho,exports_trie
PIN="95122026668d749d712dbdb069255e7385e5029f"
AOT_SHA="f69e82684bd9f9fbddae55b86f3cda1f1e7d480a4043ea83b873770cc424f4b2"
FW_SHA="607ae7e4f16e2b14c48b788c1127b8cd6617fe2784d612383170d0a65ca3168e"
BASELINE_RUNNER_SHA="25c11f00ef93ad964e3d9a74cf514649fa4e1fa727e22ccc931559cba0f3998d"
BASELINE_RUNNER_OBJECT_SHA="064176501b635f6a8bc4bff3f0dbbc8ddd3087620f6cc8ace7e9dbcabd6a80e1"
def sha(b):return hashlib.sha256(b).hexdigest()
def gitblob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def write(name,x): (OUT/name).write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
def run(name,args):
    args=list(map(str,args));write(name+".argv.json",args)
    q=subprocess.run(args,capture_output=True,text=True,timeout=120)
    (OUT/(name+".log")).write_text(q.stdout+q.stderr);print("EXIT",name,q.returncode,flush=True);print("\n".join((q.stdout+q.stderr).splitlines()[-40:]),flush=True)
    assert q.returncode==0,name
    return q.stdout
PINS={
 "prior-x86":(11091727,"a02140266a9024f3820f3f7dcf7050e4612b07d78df344840b81cc0550ca95c9"),
 "prior-arm":(11091991,"4a8415895005131a53f85b24624fbca4de3a18e123a7e3190e95c4006f1d92c4"),
 "corrected-package":(6437701,"0a1a7872071ed1117abd969be19381163892c2ec89d8d8b2cb3002e1bea9ceca"),
 "corrected-diagnostic":(4397121,"b4b4aac8b6ce86ff5c8e830a66abd309e612de5b44014084292adb9ace88ca1e"),
 "prior-v2-app":(14744126,"e0538dd931ed26012a1a81e73c97a209aa7a00975aecddbad3d14f7ae240b15d"),
 "umbrella":(21556,"2113cd15e90dc3628c125fc23495a3e837c45fd028542de3dd90839a6a19bad8")}
zips={}
for name,(size,digest) in PINS.items():
    f=ROOT/(name+".zip");assert f.stat().st_size==size and sha(f.read_bytes())==digest
    z=zipfile.ZipFile(f);assert z.testzip() is None;zips[name]=z
v2=zips["prior-v2-app"]
prior_proof_raw=v2.read("unsigned-hybrid-device-app-proof.json")
assert sha(prior_proof_raw)=="1df9a458a5d6a4b870b3b06c17aa620058f1794d4cdd6a1d510f50bb0f81da3a"
prior_proof=json.loads(prior_proof_raw)
assert prior_proof["framework_binary_sha256"]=="a7695fc2d035c63f936609b28cc5e7f1e072daefa9850bc61f32cb1f8491b90a" and prior_proof["actual_runner_sha256"]==BASELINE_RUNNER_SHA and prior_proof["app_aot_sha256"]==AOT_SHA and len(prior_proof["app_files"])==16
assert v2.read("Runner.m")== (SRC/"Runner.m").read_bytes() and v2.read("main.dart")== (SRC/"main.dart").read_bytes()
# Prove exact Dart UI source and prior build script generated it; source is
# kept here for inspection, not recompiled since both existing AOT results match.
oldscript=(REPO/"scripts/linux-device-app.sh").read_bytes()
assert gitblob(oldscript)=="ceed842ddf1374f814853f951422de29c3c24db3" and gitblob((REPO/"scripts/flutter-arm64-aot.sh").read_bytes())=="b3862b20daa54342a247a7760731812a35eb20a0"
md=re.search(rb"cat > \"\$stage/flutter-app/lib/main\.dart\" <<'DART'\n(.*?)\nDART",oldscript,re.S)
assert md and md.group(1)+b"\n"==(SRC/"main.dart").read_bytes()
assert gitblob((REPO/"flutter-app/pubspec.yaml").read_bytes())=="d3c56f4ad35c2df9cd44f3ef1a1bb616bddfb3ce"
assert gitblob((REPO/"flutter-app/assets/lab.txt").read_bytes())=="27f5c1d37db9fbd85aa9a35e3328e5977d7725cf"
# Generic Mach-O readback for device object/executable/dylib and import ordinals.
def inspect(b,kind,check_chain=False,import_filter=None):
    magic,cpu,sub,ft,n,sz,flags,res=struct.unpack_from("<8I",b)
    assert magic==0xfeedfacf and cpu==0x100000c and ft==kind and 32+sz<=len(b)
    off=32;ver=[];loads=[];ids=[];rpaths=[];sym=None;exp=None;chain=None;entry=[];sections=[]
    for _ in range(n):
        c,size=struct.unpack_from("<II",b,off);assert size>=8 and off+size<=32+sz
        seg=b[off:off+size]
        if c==0x32:ver.append(struct.unpack_from("<III",seg,8))
        if c in (0xd,0xc,0x80000018,0x8000001f,0x80000023,0x20,0x8000001c):
            o=struct.unpack_from("<I",seg,8)[0];assert 0<o<size
            name=seg[o:seg.index(b"\0",o)].decode()
            if c==0xd:ids.append(name)
            elif c==0x8000001c:rpaths.append(name)
            else:
                cur,compat=struct.unpack_from("<II",seg,16)
                loads.append(dict(path=name,command=hex(c),current=cur,compat=compat))
        if c==2:sym=struct.unpack_from("<IIII",seg,8)
        if c==0x80000033:exp=struct.unpack_from("<II",seg,8)
        if c in (0x22,0x80000022):
            fallback=struct.unpack_from("<II",seg,40)
            if fallback[1] and not exp:exp=fallback
        if c==0x80000034:chain=struct.unpack_from("<II",seg,8)
        if c==0x80000028:entry.append(struct.unpack_from("<QQ",seg,8))
        if c==0x19:
            for i in range(struct.unpack_from("<I",seg,64)[0]):
                s=seg[72+i*80:72+(i+1)*80];sections.append((s[16:32].split(b"\0",1)[0].decode(),s[:16].split(b"\0",1)[0].decode(),struct.unpack_from("<Q",s,40)[0]))
        off+=size
    assert off==32+sz and len(ver)==1 and ver[0][0]==2
    if kind in (2,6):assert flags&0x80 and not flags&0x100
    raw={};defs={};imports={}
    def add(name,ord,weak,source):
        if import_filter is not None and name not in import_filter:return
        assert 1<=ord<=len(loads),(name,ord)
        d={"provider":loads[ord-1]["path"],"weak":bool(weak)}
        if name not in imports:imports[name]={**d,"sources":[]}
        assert all(imports[name][k]==v for k,v in d.items()),(name,imports[name],d)
        imports[name]["sources"].append(source)
    if sym:
        so,ns,st,ss=sym;assert so+16*ns<=len(b) and st+ss<=len(b)
        for j in range(ns):
            ni,t,s,d,v=struct.unpack_from("<IBBHQ",b,so+16*j)
            if t&0xe0 or not t&1 or not ni:continue
            name=b[st+ni:b.index(b"\0",st+ni,st+ss)].decode()
            if not t&0x0e and not v:
                raw[name]=dict(weak=bool(d&0x40),desc=d)
                if kind!=1:add(name,d>>8,d&0x40,"nlist")
            else:defs[name]=dict(type=t,section=s,value=v)
    if chain and check_chain:
        o,size=chain;assert o+size<=len(b) and size>=28
        version,starts,ioff,symoff,nimp,fmt,sfmt=struct.unpack_from("<IIIIIII",b,o)
        assert version==0 and sfmt==0 and fmt in (1,2,3)
        for i in range(nimp):
            if fmt in (1,2):
                packed=struct.unpack_from("<I",b,o+ioff+i*(4 if fmt==1 else 8))[0];ord=packed&255;weak=(packed>>8)&1;nameoff=packed>>9
                if ord&128:ord-=256
            else:
                packed=struct.unpack_from("<Q",b,o+ioff+i*16)[0];ord=packed&65535;weak=(packed>>16)&1;nameoff=packed>>32
                if ord&32768:ord-=65536
            begin=o+symoff+nameoff;end=b.index(b"\0",begin,o+size)
            add(b[begin:end].decode(),ord,weak,"chained-fixups")
    exports=sorted(exports_trie(b[exp[0]:sum(exp)])) if exp and exp[1] else []
    return dict(sha256=sha(b),bytes=len(b),platform=ver[0],flags=hex(flags),filetype=kind,install_name=ids,rpaths=rpaths,loads=loads,undefined=raw,defined=defs,actual_imports=imports,exports=exports,entry=entry,sections=sections)
# Recover App.framework from already-released research artifacts only.
# The old archive contains a stock framework and old executable; they are
# NEVER extracted, copied, linked or used. Iterate and select App.framework
# regular files only. Host-specific .last_build_id bookkeeping may differ;
# every other file must match byte-for-byte across hosts.
AOTPINS={
 "prior-x86":"b716b998eed9d3c6a09e97a45891ff8c2fd1a4dc200f60b8eb27662d3639ceb4",
 "prior-arm":"c63677de4d8a9bbd22927b14855b220918bd6c7e12197e210c69276653a36886"}
EXPECTED={
 "App":(2508304,AOT_SHA),
 "Info.plist":(733,"ef037b913ba401138ca431f61e31de9a45a9fc9f650adf1d88ca76464d65f65f"),
 "flutter_assets/NativeAssetsManifest.json":(45,"9548a31e4a048135c1d94f919328bfb62ae2c7bb3cab96557c7941daa97776cb"),
 "flutter_assets/assets/lab.txt":(62,"4d56a5293d8c4f16ee8e30edbde8ae47c04a202b42d19ab93743c6ec5e128df2"),
 "flutter_assets/FontManifest.json":(2,"4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945"),
 "flutter_assets/shaders/ink_sparkle.frag":(21784,"21975d71de6c4a6ef89eee193565b8d5583136ba5810565dbea3b4556fd70274"),
 "flutter_assets/shaders/stretch_effect.frag":(17616,"bc7599dbbbaab310efe41520574138d21fb18a88c8fe4495ed79315309336f6f"),
 "flutter_assets/NOTICES.Z":(101845,"f3c6cee8e40b306df9e58ffa2bfae0abe34f0cd93c5cb7c1d0f0d23bfd808ca5"),
 "flutter_assets/AssetManifest.bin":(45,"b32ce1ebcefacb6d2f74cd20ee5fef418b3dee3a1b4f28e57cb1ff9cdadcd88a")}
IDHASH={"prior-x86":"37b7ba13668e8e083ad89dfb0910e251a8fc1667c30fee6425d57ba2bd3ffe6e","prior-arm":"9ae09f3b08fc6d4c6289c170fe4380a4e3e7e11e9d8937c1d2b4d40cd3257faf"}
aot_files={};aot_receipts={}
for key,hash in AOTPINS.items():
    z=zips[key];tb=z.read("LinuxFlutter.app.tar.gz")
    assert sha(tb)==hash and any(l.split()==[hash,"LinuxFlutter.app.tar.gz"] for l in z.read("SHA256SUMS").decode().splitlines())
    logs=z.read("device-build.log").decode(errors="replace")
    assert all(s in logs for s in ("Flutter 3.50.3","revision 493b58a7f9","revision 9512202666","Dart 3.14.3","FLUTTER_IOS_RELEASE_KERNEL_COMPILED","UNIFIED_DART_AOT_DYNAMIC_EXPORTS_VERIFIED","FLUTTER_IOS_DEVICE_ARM64_AOT_COMPILED",AOT_SHA))
    prefix="LinuxFlutter.app/Frameworks/App.framework/";selected={}
    with tarfile.open(fileobj=io.BytesIO(tb),mode="r:gz") as tar:
        for member in tar:
            if not member.name.startswith(prefix):continue
            if member.isdir():continue
            name=member.name[len(prefix):];assert member.isfile() and not member.issym() and name not in selected
            assert name in set(EXPECTED)|{"flutter_assets/.last_build_id"},name
            selected[name]=tar.extractfile(member).read()
    assert set(selected)==set(EXPECTED)|{"flutter_assets/.last_build_id"}
    assert all((len(selected[n]),sha(selected[n]))==v for n,v in EXPECTED.items())
    assert len(selected["flutter_assets/.last_build_id"])==32 and sha(selected["flutter_assets/.last_build_id"])==IDHASH[key]
    aa=inspect(selected["App"],6)
    assert aa["sha256"]==AOT_SHA and aa["platform"][:2]==(2,0xf0000) and aa["install_name"]==["@rpath/App.framework/App"] and set(aa["rpaths"])=={"@executable_path/Frameworks","@loader_path/Frameworks"}
    assert set(aa["exports"])=={"_kDartSnapshotData","_kDartSnapshotText"} and [r["path"] for r in aa["loads"]]==["/usr/lib/libSystem.B.dylib"]
    assert json.loads(selected["flutter_assets/NativeAssetsManifest.json"])["native-assets"]=={}
    assert selected["flutter_assets/assets/lab.txt"]==(REPO/"flutter-app/assets/lab.txt").read_bytes()
    assert b"assets/lab.txt" in selected["flutter_assets/AssetManifest.bin"] and "flutter_assets/kernel_blob.bin" not in selected
    assert plistlib.loads(selected["Info.plist"])["MinimumOSVersion"]=="15.0"
    aot_files[key]=selected;aot_receipts[key]={"tar_sha256":sha(tb),"selected_app_framework":{n:{"bytes":len(v),"sha256":sha(v)} for n,v in selected.items()},"actual_aot_macho":{k:v for k,v in aa.items() if k!="defined"},"engine_pin":PIN,"dart_version":"3.14.3","flutter_version":"3.50.3","old_flutter_framework_extracted":False,"old_runner_extracted":False}
assert all(aot_files["prior-x86"][n]==aot_files["prior-arm"][n] for n in EXPECTED)
write("exact-prior-aot-reuse.json",{"artifacts":{"prior-x86":18203345640,"prior-arm":18201803937},"same_aot_and_nine_runtime_path_bytes_except_build_bookkeeping":True,"selected_host":"prior-x86","receipts":aot_receipts,"original_Dart_source_sha256":sha((SRC/"main.dart").read_bytes()),"same_engine":PIN,"no_recompilation":True})
# Actual gated hybrid framework artifact, no stock Flutter binary at all.
pkg=zips["corrected-package"];gatebytes=pkg.read("corrected/diagnostic-static-gate.json");assert sha(gatebytes)=="fe00149654835625bf400c224b285828e768bcb5ba5125bb78357b0438cc647e";gate=json.loads(gatebytes)
assert gate["engine_revision"]==PIN and gate["source_link_run"]==53172012619 and gate["mode"]=="corrected"
assert gate["chosen_profile"]=="raw-ir-batched-source-profile" and gate["source_resource_member_count"]==22 and gate["consumer_flutter_imports"]==30
assert gate["consumer_linked_binary"]["actual_imports"]["_OBJC_CLASS_$_FlutterEngine"]["provider"]=="@rpath/Flutter.framework/Flutter"
assert not gate["physical_device_runtime_verified"] and not gate["full_framework_gate_satisfied"] and gate["not_installable_or_runtime_validated"]
member="corrected/hybrid-flutter-3.50.3-ios-arm64-typed-shader-ax-v3-diagnostic.tar.gz";tb=pkg.read(member)
assert len(tb)==6400615 and sha(tb)=="5ad3311f9555bca78375bdbbf6dddc2b87ae254dc599aca409c67cc99a6056fe"
ff={}
with tarfile.open(fileobj=io.BytesIO(tb),mode="r:gz") as tar:
    for m in tar:
        p=PurePosixPath(m.name);assert not p.is_absolute() and ".." not in p.parts
        if m.isdir():continue
        assert m.isfile() and not m.issym() and m.name not in ff
        ff[m.name]=(tar.extractfile(m).read(),m.mode)
manifest=json.loads(ff["diagnostic-package-manifest.json"][0])
assert manifest["engine_revision"]==PIN and manifest["source_link_run"]==53172012619 and manifest["chosen_profile"]=="raw-ir-batched-source-profile" and not manifest["runtime_verified"]
assert set(ff)==set(manifest["files"])|{"diagnostic-package-manifest.json"} and len(ff)==29 and len(manifest["files"])==28
for n,m in manifest["files"].items():
    data,mode=ff[n];assert len(data)==m["bytes"] and sha(data)==m["sha256"] and oct(mode)==m["mode"],n
actual=ff["Flutter.framework/Flutter"][0];assert sha(actual)==FW_SHA
fwinfo=macho(actual);assert fwinfo["minimum_ios"]=="15.0" and fwinfo["install_name"]=="@rpath/Flutter.framework/Flutter"
assert gate["exact_prior_v2_resources_unchanged"] and gate["exact_consumer_relink_identical_to_v2"]
ax=gate["ax_selector_replay_gate"]
assert ax["selected_ax_correction"]["artifact"]==18415165317 and ax["selected_ax_correction"]["native"]=="2a0b4da8b0fc48ce95ae6e5d885433b1849fe4769579122122710654a07184c7" and ax["actual"]["raw-ir-batched-source-profile"]["sha256"]==FW_SHA
# Actual __objc_methname, not a raw substring claim.
off=32;selectors=set()
for _ in range(struct.unpack_from("<I",actual,16)[0]):
 c,s=struct.unpack_from("<II",actual,off)
 if c==0x19:
  for i in range(struct.unpack_from("<I",actual,off+64)[0]):
   k=off+72+80*i
   if actual[k:k+16].split(b"\0")[0]!=b"__objc_methname":continue
   size,fo=struct.unpack_from("<QI",actual,k+40);assert fo+size<=len(actual)
   selectors.update(x for x in actual[fo:fo+size].split(b"\0") if x)
 off+=s
assert b"onOffSwitchLabelsDidChangeNotification" in selectors and b"onOffSwitchLabelsStatusDidChangeNotification" not in selectors
write("actual-linked-framework-ax-selector-proof.json",{"framework_sha256":FW_SHA,"actual_correct_selector":"onOffSwitchLabelsDidChangeNotification","incorrect_selector_absent":True,"strict_gate":ax["actual"]["raw-ir-batched-source-profile"],"physical_device_verified":False})
# Shader blobs alone must not change the public or dynamic contract.
base_contract={"exports":(475,"174a28e31a30837b7be23a6e02a3ba2f0fea1a9c94158aa707d143466a5855ec"),"imports":(973,"09ff811f8d25922f8cf2c7f3b3a296b4d1623f97bb2aebc4fab70400696eea8d"),"dylibs":(39,"45f3d3d915716c60ad008c114ee48d4d36155e8b027ee796a43d434d0a77b274")}
for k,(n,h) in base_contract.items():assert len(fwinfo[k])==n and sha(json.dumps(fwinfo[k],sort_keys=True,separators=(",",":")).encode())==h,k
write("unchanged-framework-link-contract.json",{"baseline_framework_sha256":"a7695fc2d035c63f936609b28cc5e7f1e072daefa9850bc61f32cb1f8491b90a","updated_framework_sha256":FW_SHA,"exact_same_exports_import_providers_and_dylib_order":True,"contract_hashes":base_contract})
# Full verified framework used as development import/link input. No private
# SDK copied and no framework binary from old stock-based app.
stage=ROOT/"actual-package";stage.mkdir()
for n,(data,mode) in ff.items():
    p=stage/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);p.chmod(mode)
fw=stage/"Flutter.framework";assert sha((fw/"Flutter").read_bytes())==FW_SHA
# Prepare actual provider evidence: known native system library imports from
# the verified corrected strict source link plus one real executable's
# independently observed public UIApplicationMain, never its executable bytes.
diag=zips["corrected-diagnostic"]
ss=json.loads(diag.read("strict-partial-summary.json"));assert ss["batched_profile_slots"]==3073 and ss["canonical_original_targets_retained"]==3035 and ss["ax_selector_correction_gate"]==ax
assert all(r["exit"]==0 and r["undefined_diagnostic_names"]==r["duplicate_diagnostic_names"]==0 and not r["other_errors"] for r in ss["reports"])
assert ss["hybrid_mac_translation_profile_only"] and ss["hybrid_mac_translation_artifact_id"]==18379206379 and not ss["generated_payload_gpu_runtime_verified"]
shaderproof=json.loads(diag.read("actual-generated-shader-payload-variants.json"))
assert shaderproof["canonical_original_credit"]==0 and not shaderproof["physical_gpu_verified"] and len(shaderproof["payloads"])==3
expected_payloads={"cb4bb00d396a30611975994ba39786e34d9fd38a9e7abba44aacce0f36169f6e":(225121,57),"043eaa2fc5a448b419d3777048ca2798c883af3d266977321a80040ff6262c1d":(30958,5),"245eb3460b96297b5557ac662f88021cfbcf0e1cb370f9963ef2b1bfe1b9631f":(10996,2)}
assert {m["payload_sha256"]:(m["payload_bytes"],len(m["payload_entries"])) for m in shaderproof["payloads"]}==expected_payloads
assert all(m["updated_shader_abi_admission_sha256"]=="7066925a4e88643708f5928c8b9bc52b40abfd935da13d380e06d82314129043" and m["canonical_credit"]==0 and not m["payload_mtlb_profile"]["physical_gpu_verified"] for m in shaderproof["payloads"])
# Read exact actual MTLB bytes from the final linked candidate, not just the prior object/manifest.
embedded={}
for hit in re.finditer(b"MTLB",actual):
    i=hit.start()
    if i+88>len(actual):continue
    total=struct.unpack_from("<Q",actual,i+16)[0]
    if total not in {v[0] for v in expected_payloads.values()} or i+total>len(actual):continue
    d=sha(actual[i:i+total])
    if d in expected_payloads:
        assert struct.unpack_from("<3H",actual,i+4)==(1,2,2) and d not in embedded
        embedded[d]={"bytes":total,"offset":i,"sha256":d}
assert set(embedded)==set(expected_payloads),embedded
write("actual-linked-framework-shader-byte-readback.json",{"framework_sha256":FW_SHA,"actual_linked_payloads":embedded,"verified_exact_payload_count":3,"physical_gpu_verified":False})
write("shader-typed-payload-proof.json",{"admission_sha256":"7066925a4e88643708f5928c8b9bc52b40abfd935da13d380e06d82314129043","payload_hashes_and_counts":expected_payloads,"actual_strict_link_run":53172012619,"actual_corrected_framework_sha256":FW_SHA,"physical_gpu_verified":False})
contract=json.loads(diag.read("independent-provider-link-interfaces.json"))["providers"]
by_name={}
for row in contract:
    for n in row["symbols"]:
        assert n not in by_name
        by_name[n]=row
aidoku=(ROOT/"provider-aidoku.zip").read_bytes();assert len(aidoku)==1715569 and sha(aidoku)=="9fe74d90a60ce30d388ab9e95f5e656f5a1cdb98e13e962d74d96bdcaf7a82fb"
with zipfile.ZipFile(io.BytesIO(aidoku)) as z: app=z.read("Payload/Aidoku.app/Aidoku")
if struct.unpack_from(">I",app)==(0xcafebabe,):
    rows=[struct.unpack_from(">IIIII",app,8+20*i) for i in range(struct.unpack_from(">I",app,4)[0])]
    hits=[r for r in rows if r[0]==0x100000c and r[1]==0];assert len(hits)==1
    _,_,o,size,_=hits[0];app=app[o:o+size]
assert sha(app)=="d534b6c1b8abb83c2b3cc1987a0b0ef70924e3b4e52c6126ac2b759c8f2ade34"
real=inspect(app,2,True,{"_UIApplicationMain"});assert real["platform"][:2]==(2,0xe0000)
observed=real["actual_imports"]["_UIApplicationMain"]
assert observed["provider"]=="/System/Library/Frameworks/UIKit.framework/UIKit" and not observed["weak"] and set(observed["sources"])=={"nlist","chained-fixups"}
real_uikit=[l for l in real["loads"] if l["path"]==observed["provider"]];assert len(real_uikit)==1 and real_uikit[0]["command"]=="0xc"
uikit=by_name["_OBJC_CLASS_$_UIWindow"];assert uikit["install_name"]==observed["provider"] and uikit["compatibility_version"]==real_uikit[0]["compat"]
assert "_UIApplicationMain" not in by_name
by_name["_UIApplicationMain"]=uikit
write("independent-uiapplicationmain-provider.json",{"source":"Aidoku/Aidoku v0.4 public open source app, no execution or binary extraction","asset_sha256":sha(aidoku),"native_slice_sha256":sha(app),"platform":real["platform"],"actual_import":observed,"actual_independent_load":real_uikit,"corrected_same_pin_uikit_contract":{k:uikit[k] for k in ("install_name","current_version","compatibility_version")},"provider_definition_strength_not_current_device_verified":True})
# Actual Runner source compiles against the exact packaged Flutter module and
# recorded public compatibility declarations; no handwritten Flutter or UIKit
# class declarations, no SDK binary, no old Runner.
obj=ROOT/"Runner.o"
args=[TOOLS/"clang","-target","arm64-apple-ios15.0","-fno-objc-arc","-fblocks","-isysroot",SDK,"-F"+str(stage),"-fmodules","-fimplicit-module-maps","-fmodules-cache-path="+str(ROOT/"runner-module-cache"),"-Werror=implicit-function-declaration","-Rmodule-build","-Rmodule-import","-c",SRC/"Runner.m","-o",obj]
run("actual-runner-compile",args);ro=inspect(obj.read_bytes(),1)
assert ro["platform"][:2]==(2,0xf0000) and "_main" in ro["defined"] and "_OBJC_CLASS_$_LabSceneDelegate" in ro["defined"]
run("actual-runner-native-undefined",[TOOLS/"llvm-nm","--extern-only","--undefined-only","--format=posix",obj])
runner_undef=set(ro["undefined"])
expected_flutter={"_OBJC_CLASS_$_FlutterAppDelegate","_OBJC_CLASS_$_FlutterSceneDelegate","_OBJC_METACLASS_$_FlutterSceneDelegate","_OBJC_CLASS_$_FlutterViewController"}
assert expected_flutter<=runner_undef and expected_flutter<=set(fwinfo["exports"])
assert "_UIApplicationMain" in runner_undef and "_NSStringFromClass" in runner_undef and "_OBJC_CLASS_$_UIWindow" in runner_undef
flutter_refs={n for n in runner_undef if n in fwinfo["exports"]}
selectors={n for n in runner_undef if n.startswith("_objc_msgSend$")}
system_refs=runner_undef-flutter_refs-selectors
if selectors:system_refs.add("_objc_msgSend")
assert all(n in by_name for n in system_refs),(sorted(system_refs-set(by_name)),sorted(runner_undef))
# Actual executable requires the genuine LibSystem direct loader contract,
# observed on both App dylib and public iPhoneOS executable. Include a known
# real observed public export for that explicit provider, even if no new
# Runner object reference remains after optimization; no fabricated ABI.
system_path="/usr/lib/libSystem.B.dylib";sysrow=by_name["_malloc"];assert sysrow["install_name"]==system_path
if not any(by_name[n]["install_name"]==system_path for n in system_refs):system_refs.add("_malloc")
spec={}
for n in sorted(system_refs):
    row=by_name[n];key=row["install_name"],row["current_version"],row["compatibility_version"]
    spec.setdefault(key,[]).append(n)
def version(v):return f"{v>>16}.{(v>>8)&255}.{v&255}"
tbds=[];interfaces=ROOT/"runner-import-contracts";interfaces.mkdir()
for i,((path,current,compat),names) in enumerate(sorted(spec.items())):
    p=interfaces/f"contract-{i}.tbd"
    p.write_text("--- !tapi-tbd\ntbd-version: 4\ntargets: [ arm64-ios ]\ninstall-name: "+json.dumps(path)+"\ncurrent-version: "+version(current)+"\ncompatibility-version: "+version(compat)+"\nexports:\n  - targets: [ arm64-ios ]\n    symbols: [ "+", ".join(json.dumps(n) for n in names)+" ]\n...\n")
    tbds.append((p,path,names))
write("runner-exact-link-contracts.json",{"actual_runner_object":{k:v for k,v in ro.items() if k!="defined"},"actual_flutter_refs":sorted(flutter_refs),"system_refs":sorted(system_refs),"actual_selector_stub_refs":sorted(selectors),"provider_tbd_files":[{"path":path,"symbols":names,"sha256":sha(p.read_bytes())} for p,path,names in tbds],"system_libraries_are_observed_link_declarations_not_sdk_binaries":True})
# Real native executable, actual Linux ld64 with strict undefined policy.
exe=ROOT/"Runner"
sysarg=[]
for p,path,names in tbds:
    if path==system_path:sysarg.extend(["-needed_library",p])
    else:sysarg.append(p)
argv=[TOOLS/"ld64.lld","-arch","arm64","-platform_version","ios","15.0","15.0","-pie","-e","_main","-undefined","error","--error-limit=0","-fixup_chains","-rpath","@executable_path/Frameworks",obj,fw/"Flutter",*sysarg,"-o",exe]
run("actual-runner-strict-link",argv);rexe=inspect(exe.read_bytes(),2,True)
assert rexe["platform"][:2]==(2,0xf0000) and int(rexe["flags"],16)&0x200000 and rexe["entry"] and rexe["rpaths"]==["@executable_path/Frameworks"]
assert "@rpath/Flutter.framework/Flutter" in [l["path"] for l in rexe["loads"]]
assert all(l["path"]=="@rpath/Flutter.framework/Flutter" or l["path"].startswith(("/System/Library/Frameworks/","/usr/lib/")) for l in rexe["loads"])
assert expected_flutter<=set(rexe["actual_imports"])
for n,obs in rexe["actual_imports"].items():
    assert not obs["weak"] and set(obs["sources"])=={"nlist","chained-fixups"},(n,obs)
    if n in flutter_refs:assert obs["provider"]=="@rpath/Flutter.framework/Flutter",(n,obs)
    else:assert n in system_refs and by_name[n]["install_name"]==obs["provider"],(n,obs)
assert rexe["actual_imports"]["_UIApplicationMain"]["provider"]=="/System/Library/Frameworks/UIKit.framework/UIKit"
assert ro["sha256"]==sha(obj.read_bytes()) and rexe["sha256"]==sha(exe.read_bytes())
assert ro["sha256"]==BASELINE_RUNNER_OBJECT_SHA and rexe["sha256"]==BASELINE_RUNNER_SHA, (ro["sha256"],rexe["sha256"])
write("exact-baseline-runner-relink.json",{"baseline_app_artifact_id":18380913942,"actual_runner_sha256":BASELINE_RUNNER_SHA,"actual_runner_object_sha256":BASELINE_RUNNER_OBJECT_SHA,"actual_new_framework_sha256":FW_SHA,"strict_relink_against_new_framework_exit":0,"byte_identical_actual_runner":True})
write("actual-runner-linked-executable.json",{k:v for k,v in rexe.items() if k!="defined"})
# Actual app embedding uses only runtime Flutter files; the separately
# provided complete diagnostic source framework retains public headers and
# modules. This follows normal Flutter embedding: development header/module
# resources are not included in the final application framework directory.
app=ROOT/"Payload/HybridFlutter.app";(app/"Frameworks/App.framework").mkdir(parents=True)
shutil.copy2(exe,app/"Runner");(app/"Runner").chmod(0o755)
for n,body in aot_files["prior-x86"].items():
    p=app/"Frameworks/App.framework"/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(body);p.chmod(0o755 if n=="App" else 0o644)
runtime_members=["Flutter","Info.plist","PrivacyInfo.xcprivacy","icudtl.dat"]
for n in runtime_members:
    p=app/"Frameworks/Flutter.framework"/n;p.parent.mkdir(parents=True,exist_ok=True);data,mode=ff["Flutter.framework/"+n];p.write_bytes(data);p.chmod(mode)
    assert sha(p.read_bytes())==manifest["files"]["Flutter.framework/"+n]["sha256"]
common=dict(CFBundleName="HybridFlutter",CFBundleDisplayName="Hybrid Flutter",CFBundleIdentifier="com.example.ioscilinuxlab",CFBundleExecutable="Runner",CFBundlePackageType="APPL",CFBundleVersion="1",CFBundleShortVersionString="1.0.0",CFBundleInfoDictionaryVersion="6.0",CFBundleSupportedPlatforms=["iPhoneOS"],MinimumOSVersion="15.0",LSRequiresIPhoneOS=True,UIDeviceFamily=[1,2],UILaunchScreen={},UISupportedInterfaceOrientations=["UIInterfaceOrientationPortrait"],UIApplicationSceneManifest={"UIApplicationSupportsMultipleScenes":False,"UISceneConfigurations":{"UIWindowSceneSessionRoleApplication":[{"UISceneConfigurationName":"Flutter Scene","UISceneDelegateClassName":"LabSceneDelegate"}]}})
(app/"Info.plist").write_bytes(plistlib.dumps(common))
assert sha((app/"Frameworks/Flutter.framework/Flutter").read_bytes())==FW_SHA
assert sha((app/"Frameworks/App.framework/App").read_bytes())==AOT_SHA
assert sha((app/"Runner").read_bytes())==rexe["sha256"]
assert sorted(x.name for x in (app/"Frameworks").iterdir())==["App.framework","Flutter.framework"]
assert not (app/"embedded.mobileprovision").exists() and not (app/"Frameworks/Flutter.framework/Headers").exists()
allfiles={str(p.relative_to(app)):{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes()),"mode":oct(p.stat().st_mode&0o777)} for p in sorted(app.rglob("*")) if p.is_file()}
prior_files=prior_proof["app_files"]
assert set(allfiles)==set(prior_files) and len(allfiles)==16
changed=[n for n in allfiles if allfiles[n]!=prior_files[n]]
assert changed==["Frameworks/Flutter.framework/Flutter"] and allfiles[changed[0]]["mode"]==prior_files[changed[0]]["mode"]
write("exact-v2-runtime-file-delta.json",{"prior_app_artifact":18380913942,"unchanged_runtime_file_count":15,"only_changed_runtime_file":changed[0],"prior":prior_files[changed[0]],"new":allfiles[changed[0]],"runner_and_aot_identical":True,"no_signing_or_device_run":True})
# Runtime-only IPA includes the exact executable and both frameworks.
tarout=OUT/"HybridFlutter.app.tar.gz"
with tarfile.open(tarout,"w:gz") as tar:tar.add(app,arcname=app.name)
ipa=OUT/"HybridFlutter-unsigned.ipa"
with zipfile.ZipFile(ipa,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in sorted(app.rglob("*")):
        if p.is_file():z.write(p,arcname="Payload/"+app.name+"/"+str(p.relative_to(app)))
with zipfile.ZipFile(ipa) as z:
    assert z.testzip() is None
    assert set(z.namelist())=={"Payload/"+app.name+"/"+n for n in allfiles}
    for n,row in allfiles.items():assert sha(z.read("Payload/"+app.name+"/"+n))==row["sha256"]
with tarfile.open(tarout,"r:gz") as tar:
    assert {m.name for m in tar.getmembers() if m.isfile()}=={app.name+"/"+n for n in allfiles}
    for n,row in allfiles.items():assert sha(tar.extractfile(app.name+"/"+n).read())==row["sha256"]
proof={"schema":"unsigned-hybrid-flutter-typed-shaders-ax-corrected-device-app-v3","scope":"actual linked native iPhoneOS app, hybrid source framework and exact source AOT, no signing/provisioning or runtime proof","engine_revision":PIN,"flutter_version":"3.50.3","dart_version":"3.14.3","framework_artifact":18415112192,"framework_tar_sha256":sha(tb),"framework_binary_sha256":FW_SHA,"original_linux_aot_artifacts":[18203345640,18201803937],"selected_aot_source":"prior-x86","app_aot_sha256":AOT_SHA,"actual_runner_sha256":rexe["sha256"],"runner_object_sha256":ro["sha256"],"header_module_compile_exit":0,"actual_strict_executable_link_exit":0,"strict_undefined_policy":"error","old_stock_flutter_extracted":False,"old_runner_extracted":False,"mac_only_translation":True,"baseline_app_artifact_id":18380913942,"strict_relinked_runner_byte_identical":True,"only_runtime_path_changed_from_v2":"Frameworks/Flutter.framework/Flutter","actual_ax_selector_corrected":True,"shader_abi_admission_sha256":"7066925a4e88643708f5928c8b9bc52b40abfd935da13d380e06d82314129043","typed_shader_payload_hashes_and_counts":expected_payloads,"apple_sdk_used_on_linux":False,"provider_interfaces_are_observed_declarations_only":True,"framework_runtime_members":runtime_members,"source_headers_and_modules_kept_in_separate_diagnostic_package":True,"original_canonical_targets":3035,"actual_selected_profile_slots":3073,"generated_shader_payload_runtime_verified":False,"gpu_runtime_verified":False,"physical_device_runtime_verified":False,"app_store_or_production_validated":False,"voucher_SPI_not_app_safe":True,"app_files":allfiles,"archives":{p.name:{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())} for p in (tarout,ipa)}}
write("unsigned-hybrid-device-app-proof.json",proof)
(OUT/"SHA256SUMS").write_text("".join(f"{sha(p.read_bytes())}  {p.name}\n" for p in (tarout,ipa)))
for n in ("LICENSE","LICENSE.flutter-source","LICENSE.icu-source"):shutil.copy2(stage/n,OUT/n)
shutil.copy2(SRC/"README.md",OUT/"README-SIGN-AND-TEST.md");shutil.copy2(SRC/"sign-device-app.sh",OUT/"sign-device-app.sh")
shutil.copy2(SRC/"Runner.m",OUT/"Runner.m");shutil.copy2(SRC/"main.dart",OUT/"main.dart")
print("ACTUAL_UNSIGNED_HYBRID_TYPED_SHADER_DEVICE_APP_CREATED",json.dumps({"runner_sha256":rexe["sha256"],"app_aot_sha256":AOT_SHA,"framework_sha256":FW_SHA,"actual_runtime_verified":False,"archives":proof["archives"]}),flush=True)
