#!/usr/bin/env python3
"""Independent *diagnostic hybrid* static framework and real consumer gate.
Never satisfies or weakens the earlier full Linux assembler proof requirements.
Sources: exact new three-slot typed shader hybrid artifacts and pinned nonbinary source resources.
"""
from pathlib import Path, PurePosixPath
import hashlib,json,zipfile,struct,sys,plistlib,shutil,subprocess,tarfile,tempfile,re
from xml.sax.saxutils import escape
from prior_assemble import macho,assemble,GateError,exports_trie

ROOT=Path(sys.argv[1]);OUT=Path(sys.argv[2]);SDK=Path(sys.argv[3]);TOOLS=Path(sys.argv[4]);MODE=sys.argv[5];BASEOUT=Path(sys.argv[6]) if MODE=="corrected" else None
assert MODE=="corrected"
OUT.mkdir(parents=True,exist_ok=True)
PIN="95122026668d749d712dbdb069255e7385e5029f"
PINS={
"candidate":(18380166338,12122399,"379f170e378ab135c73d1b362c210ec291ad74dcd115da741e8c0c8874700145"),
"diagnostic":(18379682995,4349560,"3773fbc468fd693bce3ed65a6cbc0a12d9933a502818d07454e9e4524cb8944c"),
"package":(18335261027,526449,"5077d775c4eb3ca6766b4112e82963185044b5ef3a9f50507d6c5a184a5802dc"),
"readback":(18334948484,2209,"81e0827824feadb3b51a4b145db80773c453293d30c98af99372de9350fbf920"),
"umbrella":(18335389157,21556,"2113cd15e90dc3628c125fc23495a3e837c45fd028542de3dd90839a6a19bad8")}
NATIVE="native-batched-source-profile";LTO="raw-ir-batched-source-profile"
BIN={NATIVE:(18926056,"44145089b4f49a75573a980dcb8c4414edd49dd8c789ac03e04699cea0730a27"),
LTO:(18879616,"dff8ffbaf32d9da3416fae4f506d4ce60f51694b108c5e07e9f82e1c7c6b7af4")}
if MODE=="corrected":
 PINS["candidate"]=(18415615027,12130102,"5f055cbeca6b0d2d846c7e6d72d94c4f68e9c4c39d6648f6e4920a52837bed77")
 PINS["diagnostic"]=(18415126557,4397121,"b4b4aac8b6ce86ff5c8e830a66abd309e612de5b44014084292adb9ace88ca1e")
 BIN={NATIVE:(18927960,"e3e5e1b24ff409c06a9eb7073c037ce8fa3f8155f9925a849220e2575ddd7c34"),LTO:(18881520,"607ae7e4f16e2b14c48b788c1127b8cd6617fe2784d612383170d0a65ca3168e")}
 LINK_RUN,LINK_JOB,LINK_HEAD=53172012619,164656097169,"487f48fcac1d6879d8effe690114a669d833b66e"
else:
 LINK_RUN,LINK_JOB,LINK_HEAD=53085166721,164383759846,"3a2ed787a5f1d1fe6ce7a8b2df40c295144033fa"
def sha(b):return hashlib.sha256(b).hexdigest()
def require(v,msg):
 if not v:raise GateError(msg)
def write(name,obj): (OUT/name).write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")
def native_object(p):
 b=p.read_bytes();require(len(b)>=32 and struct.unpack_from("<II",b)==(0xfeedfacf,0x0100000c) and struct.unpack_from("<I",b,12)[0]==1,"not actual arm64 Mach-O object")
 n,sz=struct.unpack_from("<II",b,16);off=32;vers=[]
 for _ in range(n):
  c,s=struct.unpack_from("<II",b,off);require(s>=8 and off+s<=32+sz,"bad object command")
  if c==0x32:vers.append(struct.unpack_from("<II",b,off+8))
  off+=s
 require(vers==[(2,0xf0000)] and off==32+sz,"object not native iOS15")
 return {"platform":2,"minimum":"15.0","sha256":sha(b),"bytes":len(b)}
def extras(b,expected_id,allowed_local=()):
 # Inspect actual two-level imports, including reference strength and load commands.
 require(struct.unpack_from("<IIII",b)==(0xfeedfacf,0x0100000c,struct.unpack_from("<I",b,8)[0],6),"expected ARM64 dylib")
 n,sz,flags=struct.unpack_from("<III",b,16);require(flags&0x80 and not flags&0x100,"flat namespace")
 off=32;idname=[];loads=[];rpaths=[];vers=[];sym=None;chain=None;code_signature=[]
 for _ in range(n):
  c,s=struct.unpack_from("<II",b,off);require(s>=8 and off+s<=32+sz,"bad load command")
  if c in (0xd,0xc,0x80000018,0x8000001f,0x80000023,0x20,0x8000001c):
   q=struct.unpack_from("<I",b,off+8)[0];end=b.find(b"\0",off+q,off+s);require(0<q<s and end>=off+q,"bad dylib/rpath")
   name=b[off+q:end].decode()
   if c==0xd:idname.append(name)
   elif c==0x8000001c:rpaths.append(name)
   else:loads.append({"install_name":name,"load_command":hex(c),"weak_load":c==0x80000018})
  elif c==0x32:vers.append(struct.unpack_from("<II",b,off+8))
  elif c==2:sym=struct.unpack_from("<IIII",b,off+8)
  elif c==0x80000034:chain=struct.unpack_from("<II",b,off+8)
  elif c==0x1d:code_signature.append(list(struct.unpack_from("<II",b,off+8)))
  off+=s
 require(idname==[expected_id] and vers==[(2,0xf0000)],"install name or minOS mismatch")
 require(all(x["install_name"].startswith(("/System/Library/Frameworks/","/usr/lib/")) or x["install_name"] in allowed_local for x in loads),"unexpected load provider")
 require(not rpaths,"unexpected embedded rpath")
 imports={}
 def add(name,ordinal,weak,source):
  require(1<=ordinal<=len(loads),"nonordinary ordinal "+name)
  v={"provider":loads[ordinal-1]["install_name"],"weak":bool(weak)}
  if name not in imports: imports[name]={**v,"observations":[]}
  require(imports[name]["provider"]==v["provider"] and imports[name]["weak"]==v["weak"],"import strength/provider disagreement "+name)
  imports[name]["observations"].append(source)
 if sym:
  so,ns,st,ss=sym
  for i in range(ns):
   ix,t,sect,desc,val=struct.unpack_from("<IBBHQ",b,so+16*i)
   if (t&0xe)==0 and t&1 and not t&0xe0:
    end=b.find(b"\0",st+ix,st+ss);require(end>=st+ix,"bad symbol")
    add(b[st+ix:end].decode(),desc>>8,desc&0x40,"nlist")
 if chain:
  o,z=chain;v,starts,io,sy,nimp,fmt,sfmt=struct.unpack_from("<IIIIIII",b,o)
  require(v==0 and sfmt==0 and fmt in (1,2,3),"unsupported chained imports")
  for i in range(nimp):
   if fmt in (1,2):
    packed=struct.unpack_from("<I",b,o+io+i*(4 if fmt==1 else 8))[0];ordinal=packed&255;weak=(packed>>8)&1;nameoff=packed>>9
    if ordinal&128:ordinal-=256
   else:
    packed=struct.unpack_from("<Q",b,o+io+i*16)[0];ordinal=packed&65535;weak=(packed>>16)&1;nameoff=packed>>32
    if ordinal&32768:ordinal-=65536
   begin=o+sy+nameoff;end=b.find(b"\0",begin,o+z);require(end>=begin,"bad chained name")
   add(b[begin:end].decode(),ordinal,weak,"chained-fixups")
 require(imports,"no actual import evidence")
 return {"install_name":expected_id,"platform":2,"minimum":"15.0","loads":loads,"rpaths":rpaths,"imports":imports,"code_signature_load_commands":code_signature,"application_extension_safe":bool(flags&0x02000000)}
def run(name,args):
 args=list(map(str,args));write(name+".argv.json",args)
 q=subprocess.run(args,text=True,capture_output=True,timeout=90)
 (OUT/(name+".log")).write_text(q.stdout+q.stderr);print("EXIT",name,q.returncode,flush=True)
 print("\n".join((q.stdout+q.stderr).splitlines()[-40:]),flush=True)
 require(q.returncode==0,name+" failed; package not delivered")
 return q
zips={}
for name,(aid,size,digest) in PINS.items():
 p=ROOT/(name+".zip");require(p.stat().st_size==size and sha(p.read_bytes())==digest,"input zip mismatch "+name)
 z=zipfile.ZipFile(p);require(z.testzip() is None,"bad input ZIP CRC "+name);zips[name]=z
cand,diag,pkg,readback,umbrella=[zips[n] for n in ["candidate","diagnostic","package","readback","umbrella"]]
m=json.loads(pkg.read("manifest.json"));r=json.loads(cand.read("receipt.json"));ss=json.loads(diag.read("strict-partial-summary.json"))
require(m["engine_revision"]==PIN and m["public_header_count"]==19 and len(m["inputs"])==26 and not m["official_metadata"]["binary_retrieved"],"source package manifest mismatch")
require(r["reports"]==ss["reports"] and r["linux_selected_profile_slots"]==ss["batched_profile_slots"]==3073 and r["original_canonical_targets"]==ss["canonical_original_targets_retained"]==3035 and r["mac_object_artifact"]==ss["hybrid_mac_translation_artifact_id"]==18379206379,"actual strict profile provenance mismatch")
require(ss["hybrid_mac_translation_object_sha256"]=="99f3ecd5375de6f7b940f18592975793c56817e11f0838645fe55fa260c09229" and ss["hybrid_mac_translation_profile_only"] and not ss["generated_payload_gpu_runtime_verified"],"unexpected hybrid provenance or runtime claim")
source_set=json.loads(diag.read("selected-inputs.json"));batch=json.loads(diag.read("batch-variant-inputs.json"))
missing={x["target"] for x in source_set["missing"]}-{x.get("target",x.get("actual_target")) for x in batch["new_variants"]}-set(batch["previous_profile_variants"])
excluded={x["target"] for x in source_set["excluded"]}
require(missing=={"obj/BUILD_DIR/gen/flutter/impeller/renderer/mtl/embed_mtl_compute_shaders.compute_shaders.o"} and len(excluded)==3 and all("test.comp.o" in x for x in excluded),"unexpected omitted identities")
proof={"schema":"diagnostic-hybrid-package-gate-v1","engine_revision":PIN,"status":"not-a-full-framework-proof","actual_input_artifacts":PINS,"mode":MODE,"source_link_run":LINK_RUN,"source_link_job":LINK_JOB,"source_link_head":LINK_HEAD,"original_canonical_targets":3035,"selected_profile_slots":3073,"mac_translation_object_sha256":ss["hybrid_mac_translation_object_sha256"],"omitted":sorted(missing|excluded),"source_selection_manifest_sha256":sha(diag.read("batch-variant-inputs.json")),"source_input_manifest_sha256":sha(pkg.read("manifest.json")),"full_framework_gate_satisfied":False,"physical_device_runtime_verified":False,"GPU_runtime_verified":False,"voucher_SPI_not_app_safe":ss["voucher_runtime_SPI_not_app_safe"]}
if MODE=="corrected":
 corrected=ss["corrected_existing_bridge_slots"]
 require(corrected["obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/ConnectionCollection.o"]["selected"]=="dfa3458610dcc136a072963f4b2ac2b8ca00971d0790fbba3571fafab2a34ecd","corrected ConnectionCollection missing")
 require(corrected["obj/flutter/shell/platform/darwin/ios/InternalFlutterSwift/UIPressProxy.o"]["selected"]=="b7859fc9c844e2af27b8f8a4b73c731c3df082080e85ca194760c4ada73ad5e9","corrected UIPress missing")
 proof["corrected_existing_bridge_slots"]=corrected
pt={x["install_name"]:x for x in json.loads(diag.read("independent-provider-link-interfaces.json"))["providers"]}

# Independently bind actual final binary bytes to the three exact admitted
# group payloads; unchanged old payloads are explicitly forbidden.
typed_rows=json.loads(diag.read("actual-generated-shader-payload-variants.json"))
require(len(typed_rows["payloads"])==3 and sum(len(q["payload_entries"]) for q in typed_rows["payloads"])==64 and not typed_rows["physical_gpu_verified"] and typed_rows["canonical_original_credit"]==0,"typed group receipt coverage")
SHADER_PINS=[
 ("entity",18381960308,499390,"1f2b6c9c1418a72a9496d606b9b44faff06efd6a7ef8b157bcd2af6dee4fe49c",18331725750,578187,"b03a11db7256cdaeee19bd1b2c545e2a5708d05a44ac27811cd80210f5d5c8ea","cb4bb00d396a30611975994ba39786e34d9fd38a9e7abba44aacce0f36169f6e",225121,57),
 ("modern",18381002926,134446,"1520da679aac4d79775fea60153e8bdc3c588451316ceb06acb5db6a43df8cbd",18330114286,145025,"db34ec2dcb2f61ee58b29a36c2fd95752c354549f9e482a9f0800d1cc118ba2b","043eaa2fc5a448b419d3777048ca2798c883af3d266977321a80040ff6262c1d",30958,5),
 ("framebuffer_blend",18380979767,81007,"68665e401e3a8da2a52c00b4264a051b537c35796c0620a4cd522b9ea7719be6",18331250033,81166,"f6a2d4ad4063004f17c095f7295e5ec3f8d33e24f103cacdf54fbc415c1fc5ea","245eb3460b96297b5557ac662f88021cfbcf0e1cb370f9963ef2b1bfe1b9631f",10996,2)]
typed_groups={}
for stem,aid,size,h,oldaid,oldsize,oldh,gh,glen,n in SHADER_PINS:
 def groupzip(id,sz,dig):
  b=(ROOT/f"shader-{id}.zip").read_bytes()
  require(len(b)==sz and sha(b)==dig,"shader independent ZIP identity")
  return zipfile.ZipFile(__import__("io").BytesIO(b))
 with groupzip(aid,size,h) as z,groupzip(oldaid,oldsize,oldh) as prev:
  data=z.read(f"generated/{stem}.metallib");old_data=prev.read(f"generated/{stem}.metallib")
  sm=json.loads(z.read("manifest.json"));ad=z.read("shader-integration-admission.json")
  sha_ad="7066925a4e88643708f5928c8b9bc52b40abfd935da13d380e06d82314129043"
  require(sha(ad)==sm["updated_shader_abi_admission_sha256"]==sha_ad,"wrong typed shader admission")
  require(len(data)==glen and sha(data)==gh and len(sm["payload_entries"])==n and data!=old_data,"shader payload exact")
  sr=next(q for q in typed_rows["payloads"] if q["target"]==sm["target"])
  require(sr==sm,"strict linker selected different typed shader evidence")
  typed_groups[stem]={"data":data,"old_data":old_data,"artifact":aid,"sha256":gh,"bytes":glen,"entry_count":n,"target":sm["target"]}
old_package_bytes=(BASEOUT/"prior-typed-static-gate.json").read_bytes()
require(sha(old_package_bytes)=="4915f919d14ebb35d753cbdc72591ccd68c13fc0ee88f8ad57d19c7e092362a9","prior corrected actual ABI proof not pinned")
prior_typed=json.loads(old_package_bytes)
old_abi=prior_typed["binary_profiles"]
ax_gate=json.loads(diag.read("typed-v2-ax-selector-final-gate.json"))
require(cand.read("ax-selector-replay-gate.json")==diag.read("typed-v2-ax-selector-final-gate.json") and ax_gate==ss["ax_selector_correction_gate"],"missing exact strict AX selector gate")
require(ax_gate["selected_ax_correction"]["native"]=="2a0b4da8b0fc48ce95ae6e5d885433b1849fe4769579122122710654a07184c7" and ax_gate["selected_ax_correction"]["replaces"]=="a869236833feffc6779efac04209687464dcdab015e4d6b8c7d43cf992a3e3a7" and ax_gate["selected_ax_correction"]["artifact"]==18415165317 and ax_gate["prior_exact_v2_batch_rows_unchanged"],"wrong selected AX replacement")
proof["ax_selector_replay_gate"]=ax_gate
def objc_selector_names(b):
 n,sz=struct.unpack_from("<II",b,16);off=32;seen=set()
 for _ in range(n):
  c,s=struct.unpack_from("<II",b,off);require(s>=8 and off+s<=32+sz<=len(b),"bad selector section Mach-O")
  if c==0x19:
   for i in range(struct.unpack_from("<I",b,off+64)[0]):
    k=off+72+80*i
    if b[k:k+16].split(b"\0")[0]!=b"__objc_methname":continue
    size,fo=struct.unpack_from("<QI",b,k+40);require(fo+size<=len(b),"bad selector section range")
    seen.update(x for x in b[fo:fo+size].split(b"\0") if x)
  off+=s
 return seen
typed_embedded={}

actual={};binaries={};required=set(m["required_public_export_symbols"]);require(len(required)==57,"unexpected public gate")
for prof,(size,digest) in BIN.items():
 report=next(x for x in ss["reports"] if x["profile"]==prof)
 require(report["exit"]==0 and report["undefined_diagnostic_names"]==0 and not report["duplicate_diagnostic_names"] and report["other_errors"]==[] and not report["full_engine"] and report["diagnostic_non_installable_unvalidated"],"actual strict diagnostic status")
 require(report["partial_binary_sha256"]==digest and report["partial_binary_bytes"]==size,"candidate receipt mismatch")
 argv=json.loads(diag.read(prof+".command.json"))
 require("-undefined" in argv and argv[argv.index("-undefined")+1]=="error" and not any(x in ("dynamic_lookup","-flat_namespace","-undefined=dynamic_lookup") for x in argv),"not strict actual linker command")
 b=cand.read(report["partial_binary_retention_name"]);require(len(b)==size and sha(b)==digest,"actual dylib mismatch")
 a=macho(b);x=extras(b,"@rpath/Flutter.framework/Flutter")
 require(required<=set(a["exports"]),"missing public export")
 require({n:v["provider"] for n,v in x["imports"].items()}==a["imports"],"contradictory two-level import metadata")
 require(all(p in pt and n in pt[p]["symbols"] for n,p in a["imports"].items()) and set(a["dylibs"])==set(pt),"actual imports unmapped to strict provider contracts")
 tr=[(n,v) for n,v in x["imports"].items() if v["provider"].endswith("/_Translation_SwiftUI")]
 require(len(tr)==2 and all(v["weak"] and "translationPresentation" in n for n,v in tr),"Translation actual weak imports wrong")
 require(any(y["weak_load"] and y["install_name"].endswith("/_Translation_SwiftUI") for y in x["loads"]),"Translation not weak-loaded")
 nm={line.split()[0] for line in diag.read(prof+".actual-exports.txt").decode().splitlines() if line.split()}
 require(nm==set(a["exports"]),"native export trie differs from actual linker report")
 actual[prof]={"sha256":digest,"bytes":size,"public_exports":len(required),"exports":a["exports"],"actual_imports":x["imports"],"loads":x["loads"],"rpaths":x["rpaths"],"code_signature_load_commands":x["code_signature_load_commands"],"application_extension_safe":x["application_extension_safe"],"strict_argv":argv}
 require(actual[prof]["exports"]==old_abi[prof]["exports"] and actual[prof]["actual_imports"]==old_abi[prof]["actual_imports"] and actual[prof]["loads"]==old_abi[prof]["loads"] and actual[prof]["rpaths"]==old_abi[prof]["rpaths"],"new typed shader only profile changed public/provider ABI")
 typed_embedded[prof]={}
 for stem,q in typed_groups.items():
  require(b.count(q["data"])==1 and q["old_data"] not in b,"typed shader final linked bytes absent/duplicate or old payload retained: "+prof+":"+stem)
  typed_embedded[prof][stem]={k:v for k,v in q.items() if k not in ("data","old_data")}|{"actual_binary_offset":b.find(q["data"]),"old_payload_absent":True}
 require(b"onOffSwitchLabelsDidChangeNotification" in objc_selector_names(b) and b"onOffSwitchLabelsStatusDidChangeNotification" not in objc_selector_names(b),"actual corrected AX selector missing")
 require(all(x["imports"][n]["weak"] for n in ax_gate["selected_ax_correction"]["observed_weak_swift_getters"]),"actual AX weak reference drift")
 binaries[prof]=b
require(actual[NATIVE]["exports"]==actual[LTO]["exports"] and actual[NATIVE]["actual_imports"]==actual[LTO]["actual_imports"] and actual[NATIVE]["loads"]==actual[LTO]["loads"],"native vs mixed actual ABI differs")
orig=json.loads(diag.read("original-link-flags.json"))
require("-flto" in orig["original_flags"]["ldflags"],"original graph not LTO")
proof["binary_profiles"]=actual;proof["chosen_profile"]=LTO;proof["typed_shader_embedded_groups"]=typed_embedded;proof["typed_shader_admission_sha256"]="7066925a4e88643708f5928c8b9bc52b40abfd935da13d380e06d82314129043";proof["same_actual_prior_corrected_abi_contract"]=True
proof["choice_reason"]="Both real ABI export/import/provider sets match; original GN link explicitly used -flto, so retain actual raw IR LTO selection rather than 64 separately lowered native variants."
# Check original full-framework assembler refuses real diagnostic receipt, with
# no synthetic full-source proof fabricated and no overwrite of its gate.
inputroot=ROOT/"source-inputs";inputroot.mkdir();(inputroot/"manifest.json").write_bytes(pkg.read("manifest.json"))
for name,rec in m["inputs"].items():
 pp=PurePosixPath(name);require(not pp.is_absolute() and ".." not in pp.parts,"bad payload path")
 b=pkg.read("payload/"+name);require(len(b)==rec["size"] and sha(b)==rec["sha256"],"source payload hash mismatch "+name)
 p=inputroot/"payload"/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
require(not (inputroot/"payload"/"Flutter").exists(),"unexpected source binary")
root_bin=ROOT/"chosen-LTO.dylib";root_bin.write_bytes(binaries[LTO])
receipt_path=ROOT/"actual-receipt.json";receipt_path.write_bytes(cand.read("receipt.json"))
try:
 assemble(inputroot,root_bin,receipt_path,ROOT/"forbidden-full-framework")
 raise GateError("original full gate incorrectly accepted a diagnostic receipt")
except GateError as e:
 require("actual strict full source link proof required" in str(e),"unexpected full gate response: "+str(e))
 proof["original_full_assembler_refused"]=str(e)
require(not (ROOT/"forbidden-full-framework").exists(),"full framework escaped")
expected={n for n in m["inputs"] if n.startswith(("Headers/","Modules/")) or n in ("PrivacyInfo.xcprivacy","icudtl.dat")}
require(len(expected)==22,"invalid source package layout")
rr=json.loads(readback.read("verified-package-inputs.json"))
require(rr["verified_public_headers"]==19 and rr["required_public_exports"]==57 and len(rr["stock_comparison"])==2,"independent readback mismatch")
for x in rr["stock_comparison"].values():
 require(set(x["source_byte_matches"])==expected,"stock comparison did not prove exact 22 resources")
u=json.loads(umbrella.read("summary.json"))
require(u["actual_original_source_unchanged"] and u["module_enabled"]["exit"]==0 and u["module_enabled"]["actual_flutter_module_import_remark"] and u["module_enabled"]["native"]["sha256"]=="e0693677f2f406f2c7ebe7bed1894e15850a5dbd9f070993d880b16707a1f1ee","prior public header import failed")
proof["prior_public_header_proof_artifact"]=18335389157
# Stage the real binary and exact source-derived framework layout in scratch;
# never emit runnable bundle if the new public consumer gate does not pass.
stage=ROOT/"hybrid-diagnostic";stage.mkdir();fw=stage/"Flutter.framework";fw.mkdir()
for n in sorted(expected):
 p=fw/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(inputroot/"payload"/n,p)
compiler=run("compiler-version",[TOOLS/"clang","--version"]).stdout.splitlines()[0]
require("07d67299a15ce03b053736e2d31a668ee0576987" in compiler,"wrong compiler lineage")
info=(inputroot/"payload/Info.plist.template").read_text().format(revision=escape(PIN),clang_version=escape(compiler),min_version="15.0",build_mode="release")
v=plistlib.loads(info.encode());require(v["CFBundleIdentifier"]=="io.flutter.flutter" and v["CFBundleExecutable"]=="Flutter" and v["CFBundlePackageType"]=="FMWK" and v["MinimumOSVersion"]=="15.0","bad source plist")
(fw/"Info.plist").write_text(info);shutil.copyfile(root_bin,fw/"Flutter");(fw/"Flutter").chmod(0o755)
for n in ["LICENSE","LICENSE.flutter-source","LICENSE.icu-source"]:
 shutil.copyfile(inputroot/"payload"/n,stage/n)
require(sha((fw/"Flutter").read_bytes())==BIN[LTO][1],"stage binary mismatch")
proof["source_resource_sha256"]={n:sha((fw/n).read_bytes()) for n in expected}
require(proof["source_resource_sha256"]==prior_typed["source_resource_sha256"] and prior_typed["source_resource_member_count"]==22,"typed v2 source resource bytes changed")
proof["exact_prior_v2_resources_unchanged"]=True
proof["source_resource_member_count"]=len(expected);proof["framework_layout_in_scratch"]=True
write("diagnostic-static-gate.json",proof)
# Actual consumer touches all 27 public ObjC class references and 3 globals.
# Representative instance method calls compiled; no physical execution.
classes=sorted(n.split("$_",1)[1] for n in required if n.startswith("_OBJC_CLASS_$_"))
globals_=sorted(n[1:] for n in required if not n.startswith("_OBJC_"))
src='#import <Flutter/Flutter.h>\n'+'const void *FlutterHybridPublicProbe(unsigned i) { switch(i) {\n'
for i,n in enumerate(classes):src+=f' case {i}: return (const void *)[{n} class];\n'
for i,n in enumerate(globals_,len(classes)):src+=f' case {i}: return (const void *){n};\n'
src+=' default: return 0; }}\n'
src+='FlutterEngine *FlutterHybridEngineProbe(NSString *name) { FlutterEngine *engine=[[FlutterEngine alloc] initWithName:name]; [engine run]; return engine; }\n'
src+='FlutterMethodChannel *FlutterHybridChannelProbe(NSString *name, FlutterEngine *engine) { return [FlutterMethodChannel methodChannelWithName:name binaryMessenger:engine.binaryMessenger]; }\n'
(OUT/"PublicConsumer.m").write_text(src)
common=[TOOLS/"clang","-target","arm64-apple-ios15.0","-fno-objc-arc","-fblocks","-isysroot",SDK,"-F"+str(stage),"-fmodules","-fimplicit-module-maps","-fmodules-cache-path="+str(ROOT/"consumer-module-cache"),"-Rmodule-build","-Rmodule-import"]
if MODE=="baseline":
 obj=OUT/"PublicConsumer.o"
 run("actual-public-consumer-compile",[*common,"-c",OUT/"PublicConsumer.m","-o",obj])
 proof["actual_public_consumer_object"]=native_object(obj)
 log=(OUT/"actual-public-consumer-compile.log").read_text()
 require("module 'Flutter'" in log,"real Flutter module import not observed")
 proof["consumer_object_reused"]=False
else:
 baseline=json.loads((BASEOUT/"diagnostic-static-gate.json").read_text())
 require(baseline["status"]=="baseline-static-layout-actual-consumer-linked-not-packaged","baseline consumer link prerequisite failed")
 require((OUT/"PublicConsumer.m").read_bytes()==(BASEOUT/"PublicConsumer.m").read_bytes(),"consumer source changed")
 require(proof["source_resource_sha256"]==baseline["source_resource_sha256"],"public source resources changed")
 obj=BASEOUT/"PublicConsumer.o"
 require(native_object(obj)==baseline["actual_public_consumer_object"],"actual baseline consumer object changed")
 proof["actual_public_consumer_object"]=native_object(obj)
 proof["consumer_object_reused"]=True
 proof["baseline_consumer_linked_binary_sha256"]=baseline["consumer_linked_binary"]["sha256"]
u=run("actual-consumer-undefined",[TOOLS/"llvm-nm","-u","-j",obj]);undef=set(u.stdout.splitlines());expected_exports={"_OBJC_CLASS_$_"+n for n in classes}|{"_"+n for n in globals_}
require(expected_exports<=undef,"actual consumer lacks required class/global references: "+str(sorted(expected_exports-undef)))
selector_stubs={n for n in undef if n.startswith("_objc_msgSend$")}
# ld64 synthesizes genuine selector stubs; never add fake per-selector providers.
system=undef-expected_exports-selector_stubs
if selector_stubs: system.add("_objc_msgSend")
proof["compiler_generated_selector_stub_refs"]=sorted(selector_stubs)
# Derive narrow link-only contracts from actual same-pin candidate provider evidence;
# no SDK binary or guessed names. A missing/ambiguous contract is a hard failure.
providers={}
for n in system:
 options=[q for q,v in pt.items() if n in v["symbols"]]
 require(len(options)==1,"unverified or ambiguous actual consumer system reference "+n)
 q=options[0];require(n in actual[LTO]["actual_imports"] and actual[LTO]["actual_imports"][n]["provider"]==q,"consumer system import not genuinely observed by candidate "+n)
 providers.setdefault(q,set()).add(n)
contracts=ROOT/"consumer-interfaces";contracts.mkdir()
tbds=[]
ver=lambda x:f"{x>>16}.{(x>>8)&255}.{x&255}"
for i,(q,names) in enumerate(sorted(providers.items())):
 p=contracts/f"contract-{i}.tbd";v=pt[q]
 p.write_text("--- !tapi-tbd\ntbd-version: 4\ntargets: [ arm64-ios ]\ninstall-name: "+json.dumps(q)+"\ncurrent-version: "+ver(v["current_version"])+"\ncompatibility-version: "+ver(v["compatibility_version"])+"\nexports:\n  - targets: [ arm64-ios ]\n    symbols: [ "+", ".join(json.dumps(n) for n in sorted(names))+" ]\n...\n")
 tbds.append(p)
consumer=OUT/"PublicConsumer.diagnostic.dylib"
args=[TOOLS/"ld64.lld","-arch","arm64","-platform_version","ios","15.0","15.0","-dylib","-install_name","@rpath/PublicConsumer.diagnostic.dylib","-undefined","error","--error-limit=0",obj,fw/"Flutter",*tbds,"-o",consumer]
run("actual-public-consumer-strict-link",args)
b=consumer.read_bytes();e=extras(b,"@rpath/PublicConsumer.diagnostic.dylib",("@rpath/Flutter.framework/Flutter",))
require({n for n,v in e["imports"].items() if v["provider"]=="@rpath/Flutter.framework/Flutter"}==expected_exports,"actual linked consumer Flutter import set differs")
require(not any(n.startswith("_objc_msgSend$") for n in e["imports"]),"unresolved selector stub escaped actual link")
for n in system:require(e["imports"][n]["provider"] in providers and n in providers[e["imports"][n]["provider"]],"unexpected actual linked system import")
proof["consumer_linked_binary"]={"sha256":sha(b),"bytes":len(b),"actual_imports":e["imports"],"loads":e["loads"]}
require(proof["consumer_linked_binary"]==prior_typed["consumer_linked_binary"] and sha(b)=="9cc7b6659e50fdd1bb24bf3d687dfb2ed735eec3648fd8cd1ae864fe395a6a9d","actual public consumer strict relink differs from typed v2")
proof["exact_consumer_relink_identical_to_v2"]=True
proof["consumer_flutter_imports"]=len(expected_exports);proof["consumer_system_import_contracts"]={k:sorted(v) for k,v in providers.items()}
proof["status"]="baseline-static-layout-actual-consumer-linked-not-packaged" if MODE=="baseline" else "unsigned-hybrid-diagnostic-static-package-and-actual-consumer-linked"
proof["not_installable_or_runtime_validated"]=True
write("diagnostic-static-gate.json",proof)
if MODE=="baseline":
 print("BASELINE_HYBRID_CONSUMER_LINKED",json.dumps({"source_link_run":LINK_RUN,"consumer_flutter_imports":proof["consumer_flutter_imports"],"consumer_linked_binary_sha256":proof["consumer_linked_binary"]["sha256"],"export_count":len(actual[LTO]["exports"]),"import_count":len(actual[LTO]["actual_imports"])}),flush=True)
 sys.exit(0)
# Only now emit portable tar; executable mode maintained and exact byte readback.
readme="""Diagnostic experimental 3.50.3 hybrid framework. One original Translation Swift TU was compiled on macOS; all other retained source-profile inputs were linked on Linux. This is the corrected ConnectionCollection, original-body Swift UIPress and new 64-entry typed shader candidate with the actual selected AccessibilityFeatures selector corrected. All three new group byte sequences were read back from the actual linked binary; no physical GPU claim. 3073/3077 selected, 3035 canonical; four test-related targets omitted. 57/57 public exports, 22/22 exact source resources and an actual linked public ObjC consumer passed static checks. This is not a complete original/full Linux framework, not a stock Flutter binary, not development-signed, not verified on an iPhone, and not claimed suitable for production/App Store. Runtime/Metal/provider ABI caveats remain. The original full framework assembler correctly refused this evidence. Do not install directly; treat as an experimental build candidate.
"""
(stage/"README-DIAGNOSTIC.txt").write_text(readme)
files={}
for p in sorted(stage.rglob("*")):
 if p.is_file():files[str(p.relative_to(stage))]={"bytes":p.stat().st_size,"sha256":sha(p.read_bytes()),"mode":oct(p.stat().st_mode&0o777)}
(stage/"diagnostic-package-manifest.json").write_text(json.dumps({"scope":proof["status"],"engine_revision":PIN,"chosen_profile":LTO,"files":files,"source_link_run":LINK_RUN,"runtime_verified":False},indent=2,sort_keys=True)+"\n")
tar=OUT/"hybrid-flutter-3.50.3-ios-arm64-typed-shader-ax-v3-diagnostic.tar.gz"
with tarfile.open(tar,"w:gz") as z:
 for p in sorted(stage.rglob("*")):z.add(p,arcname=p.relative_to(stage),recursive=False)
with tarfile.open(tar,"r:gz") as z:
 for n,v in files.items():
  f=z.getmember(n);require(f.isfile() and sha(z.extractfile(f).read())==v["sha256"] and f.size==v["bytes"],"archive readback mismatch "+n)
 require(z.getmember("Flutter.framework/Flutter").mode&0o111,"tar binary not executable")
proof["diagnostic_package_tar"]={"sha256":sha(tar.read_bytes()),"bytes":tar.stat().st_size,"regular_files_verified":len(files),"binary_sha256":BIN[LTO][1]}
write("diagnostic-static-gate.json",proof)
print("HYBRID_FRAMEWORK_STATIC_PACKAGE",json.dumps({k:v for k,v in proof.items() if k not in ("binary_profiles","consumer_linked_binary","source_resource_sha256")}),flush=True)
