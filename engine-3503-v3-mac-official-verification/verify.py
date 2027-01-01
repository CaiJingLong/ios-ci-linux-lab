#!/usr/bin/env python3
"""Official Apple SDK validation on standard ARM macOS; never reconstruct the engine.
Only derived receipt/log evidence leaves this runner. No SDK headers, runtime binaries,
new user app, signing secrets, or VM image are uploaded."""
import hashlib,io,json,os,pathlib,plistlib,re,shutil,struct,subprocess,sys,tarfile,zipfile
W,O=map(pathlib.Path,sys.argv[1:]);W.mkdir(parents=True,exist_ok=True);O.mkdir(parents=True,exist_ok=True)
REPO="CaiJingLong/ios-ci-linux-lab"
PIN="607ae7e4f16e2b14c48b788c1127b8cd6617fe2784d612383170d0a65ca3168e"
def H(b):return hashlib.sha256(b).hexdigest()
def write(name,x):(O/name).write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
def cmd(name,args,timeout=60,keep=True):
 args=list(map(str,args))
 try:
  p=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
  rec={"exit":p.returncode,"argv":args,"stdout":p.stdout,"stderr":p.stderr}
 except subprocess.TimeoutExpired:
  rec={"exit":124,"argv":args,"stdout":"","stderr":"timeout"}
 if keep:write(name+".json",rec)
 print(name,rec["exit"],flush=True)
 return rec
def got(name,args):
 r=cmd(name,args);assert r["exit"]==0,(name,r["stderr"]);return r["stdout"].strip()
def download(aid,size,sha,run=None,head=None):
 m=json.loads(subprocess.check_output(["gh","api",f"repos/{REPO}/actions/artifacts/{aid}"],timeout=60))
 assert m["id"]==aid and not m["expired"] and m["size_in_bytes"]==size and m["digest"]=="sha256:"+sha
 if run:assert m["workflow_run"]["id"]==run
 if head:assert m["workflow_run"]["head_sha"]==head
 p=W/(str(aid)+".zip")
 with p.open("xb") as f:subprocess.run(["gh","api",f"repos/{REPO}/actions/artifacts/{aid}/zip"],stdout=f,check=True,timeout=120)
 b=p.read_bytes();assert len(b)==size and H(b)==sha
 z=zipfile.ZipFile(io.BytesIO(b));assert z.testzip() is None and len(set(z.namelist()))==len(z.namelist())
 return z,{"artifact_id":aid,"zip_bytes":size,"zip_sha256":sha,"members":len(z.namelist()),"workflow_run":m["workflow_run"]["id"],"head":m["workflow_run"]["head_sha"],"crc_verified":True}
def tarread(b):
 files={}
 with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz") as t:
  for m in t:
   p=pathlib.PurePosixPath(m.name)
   assert not p.is_absolute() and ".." not in p.parts
   if m.isdir():continue
   assert m.isfile() and not m.issym() and m.name not in files
   files[m.name]=(t.extractfile(m).read(),m.mode)
 return files
def native(b,kind):
 assert struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==kind
 n,sz=struct.unpack_from("<II",b,16);off=32;plats=[];sections=[];sym=None;loads=[];ids=[]
 for _ in range(n):
  c,s=struct.unpack_from("<II",b,off);assert s>=8 and off+s<=32+sz<=len(b)
  if c==0x32:plats.append(struct.unpack_from("<III",b,off+8))
  if c==0x19:
   for i in range(struct.unpack_from("<I",b,off+64)[0]):
    k=off+72+80*i
    sn=b[k:k+16].split(b"\0")[0].decode();seg=b[k+16:k+32].split(b"\0")[0].decode()
    addr,size,fo,align,reloff,nreloc,flags=struct.unpack_from("<QQIIIII",b,k+32)
    sections.append({"section":sn,"segment":seg,"addr":addr,"size":size,"offset":fo,"align":align,"reloff":reloff,"nreloc":nreloc,"flags":flags,"ordinal":len(sections)+1})
  if c==2:sym=struct.unpack_from("<IIII",b,off+8)
  if c in (0xd,0xc,0x80000018,0x8000001f,0x80000023,0x20):
   q=struct.unpack_from("<I",b,off+8)[0];name=b[off+q:b.index(b"\0",off+q,off+s)].decode()
   if c==0xd:ids.append(name)
   else:loads.append({"name":name,"weak":c==0x80000018,"command":hex(c)})
  off+=s
 assert off==32+sz and len(plats)==1 and plats[0][:2]==(2,0xf0000)
 syms=[];undefined={}
 if sym:
  so,ns,st,ss=sym
  assert so+16*ns<=len(b) and st+ss<=len(b)
  for i in range(ns):
   no,k,sect,desc,val=struct.unpack_from("<IBBHQ",b,so+16*i)
   name=b[st+no:b.index(b"\0",st+no,st+ss)].decode(errors="replace") if no else ""
   syms.append({"name":name,"type":k,"section":sect,"desc":desc})
   if k&1 and not k&0xe0 and not k&0xe and not val:undefined[name]={"weak":bool(desc&64),"desc":desc}
 strings={}
 for s in sections:
  if s["section"] in ("__objc_methname","__oslogstring"):
   off0=s["offset"];size=s["size"];assert off0+size<=len(b)
   strings[s["section"]]=sorted({x.decode(errors="replace") for x in b[off0:off0+size].split(b"\0")})
 rel=[]
 for s in sections:
  if s["section"]!="__text":continue
  for i in range(s["nreloc"]):
   pos,word=struct.unpack_from("<II",b,s["reloff"]+8*i)
   ext=(word>>27)&1;idx=word&0xffffff;typ=word>>28
   target=syms[idx]["name"] if ext and idx<len(syms) else sections[idx-1]["section"] if not ext and 1<=idx<=len(sections) else ""
   destsec=syms[idx]["section"] if ext and idx<len(syms) else idx if not ext else 0
   rel.append({"section":s["section"],"offset":pos,"type":typ,"target":target,"target_section":sections[destsec-1]["section"] if 1<=destsec<=len(sections) else None})
 return {"sha256":H(b),"bytes":len(b),"platform":plats[0],"filetype":kind,"dylibs":loads,"install_name":ids,"strings":strings,"undefined":undefined,"text_relocations":rel}
app,appreceipt=download(18414367842,14745570,"6f42aaf351c0158090b573733dc39fb4bbf8de769249b04014eee8993ba83395",53173174433,"354daed1b31bb0edaa13691742cb11054ad99606")
fw,fwreceipt=download(18415112192,6437701,"0a1a7872071ed1117abd969be19381163892c2ec89d8d8b2cb3002e1bea9ceca",53172830306,"46f1a2a8e2926fa19773b9606367037d76a93b9a")
old,oldreceipt=download(18413852547,184077,"2749aaaccf0abf2366d4514d173ebe9b167edc60e64720f7d7964959495b25f4")
# All GitHub credentials remain confined to checkout/download. Do not expose them to SDK probes.
os.environ.pop("GH_TOKEN",None);os.environ.pop("GITHUB_TOKEN",None)
proof=json.loads(app.read("unsigned-hybrid-device-app-proof.json"));assert proof["framework_binary_sha256"]==PIN and len(proof["app_files"])==16
g=json.loads(fw.read("corrected/diagnostic-static-gate.json"));assert g["chosen_profile"]=="raw-ir-batched-source-profile" and g["exact_prior_v2_resources_unchanged"]
t=fw.read("corrected/hybrid-flutter-3.50.3-ios-arm64-typed-shader-ax-v3-diagnostic.tar.gz")
assert len(t)==6400615 and H(t)=="5ad3311f9555bca78375bdbbf6dddc2b87ae254dc599aca409c67cc99a6056fe"
files=tarread(t);manifest=json.loads(files["diagnostic-package-manifest.json"][0])
assert len(manifest["files"])==28 and set(files)==set(manifest["files"])|{"diagnostic-package-manifest.json"}
for n,r in manifest["files"].items():
 b,mode=files[n];assert len(b)==r["bytes"] and H(b)==r["sha256"] and oct(mode)==r["mode"]
for n,(b,mode) in files.items():
 if not n.startswith("Flutter.framework/"):continue
 p=W/"frameworks"/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b);p.chmod(mode)
framework=W/"frameworks/Flutter.framework/Flutter";fb=framework.read_bytes();assert H(fb)==PIN
af=tarread(app.read("HybridFlutter.app.tar.gz"))
assert set(af)=={"HybridFlutter.app/"+n for n in proof["app_files"]}
for n,r in proof["app_files"].items():
 b,mode=af["HybridFlutter.app/"+n];assert H(b)==r["sha256"] and len(b)==r["bytes"] and oct(mode)==r["mode"]
with zipfile.ZipFile(io.BytesIO(app.read("HybridFlutter-unsigned.ipa"))) as z:
 assert z.testzip() is None and set(z.namelist())=={"Payload/"+n for n in af}
 for n,(b,mode) in af.items():assert z.read("Payload/"+n)==b and ((z.getinfo("Payload/"+n).external_attr>>16)&0o777)==mode
assert af["HybridFlutter.app/Frameworks/Flutter.framework/Flutter"][0]==fb
fi=native(fb,6);ai=native(af["HybridFlutter.app/Frameworks/App.framework/App"][0],6);ri=native(af["HybridFlutter.app/Runner"][0],2)
assert fi["install_name"]==["@rpath/Flutter.framework/Flutter"] and ai["install_name"]==["@rpath/App.framework/App"]
assert len(fi["dylibs"])==39 and len(fi["undefined"])==973
assert "onOffSwitchLabelsDidChangeNotification" in fi["strings"]["__objc_methname"] and "onOffSwitchLabelsStatusDidChangeNotification" not in fi["strings"]["__objc_methname"]
ax=g["ax_selector_replay_gate"]["selected_ax_correction"]["observed_weak_swift_getters"]
assert all(fi["undefined"][n]["weak"] for n in ax)
for n,r in g["typed_shader_embedded_groups"]["raw-ir-batched-source-profile"].items():
 b=fb[r["actual_binary_offset"]:r["actual_binary_offset"]+r["bytes"]];assert H(b)==r["sha256"] and fb.count(b)==1
required=set(json.loads((pathlib.Path(__file__).parent/"required-public-exports.json").read_text()))
assert len(required)==57
sdk=got("iphoneos-sdk-path",["xcrun","--sdk","iphoneos","--show-sdk-path"])
sdkver=got("iphoneos-sdk-version",["xcrun","--sdk","iphoneos","--show-sdk-version"])
clang=got("iphoneos-clang-path",["xcrun","--sdk","iphoneos","--find","clang"])
ld=got("iphoneos-ld-path",["xcrun","--sdk","iphoneos","--find","ld"])
got("xcode-version",["xcodebuild","-version"]);got("actual-official-clang-version",[clang,"--version"]);cmd("actual-official-ld-version",[ld,"-v"])
host=got("host-arch",["uname","-m"]);assert host=="arm64"
cmd("host-os-version",["sw_vers"]);cmd("host-hv-sysctl",["sysctl","-n","kern.hv_support"]);cmd("host-vhe-sysctl",["sysctl","-n","hw.optional.arm.FEAT_VHE"])
# Actual Apple binary tools independently inspect Linux-produced input (never edit).
nm=cmd("actual-apple-nm-exports",["xcrun","nm","-gUj",framework]);assert nm["exit"]==0
names=set(nm["stdout"].splitlines());assert required<=names
cmd("actual-apple-otool-headers",["xcrun","otool","-hv",framework])
cmd("actual-apple-otool-loads",["xcrun","otool","-L",framework])
cmd("actual-apple-otool-selector-section",["xcrun","otool","-v","-s","__TEXT","__objc_methname",framework])
cmd("actual-framework-code-signature-read-only",["codesign","-dv","--verbose=2",framework])
# Real public SDK compile/link for existing source, no engine source rebuilding.
common=[clang,"-target","arm64-apple-ios15.0","-isysroot",sdk,"-fno-objc-arc","-fblocks","-fmodules","-fimplicit-module-maps","-F"+str(W/"frameworks"),"-Werror=implicit-function-declaration"]
linked={}
for label,src,kind in [("public-consumer",fw.read("corrected/PublicConsumer.m"),6),("runner",app.read("Runner.m"),2)]:
 p=W/(label+".m");p.write_bytes(src);obj=W/(label+".o");dst=W/(label+".linked")
 c=cmd(label+"-official-compile",common+["-fmodules-cache-path="+str(W/(label+"-modules")),"-c",p,"-o",obj],120)
 row={"source_sha256":H(src),"compile_exit":c["exit"],"actual_sdk_version":sdkver}
 if c["exit"]==0:
  row["object"]=native(obj.read_bytes(),1)
  args=[clang,"-target","arm64-apple-ios15.0","-isysroot",sdk,"-F"+str(W/"frameworks"),obj,"-framework","Flutter","-framework","UIKit","-framework","Foundation","-Wl,-undefined,error"]
  if kind==6:args+=["-dynamiclib","-Wl,-install_name,@rpath/PublicConsumer.official-sdk.dylib"]
  else:args+=["-Wl,-rpath,@executable_path/Frameworks"]
  l=cmd(label+"-official-sdk-link",args+["-o",dst],120);row["strict_link_exit"]=l["exit"]
  if l["exit"]==0:
   row["linked"]=native(dst.read_bytes(),kind)
   assert any(v["name"]=="@rpath/Flutter.framework/Flutter" for v in row["linked"]["dylibs"])
   cmd(label+"-apple-linked-otool",["xcrun","otool","-L",dst])
 linked[label]=row
# A separately compiled simulator consumer must not accept the iPhoneOS device dylib.
sim_sdk_result=cmd("official-simulator-sdk-path",["xcrun","--sdk","iphonesimulator","--show-sdk-path"])
sim_probe={"sdk_exit":sim_sdk_result["exit"],"device_framework_executed":False}
if sim_sdk_result["exit"]==0:
 simsdk=sim_sdk_result["stdout"].strip();simobj=W/"sim-public-consumer.o";simdst=W/"sim-public-consumer.linked"
 scmd=[clang,"-target","arm64-apple-ios15.0-simulator","-isysroot",simsdk,"-fno-objc-arc","-fblocks","-fmodules","-F"+str(W/"frameworks"),"-fmodules-cache-path="+str(W/"sim-modules")]
 r=cmd("simulator-public-consumer-compile",scmd+["-c",W/"public-consumer.m","-o",simobj],90);sim_probe["compile_exit"]=r["exit"]
 if r["exit"]==0:
  r=cmd("simulator-reject-device-framework-link",[clang,"-target","arm64-apple-ios15.0-simulator","-isysroot",simsdk,"-F"+str(W/"frameworks"),simobj,"-framework","Flutter","-framework","UIKit","-framework","Foundation","-Wl,-undefined,error","-dynamiclib","-o",simdst],90)
  sim_probe["link_exit"]=r["exit"];sim_probe["actual_device_platform_mismatch_diagnostic"]=r["exit"]!=0 and ("simulator" in r["stderr"].lower() or "iOS Simulator" in r["stdout"])
write("simulator-device-separation.json",sim_probe)
# Independent actual official Swift compiler public AX references, guarded for iOS18.
axsrc=W/"official-ax-reference.swift"
axsrc.write_text("""import Foundation
import Accessibility
@_cdecl("lab_ax_flags") public func lab_ax_flags() -> Int32 {
  if #available(iOS 18.0, *) {
    return (AccessibilitySettings.animatedImagesEnabled ? 1 : 0) | (AccessibilitySettings.prefersNonBlinkingTextInsertionIndicator ? 2 : 0)
  }
  return 0
}
@_cdecl("lab_ax_notification") public func lab_ax_notification() -> UnsafeMutableRawPointer? {
  if #available(iOS 18.0, *) {
    return Unmanaged.passRetained(AccessibilitySettings.animatedImagesEnabledDidChangeNotification.rawValue as NSString).toOpaque()
  }
  return nil
}
""")
axobj=W/"official-ax-reference.o";swiftc=got("iphoneos-swiftc-path",["xcrun","--sdk","iphoneos","--find","swiftc"])
ac=cmd("official-public-ax-swift-compile",[swiftc,"-target","arm64-apple-ios15.0","-sdk",sdk,"-Osize","-parse-as-library","-emit-object",axsrc,"-o",axobj],90)
axref={"compile_exit":ac["exit"],"public_availability_guarded":True,"device_runtime_tested":False}
if ac["exit"]==0:
 ar=native(axobj.read_bytes(),1);axref["official_native"]=ar
 swift_getters=[n for n in ax if n.startswith("_$s")]
 axref["same_three_observed_swift_getter_symbols_weak"]=all(n in ar["undefined"] and ar["undefined"][n]["weak"] for n in swift_getters)
write("official-ax-sdk-reference.json",axref)
# Bounded host VZ and Hypervisor capability; no guest firmware/image/boot/download.
swift=W/"host-vz.swift";swift.write_text('import Foundation\nimport Virtualization\nprint("VZVirtualMachine.isSupported=\\(VZVirtualMachine.isSupported)")\n')
vzbin=W/"host-vz";cv=cmd("host-vz-compile",["xcrun","swiftc",swift,"-framework","Virtualization","-o",vzbin],90)
vr=cmd("host-vz-actual-support",[vzbin],25) if cv["exit"]==0 else {"exit":None}
hv=W/"host-hv.c";hv.write_text('#include <Hypervisor/Hypervisor.h>\n#include <stdio.h>\nint main(void){hv_return_t r=hv_vm_create(NULL);printf("hv_vm_create=0x%08x\\n",(unsigned)r);if(r==HV_SUCCESS){hv_return_t d=hv_vm_destroy();printf("hv_vm_destroy=0x%08x\\n",(unsigned)d);}return 0;}\n')
hvbin=W/"host-hv";ch=cmd("host-hv-compile",["xcrun","clang",hv,"-framework","Hypervisor","-o",hvbin],30)
hr={"exit":None};sign={"exit":None}
if ch["exit"]==0:
 ent=W/"host-hv-entitlements.plist";ent.write_bytes(plistlib.dumps({"com.apple.security.hypervisor":True}))
 # Only ad hoc signature on ephemeral diagnostic host executable, never on user app/framework.
 sign=cmd("host-hv-ephemeral-ad-hoc-entitlement",["codesign","--force","--sign","-","--entitlements",ent,hvbin],25)
 if sign["exit"]==0:hr=cmd("host-hv-empty-vm-allocation",[hvbin],25)
sim=cmd("sim-runtime-inventory",["xcrun","simctl","list","runtimes","-j"],30,False)
simcount=None
try:
 simcount=sum(1 for r in json.loads(sim["stdout"])["runtimes"] if r.get("isAvailable"))
except Exception:pass
write("virtualization-capability.json",{"host_arch":host,"github_docs_nested_arm64_unsupported":True,"VZ_compile_exit":cv["exit"],"VZ_support":vr,"HV_compile_exit":ch["exit"],"ephemeral_ad_hoc_host_probe_sign_exit":sign["exit"],"HV_empty_allocation":hr,"available_simulator_runtime_count":simcount,"simulator_inventory_exit":sim["exit"],"vm_image_downloaded":False,"guest_os_booted":False,"device_binary_run_in_simulator":False})
# Compare actual previous exact Linux fixture against same public Apple macro source.
src=old.read("signpost-probe.cpp");assert H(src)=="267e9d694e5ad8a869b0ae7d35df1269f4493d8cad47d812caa8d99553f82370"
lp=old.read("signpost-probe.o");assert H(lp)=="3c5ed3d6530db29e7b8ebfb82a2a52507d69539693c99dd0b49b7bd960c6a63b"
linux=native(lp,1)
lproof=json.loads(old.read("signpost-probe-proof.json"));actualproof=json.loads(old.read("signpost-actual-native-proof.json"))
assert actualproof["native"]["sha256"]=="217b18bb4b2e2809c28601b31c56a9785b41b288b2c11f0b54d154a6e230ff3e"
ref=W/"signpost-probe.cpp";ref.write_bytes(src);so=W/"signpost-reference.o";si=W/"signpost-reference.ll"
clangxx=got("official-iphoneos-clangxx",["xcrun","--sdk","iphoneos","--find","clang++"])
sc=[clangxx,"-target","arm64-apple-ios15.0","-isysroot",sdk,"-std=c++20","-O2"]
sn=cmd("official-signpost-native-clang",sc+["-c",ref,"-o",so],90)
sr=cmd("official-signpost-ir-clang",sc+["-S","-emit-llvm",ref,"-o",si],90)
sp={"source_sha256":H(src),"official_compile_exit":sn["exit"],"official_ir_exit":sr["exit"],"linux_fixture":linux,"old_actual_timeline_proof":actualproof["native"],"sdk_exported":False,"runtime_tested":False}
if sn["exit"]==sr["exit"]==0:
 o=native(so.read_bytes(),1);ir=si.read_text()
 def calls(v):
  out=[]
  for line in v.splitlines():
   if "call" in line and "@_os_signpost_emit_with_name_impl(" in line:
    m=re.search(r"i32(?: noundef)? (\d+)\)",line)
    if m:out.append(int(m.group(1)))
  return sorted(out)
 sizes=calls(ir);expected=set(lproof["ir"]["observed_call_buffer_sizes"])
 sp["official_native"]=o;sp["official_ir_sha256"]=H(si.read_bytes());sp["official_call_buffer_sizes"]=sizes
 sp["linux_expected_buffer_sizes"]=sorted(expected)
 sp["same_expected_buffer_sizes"]=set(sizes)==expected=={2,12,22}
 sp["official_emitter_relocations"]=[r for r in o["text_relocations"] if "os_signpost_emit_with_name_impl" in r["target"]]
 sp["official_literal_section_relocations"]=[r for r in o["text_relocations"] if r["target_section"]=="__oslogstring"]
 sp["same_expected_signpost_literals"]=set(lproof["native"]["literal_strings"])<=set(o["strings"].get("__oslogstring",[]))
 sp["official_real_emitter_import"]="__os_signpost_emit_with_name_impl" in o["undefined"]
 sd=W/"signpost-reference.dylib";sl=cmd("official-signpost-system-link",sc+["-dynamiclib",so,"-Wl,-undefined,error","-Wl,-install_name,@rpath/SignpostReference.dylib","-o",sd],90);sp["official_system_link_exit"]=sl["exit"]
 if sl["exit"]==0:sp["official_linked_device_dylib"]=native(sd.read_bytes(),6)
# Check actual original old native member if zstd is already installed; no tool or SDK download.
if shutil.which("zstd"):
 packed=old.read("verified-payloads.tar.zst");assert H(packed)=="f47e71bba87e803d7bcc956866a1adb0d72005bcd2bb0e5acfafd6e98eb06490"
 tarbytes=subprocess.run(["zstd","-dc"],input=packed,capture_output=True,check=True,timeout=30).stdout
 assert H(tarbytes)=="a54e0d1d27a6d8821981e2ab074d3030cc22f3f38a9bb7c33bcd32ab11b04cba"
 with tarfile.open(fileobj=io.BytesIO(tarbytes)) as tz:
  n=[x for x in tz.getnames() if x.startswith("native/") and x.endswith("libdart_vm_aotruntime.timeline_macos.o")];assert len(n)==1
  ob=tz.extractfile(n[0]).read();assert H(ob)==actualproof["native"]["sha256"]
  sp["old_actual_timeline_native_readback"]=native(ob,1)
else:sp["old_actual_timeline_native_readback"]="zstd tool not already installed; exact artifact and native receipt verified"
# Store only selected derived metadata, no full Apple generated IR or SDK file.
write("signpost-sdk-comparison.json",sp)
assert H(framework.read_bytes())==PIN
summary={"scope":"Actual official iPhoneOS SDK validation on standard ARM macOS only, no engine rebuilding, no physical device run","application_input":appreceipt,"framework_input":fwreceipt,"old_signpost_input":oldreceipt,"framework_sha256_before_and_after":PIN,"input_app_aot_sha256":ai["sha256"],"input_runner_sha256":ri["sha256"],"native_device_platform":2,"minimum_ios":"15.0","public_exports_verified":len(required),"actual_apple_nm_required_exports":True,"corrected_objc_selector_verified":True,"actual_weak_ax_imports_verified":ax,"typed_shader_payload_count":3,"official_sdk_version":sdkver,"official_sdk_runner_and_public_consumer":linked,"official_ax_sdk_reference":axref,"simulator_device_separation":sim_probe,"signpost_comparison":{k:v for k,v in sp.items() if not isinstance(v,(dict,list))},"virtualization_support":vr,"hv_empty_allocation":hr,"physical_device_runtime_verified":False,"engine_rebuilt_on_mac":False,"sdk_exported":False}
write("mac-official-verification-summary.json",summary)
print("MAC_OFFICIAL_VERIFICATION",json.dumps({"sdk":sdkver,"public_exports":len(required),"sdk_links":{k:{x:v[x] for x in ["compile_exit","strict_link_exit"] if x in v} for k,v in linked.items()},"VZ":vr.get("stdout"),"HV":hr.get("stdout"),"signpost":{k:v for k,v in sp.items() if k in ["official_compile_exit","official_ir_exit","official_call_buffer_sizes","same_expected_buffer_sizes","same_expected_signpost_literals","official_real_emitter_import","official_system_link_exit"]},"device_runtime_verified":False}),flush=True)
